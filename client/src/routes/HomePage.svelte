<script lang="ts">
    import { onMount } from "svelte";
    import {
        BookOpen,
        Search,
        Sun,
        Moon,
        LayoutGrid,
        List,
        RefreshCw,
        FolderOpen,
        Sparkles,
        ChevronRight,
    } from "@lucide/svelte";
    import { toggleMode, mode } from "mode-watcher";
    import { navigate } from "../router";
    import type { ChapterItem, MangaWithSlug } from "../types/storage";
    import { statusLabel } from "../utils/status";

    let mangas = $state<MangaWithSlug[]>([]);
    let loading = $state(true);
    let error = $state<string | null>(null);
    let searchQuery = $state("");
    let selectedGenre = $state<string>("All");
    let sortBy = $state<"latest" | "title">("latest");
    let viewMode = $state<"grid" | "list">("grid");

    function normalizeStorageData(raw: unknown): MangaWithSlug[] {
        if (!raw) return [];
        if (Array.isArray(raw)) {
            return raw.filter((item): item is MangaWithSlug =>
                Boolean(item && item.slug && item.title),
            );
        }
        if (typeof raw === "object") {
            const obj = raw as Record<string, unknown>;
            if (Array.isArray(obj.mangas)) {
                return normalizeStorageData(obj.mangas);
            }
            return Object.entries(obj)
                .filter(([, value]) => value && typeof value === "object")
                .map(([slug, value]) => ({
                    slug,
                    ...(value as Omit<MangaWithSlug, "slug">),
                }))
                .filter((item) => Boolean(item.title));
        }
        return [];
    }

    async function loadStorage() {
        loading = true;
        error = null;
        try {
            const res = await fetch(`${import.meta.env.BASE_URL}storage.json`, {
                cache: "no-store",
            });
            if (!res.ok) {
                throw new Error(
                    `ไม่สามารถโหลด storage.json ได้ (HTTP ${res.status})`,
                );
            }
            const raw = await res.json();
            mangas = normalizeStorageData(raw);
        } catch (e) {
            error =
                e instanceof Error
                    ? e.message
                    : "เกิดข้อผิดพลาดในการโหลดข้อมูล";
        } finally {
            loading = false;
        }
    }

    onMount(() => {
        loadStorage();
    });

    const allGenres = $derived.by(() => {
        const set = new Set<string>();
        for (const m of mangas) {
            if (Array.isArray(m.genres)) {
                for (const g of m.genres) {
                    if (g) set.add(g);
                }
            }
        }
        return ["All", ...Array.from(set).sort()];
    });

    const filteredMangas = $derived.by(() => {
        const q = searchQuery.trim().toLowerCase();
        const list = mangas.filter((m) => {
            const matchesGenre =
                selectedGenre === "All" ||
                (Array.isArray(m.genres) && m.genres.includes(selectedGenre));
            if (!matchesGenre) return false;
            if (!q) return true;
            const inTitle = m.title.toLowerCase().includes(q);
            const inGenres =
                m.genres?.some((g) => g.toLowerCase().includes(q)) ?? false;
            return inTitle || inGenres;
        });
        return list.sort((a, b) => {
            if (sortBy === "title") {
                return a.title.localeCompare(b.title, "th");
            }
            return (b.updatedAt ?? "").localeCompare(a.updatedAt ?? "");
        });
    });

    function getChapterCount(chapters: number | ChapterItem[]): number {
        if (typeof chapters === "number") return chapters;
        if (Array.isArray(chapters)) return chapters.length;
        return 0;
    }

    function openManga(slug: string) {
        navigate(`/${slug}` as any);
    }
</script>

<div
    class="min-h-screen bg-zinc-50 text-zinc-900 transition-colors dark:bg-zinc-950 dark:text-zinc-100"
