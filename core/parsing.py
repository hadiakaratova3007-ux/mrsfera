"""Парсинг списка группы из XLSX, CSV, TXT, DOCX, PDF, PPTX.

На выходе всегда DataFrame со столбцами: «№», «ФИО», «Текущий балл».
Таблицы ищутся по заголовкам (ФИО / Студент / Фамилия), а если таблицы нет,
список извлекается построчно из текста ("1. Иванов Иван Иванович 12")."""
import io
import re

import pandas as pd

NAME_HEADERS = ("фио", "студент", "фамилия", "обучающийся", "ф.и.о")
SCORE_HEADERS = ("текущий", "балл", "рейтинг", "итого")
NUM_HEADERS = ("№", "n", "no", "номер", "п/п")

LINE_RE = re.compile(
    r"^\s*(?P<num>\d{1,3})[\.\)\s]+\s*"
    r"(?P<name>[А-ЯЁA-Z][а-яёa-z\-]+(?:\s+[А-ЯЁA-Z][а-яёa-z\-\.]*){0,3})"
    r"(?:[\s;,\t|]+(?P<score>\d{1,3}(?:[.,]\d+)?))?\s*$"
)


class ParseError(Exception):
    pass


def _norm(s) -> str:
    return str(s).strip().lower().replace("ё", "е")


def _from_table(df: pd.DataFrame) -> pd.DataFrame | None:
    """Находит в таблице столбцы ФИО / балл / №. Строка заголовка может быть не первой."""
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if df.empty:
        return None
    # ищем строку заголовка среди первых 10 строк (включая текущие названия столбцов)
    candidates = [list(df.columns)] + [list(df.iloc[i]) for i in range(min(10, len(df)))]
    for hdr_idx, header in enumerate(candidates):
        hn = [_norm(h) for h in header]
        name_col = next((i for i, h in enumerate(hn) if any(k in h for k in NAME_HEADERS)), None)
        if name_col is None:
            continue
        score_col = next((i for i, h in enumerate(hn) if i != name_col and any(k in h for k in SCORE_HEADERS)), None)
        num_col = next((i for i, h in enumerate(hn) if i not in (name_col, score_col)
                        and (h in NUM_HEADERS or h.startswith("№"))), None)
        # hdr_idx == 0: заголовок — это df.columns; иначе заголовок — строка df.iloc[hdr_idx-1]
        body = df.iloc[hdr_idx:]
        out = pd.DataFrame({
            "ФИО": body.iloc[:, name_col].astype(str).str.strip(),
            "Текущий балл": pd.to_numeric(
                body.iloc[:, score_col].astype(str).str.replace(",", "."), errors="coerce"
            ) if score_col is not None else 0.0,
        })
        out = out[out["ФИО"].str.len() > 2]
        out = out[~out["ФИО"].str.lower().isin(["nan", "none"])]
        if out.empty:
            continue
        out.insert(0, "№", range(1, len(out) + 1))
        out["Текущий балл"] = out["Текущий балл"].fillna(0.0)
        return out.reset_index(drop=True)
    return None


def _from_text(text: str) -> pd.DataFrame | None:
    rows = []
    for line in text.splitlines():
        m = LINE_RE.match(line.replace("\u00a0", " "))
        if m and len(m.group("name").split()) >= 2:
            score = m.group("score")
            rows.append({"ФИО": m.group("name").strip(),
                         "Текущий балл": float(score.replace(",", ".")) if score else 0.0})
    if not rows:
        return None
    df = pd.DataFrame(rows)
    df.insert(0, "№", range(1, len(df) + 1))
    return df


def _read_csv(data: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ParseError("Не удалось определить кодировку CSV")
    return pd.read_csv(io.StringIO(text), sep=None, engine="python", dtype=str)


def parse_group_list(filename: str, data: bytes) -> tuple[pd.DataFrame, str]:
    """Возвращает (список группы, описание способа разбора)."""
    ext = filename.lower().rsplit(".", 1)[-1]
    if ext in ("xlsx", "xls"):
        for sheet, df in pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=str).items():
            res = _from_table(df)
            if res is not None:
                return res, f"XLSX, лист «{sheet}»"
        raise ParseError("В Excel не найден столбец «ФИО»")
    if ext == "csv":
        res = _from_table(_read_csv(data))
        if res is not None:
            return res, "CSV"
        raise ParseError("В CSV не найден столбец «ФИО»")
    if ext == "txt":
        text = data.decode("utf-8-sig", errors="ignore")
        res = _from_text(text)
        if res is None:
            raise ParseError("В TXT не найдены строки вида «1. Иванов Иван Иванович 12»")
        return res, "TXT, построчный разбор"
    if ext == "docx":
        import docx
        d = docx.Document(io.BytesIO(data))
        for t in d.tables:
            rows = [[c.text for c in r.cells] for r in t.rows]
            if len(rows) > 1:
                res = _from_table(pd.DataFrame(rows[1:], columns=rows[0]))
                if res is not None:
                    return res, "DOCX, таблица"
        res = _from_text("\n".join(p.text for p in d.paragraphs))
        if res is not None:
            return res, "DOCX, текст"
        raise ParseError("В DOCX не найдена таблица со столбцом «ФИО»")
    if ext == "pdf":
        import pdfplumber
        text_parts = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                for t in page.extract_tables():
                    if len(t) > 1:
                        res = _from_table(pd.DataFrame(t[1:], columns=t[0]))
                        if res is not None:
                            return res, "PDF, таблица"
                text_parts.append(page.extract_text() or "")
        res = _from_text("\n".join(text_parts))
        if res is not None:
            return res, "PDF, текст"
        raise ParseError("В PDF нет текстового слоя со списком (для сканов загрузите фото как журнал)")
    if ext == "pptx":
        from pptx import Presentation
        prs = Presentation(io.BytesIO(data))
        texts = []
        for slide in prs.slides:
            for sh in slide.shapes:
                if sh.has_table:
                    rows = [[c.text for c in r.cells] for r in sh.table.rows]
                    res = _from_table(pd.DataFrame(rows[1:], columns=rows[0]))
                    if res is not None:
                        return res, "PPTX, таблица"
                if sh.has_text_frame:
                    texts.append(sh.text_frame.text)
        res = _from_text("\n".join(texts))
        if res is not None:
            return res, "PPTX, текст"
        raise ParseError("В PPTX не найден список группы")
    raise ParseError(f"Формат .{ext} не поддерживается")
