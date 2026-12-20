"""Сверка распознанных строк журнала (в т.ч. многоколоночных по датам) со списком группы,
проверка аномалий, расчёт среднего/суммы, поурочный контроль порога и статистика по группе."""
from __future__ import annotations

import datetime
import math
import re
from difflib import SequenceMatcher

import pandas as pd

SYSTEM_COLUMNS = {
    "№",
    "ФИО",
    "Текущий балл",
    "Балл с фото",
    "Пропуски",
    "Уверенность OCR",
    "В списке вуза",
    "На фото",
    "Итоговый балл",
    "Статус проверки",
    "Статус зачёта",
    "Комментарий ИИ",
}

MULTI_COL_MODES = [
    "Среднее по занятиям (н = 0)",
    "Среднее по оценкам (без н)",
    "Сумма баллов",
]

RISK_MODES = [
    "По каждому занятию (ниже порога по всем датам)",
    "По итоговому баллу",
]

_LATIN_TO_CYR = str.maketrans({
    "a": "а", "b": "в", "c": "с", "e": "е", "h": "н", "k": "к",
    "m": "м", "o": "о", "p": "р", "t": "т", "x": "х", "y": "у",
})

_INIT_OCR_FIX = str.maketrans({
    "3": "з", "0": "о", "6": "б", "й": "и",
})

_HANDWRITING_SKELETON = str.maketrans({
    "а": "о",
    "я": "о",
    "е": "и",
    "ё": "и",
    "й": "и",
    "ы": "и",
    "г": "к",
    "д": "т",
    "б": "в",
    "з": "с",
})


def _norm_name(name: str) -> str:
    raw = str(name or "").strip()
    raw = re.sub(r"([а-яё])([А-ЯЁ]\.)", r"\1 \2", raw)
    s = raw.lower().replace("ё", "е").translate(_LATIN_TO_CYR)
    s = re.sub(r"^[\d№#)\.\-\s]+", "", s)
    s = re.sub(r"[^\w\s]", " ", s)
    return " ".join(s.split())


def _clean_initial(ch: str) -> str:
    return ch.lower().replace("ё", "е").translate(_LATIN_TO_CYR).translate(_INIT_OCR_FIX)


def _parse_fio(name: str) -> tuple[str, str, str]:
    """Извлекает (фамилия, инициал_имени, инициал_отчества)."""
    tokens = _norm_name(name).split()
    if not tokens:
        return "", "", ""

    if len(tokens) >= 2 and len(tokens[0]) <= 2 and len(tokens[-1]) >= 3:
        surname = tokens[-1]
        rest = tokens[:-1]
    else:
        surname = tokens[0]
        rest = tokens[1:]

    first_init = ""
    mid_init = ""
    if len(rest) == 1:
        tok = rest[0]
        if len(tok) == 2:
            first_init = _clean_initial(tok[0])
            mid_init = _clean_initial(tok[1])
        elif tok:
            first_init = _clean_initial(tok[0])
    elif len(rest) >= 2:
        if rest[0]:
            first_init = _clean_initial(rest[0][0])
        if rest[1]:
            mid_init = _clean_initial(rest[1][0])

    return surname, first_init, mid_init


def _surname_similarity(sa: str, sb: str) -> float:
    if sa == sb:
        return 1.0
    raw_sim = SequenceMatcher(None, sa, sb).ratio()
    sk_a = sa.translate(_HANDWRITING_SKELETON)
    sk_b = sb.translate(_HANDWRITING_SKELETON)
    skel_sim = SequenceMatcher(None, sk_a, sk_b).ratio() * 0.96
    return max(raw_sim, skel_sim)


def _initials_similarity(fa: str, ma: str, fb: str, mb: str) -> float | None:
    if not fa or not fb:
        return None
    if ma and mb:
        if fa == fb and ma == mb:
            return 1.0
        if fa == mb and ma == fb:
            return 0.70
        if fa == fb:
            return 0.55
        if ma == mb:
            return 0.45
        return 0.0
    if fa == fb:
        return 1.0
    if (ma and fb == ma) or (mb and fa == mb):
        return 0.50
    return 0.0


def _parse_row_no(val: object) -> int | None:
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return None
    m = re.search(r"\d+", str(val))
    return int(m.group(0)) if m else None


