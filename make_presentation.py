"""Генератор презентации «МРСфера» (ультра-минимализм: цифры, схемы, тезисы, 14 слайдов)
для хакатона «Искусственный интеллект для образования» (СберОбразование × Школа 21).
Строго по 8 шагам требований. Формат 16:9 (13.333 × 7.5 in).
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls
from pptx.util import Inches, Pt

# ==============================================================================
# 1. НАСТРОЙКИ АВТОРА, ССЫЛОК И ФОТО (ОТРЕДАКТИРУЙТЕ ПЕРЕД ЗАПУСКОМ)
# ==============================================================================
OUTPUT_FILE = Path("MRSfera_Hackathon_Presentation.pptx")

AUTHOR = {
    "name": "Каратова Хаджет Расуловна",
    "role": "основатель и продакт · соло-участник",
    "academy": "Выпускница Академии цифрового развития",
    "accelerator": "Бизнес-акселератор Ингушетии — «Ваша точка роста» (Академия цифрового развития × ФРИИ)",
    "phone": "89886309441",
    "tg": "@keitjkl",
    "footer": "МРСфера · Хакатон «ИИ для образования» · Декабрь 2026",
}

# ЗАМЕНИТЕ на реальные рабочие ссылки перед сдачей — на слайде 14 они кликабельны!
LINKS = [
    ("Веб-сервис (MVP)", "Streamlit · OCR + песочница ЭИОС", "https://github.com/your-login/mrsfera"),
    ("Исходный код (GitHub)", "Репозиторий и README.md", "https://github.com/your-login/mrsfera"),
    ("Карточка прототипа", "Заполненный шаблон хакатона", "https://docs.google.com/spreadsheets/d/your-card-id"),
    ("Продуктовый отчёт", "6 бесед · барьеры · сценарии", "https://docs.google.com/document/d/your-report-id"),
    ("Скринкаст (5–7 мин)", "Полный путь · даты · экспорт · ЭИОС", "https://disk.yandex.ru/i/your-screencast-id"),
]

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
PHOTO_BEFORE = ASSETS_DIR / "photo_before.png"
SCREEN_AFTER = ASSETS_DIR / "screen_vedomost.jpg"
SCREEN_EIOS = ASSETS_DIR / "screen_eios.jpg"

# ==============================================================================
# 2. ФИРМЕННАЯ ПАЛИТРА «МРСФЕРА»
# ==============================================================================
SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
FONT = "Segoe UI"
MONO = "Consolas"

C_DARK = RGBColor(17, 22, 38)            # #111626
C_WHITE = RGBColor(255, 255, 255)        # #FFFFFF
C_CARD = RGBColor(240, 242, 250)         # #F0F2FA
C_CARD_ALT = RGBColor(247, 248, 252)     # #F7F8FC
C_LINE = RGBColor(222, 227, 240)         # #DEE3F0

C_BLUE = RGBColor(26, 86, 232)           # #1A56E8
C_BLUE_SOFT = RGBColor(125, 167, 255)    # #7DA7FF
C_GREEN = RGBColor(34, 168, 97)          # #22A861
C_RED = RGBColor(214, 54, 56)            # #D63638
C_AMBER = RGBColor(202, 120, 12)         # #CA780C

C_TEXT = RGBColor(17, 22, 38)            # #111626
C_MUTED = RGBColor(75, 85, 108)          # #4B556C
C_LIGHT_MUTED = RGBColor(175, 185, 206)  # #AFB9CE
C_CODE = RGBColor(226, 232, 240)         # #E2E8F0


# ==============================================================================
# 3. ФИРМЕННЫЙ ЛОГОТИП «М» И КРУПНАЯ КАНОНИЧЕСКАЯ DFD (ГЕЙНА–САРСОНА)
# ==============================================================================
def make_logo_bytes(size_px: int = 800) -> bytes:
    scale = 2
    s = size_px * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = int(s * 0.04)
    draw.ellipse((pad, pad, s - pad, s - pad), fill=(26, 86, 232, 255))

    w = int(s * 0.095)
    pts = [
        (int(s * 0.27), int(s * 0.69)),
        (int(s * 0.27), int(s * 0.33)),
        (int(s * 0.50), int(s * 0.55)),
        (int(s * 0.73), int(s * 0.33)),
        (int(s * 0.73), int(s * 0.69)),
    ]
    for p1, p2 in zip(pts[:-1], pts[1:]):
        draw.line([p1, p2], fill=(255, 255, 255, 255), width=w)
    r = w // 2
    for px, py in pts:
        draw.ellipse((px - r, py - r, px + r, py + r), fill=(255, 255, 255, 255))

    dot_r = int(s * 0.075)
    dot_cx = int(s * 0.80)
    dot_cy = int(s * 0.22)
    draw.ellipse((dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r), fill=(34, 168, 97, 255))

    img = img.resize((size_px, size_px), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


LOGO_PNG = make_logo_bytes(800)


def _load_dfd_font(size: int, bold: bool = False):
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_arrowhead(draw: ImageDraw.ImageDraw, x: int, y: int, direction: str, color: tuple, size: int = 14) -> None:
    if direction == "down":
        pts = [(x, y), (x - size, y - int(size * 1.45)), (x + size, y - int(size * 1.45))]
    elif direction == "up":
        pts = [(x, y), (x - size, y + int(size * 1.45)), (x + size, y + int(size * 1.45))]
    elif direction == "right":
        pts = [(x, y), (x - int(size * 1.45), y - size), (x - int(size * 1.45), y + size)]
    else:
        pts = [(x, y), (x + int(size * 1.45), y - size), (x + int(size * 1.45), y + size)]
    draw.polygon(pts, fill=color)


def _draw_multiline(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font,
    fill: tuple,
    anchor: str = "la",
    align: str = "left",
    spacing: int = 7,
) -> None:
    draw.multiline_text((x, y), text, font=font, fill=fill, anchor=anchor, align=align, spacing=spacing)


def make_dfd_png() -> bytes:
    """Крупная, ультра-чистая каноническая DFD (Гейна–Сарсона) в HiDPI 2420×1040."""
    W, H = 2420, 1040
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)

    DARK = (17, 22, 38)
    BLUE = (26, 86, 232)
    BLUE_SOFT = (125, 167, 255)
    CARD = (240, 242, 250)
    BORDER = (196, 206, 228)
    MUTED = (75, 85, 108)
    LIGHT_MUTED = (190, 200, 220)
    WHITE = (255, 255, 255)

    f_tag = _load_dfd_font(26, bold=True)
    f_title = _load_dfd_font(30, bold=True)
    f_body = _load_dfd_font(24, bold=False)
    f_flow = _load_dfd_font(23, bold=True)
    f_leg = _load_dfd_font(22, bold=False)

    def draw_entity(x1: int, y1: int, x2: int, y2: int, code: str, title: str, sub: str, dark: bool = False) -> None:
        bg = DARK if dark else WHITE
        fg = WHITE if dark else DARK
        sub_c = LIGHT_MUTED if dark else MUTED
        tag_c = BLUE_SOFT if dark else BLUE
        d.rectangle((x1, y1, x2, y2), fill=bg, outline=BLUE if dark else DARK, width=3)
        d.rectangle((x1, y1, x2, y1 + 11), fill=BLUE)
        d.rectangle((x1, y1, x1 + 11, y2), fill=BLUE)
        d.text((x1 + 24, y1 + 22), code, font=f_tag, fill=tag_c)
        d.text((x1 + 82, y1 + 20), title, font=f_title, fill=fg)
        _draw_multiline(d, x1 + 24, y1 + 72, sub, f_body, sub_c, spacing=6)

    def draw_process(x1: int, y1: int, x2: int, y2: int, code: str, title: str, sub: str) -> None:
        d.rounded_rectangle((x1, y1, x2, y2), radius=24, fill=CARD, outline=BLUE, width=3)
        d.line((x1 + 2, y1 + 54, x2 - 2, y1 + 54), fill=BLUE, width=2)
        d.text((x1 + 20, y1 + 12), code, font=f_tag, fill=BLUE)
        d.text((x1 + 72, y1 + 12), title, font=f_tag, fill=DARK)
        _draw_multiline(d, x1 + 20, y1 + 76, sub, f_body, MUTED, spacing=9)

    def draw_store(x1: int, y1: int, x2: int, y2: int, code: str, title: str, sub: str) -> None:
        d.rectangle((x1, y1, x2, y2), fill=WHITE)
        d.rectangle((x1, y1, x1 + 74, y2), fill=CARD)
        d.line((x1, y1, x2, y1), fill=DARK, width=3)
        d.line((x1, y2, x2, y2), fill=DARK, width=3)
        d.line((x1, y1, x1, y2), fill=DARK, width=3)
        d.line((x1 + 74, y1, x1 + 74, y2), fill=DARK, width=3)
        d.text((x1 + 37, (y1 + y2) // 2), code, font=f_title, fill=BLUE, anchor="mm")
        d.text((x1 + 92, y1 + 22), title, font=f_tag, fill=DARK)
        _draw_multiline(d, x1 + 92, y1 + 66, sub, f_body, MUTED, spacing=6)

    def draw_v_arrow(x: int, y_from: int, y_to: int, color: tuple = BLUE, both: bool = False) -> None:
        d.line((x, y_from, x, y_to), fill=color, width=4)
        _draw_arrowhead(d, x, y_to, "down" if y_to > y_from else "up", color)
        if both:
            _draw_arrowhead(d, x, y_from, "up" if y_to > y_from else "down", color)

    def draw_h_arrow(x_from: int, x_to: int, y: int, color: tuple = BLUE) -> None:
        d.line((x_from, y, x_to, y), fill=color, width=4)
        _draw_arrowhead(d, x_to, y, "right" if x_to > x_from else "left", color)

    draw_entity(30, 16, 480, 156, "E1", "Преподаватель", "Фото · правка · выбор дат", dark=False)
    draw_entity(840, 16, 1640, 156, "E2", "GigaChat API (контур РФ)", "Max (Vision) · Lite (аналитика)\nБез списков деканата (152-ФЗ)", dark=True)
    draw_entity(1900, 16, 2390, 156, "E3", "ЭИОС вуза / Деканат", "Списки (GET) · оценки (POST)", dark=False)

    draw_process(30, 345, 480, 535, "P1", "Загрузка", "7 форматов или GET\n+ фото журнала")
    draw_process(630, 345, 1110, 535, "P2", "OCR и сверка", "В Vision — только фото\nСверка ФИО 1-к-1")
    draw_process(1260, 345, 1750, 535, "P3", "Правка и ИИ", "Выбор дат · риск в таблице\nТокены «Студент_01»")
    draw_process(1900, 345, 2390, 535, "P4", "Экспорт и ЭИОС", "POST выбранных дат\nXLSX · PDF · ?share")

    draw_store(30, 720, 760, 860, "D1", "SQLite: Лимиты", "Квота 20/24ч · логи LLM · session_id")
    draw_store(845, 720, 1575, 860, "D2", "SQLite: Версии", "Сессии · откат · ?share (Read-Only)")
    draw_store(1660, 720, 2390, 860, "D3", "SQLite: ЭИОС", "Журнал дат · GET / POST · аудит")

    # Потоки данных
    draw_v_arrow(255, 156, 345, BLUE)
    _draw_multiline(d, 275, 212, "Фото +\nфайл", f_flow, DARK, spacing=5)

    draw_v_arrow(915, 345, 156, DARK)
    _draw_multiline(d, 895, 212, "Только фото\n(без ФИО!)", f_flow, DARK, anchor="ra", align="right", spacing=5)

    draw_v_arrow(1045, 156, 345, BLUE)
    _draw_multiline(d, 1065, 212, "JSON\nдат и «н»", f_flow, BLUE, spacing=5)

    draw_v_arrow(1400, 345, 156, DARK)
    _draw_multiline(d, 1380, 212, "Токены\n«Студент_01»", f_flow, DARK, anchor="ra", align="right", spacing=5)

    draw_v_arrow(1560, 156, 345, BLUE)
    _draw_multiline(d, 1580, 212, "Сводка\nи советы", f_flow, BLUE, spacing=5)

    draw_v_arrow(2025, 345, 156, BLUE)
    _draw_multiline(d, 2005, 212, "POST (даты)\nXLSX / PDF", f_flow, BLUE, anchor="ra", align="right", spacing=5)

    draw_v_arrow(2205, 156, 345, DARK)
    _draw_multiline(d, 2225, 212, "GET\nгруппа", f_flow, DARK, spacing=5)

    draw_h_arrow(480, 630, 440, BLUE)
    _draw_multiline(d, 555, 376, "Список +\nфото", f_flow, DARK, anchor="ma", align="center", spacing=4)

    draw_h_arrow(1110, 1260, 440, BLUE)
    _draw_multiline(d, 1185, 386, "Сверка", f_flow, DARK, anchor="ma", align="center", spacing=4)

    draw_h_arrow(1750, 1900, 440, BLUE)
    _draw_multiline(d, 1825, 376, "Итог +\nИИ", f_flow, DARK, anchor="ma", align="center", spacing=4)

    draw_v_arrow(660, 535, 720, BLUE)
    _draw_multiline(d, 640, 594, "Квота\nOCR", f_flow, MUTED, anchor="ra", align="right", spacing=5)

    d.line([(1320, 535), (1320, 632), (735, 632), (735, 720)], fill=BLUE, width=4)
    _draw_arrowhead(d, 735, 720, "down", BLUE)
    d.text((1030, 606), "Логи LLM", font=f_flow, fill=MUTED, anchor="mm")

    draw_v_arrow(1490, 535, 720, BLUE, both=True)
    _draw_multiline(d, 1512, 594, "Версии /\nоткат", f_flow, MUTED, spacing=5)

    draw_v_arrow(2145, 535, 720, BLUE, both=True)
    _draw_multiline(d, 2124, 594, "Даты\nPOST / GET", f_flow, MUTED, anchor="ra", align="right", spacing=5)

    # Легенда
    d.line((30, 912, W - 30, 912), fill=BORDER, width=2)
    ly = 946

    d.rectangle((30, ly, 94, ly + 44), fill=WHITE, outline=DARK, width=2)
    d.rectangle((30, ly, 94, ly + 8), fill=BLUE)
    d.rectangle((30, ly, 38, ly + 44), fill=BLUE)
    d.text((112, ly + 22), "Внешняя сущность (E)", font=f_leg, fill=MUTED, anchor="lm")

    d.rounded_rectangle((465, ly, 530, ly + 44), radius=10, fill=CARD, outline=BLUE, width=2)
    d.line((467, ly + 16, 528, ly + 16), fill=BLUE, width=2)
    d.text((548, ly + 22), "Процесс (P)", font=f_leg, fill=MUTED, anchor="lm")

    d.rectangle((780, ly, 845, ly + 44), fill=WHITE)
    d.rectangle((780, ly, 804, ly + 44), fill=CARD)
    d.line((780, ly, 845, ly), fill=DARK, width=2)
    d.line((780, ly + 44, 845, ly + 44), fill=DARK, width=2)
    d.line((780, ly, 780, ly + 44), fill=DARK, width=2)
    d.line((804, ly, 804, ly + 44), fill=DARK, width=2)
    d.text((864, ly + 22), "Хранилище SQLite (D)", font=f_leg, fill=MUTED, anchor="lm")

    d.line((1225, ly + 22, 1290, ly + 22), fill=BLUE, width=4)
    _draw_arrowhead(d, 1290, ly + 22, "right", BLUE, size=9)
    d.text((1310, ly + 22), "Поток данных", font=f_leg, fill=MUTED, anchor="lm")

    d.rectangle((1580, ly + 4, 1624, ly + 40), fill=DARK)
    d.text((1642, ly + 22), "Внешний контур GigaChat API (РФ · 152-ФЗ)", font=f_leg, fill=MUTED, anchor="lm")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ==============================================================================
# 4. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ (ПЛОСКИЙ СТИЛЬ БЕЗ ТЕНЕЙ)
# ==============================================================================
def remove_shadow(shape) -> None:
    shape.shadow.inherit = False
    el = shape._element
    spPr = el.spPr
    for child in list(spPr):
        if child.tag.endswith("effectLst"):
            spPr.remove(child)
    spPr.append(parse_xml(f'<a:effectLst {nsdecls("a")}/>'))
    for child in list(el):
        if child.tag.endswith("style"):
            for sub in list(child):
                if sub.tag.endswith("effectRef"):
                    sub.set("idx", "0")


def set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_logo(slide, x: float, y: float, d: float) -> None:
    slide.shapes.add_picture(io.BytesIO(LOGO_PNG), Inches(x), Inches(y), width=Inches(d), height=Inches(d))


def add_card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    fill: RGBColor = C_CARD,
    radius: float = 0.08,
    border: RGBColor | None = None,
):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if len(sh.adjustments) > 0:
        sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is not None:
        sh.line.color.rgb = border
        sh.line.width = Pt(1.0)
    else:
        sh.line.fill.background()
    remove_shadow(sh)
    return sh


def add_circle_num(slide, x: float, y: float, d: float, num: str, fill: RGBColor = C_BLUE, font_size: float = 18):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    remove_shadow(sh)
    tf = sh.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = num
    r.font.name = FONT
    r.font.size = Pt(font_size)
    r.font.bold = True
    r.font.color.rgb = C_WHITE
    return sh


def add_arrow(slide, x: float, y: float, w: float, h: float, color: RGBColor = C_BLUE, kind: str = "right"):
    shape_map = {
        "right": MSO_SHAPE.RIGHT_ARROW,
        "left_right": MSO_SHAPE.LEFT_RIGHT_ARROW,
    }
    sh = slide.shapes.add_shape(shape_map.get(kind, MSO_SHAPE.RIGHT_ARROW), Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()
    remove_shadow(sh)
    return sh


def add_text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    text: str,
    size: float = 14,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.24,
    font_name: str = FONT,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = font_name
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_dark_banner(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    lead: str,
    body: str,
    size: float = 15,
):
    add_card(slide, x, y, w, h, fill=C_DARK, radius=0.14)
    tb = slide.shapes.add_textbox(Inches(x + 0.36), Inches(y + 0.12), Inches(w - 0.72), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.line_spacing = 1.24
    r1 = p.add_run()
    r1.text = lead + " "
    r1.font.name = FONT
    r1.font.size = Pt(size)
    r1.font.bold = True
    r1.font.color.rgb = C_BLUE_SOFT
    r2 = p.add_run()
    r2.text = body
    r2.font.name = FONT
    r2.font.size = Pt(size)
    r2.font.bold = False
    r2.font.color.rgb = C_WHITE


def add_bullets(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    items: list[str],
    size: float = 14,
    color: RGBColor = C_MUTED,
    bullet_color: RGBColor | None = None,
    space_after: float = 11,
):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.22
        rb = p.add_run()
        rb.text = "•  "
        rb.font.name = FONT
        rb.font.size = Pt(size)
        rb.font.bold = True
        rb.font.color.rgb = bullet_color or color
        rt = p.add_run()
        rt.text = item
        rt.font.name = FONT
        rt.font.size = Pt(size)
        rt.font.color.rgb = color
    return tb


def add_chrome(slide, title: str, slide_num: int, step_hint: str = "") -> None:
    set_bg(slide, C_WHITE)
    add_logo(slide, 12.12, 0.38, 0.58)
    add_text(slide, 0.60, 0.38, 11.25, 1.15, title, size=30, bold=True, color=C_TEXT, line_spacing=1.10)

    footer_left = f"{AUTHOR['footer']}  ·  {step_hint}" if step_hint else AUTHOR["footer"]
    add_text(slide, 0.60, 7.02, 10.5, 0.28, footer_left, size=10, color=C_MUTED)
    add_text(slide, 11.9, 7.02, 0.80, 0.28, str(slide_num), size=10, color=C_MUTED, align=PP_ALIGN.RIGHT)


def style_cell(
    cell,
    text: str,
    size: float = 12.8,
    bold: bool = False,
    color: RGBColor = C_TEXT,
    fill: RGBColor = C_WHITE,
    align: PP_ALIGN = PP_ALIGN.LEFT,
):
    cell.fill.solid()
    cell.fill.fore_color.rgb = fill
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.16)
    cell.margin_right = Inches(0.12)
    cell.margin_top = Inches(0.08)
    cell.margin_bottom = Inches(0.08)
    tf = cell.text_frame
    tf.word_wrap = True
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.15
        r = p.add_run()
        r.text = line
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color


def add_fitted_image(
    slide,
    img_path: Path,
    box_x: float,
    box_y: float,
    box_w: float,
    box_h: float,
    crop_frac: tuple[float, float, float, float] | None = None,
    fallback_text: str = "Вставьте скриншот",
) -> None:
    if not img_path.exists():
        add_card(slide, box_x, box_y, box_w, box_h, fill=C_WHITE, radius=0.05, border=C_LINE)
        add_text(
            slide,
            box_x + 0.2,
            box_y + box_h / 2 - 0.3,
            box_w - 0.4,
            0.6,
            fallback_text,
            size=12,
            color=C_MUTED,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.MIDDLE,
        )
        return

    with Image.open(img_path) as im:
        im = im.convert("RGB")
        if crop_frac is not None:
            w0, h0 = im.size
            l, t, r, b = crop_frac
            im = im.crop((int(w0 * l), int(h0 * t), int(w0 * r), int(h0 * b)))
        iw, ih = im.size
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        buf.seek(0)

    scale = min(box_w / iw, box_h / ih)
    fw, fh = iw * scale, ih * scale
    px = box_x + (box_w - fw) / 2
    py = box_y + (box_h - fh) / 2
    slide.shapes.add_picture(buf, Inches(px), Inches(py), width=Inches(fw), height=Inches(fh))


# ==============================================================================
# 5. 14 УЛЬТРА-МИНИМАЛИСТИЧНЫХ СЛАЙДОВ (20–40 СЛОВ, ЦИФРЫ, СХЕМЫ, ТАБЛИЦЫ)
# ==============================================================================
def slide_01_cover(prs: Presentation) -> None:
    """Слайд 1 — Шаг 1: Название прототипа."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, C_DARK)

    add_text(s, 0.65, 1.85, 7.8, 1.15, "МРСфера", size=64, bold=True, color=C_WHITE)
    add_text(
        s,
        0.65,
        3.22,
        7.8,
        1.00,
        "Перенос оценок с бумажного журнала\nв систему вуза по фото",
        size=22,
        color=C_LIGHT_MUTED,
        line_spacing=1.28,
    )
    add_text(s, 0.65, 4.72, 7.8, 0.42, f"{AUTHOR['name']} · {AUTHOR['role']}", size=14.5, bold=True, color=C_WHITE)
    add_text(
        s,
        0.65,
        6.78,
        11.2,
        0.35,
        "Хакатон «ИИ для образования» · СберОбразование × Школа 21 · Декабрь 2026",
        size=11.5,
        color=RGBColor(148, 160, 184),
    )
    add_logo(s, 9.05, 1.42, 3.60)


