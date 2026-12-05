export type MangaStatus = 'Ongoing' | 'Completed' | 'Hiatus';

export interface ChapterItem {
  /** ใช้เป็นพารามิเตอร์ :chapter ใน URL (เช่น "1", "2", "10.5") */
  id: string;
  /** ชื่อตอนที่แสดงผล */
  title: string;
  /** รายชื่อ path รูปภาพแต่ละหน้า (อ้างอิงจากโฟลเดอร์ public/) */
  pages: string[];
  /** วันที่อัปเดตตอน (optional) */
  updatedAt?: string;
}

export interface MangaEntry {
  /** ชื่อเรื่อง */
  title: string;
  /** path รูปปก (อ้างอิงจากโฟลเดอร์ public/) */
  cover?: string;
  /** สถานะเรื่อง */
  status?: MangaStatus | string;
  /** แนวเรื่อง */
  genres?: string[];
  /** วันที่อัปเดตล่าสุด (optional) */
  updatedAt?: string;
  /** รายการตอนทั้งหมด */
  chapters: ChapterItem[];
}

/** โครงสร้างหลักของ public/storage.json (ใช้ slug เป็น key) */
export type StorageSchema = Record<string, MangaEntry>;

/** รูปแบบพร้อม slug สำหรับใช้แสดงผลในหน้า HomePage */
export interface MangaWithSlug extends MangaEntry {
  slug: string;
}