def _similarity(a: str, b: str, *, same_row: bool = False) -> float:
    na, nb = _norm_name(a), _norm_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0

    sa, fa, ma = _parse_fio(a)
    sb, fb, mb = _parse_fio(b)
    if not sa or not sb:
        return 0.0

    surname_sim = _surname_similarity(sa, sb)
    if surname_sim < 0.55:
        return surname_sim * 0.5

    init_sim = _initials_similarity(fa, ma, fb, mb)
    if init_sim is None:
        base = surname_sim
    else:
        base = 0.68 * surname_sim + 0.32 * init_sim

    # Мягкая подсказка по номеру строки №: помогает вытянуть пограничное искажение букв
    # на той же позиции, но никогда не склеивает разные фамилии (порог surname_sim >= 0.62).
    if same_row and surname_sim >= 0.62 and (not fa or not fb or fa[0] == fb[0] or surname_sim >= 0.72):
        base = min(0.95, base + 0.08)

    return round(base, 4)


def normalize_date_label(label: str, default_year: int | None = None) -> str:
    """Приводит заголовок столбца с датой ('02.12', '02.12.26', '2026-12-02') к полному виду ДД.ММ.ГГГГ."""
    s = str(label or "").strip()
    if not s:
        return s
    m = re.match(r"^(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?$", s)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        yr_raw = m.group(3)
        year = (default_year or datetime.date.today().year) if not yr_raw else (2000 + int(yr_raw) if len(yr_raw) == 2 else int(yr_raw))
        try:
            return datetime.date(year, month, day).strftime("%d.%m.%Y")
        except ValueError:
            return s
    m_iso = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m_iso:
        try:
            return datetime.date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))).strftime("%d.%m.%Y")
        except ValueError:
            return s
    return s


def _norm_confidence(val: object) -> float:
    try:
        conf = float(val) if val is not None else 0.0
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(conf):
        return 0.0
    if conf > 1.0:
        conf = conf / 100.0
    return round(max(0.0, min(1.0, conf)), 2)


def _format_cell(val: object) -> str:
    """Форматирует ячейку столбца даты в аккуратную строку для таблицы и редактора."""
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return ""
    if isinstance(val, (int, float)):
        return str(int(val)) if float(val).is_integer() else f"{float(val):.1f}"
    s = str(val).strip()
    return "" if s in {"-", "—", "–", "None", "null"} else s


def _parse_date_map(date_map: dict[str, object]) -> tuple[list[tuple[str, float]], list[str], list[str]]:
    """Разбирает словарь {дата: значение} на (оценки, пропуски_даты, пустые_даты)."""
    scored: list[tuple[str, float]] = []
    absent_dates: list[str] = []
    empty_dates: list[str] = []

    for col_name, val in date_map.items():
        if val is None or (isinstance(val, float) and math.isnan(val)):
            empty_dates.append(col_name)
            continue
        if isinstance(val, (int, float)):
            scored.append((col_name, float(val)))
            continue
        s = str(val).strip().replace(",", ".")
        if not s or s in {"-", "—", "–"}:
            empty_dates.append(col_name)
            continue
        low = s.lower()
        if low in {"н", "нб", "о", "н.", "н/б"}:
            absent_dates.append(col_name)
            continue
        m = re.search(r"-?\d+(?:\.\d+)?", s)
        if m:
            scored.append((col_name, float(m.group(0))))
        elif re.search(r"нб|н|о", low):
            absent_dates.append(col_name)
        else:
            empty_dates.append(col_name)

    return scored, absent_dates, empty_dates


def _aggregate_date_cells(
    date_map: dict[str, object],
    multi_col_rule: str = "Среднее по занятиям (н = 0)",
) -> tuple[float | None, int]:
    """Считает сводный балл по нескольким столбцам дат и число пропусков 'н'.

    Режимы:
      - 'Среднее по занятиям (н = 0)': сумма / общее число занятий (столбцов)
      - 'Среднее по оценкам (без н)' / 'Среднее': сумма / число выставленных оценок
      - 'Сумма баллов' / 'Сумма': сумма всех оценок
    """
    scored, absent_dates, _empty_dates = _parse_date_map(date_map)
    nums = [v for _, v in scored]
    absences = len(absent_dates)
    total_lessons = len(date_map)

    if not nums:
        if multi_col_rule == "Среднее по занятиям (н = 0)" and absences > 0:
            return 0.0, absences
        return None, absences

    if multi_col_rule == "Среднее по занятиям (н = 0)":
        return round(sum(nums) / max(1, total_lessons), 1), absences
    if multi_col_rule in {"Среднее по оценкам (без н)", "Среднее"}:
        return round(sum(nums) / len(nums), 1), absences
    return round(sum(nums), 1), absences


def get_dynamic_columns(df: pd.DataFrame) -> list[str]:
    """Возвращает список распознанных столбцов дат/занятий (например ['02.12', '03.12'])."""
    return [c for c in df.columns if c not in SYSTEM_COLUMNS]