>
    <header
        class="sticky top-0 z-30 border-b border-zinc-200/80 bg-white/80 backdrop-blur-md dark:border-zinc-800/80 dark:bg-zinc-950/80"
    >
        <div
            class="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8"
        >
            <div class="flex items-center gap-3">
                <div
                    class="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500 text-white shadow-sm shadow-amber-500/20"
                >
                    <BookOpen class="h-5 w-5" />
                </div>
                <div>
                    <h1 class="text-base font-bold tracking-tight sm:text-lg">
                        ManhuaThai
                    </h1>
                    <p class="text-xs text-zinc-500 dark:text-zinc-400">
                        Offline Reader Library
                    </p>
                </div>
            </div>
            <div class="relative hidden max-w-md flex-1 md:block">
                <Search
                    class="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-zinc-400"
                />
                <input
                    type="search"
                    bind:value={searchQuery}
                    placeholder="ค้นหาชื่อเรื่อง, แนวเรื่อง..."
                    class="w-full rounded-xl border border-zinc-200 bg-zinc-100/70 py-2 pr-4 pl-10 text-sm transition outline-none focus:border-amber-500 focus:bg-white focus:ring-2 focus:ring-amber-500/20 dark:border-zinc-800 dark:bg-zinc-900 dark:focus:border-amber-500 dark:focus:bg-zinc-950"
                />
            </div>
            <div class="flex items-center gap-2">
                <div
                    class="hidden items-center rounded-xl border border-zinc-200 bg-zinc-100/70 p-1 sm:flex dark:border-zinc-800 dark:bg-zinc-900"
                >
                    <button
                        type="button"
                        onclick={() => (viewMode = "grid")}
                        aria-label="มุมมองตาราง"
                        class="cursor-pointer rounded-lg p-1.5 transition {viewMode ===
                        'grid'
                            ? 'bg-white text-amber-600 shadow-xs dark:bg-zinc-800 dark:text-amber-400'
                            : 'text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100'}"
                    >
                        <LayoutGrid class="h-4 w-4" />
                    </button>
                    <button
                        type="button"
                        onclick={() => (viewMode = "list")}
                        aria-label="มุมมองรายการ"
                        class="cursor-pointer rounded-lg p-1.5 transition {viewMode ===
                        'list'
                            ? 'bg-white text-amber-600 shadow-xs dark:bg-zinc-800 dark:text-amber-400'
                            : 'text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100'}"
                    >
                        <List class="h-4 w-4" />
                    </button>
                </div>

                <button
                    type="button"
                    onclick={loadStorage}
                    aria-label="รีเฟรชข้อมูล"
                    class="cursor-pointer flex h-9 w-9 items-center justify-center rounded-xl border border-zinc-200 bg-white text-zinc-600 transition hover:bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
                >
                    <RefreshCw
                        class="h-4 w-4 {loading ? 'animate-spin' : ''}"
                    />
                </button>

                <button
                    type="button"
                    onclick={toggleMode}
                    aria-label="สลับธีม"
                    class="cursor-pointer flex h-9 w-9 items-center justify-center rounded-xl border border-zinc-200 bg-white text-zinc-600 transition hover:bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
                >
                    {#if mode.current === "dark"}
                        <Sun class="h-4 w-4 text-amber-400" />
                    {:else}
                        <Moon class="h-4 w-4" />
                    {/if}
                </button>
            </div>
        </div>
        <div
            class="border-t border-zinc-200/60 px-4 py-2.5 md:hidden dark:border-zinc-800/60"
        >
            <div class="relative">
                <Search
                    class="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-zinc-400"
                />
                <input
                    type="search"
                    bind:value={searchQuery}
                    placeholder="ค้นหาชื่อเรื่อง, แนวเรื่อง..."
                    class="w-full rounded-xl border border-zinc-200 bg-zinc-100/70 py-2 pr-4 pl-10 text-sm transition outline-none focus:border-amber-500 focus:bg-white dark:border-zinc-800 dark:bg-zinc-900 dark:focus:border-amber-500"
                />
            </div>
        </div>
    </header>

    <main class="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        {#if !loading && !error && mangas.length > 0}
            <div
                class="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between"
            >
                <div
                    class="flex items-center gap-2 text-sm text-zinc-500 dark:text-zinc-400"
                >
                    <Sparkles class="h-4 w-4 text-amber-500" />
                    <span>
                        พบทั้งหมด <strong
                            class="font-semibold text-zinc-900 dark:text-zinc-100"
                        >
                            {filteredMangas.length}
                        </strong> เรื่อง
                    </span>
                </div>

                {#if allGenres.length > 1}
                    <div class="flex items-center gap-2 overflow-x-auto pb-1">
                        {#each allGenres as genre}
                            <button
                                type="button"
                                onclick={() => (selectedGenre = genre)}
                                class="cursor-pointer shrink-0 rounded-full px-3.5 py-1.5 text-xs font-medium transition {selectedGenre ===
                                genre
                                    ? 'bg-amber-500 text-white shadow-xs shadow-amber-500/20'
                                    : 'border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800'}"
                            >
                                {genre === "All" ? "ทั้งหมด" : genre}
                            </button>
                        {/each}
                    </div>
                {/if}
            </div>
        {/if}
        {#if loading}
            <div
                class="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6"
            >
                {#each Array(12) as _}
                    <div
                        class="animate-pulse overflow-hidden rounded-2xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900"
                    >
                        <div
                            class="aspect-3/4 w-full bg-zinc-200 dark:bg-zinc-800"
                        ></div>
                        <div class="space-y-2 p-3">
                            <div
                                class="h-4 w-3/4 rounded bg-zinc-200 dark:bg-zinc-800"
                            ></div>
                            <div
                                class="h-3 w-1/2 rounded bg-zinc-200 dark:bg-zinc-800"
                            ></div>
                        </div>
                    </div>
                {/each}
            </div>
        {:else if error}
            <div
                class="mx-auto my-16 max-w-md rounded-2xl border border-red-200 bg-red-50/70 p-6 text-center dark:border-red-900/50 dark:bg-red-950/20"
            >
                <p class="font-semibold text-red-700 dark:text-red-400">
                    โหลดข้อมูลไม่สำเร็จ
                </p>
                <p class="mt-1 text-sm text-red-600/80 dark:text-red-300/80">
                    {error}
                </p>
                <button
                    type="button"
                    onclick={loadStorage}
                    class="cursor-pointer mt-4 inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-red-700"
                >
                    <RefreshCw class="h-4 w-4" />
                    ลองใหม่อีกครั้ง
                </button>
            </div>
        {:else if mangas.length === 0}
            <div
                class="mx-auto my-16 max-w-lg rounded-3xl border border-dashed border-zinc-300 bg-white p-10 text-center dark:border-zinc-800 dark:bg-zinc-900/50"
            >
                <div
                    class="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-500/10 text-amber-500"
                >
                    <FolderOpen class="h-7 w-7" />
                </div>
                <h2 class="text-lg font-semibold">ยังไม่มีข้อมูลมังงะในคลัง</h2>
                <p
                    class="mt-2 text-sm leading-relaxed text-zinc-500 dark:text-zinc-400"
                >
                    เพิ่มเรื่องและตอนผ่านคำสั่ง <code
                        class="rounded bg-zinc-100 px-1.5 py-0.5 text-xs dark:bg-zinc-800"
                    >
                        python download.py
                    </code> แล้วกดรีเฟรชเพื่อเริ่มอ่านแบบออฟไลน์
                </p>
            </div>
        {:else if filteredMangas.length === 0}
            <div class="my-16 text-center">
                <p
                    class="text-base font-medium text-zinc-700 dark:text-zinc-300"
                >
                    ไม่พบเรื่องที่ตรงกับ "{searchQuery}"
                </p>
                <button
                    type="button"
                    onclick={() => {
                        searchQuery = "";
                        selectedGenre = "All";
                    }}
                    class="cursor-pointer mt-3 text-sm font-medium text-amber-600 hover:underline dark:text-amber-400"
                >
                    ล้างตัวกรองทั้งหมด
                </button>
            </div>
        {:else if viewMode === "grid"}
            <div
                class="grid grid-cols-2 gap-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6"
            >
                {#each filteredMangas as manga (manga.slug)}
                    {@const chapterCount = getChapterCount(manga.chapters)}
                    <button
                        type="button"
                        onclick={() => openManga(manga.slug)}
                        class="cursor-pointer group flex flex-col overflow-hidden rounded-2xl border border-zinc-200/80 bg-white text-left shadow-xs transition duration-200 hover:-translate-y-1 hover:border-amber-500/50 hover:shadow-md dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-amber-500/50"
                    >
                        <div
                            class="relative aspect-3/4 w-full overflow-hidden bg-zinc-200 dark:bg-zinc-800"
                        >
                            {#if manga.cover}
                                <img
                                    src={manga.cover}
                                    alt={manga.title}
                                    loading="lazy"
                                    class="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                                />
                            {:else}
                                <div
                                    class="flex h-full w-full items-center justify-center text-zinc-400"
                                >
                                    <BookOpen class="h-10 w-10 opacity-40" />
                                </div>
                            {/if}

                            {#if chapterCount > 0}
                                <span
                                    class="absolute right-2 bottom-2 rounded-lg bg-black/70 px-2 py-0.5 text-[11px] font-medium text-white backdrop-blur-xs"
                                >
                                    {chapterCount} ตอน
                                </span>
                            {/if}

                            {#if manga.status}
                                <span
                                    class="absolute top-2 left-2 rounded-lg bg-amber-500/90 px-2 py-0.5 text-[10px] font-semibold text-white uppercase backdrop-blur-xs"
                                >
                                    {statusLabel(manga.status)}
                                </span>
                            {/if}
                        </div>

                        <div class="flex flex-1 flex-col justify-between p-3">
                            <h2
                                class="line-clamp-2 text-sm font-semibold leading-snug group-hover:text-amber-600 dark:group-hover:text-amber-400"
                            >
                                {manga.title}
                            </h2>
                            {#if manga.genres && manga.genres.length > 0}
                                <p
                                    class="mt-1.5 truncate text-xs text-zinc-500 dark:text-zinc-400"
                                >
                                    {manga.genres.slice(0, 2).join(" • ")}
                                </p>
                            {/if}
                        </div>
                    </button>
                {/each}
            </div>
        {:else}
            <div class="space-y-3">
                {#each filteredMangas as manga (manga.slug)}
                    {@const chapterCount = getChapterCount(manga.chapters)}
                    <button
                        type="button"
                        onclick={() => openManga(manga.slug)}
                        class="cursor-pointer group flex w-full items-center gap-4 rounded-2xl border border-zinc-200/80 bg-white p-3 text-left transition hover:border-amber-500/50 hover:shadow-sm dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-amber-500/50"
                    >
                        <div
                            class="h-24 w-18 shrink-0 overflow-hidden rounded-xl bg-zinc-200 dark:bg-zinc-800"
                        >
                            {#if manga.cover}
                                <img
                                    src={manga.cover}
                                    alt={manga.title}
                                    loading="lazy"
                                    class="h-full w-full object-cover"
                                />
                            {:else}
                                <div
                                    class="flex h-full w-full items-center justify-center text-zinc-400"
                                >
                                    <BookOpen class="h-6 w-6 opacity-40" />
                                </div>
                            {/if}
                        </div>

                        <div class="min-w-0 flex-1">
                            <div class="flex items-center gap-2">
                                <h2
                                    class="truncate text-base font-semibold group-hover:text-amber-600 dark:group-hover:text-amber-400"
                                >
                                    {manga.title}
                                </h2>
                                {#if manga.status}
                                    <span
                                        class="rounded-md bg-amber-500/15 px-2 py-0.5 text-[11px] font-medium text-amber-600 dark:text-amber-400"
                                    >
                                        {statusLabel(manga.status)}
                                    </span>
                                {/if}
                            </div>

                            <div
                                class="mt-2 flex flex-wrap items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400"
                            >
                                {#if chapterCount > 0}
                                    <span
                                        class="font-medium text-zinc-700 dark:text-zinc-300"
                                    >
                                        {chapterCount} ตอน
                                    </span>
                                {/if}
                                {#if manga.genres && manga.genres.length > 0}
                                    <span>
                                        • {manga.genres.slice(0, 3).join(", ")}
                                    </span>
                                {/if}
                            </div>
                        </div>

                        <ChevronRight
                            class="h-5 w-5 shrink-0 text-zinc-400 transition group-hover:translate-x-0.5 group-hover:text-amber-500"
                        />
                    </button>
                {/each}
            </div>
        {/if}
    </main>
</div>
