import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlparse

import tldextract
from pyclack.prompts import outro
from pyclack.prompts.text import text

from .config import CLIENT_DIR, IMG_BASE, MANGA_PREFIX, MAX_WORKER
from .console import log_status
from .models import ChapterItem, MangaSelector, MangaEntry
from .network import download_image, download_images, get_content, get_serve_path
from .storage import Storage


def is_url(value: str) -> bool:
    try:
        parsed_url = urlparse(value)
        return all([parsed_url.scheme in ("http", "https"), parsed_url.netloc])
    except ValueError:
        return False


def get_slug(url: str) -> str:
    return urlparse(url).path.rstrip("/").split("/")[-1]


async def download_manhua(manga_url: str) -> str | None:
    if not is_url(manga_url):
        return f"Invalid URL: {manga_url}"

    manga_selector: MangaSelector | None = None
    for manga_source in MANGA_PREFIX:
        if manga_source['domain'] in manga_url:
            manga_selector = manga_source['selector']
            break
    if not manga_selector:
        domain = tldextract.extract(manga_url)
        return f"Domain not supported: {domain.domain}.{domain.suffix}"
    chapter_images_selector = manga_selector.get('chapter_list_images')
    if not chapter_images_selector:
        return f"Missing chapter_list_images selector for: {manga_url}"

    manga_slug = get_slug(manga_url)
    if not manga_slug or manga_slug in {'.', '..'} or '/' in manga_slug or '\\' in manga_slug:
        return f"Invalid manga URL path: {manga_url}"

    storage = Storage.get()
    stored_manga = storage.get(manga_slug)
    log_status("Fetching manga details and chapter list...")
    page_content = get_content(manga_url)
    if page_content is None:
        return f"Failed to fetch content from URL: {manga_url}"

    def get_text(selector_key: str) -> str:
        css_selector = manga_selector.get(selector_key)
        element = page_content.select_one(css_selector) if css_selector else None
        return element.get_text(strip=True) if element else ''

    def get_genres() -> list[str]:
        css_selector = manga_selector.get('genres')
        element = page_content.select_one(css_selector) if css_selector else None
        if not element:
            return []
        links = [a.get_text(strip=True) for a in element.select('a')]
        links = [g for g in links if g]
        if links:
            return links
        return [g.strip() for g in element.get_text().split(',') if g.strip()]

    manga_title = get_text('title') or (stored_manga or {}).get('title', '')
    manga_status = get_text('status') or (stored_manga or {}).get('status', '')
    manga_genres = get_genres() or (stored_manga or {}).get('genres', [])
    updated_at = get_text('updatedAt') or (stored_manga or {}).get('updatedAt', '')
    log_status(f"Loaded manga: {manga_title or manga_slug}")

    cover_element = page_content.select_one(manga_selector['cover']) if manga_selector.get('cover') else None
    cover_url = ''
    if cover_element:
        cover_url = cover_element.get('data-src') or cover_element.get('src') or ''

    chapter_elements = page_content.select(manga_selector['chapter_list']) if manga_selector.get('chapter_list') else []
    if not chapter_elements:
        return f"No chapters found for: {manga_url}"

    manga_image_dir = IMG_BASE / manga_slug
    if not manga_image_dir.exists():
        manga_image_dir.mkdir(parents=True, exist_ok=True)

    failures: list[str] = []
    cover = (stored_manga or {}).get('cover', '')
    if cover_url:
        cover_path = manga_image_dir / 'cover.webp'
        log_status("Downloading cover image...")
        try:
            download_image(cover_url, manga_url, cover_path)
            cover = get_serve_path(cover_path, CLIENT_DIR)
            log_status("Cover image downloaded.")
        except Exception as error:
            failures.append(f"Cover: {error}")
            log_status(f"Cover image failed: {error}")

    existing_chapters = (stored_manga or {}).get('chapters', [])
    existing_by_id = {
        chapter['id']: chapter
        for chapter in existing_chapters
        if chapter.get('id')
    }

    scraped_chapters: list[ChapterItem] = []
    chapter_urls: dict[str, str] = {}
    seen_chapter_ids: set[str] = set()
    chapter_link_selector = manga_selector.get('chapter_link') or 'a'
    chapter_date_selector = manga_selector.get('chapter_updatedAt') or 'span'
    for chapter_element in chapter_elements:
        chapter_link_element = chapter_element.select_one(chapter_link_selector)
        chapter_href = chapter_link_element.get('href') if chapter_link_element else None
        if not chapter_href:
            failures.append('Skipped a chapter with no link.')
            continue
        chapter_name = urlparse(chapter_href).path.rstrip('/').split('/')[-1]
        chapter_id = chapter_name.split('-')[-1]
        if not chapter_id or chapter_id in seen_chapter_ids:
            continue
        seen_chapter_ids.add(chapter_id)
        chapter_date_element = chapter_element.select_one(chapter_date_selector)
        scraped_chapters.append({
            'id': chapter_id,
            'title': f"Chapter {chapter_id}",
            'updatedAt': chapter_date_element.get_text(strip=True) if chapter_date_element else ''
        })
        chapter_urls[chapter_id] = urljoin(manga_url, chapter_href)

    if not scraped_chapters:
        return f"No valid chapters found for: {manga_url}"
    log_status(f"Found {len(scraped_chapters)} chapter(s) on the site.")

    pending_chapters = [
        chapter for chapter in scraped_chapters
        if not existing_by_id.get(chapter['id'], {}).get('pages')
    ]
    already_downloaded_count = len(scraped_chapters) - len(pending_chapters)
    log_status(
        f"Already downloaded: {already_downloaded_count}; "
        f"new chapters available: {len(pending_chapters)}."
    )
    selected_chapters = pending_chapters
    if pending_chapters:
        chapter_ids = [chapter['id'] for chapter in pending_chapters]
        preview = ', '.join(chapter_ids[:20])
        if len(chapter_ids) > 20:
            preview += f", ... ({len(chapter_ids) - 20} more)"
        log_status(f"New chapters available: {preview}")

        numeric_chapter_ids: dict[str, Decimal] = {}
        for chapter in pending_chapters:
            try:
                numeric_chapter_ids[chapter['id']] = Decimal(chapter['id'])
            except InvalidOperation:
                continue

        def validate_chapter_selection(value: str) -> str | None:
            normalized = value.strip().casefold()
            if normalized in {'all', 'a'}:
                return None
            match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)', normalized)
            if not match:
                return 'Enter a chapter range like 1-10 or ALL.'
            start, end = sorted((Decimal(match.group(1)), Decimal(match.group(2))))
            if not any(start <= chapter_number <= end for chapter_number in numeric_chapter_ids.values()):
                return 'No new chapters match that range.'
            return None

        selection = await text(
            'Chapters to download (range or ALL):',
            placeholder='1-10 or ALL',
            validate=validate_chapter_selection
        )
        normalized_selection = selection.strip().casefold()
        if normalized_selection in {'all', 'a'}:
            selected_chapters = pending_chapters
        else:
            match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)', normalized_selection)
            if match:
                start, end = sorted((Decimal(match.group(1)), Decimal(match.group(2))))
                selected_chapters = [
                    chapter for chapter in pending_chapters
                    if chapter['id'] in numeric_chapter_ids
                    and start <= numeric_chapter_ids[chapter['id']] <= end
                ]
        log_status(
            f"Selected {len(selected_chapters)}/{len(pending_chapters)} new chapter(s)."
        )

    if MAX_WORKER < 1:
        raise ValueError('MAX_WORKER must be at least 1')

    downloaded_pages: dict[str, list[str]] = {}
    if selected_chapters:
        worker_count = min(MAX_WORKER, len(selected_chapters))
        total_chapters = len(selected_chapters)
        completed_chapters = 0
        log_status(
            f"Downloading {total_chapters} chapter(s) with {worker_count} worker(s) "
            f"(0/{total_chapters} complete)..."
        )
        with ThreadPoolExecutor(max_workers=worker_count) as executor:
            futures = {
                executor.submit(
                    download_images,
                    chapter_urls[chapter['id']],
                    manga_image_dir / chapter['id'],
                    chapter_images_selector
                ): chapter
                for chapter in selected_chapters
            }
            for future in as_completed(futures):
                chapter = futures[future]
                completed_chapters += 1
                try:
                    image_paths = future.result()
                    if not image_paths:
                        raise ValueError('No images were downloaded')
                    downloaded_pages[chapter['id']] = image_paths
                    log_status(
                        f"Progress {completed_chapters}/{total_chapters}: "
                        f"{chapter['title']} downloaded ({len(image_paths)} page(s))."
                    )
                except Exception as error:
                    failures.append(f"{chapter['title']}: {error}")
                    log_status(
                        f"Progress {completed_chapters}/{total_chapters}: "
                        f"{chapter['title']} failed: {error}"
                    )

    saved_chapters: list[ChapterItem] = []
    for chapter in scraped_chapters:
        chapter_id = chapter['id']
        image_paths = downloaded_pages.get(chapter_id)
        existing_chapter = existing_by_id.get(chapter_id)
        if image_paths:
            saved_chapters.append({**chapter, 'pages': image_paths})
        elif existing_chapter and existing_chapter.get('pages'):
            saved_chapters.append({**chapter, 'pages': existing_chapter['pages']})
    scraped_ids = {chapter['id'] for chapter in scraped_chapters}
    saved_chapters.extend(
        chapter for chapter in existing_chapters
        if chapter.get('id') not in scraped_ids and chapter.get('pages')
    )

    manga_entry: MangaEntry = {
        'title': manga_title,
        'cover': cover,
        'status': manga_status,
        'genres': manga_genres or (stored_manga or {}).get('genres', []),
        'updatedAt': updated_at,
        'chapters': saved_chapters
    }
    log_status("Saving manga and chapter information...")
    storage[manga_slug] = manga_entry
    Storage.set(storage)

    error_message = 'Some downloads failed: ' + '; '.join(failures) if failures else None
    downloaded_count = len(downloaded_pages)
    downloaded_page_count = sum(len(image_paths) for image_paths in downloaded_pages.values())
    if pending_chapters:
        outro(
            f"Manga '{manga_title}' saved. Downloaded {downloaded_count} new chapter(s), "
            f"{downloaded_page_count} page(s)."
        )
    else:
        outro(f"Manga '{manga_title}' is already up to date.")
    return error_message