def apply_rounding(value: float | None, rule: str) -> float | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if rule == "В пользу студента":
        return float(math.ceil(value))
    return float(math.floor(value + 0.5))


def evaluate_row(
    rec_score: float | None,
    base_score: float,
    absences: int,
    confidence: float,
    in_reference: bool,
    in_journal: bool,
    max_score: float,
    pass_threshold: float,
    conf_threshold: float,
    rounding_rule: str,
    note: str = "",
    date_map: dict[str, object] | None = None,
    multi_col_rule: str = "Среднее по занятиям (н = 0)",
    risk_rule: str = "По каждому занятию (ниже порога по всем датам)",
) -> dict:
    """Определяет статус проверки (Норма / Проверить / Расхождение), итоговый балл и статус зачёта."""
    reasons = [note] if note else []
    check_status = "Норма"

    scored: list[tuple[str, float]] = []
    absent_dates: list[str] = []
    if date_map:
        scored, absent_dates, _ = _parse_date_map(date_map)

    if not in_reference:
        check_status = "Расхождение"
        reasons.append("Есть в бумажном журнале, но отсутствует в списке деканата (выбыл/перевёлся)")
    elif not in_journal:
        check_status = "Расхождение"
        reasons.append("Есть в списке деканата, но отсутствует на фото журнала")
    else:
        if rec_score is None and absences == 0:
            check_status = "Проверить"
            reasons.append("Пустая ячейка без отметки пропуска «н»")

        # Валидация границ шкалы: в режиме среднего проверяем и каждое занятие отдельно
        if date_map and multi_col_rule not in {"Сумма баллов", "Сумма"}:
            bad_cells = [f"{col} ({v:g})" for col, v in scored if v < 0 or v > max_score]
            if bad_cells:
                check_status = "Проверить"
                reasons.append(f"Балл вне шкалы 0–{int(max_score)}: {', '.join(bad_cells)}")
        elif rec_score is not None and (rec_score < 0 or rec_score > max_score):
            check_status = "Проверить"
            reasons.append(f"Балл {rec_score} выходит за пределы шкалы 0–{int(max_score)}")

        if confidence < conf_threshold:
            check_status = "Проверить"
            reasons.append(f"Низкая уверенность OCR ({int(confidence * 100)}%)")

    raw_total = (rec_score if rec_score is not None else 0.0) + (base_score or 0.0)
    final_score = (
        apply_rounding(raw_total, rounding_rule)
        if rec_score is not None
        else apply_rounding(base_score, rounding_rule)
    )

    if not in_reference:
        pass_status = "Исключён из ведомости"
    elif not in_journal:
        pass_status = "Нет данных" if base_score == 0 else (
            "Выше порога" if (final_score or 0) >= pass_threshold else "Ниже порога"
        )
    elif date_map and risk_rule == "По каждому занятию (ниже порога по всем датам)":
        # Поурочная проверка: высвечиваем студента, если он ниже порога ПО ВСЕМ датам или пропустил все занятия
        if not scored and absent_dates:
            pass_status = "Ниже порога"
            reasons.append(f"Пропущены все занятия ({len(absent_dates)} из {len(date_map)})")
        elif not scored:
            pass_status = "Нет данных"
        elif all(v < pass_threshold for _, v in scored):
            pass_status = "Зона риска"
            details = ", ".join(f"{col} ({v:g})" for col, v in scored)
            reasons.append(f"Ниже порога ({int(pass_threshold)} б.) по всем датам: {details}")
        else:
            pass_status = "Выше порога"
    else:
        if final_score is None:
            pass_status = "Нет данных"
        elif final_score >= pass_threshold:
            pass_status = "Выше порога"
        elif final_score >= max(0.0, pass_threshold - 6):
            pass_status = "Зона риска"
        else:
            pass_status = "Ниже порога"

    return {
        "Итоговый балл": final_score,
        "Статус проверки": check_status,
        "Статус зачёта": pass_status,
        "Комментарий ИИ": "; ".join(dict.fromkeys(r for r in reasons if r)),
    }


def _collect_date_columns(recognized_rows: list[dict], default_year: int | None = None) -> list[str]:
    """Собирает уникальные столбцы дат/занятий в порядке их появления (если их >= 2)."""
    seen: list[str] = []
    for rec in recognized_rows:
        cols = rec.get("columns")
        if isinstance(cols, dict):
            for col_name in cols.keys():
                c = normalize_date_label(str(col_name).strip(), default_year=default_year)
                if c and c not in SYSTEM_COLUMNS and c not in seen:
                    seen.append(c)
    return seen if len(seen) >= 2 else []


