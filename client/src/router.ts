import { createRouter } from 'sv-router'
import NotFound from './AppNotFound.svelte'
import HomePage from './routes/HomePage.svelte'
import MangaPage from './routes/MangaPage.svelte'
import ReaderPage from './routes/ReaderPage.svelte'

export const { p, navigate, isActive, route } = createRouter({
    '/': HomePage,
    '/:slug': MangaPage,
    '/:slug/:chapter': ReaderPage,
    '*': NotFound
})
