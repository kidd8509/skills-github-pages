# Blog structure

The repository root **is** the GitHub Pages site root (`blog.stoepfarm.cn`).
Every page is a plain static HTML file: no Jekyll layouts, no Liquid, no front matter.
Jekyll copies them through unchanged, which keeps the rendered page identical to the file.

## URL map (English is the default language)

| Path | Language | File |
| --- | --- | --- |
| `/` | EN | `index.html` |
| `/zh/` | 中文 | `zh/index.html` |
| `/homeassistant/` | EN | `homeassistant/index.html` |
| `/zh/homeassistant/` | 中文 | `zh/homeassistant/index.html` |
| `/homeassistant/onboarding/` | EN | `homeassistant/onboarding/index.html` |
| `/zh/homeassistant/onboarding/` | 中文 | `zh/homeassistant/onboarding/index.html` |
| `/homeassistant/wlan/` | EN | `homeassistant/wlan/index.html` |
| `/zh/homeassistant/wlan/` | 中文 | `zh/homeassistant/wlan/index.html` |
| `/hypervisor/` | EN | `hypervisor/index.html` |
| `/zh/hypervisor/` | 中文 | `zh/hypervisor/index.html` |

Rule: the Chinese page for `/x/y/` is always `/zh/x/y/`. Nothing else changes.
That makes the language switch a pure path transform, and keeps every URL stable when a
post is added, edited or reordered.

## Adding a post

1. `mkdir -p <category>/<slug> zh/<category>/<slug>` — `<category>` is `homeassistant` or `hypervisor`.
2. Copy an existing article pair and rewrite the content. Keep the structure:
   `site-header` → `header.hero` → `.wrap > .layout > nav.toc + main` → `footer.site-footer`.
3. Update these in **both** files:
   - `<title>`, `<meta name="description">`
   - `<link rel="alternate" hreflang="en" …>` and `hreflang="zh-Hans"`
   - `.lang-switch`: EN page points at `/zh/...`, Chinese page at the English path
   - `.crumb`, the TOC, and the previous/next `.pager`
4. Add the post to the category index (`<ul class="post-list">`) in both languages,
   and to the `Latest` list on the home page if it is one of the two newest.
5. Screenshots go to `assets/img/<category>/<topic>/NN-name.jpg`, referenced as
   `/assets/img/...` (always absolute — pages live at different depths).
6. Update the counter on the home page category card.

## Conventions

- One `assets/site.css` for the whole site; no per-page styles except one-off inline margins.
- `figure.shot` + `onerror` fallback renders a dashed "pending screenshot" frame instead of a
  broken image, and the caption states the expected filename. Do not fake a screenshot.
- Dates in listings are `YYYY-MM-DD`; the site is in English by default and the Chinese
  version is a translation, not a separate article.
