# Job Hunt Wrapped 🎁

**Your job search, as a year-end reel.** Job Hunt Wrapped reads your Gmail (read-only), finds every application, rejection and offer, and turns them into a Spotify-Wrapped-style story: a 1080×1350 MP4 for the LinkedIn feed and a PDF carousel.

![Preview of the seven slides](docs/preview.png)

▶️ [Watch the demo video](docs/demo.mp4) (sample data, 36 seconds)

## What it shows

1. Total applications sent this year
2. This year compared with last year
3. Your busiest month
4. How you applied: LinkedIn, direct email, careers sites, Indeed
5. Rejections per 100 applications
6. How many never replied
7. The win: your offers (or a "the yes is coming" slide)

## How it works

```
Gmail (read-only) ──► classify ──► data/events.csv ──► data/stats.json ──► MP4 + PDF + PNGs
                       rules          you can review      counts
```

- **Scan:** runs a handful of Gmail searches (LinkedIn "application was sent" emails, applications you emailed, careers-site receipts, rejection and offer wording) and reads only the headers and preview text of matching emails.
- **Classify:** simple, readable regular expressions in [`jhw/classify.py`](jhw/classify.py) label each email as an application, rejection or offer, and drop job alerts and newsletters.
- **Dedupe:** a careers-site "thanks for applying" within two days of a LinkedIn application to the same company counts once. Repeat emails to the same recruiter count once.
- **Review:** everything lands in `data/events.csv`, one row per event. Open it in Excel or Google Sheets, fix or delete anything wrong, and re-run the stats.
- **Render:** a headless browser draws each frame; `ffmpeg` encodes the MP4.

## Quick start

```bash
git clone https://github.com/RUDYshange/job-hunt-wrapped.git
cd job-hunt-wrapped
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
playwright install chromium
```

You also need [ffmpeg](https://ffmpeg.org/download.html) for the video (`brew install ffmpeg`, `sudo apt install ffmpeg`, or `winget install ffmpeg`).

Try it with sample data first:

```bash
jhw demo            # writes output/demo.mp4, output/demo.pdf and one PNG per slide
```

### Get Gmail credentials (one time, about 5 minutes)

1. Go to [Google Cloud Console](https://console.cloud.google.com/) and create a project.
2. **APIs & Services → Library →** enable the **Gmail API**.
3. **APIs & Services → OAuth consent screen →** choose *External*, fill in the app name and your email, and add yourself under **Test users**.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID →** *Desktop app*.
5. Download the JSON and save it in this folder as `credentials.json`.

### Make your own

```bash
jhw scan --year 2026 --compare 2025      # opens a browser to sign in, then writes data/events.csv
# open data/events.csv, fix anything wrong
jhw stats --year 2026 --compare 2025     # writes data/stats.json
jhw render                               # writes output/job-hunt-wrapped-2026.mp4 and .pdf
```

Or all at once: `jhw scan --year 2026 --compare 2025 --all`.

Useful options:

| Option | What it does |
| --- | --- |
| `--until 2026-12-08` | Count only up to a date (shown on the slides) |
| `--compare 0` | Skip the comparison year |
| `--name "Thandi"` | Title says "Thandi's job hunt" instead of "My job hunt" |
| `--no-video` | Only make the PDF and PNG slides (fast) |
| `--fps 60` | Smoother video |

Set `JHW_CHROME=/path/to/chrome` to use an installed Chrome instead of Playwright's.

## Privacy

- The app asks only for `gmail.readonly`. It **cannot** send, delete or change email.
- It reads headers (subject, sender, date) and Gmail's short preview text, never full message bodies.
- Everything stays on your computer. Nothing is uploaded anywhere.
- `credentials.json`, `token.json`, `data/` and `output/` are in `.gitignore`, so they won't be committed by accident.
- Your slides name companies only on the final "win" slide. Check you're happy to share that before posting.

## Accuracy

Email is messy, so the counts are close, not exact. Expect a few misses: an application with an unusual subject line, a rejection worded very gently, or a company that never sent any email at all. That's what the `events.csv` review step is for. Ideas for better rules are very welcome.

## Run the tests

```bash
pip install -e ".[dev]"
pytest
```

## Project layout

```
jhw/
  cli.py            command line: scan, stats, render, demo
  gmail_client.py   read-only Gmail search
  classify.py       rules: application / rejection / offer, plus de-duplication
  stats.py          counts per year, month and channel
  render.py         frames → MP4 (ffmpeg) and PDF
  templates/reel.html   the seven animated slides
  sample/sample_stats.json   made-up data for the demo
tests/              classifier and stats tests
```

## Roadmap

- Outlook / Microsoft 365 support
- Interview stage detection
- A hosted version with one-click sign-in
- Vertical 9:16 export for Stories and TikTok

## Author

Built by **Edmond Itumeleng Shange**, software developer and SAP analytics consultant in Johannesburg, after a long 2026 job hunt and wanting to see the whole picture.

MIT licensed. See [LICENSE](LICENSE).
