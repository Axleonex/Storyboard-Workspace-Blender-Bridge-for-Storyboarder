# Storyboard Workspace manual website

The guide uses Astro Starlight. Its Markdown and MDX pages are in `src/content/docs/`. The [single-page manual](../USER-MANUAL.md) covers the same version of the add-on.

Run these commands from the repository root in PowerShell.

```powershell
python scripts/build_extension.py
npm --prefix docs/manual-site ci
npm --prefix docs/manual-site run build
npm --prefix docs/manual-site run preview -- --host 127.0.0.1 --port 4389
```

Open [the local manual](http://127.0.0.1:4389/). Use the production preview to test Pagefind search. The generated site, including the downloadable installers, is in `docs/manual-site/dist/`.
