<script lang="ts">
    import {
        ArrowLeft,
        BookOpen,
        ChevronLeft,
        ChevronRight,
        Home,
        List,
    } from "@lucide/svelte";
    import { toast } from "svelte-sonner";
    import Centered from "../components/Centered.svelte";
    import Loading from "../components/LoadingPage.svelte";
    import NotFound from "../AppNotFound.svelte";
    import { navigate, route } from "../router";
    import type { ChapterItem, MangaEntry, StorageSchema } from "../types/storage";

    const slug = $derived(route.params.slug ?? "");
    const chapterId = $derived(route.params.chapter ?? "");
    let manga = $state<MangaEntry | null>(null);
    let loading = $state(true);
    let error = $state<string | null>(null);
    let loadRequestId = 0;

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
    const chapter = $derived(
        chapters.find((item) => item.id === chapterId) ?? null,
    );
    const chapterIndex = $derived(
        chapter ? chapters.findIndex((item) => item.id === chapter.id) : -1,
    );
    const previousChapter = $derived(chapters[chapterIndex + 1] ?? null);
    const nextChapter = $derived(
        chapterIndex > 0 ? chapters[chapterIndex - 1] : null,
    );

    async function loadManga(mangaSlug = slug) {
        const requestId = ++loadRequestId;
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
            if (requestId !== loadRequestId) return;
            manga = Object.hasOwn(data, mangaSlug) ? data[mangaSlug] : null;
        } catch (cause) {
            if (requestId !== loadRequestId) return;
            error =
                cause instanceof Error
                    ? cause.message
                    : "เกิดข้อผิดพลาดในการโหลดข้อมูล";
            toast.error(error);
        } finally {
            if (requestId === loadRequestId) loading = false;
        }
    }

    function openChapter(item: ChapterItem) {
        navigate(`/${slug}/${encodeURIComponent(item.id)}` as any);
        window.scrollTo({ top: 0 });
    }

    function handleKeydown(event: KeyboardEvent) {
        if (
            event.altKey ||
            event.ctrlKey ||
            event.metaKey ||
            event.target instanceof HTMLSelectElement ||
            event.target instanceof HTMLInputElement
        ) {
            return;
        }
        if (event.key === "ArrowLeft" && previousChapter) {
            openChapter(previousChapter);
        } else if (event.key === "ArrowRight" && nextChapter) {
            openChapter(nextChapter);
        }
    }

    $effect(() => {
        void loadManga(slug);
    });
</script>

<svelte:window onkeydown={handleKeydown} />

