#!/usr/bin/env python3
"""Porodox Preza: build a polished, natively editable PPTX from outline.json."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

DESIGN_W = 13.333
DESIGN_H = 7.5
CANVAS_IN = {
    "16:9": (13.333, 7.5),
    "4:3": (10.0, 7.5),
    "square": (7.5, 7.5),
}
CHART_TYPES = {
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "line": XL_CHART_TYPE.LINE_MARKERS,
    "pie": XL_CHART_TYPE.PIE,
    "doughnut": XL_CHART_TYPE.DOUGHNUT,
    "area": XL_CHART_TYPE.AREA,
}


def hex_rgb(value: str) -> RGBColor:
    value = value.strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return RGBColor(int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def luminance(color: str) -> float:
    c = color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in (r, g, b))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ink(bg: str) -> str:
    return "#0B1020" if luminance(bg) > 0.55 else "#FFFFFF"


def load_themes(script_dir: Path) -> dict:
    for candidate in (script_dir.parent / "themes.json", script_dir / "themes.json"):
        if candidate.exists():
            data = json.loads(candidate.read_text(encoding="utf-8"))
            return {t["id"]: t for t in data["themes"]}
    raise SystemExit("themes.json not found next to scripts/")


class DeckBuilder:
    def __init__(self, outline: dict, theme: dict, base_dir: Path):
        self.outline = outline
        self.theme = dict(theme)
        self.base_dir = base_dir
        self.warnings: list[str] = []
        canvas = outline.get("canvas", "16:9")
        if canvas not in CANVAS_IN:
            raise SystemExit(f"Unsupported canvas '{canvas}'")
        self.w = CANVAS_IN[canvas][0]
        self.h = CANVAS_IN[canvas][1]
        self.sx = self.w / DESIGN_W
        self.sy = self.h / DESIGN_H
        self.fs = (self.sx + self.sy) / 2
        self.prs = Presentation()
        self.prs.slide_width = Inches(self.w)
        self.prs.slide_height = Inches(self.h)
        self.layout = self.prs.slide_layouts[6]
        props = self.prs.core_properties
        props.title = outline.get("title", "Presentation")
        props.author = outline.get("author", "")
        props.subject = outline.get("subtitle", "")
        props.comments = "Built with Porodox Preza"

    # ---------- geometry helpers ----------
    def X(self, inches: float):
        return Inches(inches * self.sx)

    def Y(self, inches: float):
        return Inches(inches * self.sy)

    def F(self, size: float):
        return Pt(size * self.fs)

    # ---------- low-level drawing ----------
    def _fill(self, shape, color: str, alpha: float | None = None):
        shape.fill.solid()
        shape.fill.fore_color.rgb = hex_rgb(color)
        if alpha is not None:
            solid_fill = shape._element.spPr.find(qn("a:solidFill"))
            if solid_fill is not None:
                srgb = solid_fill.find(qn("a:srgbClr"))
                if srgb is not None:
                    for old in srgb.findall(qn("a:alpha")):
                        srgb.remove(old)
                    node = etree.SubElement(srgb, qn("a:alpha"))
                    node.set("val", str(int(alpha * 1000)))

    def rect(self, slide, x, y, w, h, fill=None, line=None, rounded=False, radius=0.08, alpha=None, line_width=0.75):
        kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
        shp = slide.shapes.add_shape(kind, self.X(x), self.Y(y), self.X(w), self.Y(h))
        if rounded:
            try:
                shp.adjustments[0] = radius
            except Exception:
                pass
        if fill:
            self._fill(shp, fill, alpha)
        else:
            shp.fill.background()
        if line:
            shp.line.color.rgb = hex_rgb(line)
            shp.line.width = Pt(line_width)
        else:
            shp.line.fill.background()
        try:
            shp.shadow.inherit = False
        except Exception:
            pass
        return shp

    def oval(self, slide, x, y, w, h, fill, alpha=None):
        shp = slide.shapes.add_shape(MSO_SHAPE.OVAL, self.X(x), self.Y(y), self.X(w), self.Y(h))
        self._fill(shp, fill, alpha)
        shp.line.fill.background()
        try:
            shp.shadow.inherit = False
        except Exception:
            pass
        return shp

    def text(self, slide, x, y, w, h, text, size, color, bold=False, italic=False,
             font=None, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.12,
             margin=0.0, spacing_after=0.0):
        box = slide.shapes.add_textbox(self.X(x), self.Y(y), self.X(w), self.Y(h))
        tf = box.text_frame
        tf.word_wrap = True
        try:
            tf.auto_size = MSO_AUTO_SIZE.NONE
        except Exception:
            pass
        tf.vertical_anchor = anchor
        m = self.X(margin)
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = m
        lines = str(text if text is not None else "").split("\n")
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = line_spacing
            if spacing_after:
                p.space_after = Pt(spacing_after)
            run = p.add_run()
            run.text = line
            f = run.font
            f.size = self.F(size)
            f.bold = bold
            f.italic = italic
            f.name = font or self.theme.get("body_font", "Segoe UI")
            f.color.rgb = hex_rgb(color)
        return box

    def _estimate_lines(self, text, w, pt, weight=0.56):
        if not text:
            return 1
        wpt = w * 72.0
        cpl = max(4, int(wpt / (max(1.0, pt) * weight)))
        return sum(max(1, math.ceil(len(p) / cpl)) for p in str(text).split("\n"))

    def fit_size(self, text, w, h, max_pt, min_pt, weight=0.56, line=1.22,
                 extra_lines=0.0, extra_space_ratio=0.0, bold=False):
        if not text:
            return max_pt
        paras = str(text).split("\n")
        wpt = w * 72.0
        hpt = h * 72.0
        if bold:
            weight = weight * 1.04
        pt = max_pt
        while pt >= min_pt:
            cpl = max(4, int(wpt / (pt * weight)))
            lines = sum(max(1, math.ceil(len(p) / cpl)) for p in paras)
            lines += extra_lines
            total = lines * pt * line + max(0, len(paras) - 1) * pt * extra_space_ratio
            if total <= hpt:
                return pt
            pt -= 1
        return min_pt

    def bullets_block(self, slide, x, y, w, h, items, size, color, accent, max_pt=None, min_pt=11):
        if not items:
            return
        joined = "\n".join(str(i) for i in items)
        max_pt = max_pt or size
        pt = self.fit_size(joined, w - 0.35, h, max_pt, min_pt, weight=0.58,
                           line=1.24, extra_lines=len(items) * 0.12,
                           extra_space_ratio=0.55)
        box = slide.shapes.add_textbox(self.X(x), self.Y(y), self.X(w), self.Y(h))
        tf = box.text_frame
        tf.word_wrap = True
        try:
            tf.auto_size = MSO_AUTO_SIZE.NONE
        except Exception:
            pass
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = self.X(0.02)
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.line_spacing = 1.16
            p.space_after = Pt(pt * 0.55)
            p.level = 0
            r1 = p.add_run()
            r1.text = "•  "
            r1.font.size = self.F(pt)
            r1.font.bold = True
            r1.font.name = self.theme.get("body_font", "Segoe UI")
            r1.font.color.rgb = hex_rgb(accent)
            r2 = p.add_run()
            r2.text = str(item)
            r2.font.size = self.F(pt)
            r2.font.name = self.theme.get("body_font", "Segoe UI")
            r2.font.color.rgb = hex_rgb(color)
        return box

    def notes(self, slide, text):
        if text:
            slide.notes_slide.notes_text_frame.text = str(text)

    def footer(self, slide, page_no, total, data, light=False, show_page=True):
        t = self.theme
        deck_name = data.get("footer") or self.outline.get("footer") or self.outline.get("title", "")
        muted = t.get("muted", "#888888")
        if light:
            muted = "#E8ECF5"
        line_color = t.get("line", "#333333")
        self.rect(slide, 0.65, 6.98, 12.03, 0.012, fill=line_color, alpha=70)
        stype = str(data.get("type", "")).lower()
        layout = str(data.get("layout", "")).lower()
        bg_image = bool(data.get("image")) and (stype != "image" or layout == "background")
        name_w = 7.1 if bg_image else 9.5
        page_x = 8.2 if bg_image else 10.4
        page_w = 2.3 if bg_image else 2.28
        if deck_name:
            self.text(slide, 0.65, 7.05, name_w, 0.3, deck_name, 10, muted)
        if show_page and not data.get("hide_page_number"):
            self.text(slide, page_x, 7.05, page_w, 0.3, f"{page_no:02d} / {total:02d}", 10, muted, align=PP_ALIGN.RIGHT)

    def background(self, slide, accent_decor=True, image=None, scrim=None):
        t = self.theme
        self.rect(slide, 0, 0, DESIGN_W, DESIGN_H, fill=t["bg"])
        if image:
            pic = self.add_image_cover(slide, image, 0, 0, DESIGN_W, DESIGN_H)
            if pic is not None:
                # soft scrim keeps foreground text readable over the generated picture
                alpha = scrim if scrim is not None else (62 if t.get("dark") else 78)
                try:
                    alpha = float(alpha)
                except Exception:
                    alpha = 62 if t.get("dark") else 78
                self.rect(slide, 0, 0, DESIGN_W, DESIGN_H, fill=t["bg"], alpha=max(0, min(100, alpha)))
        if accent_decor:
            self.oval(slide, 9.6, -1.25, 4.6, 4.6, t.get("accent", "#6E8BFF"), alpha=9)
            self.oval(slide, -1.4, 6.2, 3.1, 3.1, t.get("accent2", "#3DD6C4"), alpha=8)

    def slide_background(self, slide, s, accent_decor=True):
        """Background for any slide. On non-image slides, s['image'] is a generated background."""
        stype = str(s.get("type", "bullets")).lower()
        image = None if stype == "image" else s.get("image")
        self.background(slide, accent_decor=accent_decor, image=image, scrim=s.get("image_scrim"))

    def header(self, slide, kicker, title, title_pt=32):
        t = self.theme
        top = 0.45
        if kicker:
            self.text(slide, 0.65, top, 12.03, 0.28, str(kicker).upper(), 11.5, t["accent"], bold=True)
            top += 0.3
        if title:
            pt = self.fit_size(title, 12.03, 0.85, title_pt, 20, weight=0.62, line=1.1, bold=True)
            self.text(slide, 0.65, top, 12.03, 0.88, title, pt, t["text"], bold=True,
                      font=t.get("heading_font", t.get("body_font")), line_spacing=1.02)
            self.rect(slide, 0.65, 1.62, 0.9, 0.055, fill=t["accent"])

    # ---------- assets ----------
    def resolve_image(self, path: str):
        p = Path(path)
        if p.is_absolute():
            return p
        return (self.base_dir / p).resolve()

    def add_image_cover(self, slide, path, x, y, w, h):
        image = self.resolve_image(path)
        if not image.exists():
            self.warnings.append(f"Image not found: {image}")
            self.rect(slide, x, y, w, h, fill=self.theme.get("bg_alt"), line=self.theme.get("line"), rounded=True)
            self.text(slide, x + 0.3, y + h / 2 - 0.25, w - 0.6, 0.5,
                      f"Изображение не найдено: {Path(path).name}", 12, self.theme["muted"], align=PP_ALIGN.CENTER)
            return None
        try:
            pic = slide.shapes.add_picture(str(image), self.X(x), self.Y(y), self.X(w), self.Y(h))
        except Exception as exc:
            self.warnings.append(f"Image error {image}: {exc}")
            return None
        img_w, img_h = pic.image.size
        target = (self.X(w)) / (self.Y(h))
        src = img_w / img_h if img_h else 1.0
        if src > target:
            excess = 1 - target / src
            pic.crop_left = excess / 2
            pic.crop_right = excess / 2
        else:
            excess = 1 - src / target
            pic.crop_top = excess / 2
            pic.crop_bottom = excess / 2
        return pic

    # ---------- slide types ----------
    def slide_title(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        if not s.get("image"):
            self.oval(slide, 8.9, 0.7, 5.2, 5.2, t["accent"], alpha=16)
            self.oval(slide, 10.2, 2.0, 3.0, 3.0, t["accent2"], alpha=26)
            self.oval(slide, 11.9, 1.2, 0.65, 0.65, t["accent3"], alpha=85)
        self.rect(slide, 0.65, 1.75, 0.9, 0.07, fill=t["accent"])
        if s.get("kicker"):
            self.text(slide, 0.65, 1.45, 8.0, 0.3, str(s["kicker"]).upper(), 12, t["accent"], bold=True)
        title = s.get("title", self.outline.get("title", ""))
        pt = self.fit_size(title, 8.0, 2.5, 50, 28, weight=0.63, line=1.08, bold=True)
        tlines = self._estimate_lines(title, 8.0, pt, 0.63)
        th = min(2.6, tlines * pt * 1.06 / 72.0 + 0.08)
        self.text(slide, 0.65, 2.05, 8.0, th + 0.12, title, pt, t["text"], bold=True,
                  font=t.get("heading_font", t.get("body_font")), line_spacing=1.05)
        sub = s.get("subtitle") or self.outline.get("subtitle", "")
        sub_y = max(4.75, 2.05 + th + 0.32)
        if sub:
            self.text(slide, 0.65, sub_y, 7.6, 0.95, sub, 19, t["muted"])
        meta = " · ".join([v for v in [s.get("author") or self.outline.get("author", ""),
                                       s.get("date") or self.outline.get("date", "")] if v])
        if meta:
            self.text(slide, 0.65, max(5.95, sub_y + 0.9), 7.6, 0.35, meta, 14, t["muted"])
        self.footer(slide, page, total, s)

    def slide_section(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s, accent_decor=False)
        self.rect(slide, 0, 0, 4.6, DESIGN_H, fill=t.get("bg_alt"))
        self.rect(slide, 4.6, 0, 0.06, DESIGN_H, fill=t["accent"])
        number = s.get("number", f"{page:02d}")
        self.text(slide, 0.6, 2.5, 3.6, 1.7, str(number), 96, t["accent"], bold=True,
                  font=t.get("heading_font", t.get("body_font")), line_spacing=0.9)
        if s.get("kicker"):
            self.text(slide, 5.2, 2.25, 7.5, 0.3, str(s["kicker"]).upper(), 12, t["accent"], bold=True)
        title = s.get("title", "")
        pt = self.fit_size(title, 7.5, 1.8, 44, 28, weight=0.54, line=1.06, bold=True)
        self.text(slide, 5.2, 2.7, 7.5, 1.9, title, pt, t["text"], bold=True,
                  font=t.get("heading_font", t.get("body_font")), line_spacing=1.04)
        if s.get("subtitle"):
            self.text(slide, 5.2, 4.75, 7.2, 0.9, s["subtitle"], 18, t["muted"])
        self.footer(slide, page, total, s)

    def slide_bullets(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        y = 1.95
        if s.get("lead"):
            self.text(slide, 0.65, y, 12.0, 0.7, s["lead"], 19, t["muted"])
            y += 0.85
        items = s.get("bullets", [])
        if items:
            self.bullets_block(slide, 0.65, y, 12.0, 6.75 - y, items, 21, t["text"], t["accent"], max_pt=21, min_pt=13)
        self.footer(slide, page, total, s)

    def slide_cards(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        cards = s.get("cards", [])
        if not cards:
            self.footer(slide, page, total, s)
            return
        n = len(cards)
        if n == 1:
            cols, rows = 1, 1
        elif n == 2:
            cols, rows = 2, 1
        elif n == 3:
            cols, rows = 3, 1
        elif n == 4:
            cols, rows = 2, 2
        else:
            cols, rows = 3, math.ceil(n / 3)
        gap = 0.32
        area_x, area_w = 0.65, 12.03
        if rows == 1:
            area_y, area_h = 2.25, 3.95
        else:
            area_y, area_h = 1.95, 4.72
        cw = (area_w - gap * (cols - 1)) / cols
        ch = (area_h - gap * (rows - 1)) / rows
        if n == 1:
            cw = 7.6
            area_x = 0.65 + (area_w - cw) / 2
        for i, card in enumerate(cards):
            r, c = divmod(i, cols)
            x = area_x + c * (cw + gap)
            y = area_y + r * (ch + gap)
            self.rect(slide, x, y, cw, ch, fill=t["card"], line=t["line"], rounded=True)
            self.rect(slide, x + 0.28, y, 0.62, 0.05, fill=t["accent"])
            cur_y = y + 0.28
            number = card.get("number") if isinstance(card, dict) else None
            if number:
                self.oval(slide, x + 0.28, cur_y, 0.42, 0.42, t["accent"])
                self.text(slide, x + 0.28, cur_y + 0.06, 0.42, 0.3, str(number), 11,
                          contrast_ink(t["accent"]), bold=True, align=PP_ALIGN.CENTER)
                cur_y += 0.58
            ctitle = card.get("title", "") if isinstance(card, dict) else str(card)
            ctext = card.get("text", "") if isinstance(card, dict) else ""
            if ctitle:
                tp = self.fit_size(ctitle, cw - 0.56, 0.85, 19, 14, weight=0.55, line=1.12, bold=True)
                tlines = self._estimate_lines(ctitle, cw - 0.56, tp, 0.58)
                th = max(0.4, tlines * tp * 1.12 / 72.0 + 0.06)
                self.text(slide, x + 0.28, cur_y, cw - 0.56, th, ctitle, tp, t["text"], bold=True,
                          font=t.get("heading_font", t.get("body_font")), line_spacing=1.06)
                cur_y += th + 0.14
            if ctext:
                remaining = (y + ch - 0.25) - cur_y
                bp = self.fit_size(ctext, cw - 0.56, max(0.5, remaining), 14.5, 10.5, weight=0.58, line=1.2)
                self.text(slide, x + 0.28, cur_y, cw - 0.56, max(0.5, remaining), ctext, bp, t["muted"], line_spacing=1.14)
        self.footer(slide, page, total, s)

    def slide_two_column(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        gap = 0.36
        pw = (12.03 - gap) / 2
        for i, key in enumerate(("left", "right")):
            col = s.get(key, {}) or {}
            x = 0.65 + i * (pw + gap)
            accent = t["accent"] if i == 0 else t["accent2"]
            self.rect(slide, x, 1.95, pw, 4.78, fill=t["card"], line=t["line"], rounded=True)
            self.rect(slide, x, 1.95, pw, 0.07, fill=accent)
            heading = col.get("heading", "")
            if heading:
                self.text(slide, x + 0.3, 2.2, pw - 0.6, 0.55, heading, 22, accent, bold=True,
                          font=t.get("heading_font", t.get("body_font")))
            items = col.get("bullets") or col.get("items") or []
            if items:
                self.bullets_block(slide, x + 0.32, 2.95, pw - 0.64, 3.55, items, 18, t["text"], accent,
                                   max_pt=18, min_pt=11)
            elif col.get("text"):
                self.text(slide, x + 0.3, 2.95, pw - 0.6, 3.4, col["text"], 17, t["text"], line_spacing=1.2)
        self.footer(slide, page, total, s)

    def slide_metrics(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        metrics = s.get("metrics", [])
        if not metrics:
            self.footer(slide, page, total, s)
            return
        n = len(metrics)
        gap = 0.32
        cols = n if n <= 4 else 3
        rows = math.ceil(n / cols)
        area_x, area_w = 0.65, 12.03
        if rows == 1:
            area_y, area_h = 2.3, 3.55
        else:
            area_y, area_h = 1.95, 4.72
        cw = (area_w - gap * (cols - 1)) / cols
        ch = (area_h - gap * (rows - 1)) / rows
        accents = [t["accent"], t["accent2"], t["accent3"], t["accent"]]
        compact = ch < 2.8
        for i, m in enumerate(metrics):
            r, c = divmod(i, cols)
            x = area_x + c * (cw + gap)
            y = area_y + r * (ch + gap)
            acc = accents[i % len(accents)]
            self.rect(slide, x, y, cw, ch, fill=t["card"], line=t["line"], rounded=True)
            self.rect(slide, x + 0.28, y + 0.26, 0.55, 0.06, fill=acc)
            val = str(m.get("value", ""))
            vp = self.fit_size(val, cw - 0.56, 0.95, 44 if not compact else 34, 24, weight=0.58, line=1.0, bold=True)
            self.text(slide, x + 0.28, y + 0.46, cw - 0.56, 1.0, val, vp, acc, bold=True,
                      font=t.get("heading_font", t.get("body_font")), line_spacing=1.0)
            label = str(m.get("label", ""))
            label_y = y + (1.42 if not compact else 1.12)
            if label:
                lp = self.fit_size(label, cw - 0.56, 0.7, 17, 12, weight=0.56, line=1.12, bold=True)
                self.text(slide, x + 0.28, label_y, cw - 0.56, 0.75, label, lp, t["text"], bold=True, line_spacing=1.08)
            note = str(m.get("note", ""))
            if note:
                ny = label_y + (0.72 if not compact else 0.62)
                np = self.fit_size(note, cw - 0.56, max(0.3, (y + ch - 0.18) - ny), 13, 10, weight=0.58, line=1.15)
                self.text(slide, x + 0.28, ny, cw - 0.56, max(0.3, (y + ch - 0.18) - ny), note, np, t["muted"], line_spacing=1.12)
        self.footer(slide, page, total, s)

    def slide_big_number(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        val = str(s.get("value", ""))
        vp = self.fit_size(val, 5.4, 2.3, 110, 52, weight=0.58, line=0.95, bold=True)
        self.oval(slide, 0.2, 2.25, 5.6, 3.9, t["accent"], alpha=12)
        self.text(slide, 0.65, 2.45, 5.6, 2.1, val, vp, t["accent"], bold=True,
                  font=t.get("heading_font", t.get("body_font")), line_spacing=0.95)
        label = s.get("label", "")
        if label:
            self.text(slide, 0.65, 4.65, 5.5, 0.6, label, 19, t["text"], bold=True)
        body = s.get("text", "")
        if body:
            self.rect(slide, 6.55, 2.2, 6.1, 4.2, fill=t["card"], line=t["line"], rounded=True)
            bp = self.fit_size(body, 5.5, 3.6, 20, 13, weight=0.58, line=1.25)
            self.text(slide, 6.85, 2.5, 5.5, 3.6, body, bp, t["text"], line_spacing=1.2)
        self.footer(slide, page, total, s)

    def slide_quote(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        if s.get("title"):
            self.header(slide, s.get("kicker"), s.get("title"))
        self.oval(slide, 0.4, 1.9, 2.3, 2.3, t["accent"], alpha=12)
        self.text(slide, 0.9, 2.05, 1.6, 1.2, "“", 90, t["accent"], bold=True,
                  font="Georgia", line_spacing=0.8)
        quote = s.get("quote", "")
        qp = self.fit_size(quote, 10.4, 2.6, 30, 18, weight=0.52, line=1.25)
        self.text(slide, 1.4, 2.55, 10.4, 2.7, quote, qp, t["text"], italic=False,
                  font=t.get("heading_font", t.get("body_font")), line_spacing=1.2)
        author = s.get("author", "")
        role = s.get("role", "")
        meta = " · ".join([v for v in [author, role] if v])
        if meta:
            self.text(slide, 1.4, 5.55, 10.4, 0.45, meta, 15, t["muted"])
        self.footer(slide, page, total, s)

    def slide_process(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        steps = s.get("steps", [])
        if not steps:
            self.footer(slide, page, total, s)
            return
        n = len(steps)
        gap = 0.26
        area_x, area_w = 0.65, 12.03
        cw = (area_w - gap * (n - 1)) / n
        line_y = 2.42
        if n > 1:
            self.rect(slide, area_x + 0.3, line_y - 0.015, area_w - 0.6, 0.03, fill=t["line"])
        for i, st in enumerate(steps):
            x = area_x + i * (cw + gap)
            accent = [t["accent"], t["accent2"], t["accent3"]][i % 3]
            self.oval(slide, x + 0.1, line_y - 0.25, 0.5, 0.5, accent)
            self.text(slide, x + 0.1, line_y - 0.14, 0.5, 0.28, str(i + 1), 12,
                      contrast_ink(accent), bold=True, align=PP_ALIGN.CENTER)
            y = 2.95
            if st.get("period"):
                self.text(slide, x, y, cw - 0.1, 0.3, str(st["period"]).upper(), 11, accent, bold=True)
                y += 0.35
            if st.get("title"):
                tp = self.fit_size(st["title"], cw - 0.15, 0.85, 18, 13, weight=0.55, line=1.1, bold=True)
                self.text(slide, x, y, cw - 0.15, 0.85, st["title"], tp, t["text"], bold=True, line_spacing=1.05)
                y += 0.9
            if st.get("text"):
                remaining = 6.75 - y
                bp = self.fit_size(st["text"], cw - 0.15, max(0.6, remaining), 14, 10.5, weight=0.58, line=1.18)
                self.text(slide, x, y, cw - 0.15, max(0.6, remaining), st["text"], bp, t["muted"], line_spacing=1.14)
        self.footer(slide, page, total, s)

    def slide_table(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        headers = s.get("headers", [])
        rows = s.get("rows", [])
        caption = s.get("caption", "")
        if not headers:
            self.footer(slide, page, total, s)
            return
        ncols = len(headers)
        nrows = len(rows) + 1
        x, y, w = 0.65, 1.95, 12.03
        n_data = max(1, len(rows))
        header_h = 0.58
        data_h = max(0.34, min(0.68, (4.25 - header_h) / n_data))
        h = header_h + data_h * n_data
        shape = slide.shapes.add_table(nrows, ncols, self.X(x), self.Y(y), self.X(w), self.Y(h))
        table = shape.table
        try:
            table.first_row = True
            tbl = shape._element.graphic.graphicData.tbl
            tblPr = tbl.tblPr
            for el in tblPr.findall(qn("a:tableStyleId")):
                tblPr.remove(el)
            sid = etree.SubElement(tblPr, qn("a:tableStyleId"))
            sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"
        except Exception:
            pass
        pt = 13.0 if n_data <= 4 else 12.0 if n_data <= 6 else 10.5 if n_data <= 8 else 9.5
        # widths: first column slightly wider
        if ncols > 1:
            first = 1.15
            rest = (ncols - 1)
            unit = w / (first + rest)
            table.columns[0].width = self.X(unit * first)
            for c in range(1, ncols):
                table.columns[c].width = self.X(unit)
        table.rows[0].height = self.Y(header_h)
        for r in range(1, nrows):
            table.rows[r].height = self.Y(data_h)
        for r in range(nrows):
            for c in range(ncols):
                cell = table.cell(r, c)
                cell.margin_left = self.X(0.1)
                cell.margin_right = self.X(0.1)
                cell.margin_top = self.Y(0.04)
                cell.margin_bottom = self.Y(0.04)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                if r == 0:
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = hex_rgb(t["accent"])
                    color = contrast_ink(t["accent"])
                    text = str(headers[c])
                    bold = True
                else:
                    cell.fill.solid()
                    cell.fill.fore_color.rgb = hex_rgb(t["card"] if r % 2 == 1 else t["bg_alt"])
                    color = t["text"]
                    text = str(rows[r - 1][c]) if c < len(rows[r - 1]) else ""
                    bold = False
                tf = cell.text_frame
                tf.word_wrap = True
                p = tf.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT
                run = p.add_run()
                run.text = text
                run.font.size = self.F(pt)
                run.font.bold = bold
                run.font.name = t.get("body_font", "Segoe UI")
                run.font.color.rgb = hex_rgb(color)
        if caption:
            self.text(slide, 0.65, y + h + 0.18, 12.0, 0.45, caption, 11, t["muted"])
        self.footer(slide, page, total, s)

    def slide_chart(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker"), s.get("title"))
        ctype = CHART_TYPES.get(str(s.get("chart_type", "column")).lower())
        if ctype is None:
            raise SystemExit(f"Unknown chart_type: {s.get('chart_type')}")
        categories = s.get("categories", [])
        series = s.get("series", [])
        takeaways = s.get("takeaways") or []
        caption = s.get("caption", "")
        data = CategoryChartData()
        data.categories = [str(c) for c in categories]
        for ser in series:
            data.add_series(str(ser.get("name", "Series")), [float(v) for v in ser.get("values", [])])
        if takeaways:
            cx, cy, cw, ch = 0.65, 1.95, 7.55, 4.5
        else:
            cx, cy, cw, ch = 0.65, 1.95, 12.03, 4.55
        gframe = slide.shapes.add_chart(ctype, self.X(cx), self.Y(cy), self.X(cw), self.Y(ch), data)
        chart = gframe.chart
        chart.has_title = False
        chart.font.size = self.F(12)
        chart.font.name = t.get("body_font", "Segoe UI")
        chart.font.color.rgb = hex_rgb(t["muted"])
        colors = t.get("chart_colors") or [t["accent"], t["accent2"], t["accent3"]]
        plot = chart.plots[0]
        try:
            if len(series) > 1 or str(s.get("chart_type", "")).lower() in ("pie", "doughnut"):
                chart.has_legend = True
                chart.legend.position = XL_LEGEND_POSITION.BOTTOM
                chart.legend.include_in_layout = False
                chart.legend.font.size = self.F(11)
                chart.legend.font.color.rgb = hex_rgb(t["text"])
            else:
                chart.has_legend = False
            if hasattr(plot, "gap_width") and ctype in (XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.BAR_CLUSTERED):
                plot.gap_width = 70
                plot.overlap = 0
            try:
                plot.vary_by_categories = False
            except Exception:
                pass
        except Exception:
            pass
        base_type = str(s.get("chart_type", "column")).lower()
        for si, ser in enumerate(plot.series):
            color = colors[si % len(colors)]
            try:
                if base_type in ("column", "bar", "area"):
                    ser.format.fill.solid()
                    ser.format.fill.fore_color.rgb = hex_rgb(color)
                    ser.format.line.fill.background()
                elif base_type == "line":
                    ser.format.line.color.rgb = hex_rgb(color)
                    ser.format.line.width = Pt(2.5)
                    try:
                        ser.smooth = False
                        ser.marker.style = XL_MARKER_STYLE.CIRCLE
                        ser.marker.size = 7
                        ser.marker.format.fill.solid()
                        ser.marker.format.fill.fore_color.rgb = hex_rgb(color)
                        ser.marker.format.line.color.rgb = hex_rgb(t["card"])
                    except Exception:
                        pass
                elif base_type in ("pie", "doughnut"):
                    for pi, point in enumerate(ser.points):
                        point.format.fill.solid()
                        point.format.fill.fore_color.rgb = hex_rgb(colors[pi % len(colors)])
                        point.format.line.color.rgb = hex_rgb(t["bg"])
            except Exception as exc:
                self.warnings.append(f"Chart series style error: {exc}")
        try:
            if base_type in ("pie", "doughnut"):
                plot.has_data_labels = True
                dl = plot.data_labels
                dl.show_percentage = True
                dl.show_value = False
                dl.font.size = self.F(11)
                dl.font.color.rgb = hex_rgb("#FFFFFF")
            elif len(series) == 1 and len(categories) <= 8:
                plot.has_data_labels = True
                dl = plot.data_labels
                dl.show_value = True
                dl.font.size = self.F(10.5)
                dl.font.color.rgb = hex_rgb(t["text"])
                dl.number_format = "0.##"
                dl.number_format_is_linked = False
        except Exception as exc:
            self.warnings.append(f"Chart labels error: {exc}")
        try:
            if base_type not in ("pie", "doughnut"):
                ca = chart.category_axis
                ca.has_major_gridlines = False
                ca.tick_labels.font.size = self.F(11)
                ca.tick_labels.font.color.rgb = hex_rgb(t["text"])
                ca.format.line.color.rgb = hex_rgb(t["line"])
                va = chart.value_axis
                va.has_major_gridlines = True
                va.major_gridlines.format.line.color.rgb = hex_rgb(t["line"])
                va.major_gridlines.format.line.width = Pt(0.5)
                va.tick_labels.font.size = self.F(10.5)
                va.tick_labels.font.color.rgb = hex_rgb(t["muted"])
                va.format.line.fill.background()
                unit = s.get("unit")
                if unit:
                    va.has_title = True
                    va.axis_title.text_frame.text = str(unit)
                    va.axis_title.text_frame.paragraphs[0].runs[0].font.size = self.F(10.5)
                    va.axis_title.text_frame.paragraphs[0].runs[0].font.color.rgb = hex_rgb(t["muted"])
        except Exception as exc:
            self.warnings.append(f"Chart axis style error: {exc}")
        if caption:
            self.text(slide, 0.65, 6.48, 7.5 if takeaways else 12.0, 0.28, caption, 10.5, t["muted"])
        if takeaways:
            x = 8.5
            self.rect(slide, x, 1.95, 4.18, 4.5, fill=t["card"], line=t["line"], rounded=True)
            self.rect(slide, x + 0.28, 1.95, 0.6, 0.055, fill=t["accent2"])
            self.text(slide, x + 0.28, 2.2, 3.6, 0.42, "Ключевое", 16, t["accent2"], bold=True)
            self.bullets_block(slide, x + 0.28, 2.75, 3.62, 3.5, takeaways, 15.5, t["text"], t["accent2"], max_pt=15.5, min_pt=10.5)
        self.footer(slide, page, total, s)

    def slide_image(self, slide, s, page, total):
        t = self.theme
        layout = str(s.get("layout", "right")).lower()
        image = s.get("image", "")
        if layout == "background" and image:
            full = self.resolve_image(image)
            if full.exists():
                self.add_image_cover(slide, image, 0, 0, DESIGN_W, DESIGN_H)
                # dark scrim for legibility
                self.rect(slide, 0, 0, DESIGN_W, DESIGN_H, fill="#05070d", alpha=58)
                title = s.get("title", "")
                pt = self.fit_size(title, 10.5, 2.2, 50, 30, weight=0.55, line=1.05, bold=True)
                if s.get("kicker"):
                    self.text(slide, 0.85, 2.1, 10.5, 0.35, str(s["kicker"]).upper(), 12, "#F5F7FF", bold=True)
                self.text(slide, 0.85, 2.55, 10.8, 2.3, title, pt, "#FFFFFF", bold=True,
                          font=t.get("heading_font", t.get("body_font")), line_spacing=1.04)
                if s.get("subtitle"):
                    self.text(slide, 0.85, 5.0, 9.8, 0.8, s["subtitle"], 18, "#E8ECF5", line_spacing=1.15)
                if s.get("caption"):
                    self.text(slide, 0.85, 5.95, 9.8, 0.35, s["caption"], 11, "#D5DCEA")
                self.footer(slide, page, total, s, light=True, show_page=not s.get("hide_page_number", False))
                return
            # missing image -> fall through to a regular layout
        self.background(slide)
        self.header(slide, s.get("kicker"), s.get("title"))
        items = s.get("bullets") or []
        caption = s.get("caption", "")
        if layout == "full" and not items:
            self.add_image_cover(slide, image, 0.65, 1.95, 12.03, 4.35 if caption else 4.7)
            if caption:
                self.text(slide, 0.65, 6.42, 12.0, 0.55, caption, 11, t["muted"])
        else:
            if layout == "left":
                ix, tx = 0.65, 7.0
            else:
                tx, ix = 0.65, 7.0
            iw, ih = 5.68, 4.55 if not caption else 4.05
            self.add_image_cover(slide, image, ix, 1.95, iw, ih)
            if caption:
                self.text(slide, ix, 1.95 + ih + 0.1, iw, 0.35, caption, 10.5, t["muted"])
            if items:
                self.bullets_block(slide, tx, 2.05, 5.68, 4.35, items, 20, t["text"], t["accent"], max_pt=20, min_pt=12)
            elif s.get("text"):
                self.text(slide, tx, 2.05, 5.68, 4.35, s["text"], 18, t["text"], line_spacing=1.2)
        self.footer(slide, page, total, s)

    def slide_agenda(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.header(slide, s.get("kicker", "Содержание"), s.get("title"))
        items = s.get("items", [])
        if not items:
            self.footer(slide, page, total, s)
            return
        n = len(items)
        cols = 2 if n > 3 else n
        rows = math.ceil(n / cols)
        gap = 0.3
        area_x, area_y, area_w, area_h = 0.65, 1.95, 12.03, 4.75
        cw = (area_w - gap * (cols - 1)) / cols
        ch = (area_h - gap * (rows - 1)) / rows
        for i, item in enumerate(items):
            r, c = divmod(i, cols)
            x = area_x + c * (cw + gap)
            y = area_y + r * (ch + gap)
            self.rect(slide, x, y, cw, ch, fill=t["card"], line=t["line"], rounded=True)
            self.oval(slide, x + 0.28, y + (ch - 0.46) / 2, 0.46, 0.46, t["accent"])
            self.text(slide, x + 0.28, y + (ch - 0.46) / 2 + 0.07, 0.46, 0.3, f"{i + 1:02d}", 11,
                      contrast_ink(t["accent"]), bold=True, align=PP_ALIGN.CENTER)
            ititle = item.get("title", "") if isinstance(item, dict) else str(item)
            itext = item.get("text", "") if isinstance(item, dict) else ""
            self.text(slide, x + 0.95, y + (0.12 if itext else (ch - 0.45) / 2), cw - 1.25, 0.45,
                      ititle, 18, t["text"], bold=True, font=t.get("heading_font", t.get("body_font")))
            if itext:
                self.text(slide, x + 0.95, y + 0.6, cw - 1.25, max(0.3, ch - 0.7), itext, 13, t["muted"], line_spacing=1.15)
        self.footer(slide, page, total, s)

    def slide_closing(self, slide, s, page, total):
        t = self.theme
        self.slide_background(slide, s)
        self.oval(slide, 4.9, 0.9, 4.2, 4.2, t["accent"], alpha=14)
        title = s.get("title", "Спасибо")
        self.text(slide, 1.5, 2.45, 10.33, 1.3, title, 54, t["text"], bold=True,
                  font=t.get("heading_font", t.get("body_font")), align=PP_ALIGN.CENTER, line_spacing=1.0)
        if s.get("subtitle"):
            self.text(slide, 2.0, 4.0, 9.33, 0.8, s["subtitle"], 20, t["muted"], align=PP_ALIGN.CENTER)
        if s.get("contact"):
            self.text(slide, 2.0, 5.0, 9.33, 0.45, s["contact"], 15, t["accent"], align=PP_ALIGN.CENTER, bold=True)
        self.footer(slide, page, total, s)

    def render_slide(self, slide, s, page, total):
        stype = str(s.get("type", "bullets")).lower().replace("_", "-")
        dispatch = {
            "title": self.slide_title,
            "section": self.slide_section,
            "bullets": self.slide_bullets,
            "content": self.slide_bullets,
            "cards": self.slide_cards,
            "two-column": self.slide_two_column,
            "two-columns": self.slide_two_column,
            "compare": self.slide_two_column,
            "metrics": self.slide_metrics,
            "stats": self.slide_metrics,
            "big-number": self.slide_big_number,
            "quote": self.slide_quote,
            "process": self.slide_process,
            "timeline": self.slide_process,
            "steps": self.slide_process,
            "table": self.slide_table,
            "chart": self.slide_chart,
            "image": self.slide_image,
            "agenda": self.slide_agenda,
            "closing": self.slide_closing,
            "thanks": self.slide_closing,
        }
        if not s.get("image"):
            self.warnings.append(f"Slide {page}: no image (Porodox Preza expects a generated picture on every slide)")
        fn = dispatch.get(stype)
        if fn is None:
            self.warnings.append(f"Unknown slide type '{stype}' on slide {page}; rendered as bullets")
            fn = self.slide_bullets
        fn(slide, s, page, total)
        self.notes(slide, s.get("notes"))

    def build(self):
        slides = self.outline.get("slides", [])
        if not slides:
            raise SystemExit("outline.json has no slides")
        for i, s in enumerate(slides, start=1):
            slide = self.prs.slides.add_slide(self.layout)
            self.render_slide(slide, s, i, len(slides))
        return self.warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build a PPTX from outline.json (Porodox Preza)")
    parser.add_argument("outline", nargs="?", help="Path to outline.json")
    parser.add_argument("-o", "--output", default=None, help="Output .pptx path (default: <outline>.pptx)")
    parser.add_argument("--theme", default=None, help="Theme id (overrides outline.theme)")
    parser.add_argument("--list-themes", action="store_true", help="List available themes and exit")
    args = parser.parse_args(argv)

    script_dir = Path(__file__).resolve().parent
    themes = load_themes(script_dir)
    if args.list_themes:
        for tid, t in themes.items():
            print(f"{tid:10s}  {t.get('name', ''):10s}  {t.get('mood', '')}")
        return 0
    if not args.outline:
        parser.error("outline.json is required (or use --list-themes)")

    outline_path = Path(args.outline).resolve()
    outline = json.loads(outline_path.read_text(encoding="utf-8"))
    theme_id = args.theme or outline.get("theme", "midnight")
    if theme_id not in themes:
        raise SystemExit(f"Unknown theme '{theme_id}'. Use --list-themes.")
    theme = dict(themes[theme_id])
    overrides = outline.get("theme_overrides") or {}
    theme.update({k: v for k, v in overrides.items() if v is not None})

    builder = DeckBuilder(outline, theme, outline_path.parent)
    warnings = builder.build()
    out_path = Path(args.output).resolve() if args.output else outline_path.with_suffix(".pptx")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    builder.prs.save(str(out_path))
    for w in warnings:
        print("WARN:", w, file=sys.stderr)
    print(json.dumps({
        "output": str(out_path),
        "slides": len(builder.prs.slides),
        "theme": theme_id,
        "canvas": outline.get("canvas", "16:9"),
        "warnings": warnings,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
