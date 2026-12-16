# control-toolbox.github.io

Source of <https://control-toolbox.org>, a [VitePress](https://vitepress.dev) site.

```bash
npm install
npm run dev      # local preview
npm run build    # output in docs/.vitepress/dist
```

- `docs/index.md`: home page.
- `docs/contributors.md`, `docs/citations.md`: generated daily by the workflows in `.github/workflows` (scripts in `scripts/`); do not edit by hand.
- `docs/public/assets/`: static files served at `/assets/` and shared by the documentation of every package (banner CSS/JS, logos). Do not move them.
- Deployment: `.github/workflows/deploy.yml` (GitHub Pages, source "GitHub Actions").