{#if loading}
    <Centered>
        <Loading />
    </Centered>
{:else if error}
    <main class="flex min-h-screen items-center justify-center bg-zinc-950 px-5 text-zinc-100">
        <section class="max-w-md text-center">
            <BookOpen class="mx-auto h-10 w-10 text-amber-400" />
            <h1 class="mt-4 text-xl font-semibold">เปิดตอนนี้ไม่ได้</h1>
            <p class="mt-2 text-sm text-zinc-400">{error}</p>
            <button
                type="button"
                onclick={() => loadManga()}
                class="mt-5 rounded-xl bg-amber-500 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-amber-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400"
            >
                ลองโหลดอีกครั้ง
            </button>
        </section>
    </main>
{:else if manga && chapter}
    <div class="min-h-screen bg-black text-zinc-100">
        <header class="sticky top-0 z-30 border-b border-white/10 bg-zinc-950/95 backdrop-blur-md">
            <div class="mx-auto flex max-w-6xl items-center gap-3 px-3 py-3 sm:px-5">
                <button
                    type="button"
                    onclick={() => navigate(`/${slug}` as any)}
                    aria-label="กลับหน้ารายละเอียดเรื่อง"
                    class="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-300 transition hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-amber-400"
                >
                    <ArrowLeft class="h-5 w-5" />
                </button>
                <div class="min-w-0 flex-1">
                    <button
                        type="button"
                        onclick={() => navigate(`/${slug}` as any)}
                        class="block max-w-full truncate text-left text-sm font-semibold hover:text-amber-300 focus-visible:outline-2 focus-visible:outline-amber-400"
                    >
                        {manga.title}
                    </button>
                    <p class="mt-0.5 truncate text-xs text-zinc-400">
                        {chapter.title || `ตอนที่ ${chapter.id}`}
                    </p>
                </div>
                <label class="sr-only" for="chapter-select">เลือกตอน</label>
                <select
                    id="chapter-select"
                    value={chapter.id}
                    onchange={(event) => {
                        const selected = chapters.find(
                            (item) => item.id === event.currentTarget.value,
                        );
                        if (selected) openChapter(selected);
                    }}
                    class="max-w-38 rounded-lg border border-white/10 bg-zinc-900 px-2.5 py-2 text-xs text-zinc-200 outline-none transition focus:border-amber-400 sm:max-w-56 sm:text-sm"
                >
                    {#each chapters as item (item.id)}
                        <option value={item.id}>
                            {item.title || `ตอนที่ ${item.id}`}
                        </option>
                    {/each}
                </select>
                <button
                    type="button"
                    onclick={() => navigate("/" as any)}
                    aria-label="กลับหน้าคลัง"
                    class="hidden h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-400 transition hover:bg-white/10 hover:text-white focus-visible:outline-2 focus-visible:outline-amber-400 sm:flex"
                >
                    <Home class="h-4 w-4" />
                </button>
            </div>
        </header>

        <main class="mx-auto min-h-[calc(100vh-57px)] max-w-4xl px-0 pb-8">
            {#if chapter.pages?.length}
                <div class="space-y-1 bg-black">
                    {#each chapter.pages as page, index (page)}
                        <img
                            src={page}
                            alt={`${manga.title} ${chapter.title || `ตอนที่ ${chapter.id}`} หน้า ${index + 1}`}
                            loading={index === 0 ? "eager" : "lazy"}
                            decoding="async"
                            draggable="false"
                            class="mx-auto block h-auto w-full select-none"
                        />
                    {/each}
                </div>
            {:else}
                <div class="flex min-h-[55vh] flex-col items-center justify-center px-6 text-center">
                    <BookOpen class="h-10 w-10 text-zinc-600" />
                    <h1 class="mt-4 text-lg font-semibold">ตอนนี้ยังไม่มีภาพ</h1>
                    <p class="mt-1 text-sm text-zinc-500">
                        ลองเลือกตอนอื่นจากรายการด้านบน
                    </p>
                </div>
            {/if}

            <nav aria-label="เปลี่ยนตอน" class="mx-auto flex max-w-2xl items-center justify-between gap-3 px-4 py-8 sm:px-6">
                {#if previousChapter}
                    <button
                        type="button"
                        onclick={() => openChapter(previousChapter)}
                        class="inline-flex min-w-0 items-center gap-2 rounded-xl border border-white/10 bg-zinc-900 px-4 py-3 text-left text-sm font-medium text-zinc-200 transition hover:border-amber-400/50 hover:bg-zinc-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400"
                    >
                        <ChevronLeft class="h-4 w-4 shrink-0" />
                        <span class="truncate">ตอนก่อนหน้า</span>
                    </button>
                {:else}
                    <span></span>
                {/if}
                <button
                    type="button"
                    onclick={() => navigate(`/${slug}` as any)}
                    class="inline-flex shrink-0 items-center gap-2 rounded-xl px-3 py-3 text-sm text-zinc-400 transition hover:bg-white/5 hover:text-white focus-visible:outline-2 focus-visible:outline-amber-400"
                >
                    <List class="h-4 w-4" />
                    สารบัญ
                </button>
                {#if nextChapter}
                    <button
                        type="button"
                        onclick={() => openChapter(nextChapter)}
                        class="inline-flex min-w-0 items-center gap-2 rounded-xl border border-amber-500 bg-amber-500 px-4 py-3 text-right text-sm font-semibold text-white transition hover:bg-amber-600 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-400"
                    >
                        <span class="truncate">ตอนถัดไป</span>
                        <ChevronRight class="h-4 w-4 shrink-0" />
                    </button>
                {:else}
                    <span></span>
                {/if}
            </nav>
            <p class="pb-5 text-center text-xs text-zinc-600">
                ใช้ปุ่ม ← และ → เพื่อเปลี่ยนตอน
            </p>
        </main>
    </div>
{:else}
    <NotFound />
{/if}
