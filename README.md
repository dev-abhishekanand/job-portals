# My Job Discovery — Daily Job Action Dashboard

A semi-automated, one-click job search & outreach command center built with **React 19 + TypeScript + Vite**, paired with a lightweight local Python server (`server.py`) for Command Prompt execution and JSON persistence, plus automatic fallback to **GitHub Pages + `localStorage`** when accessed online.

## Features
- **Day-to-Day Routine Checklist:** Morning, Midday, and Evening action items with daily reset and quick-launch links.
- **One-Click Outreach Queue:** Tailored LinkedIn connection/DM pitches (**strictly ≤ 200 characters** for LinkedIn connection notes), direct `mailto:` email triggers, and Mark Done tracking.
- **Manual Apply Queue:** Curated Wellfound & Cutshort roles with pre-filled cover notes and one-click Apply links.
- **7-Day Niche LinkedIn Posts Queue:** Daily React.js / Next.js / Performance technical posts ready to copy or track.
- **Applied Jobs Tracker:** Deduplicated log across LinkedIn, Naukri, Instahyre, and Hirist.
- **Dual Mode (Local + GitHub Pages):**
  - **Local (`http://127.0.0.1:3847`):** Reads/writes `applied_jobs.json`, `action_queue.json`, and `posts_queue.json`, and launches Windows Command Prompt for `Sync & Push to GitHub (CMD)`.
  - **GitHub Pages:** Automatically falls back to static `./data/*.json` + browser `localStorage` when the local server is not running.

## Quick Start (Local)
1. Double-click `start_dashboard.bat` (or run `python server.py`).
2. Opens `http://127.0.0.1:3847` serving the built React app (`dist/`).

## Development Mode
```bash
npm install
python server.py   # API server on :3847
npm run dev        # Vite dev server on :5173 (proxies /api to :3847)
```

## Build & Deploy to GitHub Pages
- Pushing to `master` triggers `.github/workflows/deploy.yml`, which copies the JSON files into `public/data/`, runs `npm run build`, and deploys `dist/` to GitHub Pages.
- In GitHub repo settings: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
