import os, re, sys, http, json, string, shutil, asyncio, requests, tldextract, webbrowser, http.server
from pathlib import Path
from typing import TypedDict
from bs4 import BeautifulSoup
from pyclack.prompts import intro, outro
from pyclack.prompts.text import text
from pyclack.prompts.select import select
from pyclack.core import Option
from urllib.parse import urlparse
from io import BytesIO
from PIL import Image

print("\033]0;Manhuathai Offline Reader\007", end="")

RED = "\033[31m"
GRAY = "\033[90m"
RESET = "\033[0m"

class MangaSelector(TypedDict):
    title: str
    cover: str
    status: str
    genres: str
    updatedAt: str
    chapter_list: str
    chapter_link: str
    chapter_updatedAt: str
class MangaSource(TypedDict):
    domain: str
    selector: MangaSelector
MangaPrefix = list[MangaSource]

class ChapterItem(TypedDict, total=False):
    id: str
    title: str
    pages: list[str]
    updatedAt: str
class MangaEntry(TypedDict, total=False):
    title: str
    cover: str
    status: str
    genres: list[str]
    updatedAt: str
    chapters: list[ChapterItem]
StorageData = dict[str, MangaEntry]

class ScrambledImage(TypedDict):
    src: str
    pieces: list[list[int]]

def log_error(msg: str) -> None:
    terminal = shutil.get_terminal_size(fallback=(80, 24))
    max_msg_length = terminal.columns - 3
    print(f"{GRAY}│{RESET}")
    print(f"{RED}■{RESET}  {RED}{msg if len(msg) <= max_msg_length else msg[:max_msg_length - 3] + '...'}{RESET}")

def is_url(text: str) -> bool:
    try:
        result = urlparse(text)
        return all([result.scheme in ("http", "https"), result.netloc])
    except ValueError:
        return False

def get_serve_path(path: Path, base: Path) -> str:
    return "/" + path.relative_to(base).as_posix()

def get_slug(url: str) -> str:
    return urlparse(url).path.rstrip("/").split("/")[-1]

def get_base_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    else:
        return Path(__file__).resolve().parent

def get_prefix() -> MangaPrefix:
    if PREFIX_PATH.exists():
        with open(PREFIX_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    else:
        return []

def get_content(url: str) -> BeautifulSoup | None:
    try:
        response = session.get(url, headers={
            'User-Agent': USER_AGENT,
            'Referer': url
        }, timeout=MAX_TIMEOUT)
        return BeautifulSoup(response.text, 'html.parser') if response.status_code == 200 else None
    except Exception as e:
        print(f'Error in get_content: {type(e).__name__}: {e}')
        return None

def download_image(url: str, referer: str, output: Path) -> None:
    res = session.get(
        url,
        headers={'User-Agent': USER_AGENT, 'Referer': referer},
        timeout=MAX_TIMEOUT
    )
    res.raise_for_status()
    output.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(BytesIO(res.content)) as img:
        img.save(output, format='WEBP', quality=90, method=6)

def stitch_image(url: str, referer: str, pattern: list[list[int]], output_path: Path) -> None:
    if not pattern:
        raise ValueError('Pattern cannot be empty')
    res = session.get(url, headers={'User-Agent': USER_AGENT, 'Referer': referer}, timeout=MAX_TIMEOUT)
    res.raise_for_status()
    with Image.open(BytesIO(res.content)) as img:
        img = img.convert('RGB')
        xs = sorted({p[0] for p in pattern})
        ys = sorted({p[1] for p in pattern})
        if len(xs) < 2 or len(ys) < 2:
            raise ValueError('Invalid pattern: cannot determine tile size')
        tile_w = xs[1] - xs[0]
        tile_h = ys[1] - ys[0]
        if tile_w <= 0 or tile_h <= 0:
            raise ValueError('Invalid tile dimensions')
        width = max(xs) + tile_w
        height = max(ys) + tile_h
        canvas = Image.new('RGB', (width, height))
        for dx, dy, sx, sy in pattern:
            tile = img.crop((
                sx, sy,
                sx + tile_w,
                sy + tile_h
            ))
            canvas.paste(tile, (dx, dy))
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path)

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
    words = dictionary.split("|")
    def encode(number: int) -> str:
        chars = "0123456789abcdefghijklmnopqrstuvwxyz"
        result = ""
        while number:
            result = chars[number % radix] + result
            number //= radix
        return result or "0"
    for i in range(count - 1, -1, -1):
        key = encode(i)
        if i < len(words) and words[i]:
            payload = re.sub(
                r"\b" + re.escape(key) + r"\b",
                lambda _: words[i],
                payload
            )
    src_match = re.search(
        r'<img\s+src=[\'"]([^\'"]+)',
        payload
    )
    if not src_match:
        return None
    array_match = re.search(
        r"var\s+sovleImage\s*=\s*(\[\[.*?\]\])\s*;",
        payload,
        re.DOTALL
    )
    if not array_match:
        return None
    raw_pieces = json.loads(array_match.group(1))
    pieces = [
        [int(float(value)) for value in piece]
        for piece in raw_pieces
    ]
    return {
        "src": src_match.group(1),
        "pieces": pieces
    }