def slide_02_team(prs: Presentation) -> None:
    """Слайд 2 — Шаг 2: Команда (минимум слов)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Команда и зоны ответственности", 2, "Шаг 2 из 8 · Команда")

    add_card(s, 0.60, 1.80, 5.15, 4.82, fill=C_DARK, radius=0.06)
    add_logo(s, 0.92, 2.12, 0.66)
    add_text(s, 0.92, 2.94, 4.50, 0.30, "КОМАНДА «МРСФЕРА»  ·  СОЛО", size=11, bold=True, color=C_BLUE_SOFT)
    add_text(s, 0.92, 3.30, 4.50, 0.92, "Каратова Хаджет\nРасуловна", size=25, bold=True, color=C_WHITE, line_spacing=1.14)
    add_text(s, 0.92, 4.34, 4.50, 0.38, "Основатель и продакт", size=15, bold=True, color=C_WHITE)
    add_text(
        s,
        0.92,
        4.82,
        4.50,
        0.90,
        "Академия цифрового развития\nБизнес-акселератор Ингушетии —\n«Ваша точка роста»",
        size=13,
        color=C_LIGHT_MUTED,
        line_spacing=1.28,
    )
    add_text(s, 0.92, 6.08, 4.50, 0.36, f"tg: {AUTHOR['tg']}  ·  {AUTHOR['phone']}", size=13.5, bold=True, color=C_WHITE)

    add_card(s, 6.05, 1.80, 6.68, 4.82, fill=C_CARD, radius=0.06)
    add_text(s, 6.45, 2.14, 5.90, 0.42, "Распределение ролей", size=20, bold=True, color=C_TEXT)

    blocks = [
        ("Продукт и архитектура (лично)", "6 интервью · правила сверки · 152-ФЗ · UX · живые тесты"),
        ("Сборка MVP (AI-assisted)", "Python · Streamlit · SQLite · GigaChat API под моим контролем"),
        ("Пилот (переговоры с ИнгГУ)", "Кафедра и ИТ-отдел · апробация и выбор переноса в ЭИОС"),
    ]
    for i, (sub, body) in enumerate(blocks):
        by = 2.86 + i * 1.24
        add_text(s, 6.45, by, 5.90, 0.36, sub, size=15.5, bold=True, color=C_BLUE)
        add_text(s, 6.45, by + 0.40, 5.90, 0.65, body, size=14.2, color=C_MUTED)


def slide_03_problem(prs: Presentation) -> None:
    """Слайд 3 — Шаг 3: Проблема и сценарий (акцент на цифрах!)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Двойной ввод оценок отнимает часы каждый месяц", 3, "Шаг 3 из 8 · Проблема")

    cards = [
        ("1. ЧТО ПРОИСХОДИТ", "6–12 ч/мес", "Бумага на паре → ручной ввод в ЭИОС вечером"),
        ("2. ЧТО МЕШАЕТ", "~15 мин", "На группу · нет ПК · сбитые строки · поздний риск"),
        ("3. ЧЕГО ХОТЯТ ДОСТИЧЬ", "1–2 мин", "Перенос по фото без отказа от привычной бумаги"),
    ]
    for i, (tag, big, desc) in enumerate(cards):
        x = 0.60 + i * 4.13
        add_card(s, x, 1.66, 3.87, 2.52, fill=C_CARD, radius=0.07)
        add_text(s, x + 0.28, 1.86, 3.31, 0.26, tag, size=10.5, bold=True, color=C_MUTED)
        add_text(s, x + 0.28, 2.20, 3.31, 0.72, big, size=34, bold=True, color=C_BLUE)
        add_text(s, x + 0.28, 3.02, 3.31, 0.98, desc, size=14.2, color=C_TEXT, line_spacing=1.24)

    # Визуальная полоса сокращения времени («Было -> Стало»)
    add_card(s, 0.60, 4.36, 12.13, 1.06, fill=C_CARD, radius=0.08, border=C_LINE)
    add_text(s, 0.88, 4.50, 2.00, 0.30, "Ручной ввод", size=13, bold=False, color=C_MUTED)
    add_card(s, 3.00, 4.54, 7.20, 0.26, fill=C_RED, radius=0.5)
    add_text(s, 10.38, 4.50, 2.15, 0.30, "~15 мин / группа", size=13, bold=True, color=C_RED)

    add_text(s, 0.88, 4.92, 2.00, 0.30, "МРСфера", size=13, bold=True, color=C_BLUE)
    add_card(s, 3.00, 4.96, 1.05, 0.26, fill=C_GREEN, radius=0.5)
    add_text(s, 4.22, 4.92, 4.20, 0.30, "1–2 мин · быстрее в 8–10×", size=13.5, bold=True, color=C_GREEN)

    add_dark_banner(
        s,
        0.60,
        5.62,
        12.13,
        1.02,
        "Исследование:",
        "6 бесед (ЧГУ, СПбГУ, вуз и колледж Ингушетии; 2 проблемных интервью с преподавателями).",
        size=14.5,
    )


