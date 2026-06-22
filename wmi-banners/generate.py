#!/usr/bin/env python3
"""Generate WMI achievement banners as PNG images."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / 'data.json'
OUTPUT_DIR = ROOT / 'output'
RENDERER = ROOT / 'renderer.html'

WIDTH = 1080
HEIGHT = 1080


def load_data() -> dict:
    with DATA_FILE.open(encoding='utf-8') as f:
        return json.load(f)


def build_banner_html(data: dict, student: dict, theme_id: str) -> str:
    award = data['awards'][student['award']]
    photo_html = (
        f'<img class="wmi-banner__photo" src="{student["photo"]}" alt="">'
        if student.get('photo')
        else '<div class="wmi-banner__photo-placeholder">👧</div>'
    )
    return f"""
    <div class="wmi-banner wmi-banner--{theme_id} wmi-banner--post"
         style="width:{WIDTH}px;height:{HEIGHT}px;font-size:28px;">
      <div class="wmi-banner__bg"></div>
      <div class="wmi-banner__glow wmi-banner__glow--1"></div>
      <div class="wmi-banner__glow wmi-banner__glow--2"></div>
      <div class="wmi-banner__pattern"></div>
      <div class="wmi-banner__content">
        <header class="wmi-banner__header">
          <div class="wmi-banner__school">{data['school_name']}</div>
          <div class="wmi-banner__honor">افتخارآفرینان</div>
          <div class="wmi-banner__wmi">{data['competition_short']}</div>
          <div class="wmi-banner__competition">{data['competition_title']}</div>
        </header>
        <div class="wmi-banner__body">
          <div class="wmi-banner__photo-wrap">{photo_html}</div>
          <div class="wmi-banner__info">
            <div class="wmi-banner__name">{student['name']}</div>
            <div class="wmi-banner__award">
              <span>{award['icon']}</span>
              <span>{student['award_label']}</span>
            </div>
          </div>
          <div class="wmi-banner__medal">
            <div class="wmi-banner__medal-icon wmi-banner__medal-icon--{student['award']}">{award['icon']}</div>
          </div>
        </div>
        <footer class="wmi-banner__footer">معرفت هوشمند و دوزبانه</footer>
      </div>
    </div>"""


def generate_all() -> list[Path]:
    data = load_data()
    OUTPUT_DIR.mkdir(exist_ok=True)
    css = (ROOT / 'styles.css').read_text(encoding='utf-8')
    saved: list[Path] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': WIDTH, 'height': HEIGHT})

        for student in data['students']:
            for theme in data['themes']:
                html = f"""<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
  <meta charset="UTF-8">
  <link href="https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/Vazirmatn-font-face.css" rel="stylesheet">
  <style>{css}</style>
</head>
<body style="margin:0;padding:0;background:#000;">
{build_banner_html(data, student, theme['id'])}
</body>
</html>"""

                page.set_content(html, wait_until='networkidle')
                banner = page.locator('.wmi-banner')
                filename = f"{student['id']}-{theme['id']}.png"
                out_path = OUTPUT_DIR / filename
                banner.screenshot(path=str(out_path), type='png')
                saved.append(out_path)
                print(f'✓ {out_path.name}')

        browser.close()

    return saved


def main() -> int:
    try:
        paths = generate_all()
    except Exception as exc:
        print(f'خطا: {exc}', file=sys.stderr)
        print('ابتدا اجرا کنید: pip install playwright && playwright install chromium', file=sys.stderr)
        return 1

    print(f'\n{len(paths)} بنر در پوشه output/ ذخیره شد.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
