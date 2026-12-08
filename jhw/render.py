"""Render the reel as an MP4 (1080x1350, LinkedIn's 4:5 feed size) and a PDF carousel."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from importlib import resources
from pathlib import Path


def build_html(stats: dict) -> str:
    tpl = resources.files("jhw").joinpath("templates/reel.html").read_text(encoding="utf-8")
    # escape "</" so names in the data can't close the script tag
    return tpl.replace("__STATS__", json.dumps(stats).replace("</", "<\\/"))


def render(stats: dict, out_dir: str, fps: int = 30, video: bool = True, pdf: bool = True,
           basename: str | None = None) -> list[str]:
    from playwright.sync_api import sync_playwright

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    base = basename or f"job-hunt-wrapped-{stats['year']}"
    tmp = Path(tempfile.mkdtemp(prefix="jhw-"))
    page_file = tmp / "reel.html"
    page_file.write_text(build_html(stats), encoding="utf-8")

    launch = {"args": ["--no-sandbox"]}
    if os.environ.get("JHW_CHROME"):
        launch["executable_path"] = os.environ["JHW_CHROME"]

    stills, made = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(**launch)
        page = browser.new_page(viewport={"width": 1080, "height": 1350})
        page.goto(page_file.as_uri())
        page.wait_for_timeout(400)
        n, dur = page.evaluate("N"), page.evaluate("DUR")
        f = 0
        for i in range(n):
            if video:
                for k in range(int(dur * fps)):
                    page.evaluate(f"render({i},{k / fps})")
                    page.screenshot(path=str(tmp / f"f{f:05d}.png"))
                    f += 1
            page.evaluate(f"render({i},{dur - 0.31}); document.getElementById('s').style.opacity=1")
            still = tmp / f"s{i}.png"
            page.screenshot(path=str(still))
            stills.append(still)
        browser.close()

    if video:
        if not shutil.which("ffmpeg"):
            raise SystemExit("ffmpeg not found. Install it (see README) or run with --no-video.")
        mp4 = out / f"{base}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(tmp / "f%05d.png"),
                        "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(mp4)], check=True)
        made.append(str(mp4))
    if pdf:
        from PIL import Image
        imgs = [Image.open(s).convert("RGB") for s in stills]
        pdf_path = out / f"{base}.pdf"
        imgs[0].save(pdf_path, save_all=True, append_images=imgs[1:], resolution=144)
        made.append(str(pdf_path))
    for i, s in enumerate(stills):
        shutil.copy(s, out / f"{base}-slide{i + 1}.png")
    shutil.rmtree(tmp, ignore_errors=True)
    return made