def slide_04_users(prs: Presentation) -> None:
    """Слайд 4 — Шаг 3 (продолжение): Целевая аудитория (3 тезиса)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Пользуется преподаватель, решение принимает вуз", 4, "Шаг 3 из 8 · Пользователи")

    users = [
        ("Преподаватели", "Пользователь", "Бумага на паре · ввод вечером · без сложного обучения"),
        ("Кафедры и деканаты", "Стейкхолдер", "Сводка ведомостей · сроки · раннее выявление риска"),
        ("Ректорат и ИТ-отдел", "ЛПР", "Пилот · формат переноса (Excel / API) · 152-ФЗ"),
    ]
    for i, (title, tag, body) in enumerate(users):
        x = 0.60 + i * 4.13
        add_card(s, x, 1.84, 3.87, 3.16, fill=C_CARD, radius=0.07)
        add_text(s, x + 0.28, 2.18, 3.31, 0.42, title, size=19, bold=True, color=C_TEXT)
        add_text(s, x + 0.28, 2.68, 3.31, 0.34, tag, size=13, bold=True, color=C_BLUE)
        add_text(s, x + 0.28, 3.24, 3.31, 1.45, body, size=15, color=C_MUTED, line_spacing=1.32)

    add_dark_banner(
        s,
        0.60,
        5.36,
        12.13,
        1.06,
        "Сегмент:",
        "Госвузы и колледжи с МРС · целевая площадка пилота — кафедра ИнгГУ.",
        size=15,
    )


def slide_05_solution(prs: Presentation) -> None:
    """Слайд 5 — Шаг 4: Решение — 4 шага (ультра-коротко)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Четыре шага: фото вместо ручного ввода", 5, "Шаг 4 из 8 · Решение")

    steps = [
        ("1", "Загрузка", "Список (GET / файл)\n+ фото журнала"),
        ("2", "OCR и сверка", "GigaChat-2-Max\n+ ФИО 1-к-1"),
        ("3", "Проверка", "Выбор дат\n+ подсветка риска в таблице"),
        ("4", "Перенос", "POST ЭИОС · XLSX\nPDF · ?share"),
    ]
    for i, (num, title, desc) in enumerate(steps):
        x = 0.60 + i * 3.10
        w = 2.82
        add_card(s, x, 1.84, w, 3.24, fill=C_CARD, radius=0.07)
        add_circle_num(s, x + 0.26, 2.16, 0.58, num, font_size=19)
        add_text(s, x + 0.26, 2.96, w - 0.52, 0.40, title, size=18, bold=True, color=C_TEXT)
        add_text(s, x + 0.26, 3.52, w - 0.52, 1.30, desc, size=14.5, color=C_MUTED, line_spacing=1.30)
        if i < 3:
            add_arrow(s, x + w + 0.04, 3.38, 0.20, 0.22, C_BLUE, "right")

    add_dark_banner(
        s,
        0.60,
        5.42,
        12.13,
        1.06,
        "Цель MVP:",
        "1–2 минуты на группу вместо ~15 · без сбитых строк · раннее выявление отстающих.",
        size=15.5,
    )