class Storage:
    @staticmethod
    def get() -> StorageData:
        if STORAGE_PATH.exists():
            with open(STORAGE_PATH, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    @staticmethod
    def set(data: StorageData) -> None:
        with open(STORAGE_PATH, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

GLOBAL_ERROR: str | None = None

BASE_DIR = get_base_dir()
BASE62_ALPHABET = string.digits + string.ascii_lowercase + string.ascii_uppercase
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36'
CLIENT_DIR = BASE_DIR / 'application'
STORAGE_PATH = CLIENT_DIR / 'storage.json'
IMG_BASE = CLIENT_DIR / 'images'
PREFIX_PATH = CLIENT_DIR / 'prefix.json'
MAX_TIMEOUT = (24, 240)
MAX_WORKER = 12
PORT = 80

session = requests.Session()
prefix = get_prefix()

def download_images(url: str, output: Path) -> list[str]:
    content = get_content(url)
    if content is None:
        return []
    container = content.select_one('.read-container .text-center')
    if not container:
        return []
    elements = container.find_all(['img', 'script'])
    images_paths: list[str] = []
    for index, elem in enumerate(elements, start=1):
        if elem.name == 'script' and elem.string:
            scrambled = decode_scrambled_image(elem.string)
            if scrambled:
                img_url = scrambled['src']
                pieces = scrambled['pieces']
                img_path = output / f"{index:03d}.webp"
                stitch_image(img_url, url, pieces, img_path)
                images_paths.append(get_serve_path(img_path, CLIENT_DIR))
        elif elem.name == 'img':
            img_url = elem.get('src')
            if img_url:
                img_path = output / f"{index:03d}.webp"
                download_image(img_url, url, img_path)
                images_paths.append(get_serve_path(img_path, CLIENT_DIR))
    return images_paths

def download_manhua(url: str) -> None:
    global GLOBAL_ERROR

    if not is_url(url):
        GLOBAL_ERROR = f"Invalid URL: {url}"
        return
    
    selector: MangaSelector | None = None
    for source in prefix:
        if source['domain'] in url:
            selector = source['selector']
            break
    if not selector:
        result = tldextract.extract(url)
        GLOBAL_ERROR = f"Domain not supported: {result.domain}.{result.suffix}"
        return

    slug = get_slug(url)
    storage = Storage.get()
    stored_manga = storage.get(slug)

    FOLDER_TARGET = CLIENT_DIR / 'images' / slug

    if not FOLDER_TARGET.exists():
        FOLDER_TARGET.mkdir(parents=True, exist_ok=True)

    if stored_manga:
        outro(f"{stored_manga['title']} already exists. Updating...")
        # ดึงข้อมูลใหม่เทียบกับ stored_manga และอัปเดตเฉพาะตอนที่ไม่มี ให้ user เลือกเองว่าโหลดตอนไหนบ้าง pyclack input ให้ user กรอกตอน "n-n" หรือ "ALL|A" (ignore upper/lower case) เพื่อโหลดทุกตอน
    else:
        # ถามเหมือนอัปเดท แต่ไม่ต้องเทียบกับ stored_manga เพราะไม่มีข้อมูลเก่า
        content = get_content(url)
        if content is None:
            outro(f"Failed to fetch content from URL: {url}")
            return
        title = content.select_one(selector['title']).get_text(strip=True) if selector.get('title') else ''
        cover = content.select_one(selector['cover']).attrs.get('data-src', '') if selector.get('cover') else ''
        status = content.select_one(selector['status']).get_text(strip=True) if selector.get('status') else ''
        genres = content.select_one(selector['genres']).get_text(strip=True) if selector.get('genres') else ''
        updatedAt = content.select_one(selector['updatedAt']).get_text(strip=True) if selector.get('updatedAt') else ''
        chapter_list_elem = content.select(selector['chapter_list']) if selector.get('chapter_list') else None

        if not cover == '':
            cover_path = FOLDER_TARGET / 'cover.webp'
            download_image(cover, url, cover_path)
            cover = get_serve_path(cover_path, CLIENT_DIR)
        
        chapters: list[ChapterItem] = []
        if chapter_list_elem:
            for chapter_elem in chapter_list_elem:
                atag = chapter_elem.find(selector['chapter_link'] if selector.get('chapter_link') else 'a')
                chapter_date = chapter_elem.find(selector['chapter_updatedAt'] if selector.get('chapter_updatedAt') else 'span')
                chapter_id = atag['href'].rstrip('/').split('/')[-1].split('-')[-1]
                chapter_title = f"Chapter {chapter_id}"
                images = download_images(atag['href'], FOLDER_TARGET / chapter_id)
                chapters.append({'id': chapter_id, 'title': chapter_title, 'pages': images, 'updatedAt': chapter_date.get_text(strip=True) if chapter_date else ''})
        else:
            GLOBAL_ERROR = f"No chapters found for: {url}"
            return

        manga_entry: MangaEntry = {
            'title': title,
            'cover': cover,
            'status': status,
            'genres': [g.strip() for g in genres.split(',')] if genres else [],
            'updatedAt': updatedAt,
            'chapters': chapters
        }
        storage[slug] = manga_entry
        Storage.set(storage)
        outro(f"Manga '{title}' {('downloaded' if not stored_manga else 'updated')} successfully.")

class SPAHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(CLIENT_DIR), **kwargs)
    def do_GET(self):
        path = self.translate_path(self.path)
        if os.path.isfile(path):
            return super().do_GET()
        self.path = "/index.html"
        return super().do_GET()

class ReusableHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

def server() -> None:
    if not CLIENT_DIR.is_dir():
        raise FileNotFoundError(
            f"Build directory not found: {CLIENT_DIR}\n"
            "Please run 'npm run build' first."
        )
    server = ReusableHTTPServer(("127.0.0.1", PORT), SPAHandler)
    url = f"http://localhost:{PORT}/"
    print(f"\nServer running at {url}")
    print("Press Ctrl+C to stop\n")
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.shutdown()
        server.server_close()
        print("Server stopped.")

async def menu_async() -> None:
    global GLOBAL_ERROR
    intro('Manhuathai Offline Reader')
    if GLOBAL_ERROR:
        log_error(f"Error: {GLOBAL_ERROR}")
        GLOBAL_ERROR = None
    choice = await select(
        'Select progress:',
        options=[
            Option('download', 'Download / Update Manhua'),
            Option('delete',   'Delete Downloaded Manhua'),
            Option('read',     'Start Read (offline)'),
            Option('exit',     'Exit'),
        ]
    )
    if choice == 'download':
        url = await text(
            'Manhuathai URL:',
            placeholder='https://www.manhuathai.com/manga/...',
            validate=lambda v: 'Please type URL' if not v.strip() else None
        )
        outro('')
        download_manhua(url.strip())
        await menu_async()
    elif choice == 'read':
        outro('Starting server...')
        server()
    # elif choice == 'delete':
    else:
        outro('Program terminated.')

def menu() -> None:
    asyncio.run(menu_async())

if __name__ == '__main__':
    menu()
