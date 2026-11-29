# Stoepfarm blog

Static blog for <https://blog.stoepfarm.cn>, served by GitHub Pages from this repository root.

- **Default language:** English.
- **Chinese mirror:** every page at `/x/` has a counterpart at `/zh/x/`.
- **Categories:** `homeassistant`, `hypervisor`.

The site is plain static HTML — no Jekyll layouts, no Liquid, no front matter. GitHub Pages
copies the files through unchanged, so what you preview locally is exactly what ships.

## Preview locally

```bash
python3 -m http.server 8899
# http://127.0.0.1:8899/
```

## Where things live

```text
index.html                      /                     English home
zh/index.html                   /zh/                  Chinese home
homeassistant/index.html        /homeassistant/       category index
homeassistant/onboarding/       article: onboarding
homeassistant/wlan/             article: adding WLAN
hypervisor/index.html           /hypervisor/          category index (no posts yet)
assets/site.css                 one stylesheet for the whole site
assets/img/<category>/…         screenshots
_authoring/README.md            structure rules and how to add a post
```

`_authoring/` is not published — Jekyll skips underscore-prefixed directories.

## Notes

- `CNAME` pins the custom domain; leave it in place.
- `.github/workflows/` holds leftover GitHub Skills course workflows. They are harmless on push
  and can be deleted once the repo no longer needs them.
