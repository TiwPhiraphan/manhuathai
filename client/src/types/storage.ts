export type MangaStatus =
  | 'Ongoing'
  | 'Completed'
  | 'Canceled'
  | 'On Hold'
  | 'Upcoming'
  | 'Hiatus';

export interface ChapterItem {
  id: string;
  title: string;
  pages: string[];
  updatedAt?: string;
}

export interface MangaEntry {
  title: string;
  cover?: string;
  status?: MangaStatus | string;
  genres?: string[];
  updatedAt?: string;
  chapters: ChapterItem[];
}

export type StorageSchema = Record<string, MangaEntry>;

export interface MangaWithSlug extends MangaEntry {
  slug: string;
}
