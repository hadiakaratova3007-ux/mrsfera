"""Интеграция с GigaChat API (Vision + текстовая аналитика) с учётом лимитов,
поддержкой многоколоночных журналов (по датам), требований ФЗ-152 и демо-режима."""
from __future__ import annotations

import io
import json
import re
import time
import uuid
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat
import requests

from core import config, db
from core.anonymizer import Anonymizer

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_BASE = "https://gigachat.devices.sberbank.ru/api/v1"

OCR_SYSTEM_PROMPT = (
    "Ты — точный ассистент преподавателя вуза по оцифровке бумажных журналов "
    "модульно-рейтинговой системы (МРС). "
    "Читай таблицу строго построчно по колонке «№», не пропуская самую первую строку (№ 1) "
    "сразу под заголовком или пунктирной/горизонтальной линией и не смещая значения при пустых ячейках. "
    "Если в журнале несколько столбцов с датами или видами работ (например 02.12, 03.12, Лаб 1), "
    "обязательно сохраняй каждый столбец отдельно в объекте columns. "
    "Учитывай особенности почерка: путаница 1 и 7, 3 и 8, 4 и 9, 0 и 6; "
    "отметки пропусков 'н', 'нб', 'о' (отсутствовал); зачёркнутые и исправленные цифры; "
    "не заменяй короткие, редкие и национальные фамилии на похожие русские "
    "(например, Алиев/Барахоева/Гагиев/Евлоев/Кодзоева/Мальсагов) — читай каждую букву строго кириллицей. "
    "Для каждой строки оцени уверенность распознавания confidence от 0.0 до 1.0. "
    "Если цифра смазана, исправлена, есть знак '?' или ячейка неразборчива — ставь confidence <= 0.70 и поясни в note. "
    "Верни строго JSON без пояснений вне JSON."
)

ANALYTICS_SYSTEM_PROMPT = (
    "Ты — аналитический помощник преподавателя и кафедры по модульно-рейтинговой системе (МРС). "
    "На вход подаётся обезличенная сводка по группе (токены Студент_01, Студент_02 и т.д.). "
    "СТРОГИЕ ПРАВИЛА:\n"
    "1) НИКОГДА не используй слова «Зачёт», «Незачёт» и «заочный» — наш сервис не выставляет официальный зачёт "
    "(его ставит только ЭИОС вуза). Используй только нейтральные формулировки: «выше порога», «зона риска», "
    "«ниже порога», «требует отработки».\n"
    "2) НИКОГДА не склоняй токены студентов (НЕ пиши «Студента_07», «Студенту_07» — пиши строго в исходном виде "
    "«Студент_01», «Студент_07», например: «у Студент_07» или «передать Студент_07»).\n"
    "3) Сформируй краткую деловую справку на русском языке строго из 3 пунктов:\n"
    "1) Общая картина по распознанным строкам (средний балл, сколько выше порога, сколько требуют внимания/отработки, "
    "а если есть строки, отсутствующие на фото — кратко укажи их количество, опираясь строго на числа из summary).\n"
    "2) Требуют внимания: перечисли ТОЛЬКО студентов, у которых есть пропуски (Пропуски > 0) или ориентир "
    "«Зона риска» / «Ниже порога», с указанием точных чисел (Итог, Пропуски, причина — пропуск или баллы ниже порога).\n"
    "3) Рекомендация куратору: кратко и грамотно перечисли тех же проблемных студентов ОДИН раз (без повторов) "
    "и какие конкретные пропущенные даты или работы нужно отработать.\n"
    "НЕ пиши писем студентам и НЕ используй абстрактные заглушки «Студент_XX» / «XX баллов»."
)


class RateLimitError(Exception):
    pass