def slide_06_comparison(prs: Presentation) -> None:
    """Слайд 6 — Шаг 4 (продолжение): Сравнение решений (2–3 слова в ячейке)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Сравнение с существующими подходами", 6, "Шаг 4 из 8 · Сравнение решений")

    rows = [
        ["Критерий", "Бумага / Excel", "ЭИОС вуза", "Обычный OCR", "МРСфера (MVP)"],
        ["Учёт на паре", "Да", "Только в вузе", "Ручной разбор", "Да · по фото"],
        ["Даты и «н»", "Вручную", "По ячейкам", "Ломает сетку", "Авто + выбор дат"],
        ["Порядок ФИО", "Вручную", "Нет сверки", "Нет", "1-к-1 + строгий флаг"],
        ["Зона риска", "Поздно", "Нет", "Нет", "Подсветка в таблице"],
        ["152-ФЗ", "У вуза", "В вузе", "Внешние облака", "РФ + токены"],
        ["Перенос", "~15 мин", "Ввод сразу", "Копипаст", "4 пути · 1–2 мин"],
    ]

    tbl_sh = s.shapes.add_table(len(rows), 5, Inches(0.60), Inches(1.78), Inches(12.13), Inches(4.92))
    tbl = tbl_sh.table
    for ci, cw in enumerate([2.55, 2.20, 2.20, 2.33, 2.85]):
        tbl.columns[ci].width = Inches(cw)

    for ri, row in enumerate(rows):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            if ri == 0:
                bg = C_BLUE if ci == 4 else C_DARK
                style_cell(cell, val, size=13.5, bold=True, color=C_WHITE, fill=bg)
            else:
                if ci == 4:
                    style_cell(cell, val, size=13.2, bold=True, color=C_TEXT, fill=C_CARD)
                elif ci == 0:
                    bg = C_WHITE if ri % 2 == 1 else C_CARD_ALT
                    style_cell(cell, val, size=13.2, bold=True, color=C_TEXT, fill=bg)
                else:
                    bg = C_WHITE if ri % 2 == 1 else C_CARD_ALT
                    style_cell(cell, val, size=13.0, bold=False, color=C_MUTED, fill=bg)


def slide_07_architecture(prs: Presentation) -> None:
    """Слайд 7 — Шаг 5 (1/4): Архитектура и стек (лаконично)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Архитектура «клиент — сервер — LLM — БД»", 7, "Шаг 5 из 8 · Архитектура и стек")

    arch = [
        ("КЛИЕНТ", "Streamlit UI", "Загрузка · редактор\nдаты · ?share", C_CARD, C_TEXT, C_MUTED, C_BLUE),
        ("СЕРВЕР", "Python Core", "Парсинг · сверка\n152-ФЗ · ЭИОС API", C_CARD, C_TEXT, C_MUTED, C_BLUE),
        ("LLM (РФ)", "GigaChat API", "Max (Vision OCR)\nLite (аналитика)", C_DARK, C_WHITE, C_LIGHT_MUTED, C_BLUE_SOFT),
        ("БАЗА", "SQLite", "Сессии · версии\nлоги · квоты", C_CARD, C_TEXT, C_MUTED, C_BLUE),
    ]
    w = 2.72
    gap = 0.417
    for i, (tag, title, desc, bg, tc, mc, tag_col) in enumerate(arch):
        x = 0.60 + i * (w + gap)
        add_card(s, x, 1.88, w, 2.38, fill=bg, radius=0.07)
        add_text(s, x + 0.24, 2.12, w - 0.48, 0.28, tag, size=11, bold=True, color=tag_col)
        add_text(s, x + 0.24, 2.48, w - 0.48, 0.40, title, size=17.5, bold=True, color=tc)
        add_text(s, x + 0.24, 3.04, w - 0.48, 1.00, desc, size=14, color=mc, line_spacing=1.30)
        if i < 3:
            add_arrow(s, x + w + 0.048, 2.98, 0.32, 0.16, C_BLUE, "left_right")

    add_card(s, 0.60, 4.62, 12.13, 1.98, fill=C_CARD, radius=0.07)
    add_text(s, 0.90, 4.86, 11.5, 0.38, "Стек технологий", size=17, bold=True, color=C_TEXT)
    add_text(
        s,
        0.90,
        5.36,
        11.5,
        1.00,
        "Python 3.11  ·  Streamlit  ·  GigaChat API (Max + Lite)  ·  SQLite 3\nPandas  ·  OpenPyXL  ·  ReportLab  ·  pdfplumber / docx / pptx  ·  Pillow",
        size=15,
        color=C_MUTED,
        line_spacing=1.38,
    )


