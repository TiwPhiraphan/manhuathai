from typing import TypedDict


class MangaSelector(TypedDict):
    title: str
    cover: str
    status: str
    genres: str
    updatedAt: str
    chapter_list: str
    chapter_link: str
    chapter_updatedAt: str
    chapter_list_images: str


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
