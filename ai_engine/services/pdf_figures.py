"""Extract diagram/figure crops from PDF pages near matched question text."""
from __future__ import annotations

import re
import uuid
from pathlib import Path

from django.core.files.base import ContentFile

from ai_engine.models import Textbook

GEOMETRY_HINTS = (
    'شکل', 'نمودار', 'مثلث', 'مربع', 'دایره', 'زاویه', 'محور', 'نقطه', 'خط',
    'ضلع', 'مساحت', 'محیط', 'هندس', 'مستطیل', 'لوزی', 'قطر', 'ارتفاع',
    'پاره\u200cخط', 'موازی', 'عمود',
)

MIN_FIGURE_AREA = 400
RENDER_DPI = 144


def _normalize_text(text: str) -> str:
    s = (text or '').replace('\u200c', '').replace('\xa0', ' ')
    s = re.sub(r'\s+', ' ', s.strip())
    return s


def _search_needles(question_text: str) -> list[str]:
    qn = _normalize_text(question_text)
    if len(qn) < 6:
        return []
    needles: list[str] = []
    for size in (70, 50, 35, 22):
        if len(qn) >= size:
            needles.append(qn[:size])
    words = [w for w in qn.split() if len(w) >= 2][:10]
    if len(words) >= 4:
        needles.append(' '.join(words[:6]))
    if len(words) >= 2:
        needles.append(' '.join(words[:3]))
    seen: set[str] = set()
    out: list[str] = []
    for n in needles:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def _find_text_anchor(doc, question_text: str) -> tuple[int, object] | None:
    import fitz

    needles = _search_needles(question_text)
    if not needles:
        return None

    best: tuple[int, object, int] | None = None
    qn = _normalize_text(question_text)

    for pno in range(doc.page_count):
        page = doc[pno]
        page_text = _normalize_text(page.get_text('text'))
        blocks = page.get_text('blocks')

        for needle in needles:
            if needle not in page_text and needle[: min(18, len(needle))] not in page_text:
                continue
            for block in blocks:
                if block[6] != 0:
                    continue
                bt = _normalize_text(block[4])
                if not bt:
                    continue
                hit = (
                    needle in bt
                    or bt in qn
                    or needle[: min(20, len(needle))] in bt
                    or bt[: min(30, len(bt))] in qn
                )
                if not hit:
                    continue
                rect = fitz.Rect(block[0], block[1], block[2], block[3])
                score = len(needle)
                if best is None or score > best[2]:
                    best = (pno, rect, score)
                break

    if best is None:
        return None
    return best[0], best[1]


def _needs_figure(question_text: str, topic: str) -> bool:
    blob = f'{question_text} {topic}'
    return topic == 'هندسه' or any(h in blob for h in GEOMETRY_HINTS)


def _figure_rects_on_page(page, anchor) -> list:
    import fitz

    rects: list = []
    band = fitz.Rect(
        page.rect.x0 + 16,
        max(page.rect.y0, anchor.y0 - 12),
        page.rect.x1 - 16,
        min(page.rect.y1, anchor.y1 + 420),
    )

    try:
        for info in page.get_image_info():
            r = fitz.Rect(info['bbox'])
            if r.intersects(band) and r.get_area() >= MIN_FIGURE_AREA:
                rects.append(r)
    except Exception:
        for img in page.get_images(full=True):
            xref = img[0]
            try:
                for r in page.get_image_rects(xref):
                    if r.intersects(band) and r.get_area() >= MIN_FIGURE_AREA:
                        rects.append(r)
            except Exception:
                continue

    try:
        for drawing in page.get_drawings():
            r = drawing.get('rect')
            if r is None:
                continue
            dr = fitz.Rect(r)
            if dr.intersects(band) and dr.get_area() >= MIN_FIGURE_AREA // 2:
                rects.append(dr)
    except Exception:
        pass

    return rects


def _merge_rects(rects: list, pad: float = 10):
    if not rects:
        return None
    merged = rects[0]
    for r in rects[1:]:
        merged |= r
    merged.x0 = max(0, merged.x0 - pad)
    merged.y0 = max(0, merged.y0 - pad)
    merged.x1 += pad
    merged.y1 += pad
    return merged


def _render_region(page, rect) -> bytes | None:
    import fitz

    if rect is None or rect.is_empty or rect.get_area() < 100:
        return None
    mat = fitz.Matrix(RENDER_DPI / 72, RENDER_DPI / 72)
    pix = page.get_pixmap(matrix=mat, clip=rect, alpha=False)
    if pix.width < 24 or pix.height < 24:
        return None
    return pix.tobytes('png')


def extract_figure_bytes(doc, question_text: str, *, topic: str = '') -> bytes | None:
    import fitz

    anchor_info = _find_text_anchor(doc, question_text)
    if anchor_info is None:
        return None

    pno, anchor = anchor_info
    page = doc[pno]
    merged = _merge_rects(_figure_rects_on_page(page, anchor))

    if merged is None and _needs_figure(question_text, topic):
        merged = fitz.Rect(
            page.rect.x0 + 24,
            min(page.rect.y1 - 40, anchor.y1 + 8),
            page.rect.x1 - 24,
            min(page.rect.y1, anchor.y1 + 300),
        )

    if merged is None:
        return None
    return _render_region(page, merged)


def attach_figures_to_questions(textbook: Textbook, pdf_path: str | Path) -> int:
    """Match each saved question to PDF layout and store cropped figure PNG."""
    import fitz

    path = Path(pdf_path)
    if not path.exists():
        return 0

    questions = list(textbook.questions.order_by('order', 'id'))
    if not questions:
        return 0

    attached = 0
    with fitz.open(path) as doc:
        for q in questions:
            try:
                png = extract_figure_bytes(doc, q.text, topic=q.topic)
            except Exception:
                continue
            if not png:
                continue
            name = f'q{q.pk or uuid.uuid4().hex[:8]}.png'
            if q.figure_image:
                q.figure_image.delete(save=False)
            q.figure_image.save(name, ContentFile(png), save=True)
            attached += 1

    return attached