def slide_08_dfd(prs: Presentation) -> None:
    """Слайд 8 — Шаг 5 (2/4): Каноническая DFD (Гейна–Сарсона)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Диаграмма потоков данных (DFD · 152-ФЗ)", 8, "Шаг 5 из 8 · Потоки данных")
    dfd_png = make_dfd_png()
    s.shapes.add_picture(io.BytesIO(dfd_png), Inches(0.60), Inches(1.56), width=Inches(12.13), height=Inches(5.26))


def slide_09_llm_and_tech_kpis(prs: Presentation) -> None:
    """Слайд 9 — Шаг 5 (3/4): Выбор LLM + 4 KPI-плитки (парсинг, БД, лимит, вывод)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Выбор моделей GigaChat и ключевые модули", 9, "Шаг 5 из 8 · LLM, парсинг и лимиты")

    m_rows = [
        ["Модель", "Рукопись РФ", "152-ФЗ", "Замер (Studio)", "Роль"],
        ["Tesseract / EasyOCR", "Ошибки в клетке", "Локально", "Ломает даты", "Отклонили"],
        ["GigaChat-2 (Lite)", "Только текст", "РФ", "~1 тыс. ток.", "Аналитика"],
        ["GigaChat-2-Max", "Учёт 1/7, 3/8, «н», conf.", "РФ", "~3 тыс. ток. · 0,18%", "Vision OCR + промпт"],
    ]
    tbl_sh = s.shapes.add_table(4, 5, Inches(0.60), Inches(1.72), Inches(12.13), Inches(2.58))
    tbl = tbl_sh.table
    for ci, cw in enumerate([2.55, 2.55, 1.50, 2.83, 2.70]):
        tbl.columns[ci].width = Inches(cw)
    for ri, row in enumerate(m_rows):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            if ri == 0:
                style_cell(cell, val, size=12.8, bold=True, color=C_WHITE, fill=C_BLUE if ci == 4 else C_DARK)
            elif ri == 3:
                style_cell(cell, val, size=12.5, bold=(ci in (0, 4)), color=C_BLUE if ci == 4 else C_TEXT, fill=C_CARD)
            else:
                bg = C_WHITE if ri % 2 == 1 else C_CARD_ALT
                style_cell(cell, val, size=12.3, bold=(ci == 0), color=C_TEXT if ci == 0 else C_MUTED, fill=bg)

    # 4 крупные KPI-плитки вместо списков предложений!
    tiles = [
        ("7+ форматов", "TXT · PDF · PPTX · DOCX\nXLSX · CSV · JPG/PNG", C_CARD, C_BLUE, C_MUTED),
        ("SQLite", "Сессии · версии · откат\nлоги LLM · ЭИОС", C_CARD, C_BLUE, C_MUTED),
        ("20 / 24 ч", "Лимит LLM на польз.\nизоляция session_id", C_DARK, C_BLUE_SOFT, C_LIGHT_MUTED),
        ("4 вывода", "XLSX · PDF · CSV\n?share (session_id)", C_CARD, C_BLUE, C_MUTED),
    ]
    for i, (big, sub, bg, hc, sc) in enumerate(tiles):
        x = 0.60 + i * 3.10
        add_card(s, x, 4.58, 2.84, 2.12, fill=bg, radius=0.08)
        add_text(s, x + 0.22, 4.82, 2.40, 0.56, big, size=25, bold=True, color=hc)
        add_text(s, x + 0.22, 5.52, 2.40, 1.00, sub, size=12.8, color=sc, line_spacing=1.28)


