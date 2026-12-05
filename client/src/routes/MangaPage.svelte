<script lang="ts">
    import { onMount } from "svelte";
    import {
        ArrowLeft,
        BookOpen,
        CalendarDays,
        ChevronRight,
        Clock3,
        Home,
        Play,
        Sun,
        Moon,
    } from "@lucide/svelte";
    import { mode, toggleMode } from "mode-watcher";
    import { toast } from "svelte-sonner";
    import Centered from "../components/Centered.svelte";
    import Loading from "../components/LoadingPage.svelte";
    import NotFound from "../AppNotFound.svelte";
    import { navigate, route } from "../router";
    import type { ChapterItem, MangaEntry, StorageSchema } from "../types/storage";

    const slug = route.params.slug as string;
    let manga = $state<MangaEntry | null>(null);
    let loading = $state(true);
    let error = $state<string | null>(null);

    const chapters = $derived.by(() =>
        [...(manga?.chapters ?? [])].sort((a, b) => {
            const aNumber = Number(a.id);
            const bNumber = Number(b.id);
            if (Number.isFinite(aNumber) && Number.isFinite(bNumber)) {
                return bNumber - aNumber;
            }
            return b.id.localeCompare(a.id, "th", { numeric: true });
        }),
    );

    async function loadManga() {
        loading = true;
        error = null;
        try {
            const response = await fetch(
                `${import.meta.env.BASE_URL}storage.json`,
                { cache: "no-store" },
            );
            if (!response.ok) {
                throw new Error(`โหลดข้อมูลไม่สำเร็จ (HTTP ${response.status})`);
            }
            const data = (await response.json()) as StorageSchema;
            manga = Object.hasOwn(data, slug) ? data[slug] : null;
        } catch (cause) {
            error =
                cause instanceof Error
                    ? cause.message
                    : "เกิดข้อผิดพลาดในการโหลดข้อมูล";
            toast.error(error);
        } finally {
            loading = false;
        }
    }

    function openChapter(chapter: ChapterItem) {
        navigate(`/${slug}/${encodeURIComponent(chapter.id)}` as any);
    }

    function formatDate(value?: string) {
        if (!value) return null;
        const date = new Date(value);
        if (Number.isNaN(date.getTime())) return value;
        return new Intl.DateTimeFormat("th-TH", {
            dateStyle: "medium",
        }).format(date);
    }

    function statusLabel(status?: string) {
        if (status === "Ongoing") return "กำลังดำเนินเรื่อง";
        if (status === "Completed") return "จบแล้ว";
        if (status === "Hiatus") return "พักอัปเดต";
        return status;
    }

    onMount(loadManga);
</script>

