<script lang="ts">
  import { ModeWatcher } from "mode-watcher";
  import { Toaster } from "svelte-sonner";
  import { Router } from "sv-router";
  import "./router";
</script>

<ModeWatcher />
<Toaster position="top-right" theme="system" richColors />
<Router />