def slide_10_eios_integration(prs: Presentation) -> None:
    """Слайд 10 — Шаг 5 (4/4): Интеграция с ЭИОС вуза (схема + JSON + скриншот ЭИОС)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Интеграция с ЭИОС вуза: GET → сверка → POST", 10, "Шаг 5 из 8 · Интеграция с ЭИОС")

    cycle = [
        ("1", "GET /groups", "Список группы из ЭИОС"),
        ("2", "Сверка и даты", "Выбор дат · подсветка риска"),
        ("3", "POST /gradebook", "Выбранные даты · 200 OK"),
    ]
    for i, (num, title, desc) in enumerate(cycle):
        x = 0.60 + i * 4.21
        w = 3.71
        add_card(s, x, 1.72, w, 1.42, fill=C_CARD, radius=0.07)
        add_circle_num(s, x + 0.22, 1.92, 0.44, num, font_size=14)
        add_text(s, x + 0.78, 1.96, w - 0.96, 0.36, title, size=16, bold=True, color=C_TEXT)
        add_text(s, x + 0.22, 2.48, w - 0.44, 0.48, desc, size=13.5, color=C_MUTED)
        if i < 2:
            add_arrow(s, x + w + 0.12, 2.32, 0.26, 0.22, C_BLUE, "right")

    add_card(s, 0.60, 3.36, 5.45, 3.42, fill=C_DARK, radius=0.07)
    add_text(s, 0.88, 3.56, 4.90, 0.34, "Контракт JSON (univ_api.py)", size=15.5, bold=True, color=C_BLUE_SOFT)
    json_snippet = (
        'POST /api/v1/eios/gradebook -> 200 OK\n'
        '{\n'
        '  "group": "ПИ-21",\n'
        '  "date_columns": ["02.12.2026", "03.12.2026"],\n'
        '  "records": [{"student": "Алиев М.И.",\n'
        '    "dates": {"02.12.2026":"20", "03.12.2026":"45"}}]\n'
        '}'
    )
    add_text(s, 0.88, 3.98, 4.95, 1.98, json_snippet, size=11.2, color=C_CODE, line_spacing=1.26, font_name=MONO)
    add_text(
        s,
        0.88,
        6.04,
        4.95,
        0.58,
        "Этапы: XLSX сейчас → песочница SQLite → боевой API вуза",
        size=11.8,
        color=C_LIGHT_MUTED,
        line_spacing=1.22,
    )

    add_card(s, 6.28, 3.36, 6.45, 3.42, fill=C_DARK, radius=0.07)
    add_text(s, 6.48, 3.50, 6.05, 0.32, "Журнал ЭИОС: выбор дат и подсветка «Незачёт»", size=13.5, bold=True, color=C_WHITE)
    add_fitted_image(
        s,
        SCREEN_EIOS,
        6.40,
        3.84,
        6.21,
        2.82,
        crop_frac=None,
        fallback_text="Скриншот журнала ЭИОС",
    )


def slide_11_mvp_demo(prs: Presentation) -> None:
    """Слайд 11 — Шаг 6 (1/2): Живой тест MVP («До / После» — 80% визуала!)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Живой тест MVP на рукописной тетради: 7 из 7", 11, "Шаг 6 из 8 · Демонстрация MVP")

    add_card(s, 0.60, 1.66, 5.05, 3.98, fill=C_CARD, radius=0.06)
    add_text(s, 0.80, 1.80, 4.65, 0.34, "До: тетрадь (02.12 · 03.12 · «н»)", size=13.5, bold=True, color=C_TEXT)
    add_fitted_image(
        s,
        PHOTO_BEFORE,
        0.74,
        2.20,
        4.77,
        3.32,
        crop_frac=None,
        fallback_text="Фото рукописной тетради",
    )

    add_arrow(s, 5.76, 3.52, 0.40, 0.28, C_BLUE, "right")

    add_card(s, 6.28, 1.66, 6.45, 3.98, fill=C_DARK, radius=0.06)
    add_text(s, 6.48, 1.80, 6.05, 0.34, "После: ведомость МРСфера (7 из 7)", size=13.0, bold=True, color=C_WHITE)
    add_fitted_image(
        s,
        SCREEN_AFTER,
        6.40,
        2.14,
        6.21,
        2.92,
        crop_frac=None,
        fallback_text="Скриншот ведомости МРСфера (7/7)",
    )
    add_text(
        s,
        6.44,
        5.12,
        6.13,
        0.42,
        "1) Даты 02.12–03.12  ·  2) Строгий флаг «Проверить» на нечётких ФИО  ·  3) Красная подсветка пропусков",
        size=10.8,
        bold=True,
        color=C_BLUE_SOFT,
    )

    facts = [
        ("7 из 7", "строгий контроль ФИО"),
        ("0 ошибок", "14 ячеек, «н» и риск"),
        ("18 сек", "OCR GigaChat-2-Max"),
        ("Версии и KPI", "правка · откат · сводка"),
    ]
    for i, (big, sub) in enumerate(facts):
        x = 0.60 + i * 3.10
        add_card(s, x, 5.82, 2.84, 1.00, fill=C_CARD, radius=0.10)
        add_text(s, x + 0.20, 5.91, 2.44, 0.38, big, size=18, bold=True, color=C_BLUE)
        add_text(s, x + 0.20, 6.34, 2.44, 0.38, sub, size=12, color=C_MUTED)