class GigaChatClient:
    def __init__(self):
        self._token: str | None = None
        self._token_exp: float = 0.0

    def _verify(self):
        if config.GIGACHAT_CA_BUNDLE and Path(config.GIGACHAT_CA_BUNDLE).exists():
            return config.GIGACHAT_CA_BUNDLE
        return config.GIGACHAT_VERIFY_SSL

    def _get_token(self) -> str:
        if self._token and time.time() < self._token_exp - 60:
            return self._token
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": str(uuid.uuid4()),
            "Authorization": f"Basic {config.GIGACHAT_AUTH_KEY}",
        }
        resp = requests.post(
            OAUTH_URL,
            headers=headers,
            data={"scope": config.GIGACHAT_SCOPE},
            verify=self._verify(),
            timeout=20,
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_exp = float(data.get("expires_at", (time.time() + 1500) * 1000)) / 1000.0
        return self._token

    def _upload_image(self, image_bytes: bytes, filename: str) -> str:
        token = self._get_token()
        mime = "image/png" if filename.lower().endswith(".png") else "image/jpeg"
        resp = requests.post(
            f"{API_BASE}/files",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": (filename, image_bytes, mime)},
            data={"purpose": "general"},
            verify=self._verify(),
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["id"]

    def chat(self, model: str, messages: list[dict], temperature: float = 0.1) -> str:
        token = self._get_token()
        resp = requests.post(
            f"{API_BASE}/chat/completions",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
            },
            verify=self._verify(),
            timeout=60,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def recognize_journal_image(self, image_bytes: bytes, filename: str, max_score: float) -> list[dict]:
        """Распознаёт таблицу с фото (в т.ч. несколько столбцов дат/занятий) без отправки списка ФИО (ФЗ-152)."""
        file_id = self._upload_image(image_bytes, filename)
        user_prompt = (
            f"Распознай таблицу бумажного журнала строго построчно по колонке «№». Максимум за модуль: {max_score}.\n"
            "Правила:\n"
            "1) НЕ пропускай первую строку («№ 1») сразу под линией шапки и НЕ смещай значения между строками: "
            "если ячейка пустая — ставь null, никогда не копируй число из соседней строки.\n"
            "2) В поле \"fio\" записывай фамилию и инициалы СТРОГО кириллицей, побуквенно как на фото, "
            "без номера строки (формат «Фамилия И.О.»).\n"
            "3) В поле \"row_no\" укажи целое число из колонки «№».\n"
            "4) В поле \"columns\" запиши ВСЕ столбцы с датами или оценками из шапки таблицы "
            "(например {\"02.12\": 20, \"03.12\": 45} или {\"02.12\": 78, \"03.12\": \"н\"}). "
            "Если в ячейке пропуск — пиши \"н\", если пусто — null, если число — число. "
            "Заголовки столбцов в \"columns\" должны быть одинаковыми у всех строк.\n"
            "5) Если в таблице один столбец баллов (без дат), продублируй его в \"score\". "
            "Если столбцов несколько — в \"score\" укажи сумму чисел из \"columns\" (или null, если чисел нет).\n"
            "6) В \"absences\" укажи общее количество пропусков ('н', 'нб', 'о') в строке (если их нет — 0).\n"
            "7) При знаке '?', зачёркивании, неразборчивой цифре или числе выше максимума "
            "ставь confidence <= 0.70 и укажи причину в \"note\".\n"
            "Верни строго JSON-массив объектов вида:\n"
            '[{"row_no": 1, "fio": "Фамилия И.О.", "columns": {"02.12": 20, "03.12": 45}, '
            '"score": 65, "absences": 0, "confidence": 0.92, "note": ""}]'
        )
        raw = self.chat(
            model=config.GIGACHAT_VISION_MODEL,
            messages=[
                {"role": "system", "content": OCR_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt, "attachments": [file_id]},
            ],
            temperature=0.05,
        )
        return _sanitize_ocr_rows(_extract_json_list(raw))


_client = GigaChatClient()


def _extract_json_list(text: str) -> list[dict]:
    cleaned = re.sub(r"```(?:json)?", "", text, flags=re.I).replace("```", "")
    m = re.search(r"\[.*\]", cleaned, flags=re.S)
    if not m:
        raise ValueError("Модель не вернула JSON-массив")
    data = json.loads(m.group(0))
    if not isinstance(data, list):
        raise ValueError("Ожидался JSON-массив строк")
    return data


def _parse_score(val: object) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", ".")
    if not s or s.lower() in {"-", "—", "–", "null", "none", "н", "нб", "о"}:
        return None
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group(0)) if m else None


def _parse_cell_value(val: object) -> float | str | None:
    """Нормализует значение ячейки столбца даты/работы: число, 'н' или None."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s in {"-", "—", "–", "null", "None"}:
        return None
    low = s.lower()
    if low in {"н", "нб", "о", "н.", "н/б"}:
        return "н"
    num = _parse_score(s)
    return num if num is not None else s


def _parse_absences(val: object) -> int:
    if val is None:
        return 0
    if isinstance(val, bool):
        return int(val)
    if isinstance(val, (int, float)):
        return max(0, int(val))
    s = str(val).strip().lower()
    if not s or s in {"-", "—", "–", "0", "нет"}:
        return 0
    if s.isdigit():
        return int(s)
    marks = re.findall(r"нб|н|о", s)
    return len(marks)


def _parse_confidence(val: object) -> float:
    try:
        conf = float(str(val).replace("%", "").replace(",", ".").strip()) if val is not None else 0.75
    except (TypeError, ValueError):
        return 0.75
    if conf > 1.0:
        conf = conf / 100.0
    return round(max(0.0, min(1.0, conf)), 2)


def _sanitize_ocr_rows(raw_rows: list[dict]) -> list[dict]:
    """Приводит ответ Vision-модели (одно- и многоколоночный) к строгому формату."""
    cleaned: list[dict] = []
    for item in raw_rows:
        if not isinstance(item, dict):
            continue
        fio = str(item.get("fio") or item.get("ФИО") or "").strip()
        if not fio:
            continue

        raw_cols = item.get("columns")
        columns: dict[str, float | str | None] = {}
        if isinstance(raw_cols, dict):
            for k, v in raw_cols.items():
                col_name = str(k).strip()
                if col_name and col_name.lower() not in {"№", "фио", "фио студента", "прим.", "прим"}:
                    columns[col_name] = _parse_cell_value(v)

        cleaned.append({
            "row_no": item.get("row_no"),
            "fio": fio,
            "columns": columns,
            "score": _parse_score(item.get("score")),
            "absences": _parse_absences(item.get("absences")),
            "confidence": _parse_confidence(item.get("confidence")),
            "note": str(item.get("note") or "").strip(),
        })
    return cleaned


def check_rate_limit(session_id: str) -> tuple[int, int]:
    used = db.llm_calls_used(session_id)
    limit = config.LLM_LIMIT_PER_SESSION
    if used >= limit:
        raise RateLimitError(
            f"Превышен лимит запросов к LLM ({used}/{limit} за {config.LLM_LIMIT_WINDOW_HOURS} ч). "
            "Подождите или начните новую сессию."
        )
    return used, limit


def normalize_image_orientation(image_bytes: bytes) -> bytes:
    """Выравнивает фото по EXIF-метке телефона сразу при загрузке, чтобы оно не отображалось боком."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as raw_im:
            orient = raw_im.getexif().get(0x0112, 1)
            if orient in (None, 1):
                return image_bytes
            fixed = ImageOps.exif_transpose(raw_im).convert("RGB")
        buf = io.BytesIO()
        fixed.save(buf, format="JPEG", quality=95, optimize=True)
        return buf.getvalue()
    except Exception:
        return image_bytes


def assess_image_quality(image_bytes: bytes) -> dict:
    """Проверяет разрешение, яркость и резкость штрихов текста перед отправкой в OCR."""
    with Image.open(io.BytesIO(image_bytes)) as raw_im:
        im = ImageOps.exif_transpose(raw_im).convert("L")
    w, h = im.size
    brightness = float(ImageStat.Stat(im).mean[0])

    # Приводим копию к единому масштабу 900 px и оцениваем высокочастотную резкость
    # по 4 самым контрастным зонам (где текст), чтобы гладкий фон стола не занижал оценку.
    longest = max(w, h)
    if longest > 900:
        scale = 900.0 / longest
        norm_im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.BILINEAR)
    else:
        norm_im = im
    rw, rh = norm_im.size
    diff = ImageChops.difference(norm_im, norm_im.filter(ImageFilter.GaussianBlur(1.5)))
    tiles = sorted(
        (
            ImageStat.Stat(
                diff.crop((c * rw // 4, r * rh // 4, (c + 1) * rw // 4, (r + 1) * rh // 4))
            ).stddev[0]
            for r in range(4)
            for c in range(4)
        ),
        reverse=True,
    )
    sharpness = float(sum(tiles[:4]) / max(1, min(4, len(tiles))))

    warnings: list[str] = []
    if max(w, h) < 720 or min(w, h) < 400:
        warnings.append(
            f"Низкое разрешение ({w}×{h}) — мелкие цифры могут читаться с ошибками; "
            "при съёмке с телефона надёжнее «Загрузить фото» и выбрать родную камеру."
        )
    if brightness < 65:
        warnings.append("Фото слишком тёмное — включите свет или вспышку при повторном снимке.")
    if sharpness < 2.5:
        warnings.append("Кадр выглядит сильно размытым — приблизьте лист или сделайте снимок ровнее.")

    return {
        "width": w,
        "height": h,
        "brightness": round(brightness, 1),
        "sharpness": round(sharpness, 2),
        "warnings": warnings,
    }


def preprocess_journal_image(image_bytes: bytes) -> tuple[bytes, str]:
    """Исправляет поворот EXIF, выравнивает контраст/резкость и масштабирует фото для OCR."""
    with Image.open(io.BytesIO(image_bytes)) as raw_im:
        im = ImageOps.exif_transpose(raw_im).convert("RGB")
    w, h = im.size
    longest = max(w, h)
    scale_note = f"{w}×{h}"

    if longest < 1200:
        ratio = 1400 / max(1, longest)
        nw, nh = int(round(w * ratio)), int(round(h * ratio))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        scale_note = f"{w}×{h}→{nw}×{nh}"
    elif longest > 2200:
        ratio = 2000 / longest
        nw, nh = int(round(w * ratio)), int(round(h * ratio))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        scale_note = f"{w}×{h}→{nw}×{nh}"

    im = ImageOps.autocontrast(im, cutoff=1)
    im = ImageEnhance.Contrast(im).enhance(1.22)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.5, percent=135, threshold=3))

    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=92, optimize=True)
    return buf.getvalue(), scale_note


