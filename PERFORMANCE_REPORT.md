# Performance Report — Karnatik Organics (`qa-fixes`)

## Measured Build Output (Actual)
From `npm run build` (`vite v6.4.6`, `6.16s`):
- `dist/index.html`: `3.26 kB` (`0.94 kB` gzip)
- `dist/assets/index-*.css`: `67.41 kB` (`12.19 kB` gzip)
- `dist/assets/react-vendor-*.js`: `182.36 kB` (`60.13 kB` gzip)
- `dist/assets/index-*.js`: `185.57 kB` (`50.14 kB` gzip)
- Route-level lazy chunks (`React.lazy`) split cleanly across admin and storefront pages.

## Static Performance Practices Verified
- `loading="lazy"` present on offscreen images (`ProductCard`, `ProductMediaGallery`, `PageBlockRenderer`, `QualityBadgesStrip`, `HomePage`, `ContactPage`).
- High-priority preload hints in `frontend/index.html` for hero banner and botanical backdrop WebP assets.
- `Cache-Control: no-cache` on `/sw.js` in `vercel.json`.

## Not Executed (Honest Status)
- **Lighthouse (LCP / INP / CLS / FCP / TBT):** **NOT RUN** — Chrome remote debugging (`DevToolsActivePort`) and Lighthouse CLI are not available in this environment. Do not assume targets are met until measured in Chrome DevTools / Lighthouse.