def slide_12_kpi_roadmap_resources(prs: Presentation) -> None:
    """Слайд 12 — Шаг 6 (2/2): Дорожная карта, KPI и Ресурсы (цифры и таймлайн)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Дорожная карта развития, KPI и ресурсы MVP", 12, "Шаг 6 из 8 · KPI и дорожная карта")

    kpis = [
        ("≤ 2%", "ошибок на 10 листах"),
        ("≤ 2 мин", "вместо ~15 мин"),
        ("8 из 10", "без подсказок"),
        ("1 из 4", "путей переноса в вузе"),
    ]
    for i, (big, desc) in enumerate(kpis):
        x = 0.60 + i * 3.10
        add_card(s, x, 1.60, 2.84, 1.08, fill=C_CARD, radius=0.08)
        add_text(s, x + 0.22, 1.68, 2.40, 0.48, big, size=26, bold=True, color=C_BLUE)
        add_text(s, x + 0.22, 2.22, 2.40, 0.36, desc, size=11.8, color=C_MUTED)

    add_text(s, 0.60, 2.86, 5.00, 0.28, "ДОРОЖНАЯ КАРТА РАЗВИТИЯ", size=11, bold=True, color=C_BLUE)
    add_card(s, 0.90, 3.44, 11.50, 0.05, fill=C_LINE, radius=0.0)

    stages = [
        ("1", "Декабрь 2026", "1. MVP готов", "OCR · сверка · экспорт · ЭИОС", C_CARD, C_TEXT, C_MUTED, C_GREEN),
        ("2", "Q1 2027", "2. Пилот ИнгГУ", "Письмо вуза · замер «до/после» · кафедра", C_CARD, C_TEXT, C_MUTED, C_BLUE),
        ("3", "Q2–H2 2027", "3. API и масштаб", "Боевой API · on-premise OCR · новые вузы", C_DARK, C_WHITE, C_LIGHT_MUTED, C_BLUE),
    ]
    for i, (num, date_lbl, title, body, bg, tc, mc, dot_col) in enumerate(stages):
        x = 0.60 + i * 4.21
        w = 3.71
        add_circle_num(s, x + 0.22, 3.24, 0.44, num, fill=dot_col, font_size=15)
        add_text(s, x + 0.78, 3.28, w - 0.85, 0.34, date_lbl, size=12, bold=True, color=C_BLUE)

        add_card(s, x, 3.84, w, 1.82, fill=bg, radius=0.07)
        add_text(s, x + 0.26, 4.06, w - 0.52, 0.38, title, size=17, bold=True, color=tc)
        add_text(s, x + 0.26, 4.56, w - 0.52, 0.86, body, size=13.2, color=mc, line_spacing=1.24)
        if i < 2:
            add_arrow(s, x + w + 0.12, 4.62, 0.26, 0.24, C_BLUE, "right")

    add_dark_banner(
        s,
        0.60,
        5.94,
        12.13,
        0.84,
        "Ресурсы MVP:",
        "1 автор + ИИ-инструменты (3 нед.) · Open Source (Python/SQLite) · квота GigaChat (0 ₽) · 6 интервью.",
        size=13.5,
    )


def slide_13_risks(prs: Presentation) -> None:
    """Слайд 13 — Шаг 7: Риски и меры нейтрализации (3–6 слов в ячейке)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_chrome(s, "Риски и меры нейтрализации", 13, "Шаг 7 из 8 · Риски")

    risks = [
        ["Риск", "Уровень", "Мера нейтрализации"],
        ["Почерк и блики", "Высокий", "Порог OCR · закреплённые ФИО · правка и откат"],
        ["152-ФЗ в ИИ", "Высокий", "Без ФИО в Vision · токены · контур РФ → on-premise"],
        ["Нет API в вузе", "Средний", "XLSX / PDF / CSV сейчас · адаптер univ_api.py"],
        ["Разный порядок ФИО", "Средний", "Сверка 1-к-1 · строгий флаг «Проверить» при любом отличии"],
        ["Расход LLM", "Низкий", "Лимит 20/24ч · 0,18% квоты · демо-режим"],
    ]

    tbl_sh = s.shapes.add_table(len(risks), 3, Inches(0.60), Inches(1.78), Inches(12.13), Inches(4.90))
    tbl = tbl_sh.table
    for ci, cw in enumerate([3.30, 1.55, 7.28]):
        tbl.columns[ci].width = Inches(cw)

    for ri, row in enumerate(risks):
        for ci, val in enumerate(row):
            cell = tbl.cell(ri, ci)
            if ri == 0:
                bg = C_BLUE if ci == 2 else C_DARK
                style_cell(cell, val, size=13.5, bold=True, color=C_WHITE, fill=bg, align=PP_ALIGN.CENTER if ci == 1 else PP_ALIGN.LEFT)
            else:
                bg = C_WHITE if ri % 2 == 1 else C_CARD_ALT
                if ci == 1:
                    col = C_RED if val == "Высокий" else (C_AMBER if val == "Средний" else C_GREEN)
                    style_cell(cell, val, size=13, bold=True, color=col, fill=C_CARD, align=PP_ALIGN.CENTER)
                elif ci == 0:
                    style_cell(cell, val, size=13.5, bold=True, color=C_TEXT, fill=bg)
                else:
                    style_cell(cell, val, size=13.2, bold=False, color=C_MUTED, fill=bg)


