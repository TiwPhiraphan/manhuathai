import json
import re
from io import BytesIO
from pathlib import Path
from threading import local
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image

from .config import BASE62_ALPHABET, CLIENT_DIR, MAX_TIMEOUT, USER_AGENT
from .models import ScrambledImage


_thread_local = local()


def get_session() -> requests.Session:
    thread_session = getattr(_thread_local, 'session', None)
    if thread_session is None:
        thread_session = requests.Session()
        _thread_local.session = thread_session
    return thread_session


def get_content(url: str) -> BeautifulSoup | None:
    try:
        response = get_session().get(
            url,
            headers={'User-Agent': USER_AGENT, 'Referer': url},
            timeout=MAX_TIMEOUT
        )
        return BeautifulSoup(response.text, 'html.parser') if response.status_code == 200 else None
    except Exception as error:
        print(f'Error in get_content: {type(error).__name__}: {error}')
        return None


def get_serve_path(path: Path, base: Path) -> str:
    return "/" + path.relative_to(base).as_posix()


def download_image(url: str, referer: str, output: Path) -> None:
    response = get_session().get(
        url,
        headers={'User-Agent': USER_AGENT, 'Referer': referer},
        timeout=MAX_TIMEOUT
    )
    response.raise_for_status()
    output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(BytesIO(response.content)) as image:
        image.save(output, format='WEBP', quality=90, method=6)


def stitch_image(url: str, referer: str, pattern: list[list[int]], output_path: Path) -> None:
    if not pattern:
        raise ValueError('Pattern cannot be empty')
    response = get_session().get(
        url,
        headers={'User-Agent': USER_AGENT, 'Referer': referer},
        timeout=MAX_TIMEOUT
    )
    response.raise_for_status()
    with Image.open(BytesIO(response.content)) as source_image:
        source_image = source_image.convert('RGB')
        xs = sorted({piece[0] for piece in pattern})
        ys = sorted({piece[1] for piece in pattern})
        if len(xs) < 2 or len(ys) < 2:
            raise ValueError('Invalid pattern: cannot determine tile size')
        tile_width = xs[1] - xs[0]
        tile_height = ys[1] - ys[0]
        if tile_width <= 0 or tile_height <= 0:
            raise ValueError('Invalid tile dimensions')
        width = max(xs) + tile_width
        height = max(ys) + tile_height
        canvas = Image.new('RGB', (width, height))
        for destination_x, destination_y, source_x, source_y in pattern:
            tile = source_image.crop((
                source_x,
                source_y,
                source_x + tile_width,
                source_y + tile_height
            ))
            canvas.paste(tile, (destination_x, destination_y))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path, format='WEBP', quality=90, method=6)


def decode_scrambled_image(script: str) -> ScrambledImage | None:
    match = re.search(
        r"eval\(function\(p,a,c,k,e,d\).*?\}\('(.+?)',(\d+),(\d+),'(.*?)'\.split\('\|'\)",
        script,
        re.DOTALL
    )
    if not match:
        return None
    payload, radix, count, dictionary = match.groups()
    radix = int(radix)
    count = int(count)
    if not 2 <= radix <= len(BASE62_ALPHABET):
        return None
    words = dictionary.split("|")

    def encode(number: int) -> str:
        result = ""
        while number:
            result = BASE62_ALPHABET[number % radix] + result
            number //= radix
        return result or "0"

    for word_index in range(count - 1, -1, -1):
        key = encode(word_index)
        if word_index < len(words) and words[word_index]:
            payload = re.sub(
                r"\b" + re.escape(key) + r"\b",
                lambda _: words[word_index],
                payload
            )
    source_match = re.search(r'<img\s+src=[\'"]([^\'"]+)', payload)
    if not source_match:
        return None
    pieces_match = re.search(
        r"var\s+sovleImage\s*=\s*(\[\[.*?\]\])\s*;",
        payload,
        re.DOTALL
    )
    if not pieces_match:
        return None
    raw_pieces = json.loads(pieces_match.group(1))
    pieces = [
        [int(float(value)) for value in piece]
        for piece in raw_pieces
    ]
    return {'src': source_match.group(1), 'pieces': pieces}


def download_images(url: str, output: Path, chapter_images_selector: str) -> list[str]:
    page_content = get_content(url)
    if page_content is None:
        return []
    image_container = page_content.select_one(chapter_images_selector)
    content_elements = image_container.find_all(['img', 'script']) if image_container else []
    image_paths: list[str] = []
    for element_index, content_element in enumerate(content_elements, start=1):
        if content_element.name == 'script' and content_element.string:
            scrambled_image = decode_scrambled_image(content_element.string)
            if scrambled_image:
                image_path = output / f"{element_index:03d}.webp"
                stitch_image(
                    scrambled_image['src'],
                    url,
                    scrambled_image['pieces'],
                    image_path
                )
                image_paths.append(get_serve_path(image_path, CLIENT_DIR))
        elif content_element.name == 'img':
            image_url = content_element.get('src')
            if image_url:
                image_path = output / f"{element_index:03d}.webp"
                download_image(image_url, url, image_path)
                image_paths.append(get_serve_path(image_path, CLIENT_DIR))

    if not image_paths:
        for script_tag in page_content.find_all('script'):
            script_text = script_tag.string or script_tag.get_text()
            if not script_text or 'ts_reader.run' not in script_text:
                continue
            json_match = re.search(
                r'ts_reader\.run\((\{.*?\})\)',
                script_text,
                re.DOTALL
            )
            if not json_match:
                continue
            try:
                reader_data = json.loads(json_match.group(1))
            except json.JSONDecodeError as error:
                print(f'Error parsing ts_reader data: {error}')
                continue
            sources = reader_data.get('sources') if isinstance(reader_data, dict) else None
            if not isinstance(sources, list) or not sources or not isinstance(sources[0], dict):
                continue
            image_urls = sources[0].get('images', [])
            if not isinstance(image_urls, list):
                continue
            for image_index, image_url in enumerate(image_urls, start=1):
                if not isinstance(image_url, str) or not image_url.strip():
                    continue
                image_path = output / f"{image_index:03d}.webp"
                download_image(urljoin(url, image_url.strip()), url, image_path)
                image_paths.append(get_serve_path(image_path, CLIENT_DIR))
            if image_paths:
                break
    return image_paths
