import asyncio
import http.server
import os
import shutil
import webbrowser

from pyclack.core import Option
from pyclack.prompts import intro, outro
from pyclack.prompts.select import select
from pyclack.prompts.text import text

from .config import CLIENT_DIR, IMG_BASE, PORT
from .console import log_error
from .downloader import download_manhua
from .storage import Storage


class SPAHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(CLIENT_DIR), **kwargs)

    def log_request(self, code="-", size="-"):
        _ = code, size
        return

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
    http_server = ReusableHTTPServer(("127.0.0.1", PORT), SPAHandler)
    server_url = f"http://localhost:{PORT}/"
    print(f"\nServer running at {server_url}")
    print("Press Ctrl+C to stop\n")
    webbrowser.open(server_url)
    try:
        http_server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        http_server.shutdown()
        http_server.server_close()
        print("Server stopped.")


async def menu_async() -> None:
    error_message: str | None = None
    while True:
        intro('Manhuathai Offline Reader')
        if error_message:
            log_error(f"Error: {error_message}")
            error_message = None
        choice = await select(
            'Select progress:',
            options=[
                Option('download', 'Download / Update Manhua'),
                Option('delete', 'Delete Downloaded Manhua'),
                Option('read', 'Start Read (offline)'),
                Option('exit', 'Exit'),
            ]
        )
        if choice == 'download':
            manga_url = await text(
                'Manhuathai URL:',
                placeholder='https://www.manhuathai.com/manga/...',
                validate=lambda value: 'Please type URL' if not value.strip() else None
            )
            outro('')
            error_message = await download_manhua(manga_url.strip())
        elif choice == 'delete':
            storage = Storage.get()
            if not storage:
                outro('No downloaded manhua to delete.')
                continue

            manga_slug = await select(
                'Select downloaded manhua to delete:',
                options=[
                    Option(slug, f"{manga.get('title', slug)} ({slug})")
                    for slug, manga in storage.items()
                ]
            )
            manga_title = storage[manga_slug].get('title', manga_slug)
            confirmation = await select(
                f"Delete '{manga_title}' and its downloaded images?",
                options=[
                    Option('delete', 'Delete'),
                    Option('cancel', 'Cancel'),
                ]
            )
            if confirmation == 'cancel':
                outro('Deletion cancelled.')
                continue

            image_dir = (IMG_BASE / manga_slug).resolve()
            if image_dir.parent != IMG_BASE.resolve():
                raise ValueError(f"Invalid manga storage key: {manga_slug}")
            if image_dir.exists():
                shutil.rmtree(image_dir)
            storage.pop(manga_slug)
            Storage.set(storage)
            outro(f"'{manga_title}' deleted successfully.")
        elif choice == 'read':
            outro('Starting server...')
            server()
            return
        else:
            outro('Program terminated.')
            return


def menu() -> None:
    asyncio.run(menu_async())