def _demo_recognize(sample_id: str | None, group_names: list[str], max_score: float) -> list[dict]:
    """Детерминированное распознавание для 3 встроенных тестовых листов (или произвольного фото в демо-режиме)."""
    sample_meta = config.SAMPLES_DIR / f"{sample_id}.json" if sample_id else None
    if sample_meta and sample_meta.exists():
        return _sanitize_ocr_rows(json.loads(sample_meta.read_text(encoding="utf-8")))

    rows = []
    for idx, name in enumerate(group_names):
        if idx == 2:
            rows.append({"fio": name, "columns": {}, "score": round(max_score * 0.54), "absences": 2,
                         "confidence": 0.64, "note": "Нечёткая цифра (похожа на 1 или 7)"})
        elif idx == 4:
            rows.append({"fio": name, "columns": {}, "score": round(max_score + 5), "absences": 0,
                         "confidence": 0.88, "note": "Зачёркивание, значение выше максимума"})
        elif idx == 6:
            rows.append({"fio": name, "columns": {}, "score": None, "absences": 0,
                         "confidence": 0.58, "note": "Пустая ячейка без отметки «н»"})
        else:
            val = max(10, min(int(max_score), int(max_score * (0.58 + (idx % 5) * 0.09))))
            rows.append({"fio": name, "columns": {}, "score": val, "absences": idx % 3,
                         "confidence": 0.95, "note": ""})
    rows.append({"fio": "Сагов Руслан Ибрагимович", "columns": {}, "score": 31, "absences": 1,
                 "confidence": 0.91, "note": "Есть в бумажном журнале"})
    return rows