{#if loading}
    <Centered>
        <Loading />
    </Centered>
{:else if error}
    <main class="flex min-h-screen items-center justify-center bg-zinc-50 px-5 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
        <section class="max-w-md text-center">
            <BookOpen class="mx-auto h-10 w-10 text-amber-500" />
            <h1 class="mt-4 text-xl font-semibold">เปิดข้อมูลเรื่องนี้ไม่ได้</h1>
            <p class="mt-2 text-sm text-zinc-500 dark:text-zinc-400">{error}</p>
            <button
                type="button"
                onclick={loadManga}
                class="mt-5 rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-amber-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-500"
            >
                ลองโหลดอีกครั้ง
            </button>
        </section>
    </main>
{:else if manga}
    <div class="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
        <header class="sticky top-0 z-30 border-b border-zinc-200/80 bg-white/90 backdrop-blur-md dark:border-zinc-800/80 dark:bg-zinc-950/90">
            <div class="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
                <button
                    type="button"
                    onclick={() => navigate("/" as any)}
                    class="inline-flex items-center gap-2 rounded-lg py-1 text-sm font-medium text-zinc-600 transition hover:text-amber-600 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-amber-500 dark:text-zinc-300 dark:hover:text-amber-400"
                >
                    <ArrowLeft class="h-4 w-4" />
                    <span class="hidden sm:inline">กลับไปหน้าคลัง</span>
                    <Home class="h-4 w-4 sm:hidden" />
                </button>
                <button
                    type="button"
                    onclick={() => navigate("/" as any)}
                    class="flex items-center gap-2 text-sm font-bold tracking-tight focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-amber-500"
                >
                    <span class="flex h-8 w-8 items-center justify-center rounded-lg bg-amber-500 text-white">
                        <BookOpen class="h-4 w-4" />
                    </span>
                    ManhuaThai
                </button>
                <button
                    type="button"
                    onclick={toggleMode}
                    aria-label="สลับธีม"
                    class="flex h-9 w-9 items-center justify-center rounded-xl border border-zinc-200 bg-white text-zinc-600 transition hover:bg-zinc-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-500 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
                >
                    {#if mode.current === "dark"}
                        <Sun class="h-4 w-4 text-amber-400" />
                    {:else}
                        <Moon class="h-4 w-4" />
                    {/if}
                </button>
            </div>
        </header>

        <main class="mx-auto max-w-6xl px-4 pb-16 pt-7 sm:px-6 sm:pt-10">
            <section class="grid gap-7 md:grid-cols-[minmax(190px,260px)_1fr] md:gap-10">
                <div class="mx-auto w-full max-w-60 md:mx-0 md:max-w-none">
                    <div class="relative aspect-3/4 overflow-hidden rounded-2xl bg-zinc-200 shadow-lg shadow-zinc-900/10 dark:bg-zinc-800">
                        {#if manga.cover}
                            <img
                                src={manga.cover}
                                alt={`ปกเรื่อง ${manga.title}`}
                                class="h-full w-full object-cover"
                            />
                        {:else}
                            <div class="flex h-full flex-col items-center justify-center gap-3 text-zinc-400">
                                <BookOpen class="h-12 w-12" />
                                <span class="text-sm">ไม่มีภาพปก</span>
                            </div>
                        {/if}
                        {#if manga.status}
                            <span class="absolute bottom-3 left-3 rounded-lg bg-zinc-950/75 px-3 py-1.5 text-xs font-medium text-white backdrop-blur">
                                {statusLabel(manga.status)}
                            </span>
                        {/if}
                    </div>
                </div>

                <div class="flex min-w-0 flex-col justify-center">
                    <div class="mb-3 flex flex-wrap gap-2">
                        {#each manga.genres ?? [] as genre (genre)}
                            <span class="rounded-full bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-700 dark:text-amber-300">
                                {genre}
                            </span>
                        {/each}
                    </div>
                    <h1 class="text-3xl font-bold leading-tight tracking-tight sm:text-4xl">
                        {manga.title}
                    </h1>

                    <div class="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm text-zinc-500 dark:text-zinc-400">
                        <span class="inline-flex items-center gap-2">
                            <BookOpen class="h-4 w-4 text-amber-500" />
                            {chapters.length} ตอน
                        </span>
                        {#if manga.updatedAt}
                            <span class="inline-flex items-center gap-2">
                                <CalendarDays class="h-4 w-4 text-amber-500" />
                                อัปเดต {formatDate(manga.updatedAt)}
                            </span>
                        {/if}
                    </div>

                    {#if chapters.length > 0}
                        <button
                            type="button"
                            onclick={() => openChapter(chapters[0])}
                            class="mt-7 inline-flex w-fit items-center gap-2 rounded-xl bg-amber-500 px-5 py-3 text-sm font-semibold text-white shadow-sm shadow-amber-500/20 transition hover:bg-amber-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-500"
                        >
                            <Play class="h-4 w-4 fill-current" />
                            อ่านตอนล่าสุด
                        </button>
                    {/if}
                </div>
            </section>

            <section class="mt-12">
                <div class="mb-4 flex items-end justify-between border-b border-zinc-200 pb-3 dark:border-zinc-800">
                    <div>
                        <h2 class="text-xl font-bold tracking-tight">สารบัญตอน</h2>
                        <p class="mt-1 text-sm text-zinc-500 dark:text-zinc-400">
                            เลือกตอนที่ต้องการอ่าน
                        </p>
                    </div>
                    <span class="text-sm tabular-nums text-zinc-500 dark:text-zinc-400">{chapters.length} ตอน</span>
                </div>

                {#if chapters.length > 0}
                    <ol class="divide-y divide-zinc-200 dark:divide-zinc-800">
                        {#each chapters as chapter (chapter.id)}
                            <li>
                                <button
                                    type="button"
                                    onclick={() => openChapter(chapter)}
                                    class="group flex w-full items-center justify-between gap-4 py-4 text-left transition hover:text-amber-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-500 dark:hover:text-amber-300"
                                >
                                    <span class="min-w-0">
                                        <span class="block truncate text-sm font-semibold">
                                            {chapter.title || `ตอนที่ ${chapter.id}`}
                                        </span>
                                        {#if chapter.updatedAt}
                                            <span class="mt-1 inline-flex items-center gap-1.5 text-xs text-zinc-500 dark:text-zinc-400">
                                                <Clock3 class="h-3.5 w-3.5" />
                                                {formatDate(chapter.updatedAt)}
                                            </span>
                                        {/if}
                                    </span>
                                    <ChevronRight class="h-5 w-5 shrink-0 text-zinc-400 transition group-hover:translate-x-0.5 group-hover:text-amber-500" />
                                </button>
                            </li>
                        {/each}
                    </ol>
                {:else}
                    <p class="rounded-xl bg-white px-4 py-8 text-center text-sm text-zinc-500 dark:bg-zinc-900 dark:text-zinc-400">
                        เรื่องนี้ยังไม่มีตอนให้อ่าน
                    </p>
                {/if}
            </section>
        </main>
    </div>
{:else}
    <NotFound />
{/if}