def reconcile(
    group_df: pd.DataFrame,
    recognized_rows: list[dict],
    max_score: float,
    pass_threshold: float,
    conf_threshold: float,
    rounding_rule: str,
    multi_col_rule: str = "Среднее по занятиям (н = 0)",
    risk_rule: str = "По каждому занятию (ниже порога по всем датам)",
    default_year: int | None = None,
) -> pd.DataFrame:
    """Сопоставляет распознанные строки журнала (включая многоколоночные по датам)
    с эталонным списком группы независимо от порядка строк."""
    ref_list = group_df.to_dict("records")
    date_cols = _collect_date_columns(recognized_rows, default_year=default_year)

    candidates: list[tuple[float, int, int]] = []
    for i, ref in enumerate(ref_list):
        ref_name = str(ref["ФИО"]).strip()
        ref_no = _parse_row_no(ref.get("№")) or (i + 1)
        for j, rec in enumerate(recognized_rows):
            rec_no = _parse_row_no(rec.get("row_no"))
            same_row = rec_no is not None and rec_no == ref_no
            sim = _similarity(ref_name, rec.get("fio", ""), same_row=same_row)
            if sim >= 0.72:
                candidates.append((sim, i, j))
    candidates.sort(key=lambda item: item[0], reverse=True)

    ref_to_rec: dict[int, int] = {}
    matched_rec_indices: set[int] = set()
    for _sim, i, j in candidates:
        if i in ref_to_rec or j in matched_rec_indices:
            continue
        ref_to_rec[i] = j
        matched_rec_indices.add(j)

    def _extract_scores(rec: dict) -> tuple[dict[str, str], dict[str, object] | None, float | None, int]:
        raw_map = rec.get("columns") if isinstance(rec.get("columns"), dict) else {}
        norm_col_map = {
            normalize_date_label(str(k).strip(), default_year=default_year): v
            for k, v in raw_map.items()
        }
        if date_cols:
            date_map = {c: norm_col_map.get(c) for c in date_cols}
            dyn_cells = {c: _format_cell(date_map[c]) for c in date_cols}
            agg_score, counted_abs = _aggregate_date_cells(date_map, multi_col_rule)
            absences = max(int(rec.get("absences") or 0), counted_abs)
            return dyn_cells, date_map, agg_score, absences
        rec_score = rec.get("score")
        rec_score = float(rec_score) if rec_score is not None else None
        return {}, None, rec_score, int(rec.get("absences") or 0)

    rows: list[dict] = []
    for idx, ref in enumerate(ref_list, start=1):
        ref_name = str(ref["ФИО"]).strip()
        base_score = float(ref.get("Текущий балл") or 0.0)
        rec_idx = ref_to_rec.get(idx - 1)

        if rec_idx is not None:
            rec = recognized_rows[rec_idx]
            dyn_cells, date_map, rec_score, absences = _extract_scores(rec)
            conf = _norm_confidence(rec.get("confidence"))
            rec_fio = str(rec.get("fio") or "").strip()
            ref_sur, _, _ = _parse_fio(ref_name)
            rec_sur, _, _ = _parse_fio(rec_fio)
            fuzzy_warn = (
                f"Нечёткая фамилия на фото: «{rec_fio}» — проверьте, опечатка это или другой студент"
                if (ref_sur and rec_sur and ref_sur != rec_sur)
                else ""
            )
            note_parts = [str(rec.get("note") or "").strip(), fuzzy_warn]
            ev = evaluate_row(
                rec_score, base_score, absences, conf,
                in_reference=True, in_journal=True,
                max_score=max_score, pass_threshold=pass_threshold,
                conf_threshold=conf_threshold, rounding_rule=rounding_rule,
                note="; ".join(p for p in note_parts if p),
                date_map=date_map,
                multi_col_rule=multi_col_rule,
                risk_rule=risk_rule,
            )
            if fuzzy_warn and ev["Статус проверки"] == "Норма":
                ev["Статус проверки"] = "Проверить"
            rows.append({
                "№": idx,
                "ФИО": ref_name,
                "Текущий балл": base_score,
                **dyn_cells,
                "Балл с фото": rec_score,
                "Пропуски": absences,
                "Уверенность OCR": conf,
                "В списке вуза": True,
                "На фото": True,
                **ev,
            })
        else:
            ev = evaluate_row(
                None, base_score, 0, 0.0,
                in_reference=True, in_journal=False,
                max_score=max_score, pass_threshold=pass_threshold,
                conf_threshold=conf_threshold, rounding_rule=rounding_rule,
                multi_col_rule=multi_col_rule,
                risk_rule=risk_rule,
            )
            rows.append({
                "№": idx,
                "ФИО": ref_name,
                "Текущий балл": base_score,
                **{c: "" for c in date_cols},
                "Балл с фото": None,
                "Пропуски": 0,
                "Уверенность OCR": 0.0,
                "В списке вуза": True,
                "На фото": False,
                **ev,
            })

    extra_no = len(rows) + 1
    for j, rec in enumerate(recognized_rows):
        if j in matched_rec_indices:
            continue
        dyn_cells, date_map, rec_score, absences = _extract_scores(rec)
        conf = _norm_confidence(rec.get("confidence"))
        ev = evaluate_row(
            rec_score, 0.0, absences, conf,
            in_reference=False, in_journal=True,
            max_score=max_score, pass_threshold=pass_threshold,
            conf_threshold=conf_threshold, rounding_rule=rounding_rule,
            note=str(rec.get("note") or ""),
            date_map=date_map,
            multi_col_rule=multi_col_rule,
            risk_rule=risk_rule,
        )
        rows.append({
            "№": extra_no,
            "ФИО": str(rec.get("fio", "Неизвестный студент")).strip(),
            "Текущий балл": 0.0,
            **dyn_cells,
            "Балл с фото": rec_score,
            "Пропуски": absences,
            "Уверенность OCR": conf,
            "В списке вуза": False,
            "На фото": True,
            **ev,
        })
        extra_no += 1

    return pd.DataFrame(rows)


