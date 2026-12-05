<script lang="ts">
    import type { Snippet } from "svelte";
    let { children }: { children: Snippet } = $props();
</script>

<section class="w-dvw h-dvh flex items-center justify-center">
    {@render children()}
</section>