def slide_14_closing_links(prs: Presentation) -> None:
    """Слайд 14 — Шаг 8: Итоги, контакты и кликабельные ссылки (минимум слов)."""
    s = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(s, C_DARK)

    add_logo(s, 0.65, 0.50, 0.70)
    add_text(s, 1.52, 0.52, 5.2, 0.66, "МРСфера", size=36, bold=True, color=C_WHITE)

    add_text(
        s,
        0.65,
        1.52,
        5.85,
        0.96,
        "Оценки с бумажного журнала\nв систему вуза за 1–2 минуты",
        size=22,
        bold=True,
        color=C_WHITE,
        line_spacing=1.22,
    )

    add_bullets(
        s,
        0.65,
        2.82,
        5.85,
        2.05,
        [
            "6 интервью в вузах · переговоры о пилоте в ИнгГУ",
            "Живой тест на тетради: 7 из 7 · 0 ошибок",
            "Экспорт сейчас · REST-API проверен в песочнице",
        ],
        size=13.5,
        color=C_LIGHT_MUTED,
        bullet_color=C_BLUE_SOFT,
        space_after=12,
    )

    add_text(
        s,
        0.65,
        5.16,
        5.85,
        1.05,
        f"{AUTHOR['name']} · соло-участник\n{AUTHOR['academy']}\nБизнес-акселератор Ингушетии — «Ваша точка роста»",
        size=12,
        color=C_LIGHT_MUTED,
        line_spacing=1.28,
    )
    add_text(
        s,
        0.65,
        6.44,
        5.85,
        0.40,
        f"{AUTHOR['phone']}  ·  tg: {AUTHOR['tg']}",
        size=15,
        bold=True,
        color=C_WHITE,
    )

    add_text(s, 6.85, 0.66, 5.85, 0.42, "Артефакты проекта", size=17, bold=True, color=C_BLUE_SOFT)

    for i, (title, desc, url) in enumerate(LINKS[:5]):
        y = 1.26 + i * 1.13
        add_card(s, 6.85, y, 5.85, 0.96, fill=C_CARD, radius=0.12)
        add_circle_num(s, 7.08, y + 0.24, 0.48, str(i + 1), fill=C_GREEN if i == 0 else C_BLUE, font_size=14)

        tb = s.shapes.add_textbox(Inches(7.72), Inches(y + 0.10), Inches(4.82), Inches(0.76))
        tf = tb.text_frame
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        r1 = p1.add_run()
        r1.text = f"{title}   "
        r1.font.name = FONT
        r1.font.size = Pt(14.5)
        r1.font.bold = True
        r1.font.color.rgb = C_TEXT

        rl = p1.add_run()
        rl.text = "Открыть ↗"
        rl.font.name = FONT
        rl.font.size = Pt(13.5)
        rl.font.bold = True
        rl.font.color.rgb = C_BLUE
        rl.hyperlink.address = url

        p2 = tf.add_paragraph()
        p2.space_before = Pt(3)
        r2 = p2.add_run()
        r2.text = desc
        r2.font.name = FONT
        r2.font.size = Pt(12)
        r2.font.color.rgb = C_MUTED


def main() -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_01_cover(prs)
    slide_02_team(prs)
    slide_03_problem(prs)
    slide_04_users(prs)
    slide_05_solution(prs)
    slide_06_comparison(prs)
    slide_07_architecture(prs)
    slide_08_dfd(prs)
    slide_09_llm_and_tech_kpis(prs)
    slide_10_eios_integration(prs)
    slide_11_mvp_demo(prs)
    slide_12_kpi_roadmap_resources(prs)
    slide_13_risks(prs)
    slide_14_closing_links(prs)

    prs.save(str(OUTPUT_FILE))
    print(f"Готово! Презентация сохранена: {OUTPUT_FILE.resolve()} (14 слайдов)")


if __name__ == "__main__":
    main()