def recalculate_table(
    df: pd.DataFrame,
    max_score: float,
    pass_threshold: float,
    conf_threshold: float,
    rounding_rule: str,
    multi_col_rule: str = "Среднее по занятиям (н = 0)",
    risk_rule: str = "По каждому занятию (ниже порога по всем датам)",
    active_date_cols: list[str] | None = None,
) -> pd.DataFrame:
    """Пересчитывает итоги, пропуски и флаги после ручного редактирования
    или смены правила расчёта / выбранных дат."""
    out = df.copy()
    all_date_cols = get_dynamic_columns(out)
    date_cols = [c for c in active_date_cols if c in all_date_cols] if active_date_cols else all_date_cols

    for i, r in out.iterrows():
        base_score = 0.0 if pd.isna(r["Текущий балл"]) else float(r["Текущий балл"])
        conf = 1.0 if pd.isna(r["Уверенность OCR"]) else _norm_confidence(r["Уверенность OCR"])
        in_ref = bool(r.get("В списке вуза", True))
        in_jr = bool(r.get("На фото", True))

        date_map: dict[str, object] | None = None
        if date_cols and in_jr:
            date_map = {c: r[c] for c in date_cols}
            rec_score, absences = _aggregate_date_cells(date_map, multi_col_rule)
            out.at[i, "Балл с фото"] = rec_score
            out.at[i, "Пропуски"] = absences
        else:
            rec_score = None if pd.isna(r["Балл с фото"]) else float(r["Балл с фото"])
            absences = 0 if pd.isna(r["Пропуски"]) else int(r["Пропуски"])

        ev = evaluate_row(
            rec_score, base_score, absences, conf,
            in_reference=in_ref, in_journal=in_jr,
            max_score=max_score, pass_threshold=pass_threshold,
            conf_threshold=conf_threshold, rounding_rule=rounding_rule,
            date_map=date_map,
            multi_col_rule=multi_col_rule,
            risk_rule=risk_rule,
        )
        for k, v in ev.items():
            out.at[i, k] = v
    return out


def compute_stats(df: pd.DataFrame, pass_threshold: float) -> dict:
    active = df[df["В списке вуза"] == True]  # noqa: E712
    total = len(active)
    scores = pd.to_numeric(active["Итоговый балл"], errors="coerce").dropna()
    avg_score = round(float(scores.mean()), 1) if len(scores) else 0.0
    passed = int((active["Статус зачёта"] == "Выше порога").sum())
    risk = int((active["Статус зачёта"] == "Зона риска").sum())
    failed = int((active["Статус зачёта"] == "Ниже порога").sum())
    need_check = int((df["Статус проверки"] == "Проверить").sum())
    mismatches = int((df["Статус проверки"] == "Расхождение").sum())
    pass_rate = round(100.0 * passed / total, 1) if total else 0.0
    return {
        "total": total,
        "avg_score": avg_score,
        "passed": passed,
        "risk": risk,
        "failed": failed,
        "pass_rate": pass_rate,
        "need_check": need_check,
        "mismatches": mismatches,
        "pass_threshold": pass_threshold,
    }