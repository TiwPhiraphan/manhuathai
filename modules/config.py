import json
import string
import sys
from pathlib import Path

from .models import MangaPrefix


def get_base_dir() -> Path:
    if getattr(sys, 'frozen', False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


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


def load_prefix() -> MangaPrefix:
    if PREFIX_PATH.exists():
        with open(PREFIX_PATH, 'r', encoding='utf-8') as prefix_file:
            return json.load(prefix_file)
    return []


MANGA_PREFIX = load_prefix()
