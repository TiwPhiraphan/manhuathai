import json

from .config import STORAGE_PATH
from .models import StorageData


class Storage:
    @staticmethod
    def get() -> StorageData:
        if STORAGE_PATH.exists():
            with open(STORAGE_PATH, 'r', encoding='utf-8') as storage_file:
                return json.load(storage_file)
        return {}

    @staticmethod
    def set(data: StorageData) -> None:
        with open(STORAGE_PATH, 'w', encoding='utf-8') as storage_file:
            json.dump(data, storage_file, ensure_ascii=False, indent=4)