def recognize_journal(
    session_id: str,
    image_bytes: bytes,
    filename: str,
    group_names: list[str],
    max_score: float,
    sample_id: str | None = None,
    enhance_image: bool = True,
) -> tuple[list[dict], str]:
    """Распознаёт журнал через GigaChat Vision (или демо-режим) с учётом лимита и логированием."""
    check_rate_limit(session_id)
    t0 = time.perf_counter()

    if config.llm_mode() == "gigachat":
        try:
            send_bytes, send_name = image_bytes, filename
            if enhance_image:
                send_bytes, _ = preprocess_journal_image(image_bytes)
                send_name = Path(filename).stem + "_enhanced.jpg"
            rows = _client.recognize_journal_image(send_bytes, send_name, max_score)
            ms = int((time.perf_counter() - t0) * 1000)
            db.log_llm_call(session_id, "vision", config.GIGACHAT_VISION_MODEL, True, ms, f"rows={len(rows)}")
            return rows, f"GigaChat Vision ({config.GIGACHAT_VISION_MODEL}), {ms} мс"
        except Exception as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            db.log_llm_call(session_id, "vision", config.GIGACHAT_VISION_MODEL, False, ms, str(exc)[:180])
            rows = _demo_recognize(sample_id, group_names, max_score)
            return rows, f"Резервный OCR (ошибка GigaChat: {exc})"

    time.sleep(0.25)
    rows = _demo_recognize(sample_id, group_names, max_score)
    ms = int((time.perf_counter() - t0) * 1000)
    db.log_llm_call(session_id, "vision", "Demo-OCR (без ключа)", True, ms, f"sample={sample_id or 'custom'}")
    return rows, f"Демо-OCR (подключите GIGACHAT_AUTH_KEY в .env для GigaChat Vision), {ms} мс"


