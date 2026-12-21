"""Экспорт ведомости в XLSX (с формулами деканата) и PDF (оформленный протокол с ИИ-сводкой)."""
from __future__ import annotations

import io
import re
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _find_cyrillic_fonts() -> tuple[str, str]:
    """Ищет кириллические шрифты Windows/Linux для ReportLab."""
    candidates = [
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("C:/Windows/Fonts/DejaVuSans.ttf", "C:/Windows/Fonts/DejaVuSans-Bold.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for reg, bold in candidates:
        if Path(reg).exists():
            pdfmetrics.registerFont(TTFont("CyrRegular", reg))
            if Path(bold).exists():
                pdfmetrics.registerFont(TTFont("CyrBold", bold))
                return "CyrRegular", "CyrBold"
            return "CyrRegular", "CyrRegular"
    return "Helvetica", "Helvetica-Bold"


def export_xlsx(
    df: pd.DataFrame,
    meta: dict,
    stats: dict,
) -> bytes:
    """Генерирует ведомость деканата в формате XLSX с формулами Excel."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Ведомость МРС"

    header_fill = PatternFill("solid", fgColor="1E3A8A")
    sub_fill = PatternFill("solid", fgColor="EFF6FF")
    ok_fill = PatternFill("solid", fgColor="ECFDF5")
    warn_fill = PatternFill("solid", fgColor="FEF9C3")
    err_fill = PatternFill("solid", fgColor="FEE2E2")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Шапка документа
    ws["A1"] = "ЭЛЕКТРОННАЯ ВЕДОМОСТЬ МОДУЛЬНО-РЕЙТИНГОВОЙ СИСТЕМЫ (МРСфера)"
    ws["A1"].font = Font(name="Arial", size=13, bold=True, color="1E3A8A")
    ws.merge_cells("A1:H1")

    ws["A2"] = f"Дисциплина: {meta.get('discipline', '—')}   |   Группа: {meta.get('group', '—')}   |   Модуль: {meta.get('module', '—')}"
    ws["A2"].font = Font(name="Arial", size=10, bold=True)
    ws.merge_cells("A2:H2")

    ws["A3"] = (
        f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}   |   "
        f"Макс. балл: {meta.get('max_score', 50)}   |   Порог зачёта: {meta.get('pass_threshold', 30)}   |   "
        f"Округление: {meta.get('rounding', 'Математическое')}"
    )
    ws["A3"].font = Font(name="Arial", size=9, color="475569")
    ws.merge_cells("A3:H3")

    cols = ["№", "ФИО студента", "Текущий балл", "Балл с фото", "Итоговый балл", "Пропуски", "Ориентир по порогу", "Статус проверки"]
    start_row = 5
    for c_idx, title in enumerate(cols, start=1):
        cell = ws.cell(row=start_row, column=c_idx, value=title)
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
    ws.row_dimensions[start_row].height = 24

    active_df = df[df["В списке вуза"] == True].reset_index(drop=True)  # noqa: E712
    pass_thr = meta.get("pass_threshold", 30)
    rounding = meta.get("rounding", "Математическое")

    for i, r in active_df.iterrows():
        row_num = start_row + 1 + i
        base = 0.0 if pd.isna(r["Текущий балл"]) else float(r["Текущий балл"])
        photo = None if pd.isna(r["Балл с фото"]) else float(r["Балл с фото"])
        absences = 0 if pd.isna(r["Пропуски"]) else int(r["Пропуски"])

        # Формула Excel для итогового балла
        if rounding == "В пользу студента":
            total_formula = f"=ROUNDUP(C{row_num}+D{row_num},0)"
        else:
            total_formula = f"=ROUND(C{row_num}+D{row_num},0)"
        status_formula = f'=IF(E{row_num}>={pass_thr},"Выше порога",IF(E{row_num}>={max(0, pass_thr - 6)},"Зона риска","Ниже порога"))'

        vals = [
            i + 1,
            r["ФИО"],
            base,
            photo if photo is not None else 0,
            total_formula,
            absences,
            status_formula,
            r["Статус проверки"],
        ]
        fill = ok_fill
        if r["Статус проверки"] == "Проверить":
            fill = warn_fill
        elif r["Статус проверки"] == "Расхождение":
            fill = err_fill

        for c_idx, val in enumerate(vals, start=1):
            cell = ws.cell(row=row_num, column=c_idx, value=val)
            cell.font = Font(name="Arial", size=10)
            cell.border = border
            cell.fill = fill
            cell.alignment = Alignment(horizontal="left" if c_idx == 2 else "center", vertical="center")

    last_data_row = start_row + len(active_df)
    summary_row = last_data_row + 2
    ws.cell(row=summary_row, column=2, value="Средний балл по группе:").font = Font(name="Arial", size=10, bold=True)
    c_avg = ws.cell(row=summary_row, column=5, value=f"=AVERAGE(E{start_row + 1}:E{last_data_row})")
    c_avg.font = Font(name="Arial", size=10, bold=True)
    c_avg.number_format = "0.0"
    c_avg.fill = sub_fill

    ws.cell(row=summary_row + 1, column=2, value="Выше порога модуля:").font = Font(name="Arial", size=10, bold=True)
    c_cnt = ws.cell(row=summary_row + 1, column=5, value=f'=COUNTIF(G{start_row + 1}:G{last_data_row},"Выше порога")')
    c_cnt.font = Font(name="Arial", size=10, bold=True)
    c_cnt.fill = sub_fill

    widths = [5, 34, 14, 14, 15, 11, 15, 16]
    for idx, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = w

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_csv(df: pd.DataFrame) -> bytes:
    cols = ["№", "ФИО", "Текущий балл", "Балл с фото", "Итоговый балл", "Пропуски", "Статус зачёта", "Статус проверки"]
    avail = [c for c in cols if c in df.columns]
    active = df[df["В списке вуза"] == True][avail].rename(columns={"Статус зачёта": "Ориентир по порогу"})  # noqa: E712
    return active.to_csv(index=False, sep=";").encode("utf-8-sig")


def _md_to_rl_html(text: str) -> str:
    """Минимальное преобразование markdown (**жирный**, *курсив*) в теги ReportLab."""
    s = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\*(.+?)\*", r"<i>\1</i>", s)
    return s


def export_pdf(
    df: pd.DataFrame,
    meta: dict,
    stats: dict,
    ai_summary: str,
) -> bytes:
    """Генерирует оформленный PDF-протокол с таблицей баллов и ИИ-сводкой."""
    reg_font, bold_font = _find_cyrillic_fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("T", parent=styles["Normal"], fontName=bold_font, fontSize=14, leading=18, textColor=colors.HexColor("#1E3A8A"))
    sub_style = ParagraphStyle("S", parent=styles["Normal"], fontName=reg_font, fontSize=9.5, leading=13, textColor=colors.HexColor("#334155"))
    h2_style = ParagraphStyle("H2", parent=styles["Normal"], fontName=bold_font, fontSize=11, leading=15, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor("#0F172A"))
    body_style = ParagraphStyle("B", parent=styles["Normal"], fontName=reg_font, fontSize=9, leading=13)
    cell_style = ParagraphStyle("C", parent=styles["Normal"], fontName=reg_font, fontSize=8.5, leading=11)

    story = [
        Paragraph("ПРОТОКОЛ ОЦИФРОВКИ ВЕДОМОСТИ (МРСфера)", title_style),
        Spacer(1, 3 * mm),
        Paragraph(
            f"<b>Дисциплина:</b> {meta.get('discipline', '—')} &nbsp;|&nbsp; "
            f"<b>Группа:</b> {meta.get('group', '—')} &nbsp;|&nbsp; "
            f"<b>Модуль:</b> {meta.get('module', '—')}",
            sub_style,
        ),
        Paragraph(
            f"<b>Дата:</b> {datetime.now().strftime('%d.%m.%Y %H:%M')} &nbsp;|&nbsp; "
            f"<b>Макс. балл:</b> {meta.get('max_score', 50)} &nbsp;|&nbsp; "
            f"<b>Порог зачёта:</b> {meta.get('pass_threshold', 30)} &nbsp;|&nbsp; "
            f"<b>Средний балл:</b> {stats.get('avg_score', 0)} &nbsp;|&nbsp; "
            f"<b>Успеваемость:</b> {stats.get('pass_rate', 0)}%",
            sub_style,
        ),
        Spacer(1, 5 * mm),
    ]

    data = [["№", "ФИО студента", "Тек.", "Фото", "Итог", "Проп.", "Статус", "Проверка"]]
    active_df = df[df["В списке вуза"] == True].reset_index(drop=True)  # noqa: E712
    for i, r in active_df.iterrows():
        data.append([
            str(i + 1),
            Paragraph(str(r["ФИО"]), cell_style),
            f"{float(r['Текущий балл']):g}" if not pd.isna(r["Текущий балл"]) else "0",
            f"{float(r['Балл с фото']):g}" if not pd.isna(r["Балл с фото"]) else "—",
            f"{float(r['Итоговый балл']):g}" if not pd.isna(r["Итоговый балл"]) else "—",
            str(int(r["Пропуски"])) if not pd.isna(r["Пропуски"]) else "0",
            str(r["Статус зачёта"]),
            str(r["Статус проверки"]),
        ])

    tbl = Table(data, colWidths=[9 * mm, 63 * mm, 13 * mm, 14 * mm, 14 * mm, 13 * mm, 26 * mm, 26 * mm], repeatRows=1)
    tbl_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), bold_font),
        ("FONTNAME", (0, 1), (-1, -1), reg_font),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ALIGN", (1, 1), (1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for idx, r in active_df.iterrows():
        row_i = idx + 1
        if r["Статус проверки"] == "Проверить":
            tbl_style.append(("BACKGROUND", (0, row_i), (-1, row_i), colors.HexColor("#FEF9C3")))
        elif r["Статус проверки"] == "Расхождение":
            tbl_style.append(("BACKGROUND", (0, row_i), (-1, row_i), colors.HexColor("#FEE2E2")))
        elif r["Статус зачёта"] == "Зона риска":
            tbl_style.append(("BACKGROUND", (6, row_i), (6, row_i), colors.HexColor("#FFEDD5")))
    tbl.setStyle(TableStyle(tbl_style))
    story.append(tbl)

    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Аналитическая сводка и рекомендации ИИ (GigaChat)", h2_style))
    for line in (ai_summary or "Сводка не сформирована.").splitlines():
        if line.strip():
            story.append(Paragraph(_md_to_rl_html(line.strip()), body_style))
            story.append(Spacer(1, 1.5 * mm))

    story.append(Spacer(1, 8 * mm))
    story.append(Paragraph("Преподаватель: _______________________   Подпись: ___________________", sub_style))

    doc.build(story)
    return buf.getvalue()
