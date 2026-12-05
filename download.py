import sys, json, string, requests
from pathlib import Path
from typing import TypedDict

print("\033]0;Manhuathai Offline Reader\007", end="")

class MangaSelector(TypedDict):
    title: str
    cover: str
    status: str
    genres: str
    updatedAt: str
    chapter_list: str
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

BASE_DIR = get_base_dir()
BASE62_ALPHABET = string.digits + string.ascii_lowercase + string.ascii_uppercase
USER_AGENT = 'Mozilla/5.0 (iPhone 17 Pro Max; CPU iPhone OS 19_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.8'
VIEWER_DIR = BASE_DIR / 'application'
STORAGE_PATH = VIEWER_DIR / 'storage.json'
IMG_BASE = VIEWER_DIR / 'images'
PREFIX_PATH = VIEWER_DIR / 'prefix.json'
MAX_TIMEOUT = (24, 240)
MAX_WORKER = 12
PORT = 80

session = requests.Session()