def _demo_analytics(masked_rows: list[dict], stats: dict, pass_threshold: float, max_score: float) -> str:
    need_rows = [
        r for r in masked_rows
        if r.get("Ориентир") in {"Зона риска", "Ниже порога", "Выше порога (есть пропуск)"} or (r.get("Пропуски") or 0) > 0
    ]

    lines = [
        f"1. **Общая картина по группе:** средний итоговый балл по распознанным студентам — "
        f"**{stats['avg_score']}** из {max_score}, ориентир порога ({pass_threshold} б.) преодолели "
        f"**{stats['passed']}** из {stats['recognized']} распознанных студентов "
        f"(строк вне фото / с расхождением: {stats['missing_on_photo']}).",
        "",
    ]
    if need_rows:
        lines.append("2. **Требуют внимания (пропуски или отставание от порога):**")
        for r in need_rows:
            lines.append(
                f"- **{r['ФИО']}** — Итог: {r['Итог']} б., пропусков: {r['Пропуски']}, "
                f"ориентир: {r['Ориентир']}"
            )
        lines.append("")
        tokens = ", ".join(r["ФИО"] for r in need_rows)
        lines.append(
            f"3. **Рекомендация куратору:** уточнить причины пропусков и организовать отработку занятий для: {tokens}."
        )
    else:
        lines.append("2. **Требуют внимания:** студентов в зоне риска или с пропусками нет.")
        lines.append("")
        lines.append("3. **Рекомендация куратору:** группа идёт в плановом темпе, дополнительных мер не требуется.")
    return "\n".join(lines)


