import { cpSync, existsSync, mkdirSync, readdirSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { svelte } from '@sveltejs/vite-plugin-svelte'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig, type Plugin } from 'vite'

const clientDir = dirname(fileURLToPath(import.meta.url))
const publicDir = resolve(clientDir, 'public')
const applicationDir = resolve(clientDir, '../application')

function copyPublicAssetsWithoutStorage(): Plugin {
  return {
    name: 'copy-public-assets-without-storage',
    apply: 'build',
    closeBundle() {
      mkdirSync(applicationDir, { recursive: true })
      for (const entry of readdirSync(publicDir, { withFileTypes: true })) {
        if (entry.name === 'storage.json') continue
        cpSync(
          resolve(publicDir, entry.name),
          resolve(applicationDir, entry.name),
          { recursive: true },
        )
      }

      const storageFile = resolve(applicationDir, 'storage.json')
      if (!existsSync(storageFile)) {
        writeFileSync(storageFile, '{}\n', 'utf8')
      }
    },
  }
}

export default defineConfig({
  root: clientDir,
  plugins: [svelte(), tailwindcss(), copyPublicAssetsWithoutStorage()],
  build: {
    outDir: applicationDir,
    emptyOutDir: false,
    copyPublicDir: false,
  },
})
