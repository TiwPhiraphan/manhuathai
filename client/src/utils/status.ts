export function statusLabel(status?: string): string | undefined {
    if (!status) return status;

    const normalized = status.trim().toLowerCase().replace(/\s+/g, " ");
    const labels: Record<string, string> = {
        ongoing: "กำลังดำเนินเรื่อง",
        completed: "จบแล้ว",
        canceled: "ยกเลิกแล้ว",
        cancelled: "ยกเลิกแล้ว",
        "on hold": "พักอัปเดต",
        hiatus: "พักอัปเดต",
        upcoming: "ยังไม่เริ่มเผยแพร่",
    };
    return labels[normalized] ?? status;
}