def generate_analytics(
    session_id: str,
    table_rows: list[dict],
    stats: dict,
    module_name: str,
    max_score: float,
    pass_threshold: float,
) -> tuple[str, list[dict], str]:
    """Генерирует рекомендации GigaChat с предварительным обезличиванием ФИО (ФЗ-152)."""
    check_rate_limit(session_id)

    anon = Anonymizer([r["ФИО"] for r in table_rows if r.get("ФИО")])
    system_keys = {
        "№", "ФИО", "Текущий балл", "Балл с фото", "Пропуски", "Уверенность OCR",
        "В списке вуза", "На фото", "Итоговый балл", "Статус проверки", "Статус зачёта", "Комментарий ИИ",
    }

    def _clean_status(raw_status: str, abs_cnt: int) -> str:
        s = str(raw_status or "").strip()
        if s == "Зачёт":
            s = "Выше порога"
        elif s == "Незачёт":
            s = "Ниже порога"
        if s == "Выше порога" and abs_cnt > 0:
            return "Выше порога (есть пропуск)"
        return s or "Нет данных"

    photo_rows = [
        r for r in table_rows
        if r.get("Статус проверки") != "Расхождение" and bool(r.get("На фото", True))
    ]
    missing_count = sum(1 for r in table_rows if r.get("Статус проверки") == "Расхождение")

    raw_records = []
    for r in photo_rows:
        abs_cnt = int(r.get("Пропуски") or 0)
        date_scores = {
            k: r[k] for k in r.keys()
            if k not in system_keys and str(r[k] or "").strip() != ""
        }
        status_lbl = _clean_status(r.get("Статус зачёта"), abs_cnt)
        raw_records.append({
            "ФИО": r["ФИО"],
            "Итог": r["Итоговый балл"],
            "Пропуски": abs_cnt,
            "Баллы_по_датам": date_scores,
            "Ориентир": status_lbl,
            "Требует_внимания": bool(abs_cnt > 0 or status_lbl in {"Зона риска", "Ниже порога"}),
            "Флаг_сверки": r["Статус проверки"],
        })

    masked_rows = anon.mask_records(raw_records, name_field="ФИО")
    scores_list = [float(r["Итог"]) for r in raw_records if r.get("Итог") is not None]
    summary_stats = {
        "recognized": len(raw_records),
        "missing_on_photo": missing_count,
        "avg_score": round(sum(scores_list) / len(scores_list), 1) if scores_list else 0.0,
        "passed": sum(1 for r in raw_records if str(r["Ориентир"]).startswith("Выше порога")),
        "risk": sum(1 for r in raw_records if r["Ориентир"] == "Зона риска"),
        "below": sum(1 for r in raw_records if r["Ориентир"] == "Ниже порога"),
        "with_absences": sum(1 for r in raw_records if (r["Пропуски"] or 0) > 0),
        "need_attention": sum(1 for r in raw_records if r["Требует_внимания"]),
    }

    t0 = time.perf_counter()
    if config.llm_mode() == "gigachat":
        try:
            prompt = (
                f"Раздел: {module_name}. Максимум баллов: {max_score}. Ориентировочный порог: {pass_threshold}.\n"
                f"Точные счётчики (summary): {json.dumps(summary_stats, ensure_ascii=False)}\n"
                f"Обезличенная ведомость (только распознанные с фото): {json.dumps(masked_rows, ensure_ascii=False)}"
            )
            masked_reply = _client.chat(
                model=config.GIGACHAT_TEXT_MODEL,
                messages=[
                    {"role": "system", "content": ANALYTICS_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
            )
            ms = int((time.perf_counter() - t0) * 1000)
            db.log_llm_call(session_id, "text", config.GIGACHAT_TEXT_MODEL, True, ms, "analytics")
            return anon.unmask_text(masked_reply), anon.mapping_table(), f"GigaChat ({config.GIGACHAT_TEXT_MODEL}), {ms} мс"
        except Exception as exc:
            ms = int((time.perf_counter() - t0) * 1000)
            db.log_llm_call(session_id, "text", config.GIGACHAT_TEXT_MODEL, False, ms, str(exc)[:180])
            masked_reply = _demo_analytics(masked_rows, summary_stats, pass_threshold, max_score)
            return anon.unmask_text(masked_reply), anon.mapping_table(), f"Резервная аналитика (ошибка GigaChat: {exc})"

    masked_reply = _demo_analytics(masked_rows, summary_stats, pass_threshold, max_score)
    ms = int((time.perf_counter() - t0) * 1000)
    db.log_llm_call(session_id, "text", "Demo-LLM (без ключа)", True, ms, "analytics")
    return anon.unmask_text(masked_reply), anon.mapping_table(), "Демо-аналитика (обезличивание ФЗ-152 активно)"