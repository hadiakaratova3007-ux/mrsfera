"""Генерация 3 тестовых листов бумажного журнала (JPG) и эталонных списков группы
(XLSX, CSV, DOCX, TXT) для живой защиты и скринкаста."""
from __future__ import annotations

import json
import random
from pathlib import Path

import docx
import pandas as pd
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "samples"
OUT.mkdir(parents=True, exist_ok=True)


def _font(size: int, handwritten: bool = False):
    candidates = (
        ["C:/Windows/Fonts/segoepr.ttf", "C:/Windows/Fonts/comic.ttf", "C:/Windows/Fonts/ariali.ttf"]
        if handwritten
        else ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


SAMPLES = [
    {
        "id": "sample_1",
        "title": "Группа ПИ-21 · Математический анализ (Модуль 1)",
        "discipline": "Математический анализ",
        "group": "ПИ-21",
        "module": "Модуль 1",
        "max_score": 50,
        "pass_threshold": 30,
        "reference": [
            ("Алиев Магомед Исаевич", 0),
            ("Барахоева Амина Руслановна", 0),
            ("Гагиев Тимур Мусаевич", 0),
            ("Дзортова Лейла Хасановна", 0),
            ("Евлоев Адам Султанович", 0),
            ("Кодзоева Залина Башировна", 0),
            ("Мальсагов Ибрагим Алиевич", 0),
            ("Оздоева Мадина Магомедовна", 0),
            ("Плиев Хасан Исраилович", 0),
            ("Хамхоева Фатима Юсуповна", 0),
        ],
        # Что «написано» на фото журнала (включает 1 нечёткую цифру, 1 балл > 50, 1 пустую ячейку и 1 выбывшего студента)
        "journal": [
            {"fio": "Алиев М.И.", "score": 44, "absences": 0, "confidence": 0.97, "note": ""},
            {"fio": "Барахоева А.Р.", "score": 38, "absences": 1, "confidence": 0.95, "note": ""},
            {"fio": "Гагиев Т.М.", "score": 27, "absences": 2, "confidence": 0.64, "note": "Нечёткая цифра (похожа на 21 или 27)"},
            {"fio": "Дзортова Л.Х.", "score": 49, "absences": 0, "confidence": 0.96, "note": ""},
            {"fio": "Евлоев А.С.", "score": 55, "absences": 0, "confidence": 0.89, "note": "Исправление поверх цифры, значение > 50"},
            {"fio": "Кодзоева З.Б.", "score": 28, "absences": 1, "confidence": 0.93, "note": ""},
            {"fio": "Мальсагов И.А.", "score": None, "absences": 0, "confidence": 0.55, "note": "Пустая ячейка без отметки «н»"},
            {"fio": "Оздоева М.М.", "score": 35, "absences": 0, "confidence": 0.94, "note": ""},
            {"fio": "Плиев Х.И.", "score": 21, "absences": 3, "confidence": 0.92, "note": ""},
            {"fio": "Хамхоева Ф.Ю.", "score": 41, "absences": 0, "confidence": 0.97, "note": ""},
            {"fio": "Сагов Р.И.", "score": 32, "absences": 1, "confidence": 0.91, "note": "Есть в бумажном журнале"},
        ],
    },
    {
        "id": "sample_2",
        "title": "Группа ЭК-32 · Экономическая теория (Модуль 2)",
        "discipline": "Экономическая теория",
        "group": "ЭК-32",
        "module": "Модуль 2",
        "max_score": 50,
        "pass_threshold": 30,
        "reference": [
            ("Аушев Мурад Багаудинович", 10),
            ("Богатырёва Хава Алихановна", 12),
            ("Ведзижев Ислам Магомедович", 8),
            ("Горчханова Ася Руслановна", 14),
            ("Даурбеков Ахмед Сулейманович", 6),
            ("Картоева Марем Исаевна", 11),
            ("Нальгиев Рашид Юнусович", 9),
            ("Торшхоева Лида Хамзатовна", 13),
        ],
        "journal": [
            {"fio": "Аушев М.Б.", "score": 28, "absences": 0, "confidence": 0.96, "note": ""},
            {"fio": "Богатырёва Х.А.", "score": 31, "absences": 0, "confidence": 0.95, "note": ""},
            {"fio": "Ведзижев И.М.", "score": 19, "absences": 2, "confidence": 0.68, "note": "Смазано чернилами (14 или 19)"},
            {"fio": "Горчханова А.Р.", "score": 34, "absences": 0, "confidence": 0.98, "note": ""},
            {"fio": "Даурбеков А.С.", "score": 21, "absences": 3, "confidence": 0.92, "note": ""},
            {"fio": "Картоева М.И.", "score": 25, "absences": 1, "confidence": 0.94, "note": ""},
            # Нальгиев пропущен на фото -> расхождение
            {"fio": "Торшхоева Л.Х.", "score": 33, "absences": 0, "confidence": 0.96, "note": ""},
        ],
    },
    {
        "id": "sample_3",
        "title": "Группа ИТ-11 · Алгоритмы и структуры данных (Итоговая)",
        "discipline": "Алгоритмы и структуры данных",
        "group": "ИТ-11",
        "module": "Итоговая ведомость",
        "max_score": 100,
        "pass_threshold": 60,
        "reference": [
            ("Беков Аслан Русланович", 25),
            ("Гелисханова Аминат Мусаевна", 30),
            ("Долгиев Магомед Исаевич", 20),
            ("Зязикова Хеди Башировна", 35),
            ("Келигов Умар Султанович", 22),
            ("Осканова Тамила Алиевна", 28),
            ("Тумгоев Илез Хасанович", 18),
            ("Цечоева Раяна Магомедовна", 32),
        ],
        "journal": [
            {"fio": "Беков А.Р.", "score": 52, "absences": 0, "confidence": 0.97, "note": ""},
            {"fio": "Гелисханова А.М.", "score": 61, "absences": 0, "confidence": 0.96, "note": ""},
            {"fio": "Долгиев М.И.", "score": 36, "absences": 2, "confidence": 0.91, "note": ""},
            {"fio": "Зязикова Х.Б.", "score": 63, "absences": 0, "confidence": 0.98, "note": ""},
            {"fio": "Келигов У.С.", "score": 35, "absences": 1, "confidence": 0.66, "note": "Неразборчивая 5 (похожа на 3)"},
            {"fio": "Осканова Т.А.", "score": 54, "absences": 0, "confidence": 0.95, "note": ""},
            {"fio": "Тумгоев И.Х.", "score": 29, "absences": 4, "confidence": 0.93, "note": ""},
            {"fio": "Цечоева Р.М.", "score": 60, "absences": 0, "confidence": 0.97, "note": ""},
        ],
    },
]


def draw_journal_image(sample: dict, out_path: Path):
    """Рисует реалистичный лист бумажного журнала с «рукописными» оценками синей ручкой."""
    rng = random.Random(sample["id"])
    w, h = 1100, 140 + len(sample["journal"]) * 54 + 80
    img = Image.new("RGB", (w, h), (249, 246, 238))
    dr = ImageDraw.Draw(img)

    # Лёгкая сетка тетрадного листа
    for gx in range(25, w, 28):
        dr.line([(gx, 0), (gx, h)], fill=(228, 235, 244), width=1)
    for gy in range(25, h, 28):
        dr.line([(0, gy), (w, gy)], fill=(228, 235, 244), width=1)

    f_hdr = _font(24, handwritten=False)
    f_col = _font(19, handwritten=False)
    f_ink = _font(24, handwritten=True)
    ink = (22, 46, 138)

    dr.text((40, 22), f"ЖУРНАЛ УЧЁТА БАЛЛОВ (МРС) — {sample['group']}", fill=(30, 41, 59), font=f_hdr)
    dr.text((40, 56), f"{sample['discipline']} · {sample['module']} (макс. {sample['max_score']})", fill=(71, 85, 105), font=f_col)

    # Границы таблицы
    top = 100
    cols_x = [40, 105, 520, 740, 920, 1060]
    headers = ["№", "ФИО студента", "Баллы", "Пропуски", "Прим."]
    dr.rectangle([cols_x[0], top, cols_x[-1], top + 44], fill=(235, 240, 248), outline=(71, 85, 105), width=2)
    for i, title in enumerate(headers):
        dr.line([(cols_x[i], top), (cols_x[i], top + 44)], fill=(71, 85, 105), width=2)
        dr.text((cols_x[i] + 12, top + 10), title, fill=(15, 23, 42), font=f_col)

    for idx, row in enumerate(sample["journal"], start=1):
        y = top + 44 + (idx - 1) * 52
        dr.rectangle([cols_x[0], y, cols_x[-1], y + 52], outline=(100, 116, 139), width=1)
        for cx in cols_x[1:-1]:
            dr.line([(cx, y), (cx, y + 52)], fill=(100, 116, 139), width=1)

        dy = rng.randint(-2, 3)
        dr.text((cols_x[0] + 18, y + 12 + dy), str(idx), fill=ink, font=f_ink)
        dr.text((cols_x[1] + 14, y + 10 + dy), row["fio"], fill=ink, font=f_ink)

        score_str = "" if row["score"] is None else str(row["score"])
        abs_str = "н " * row["absences"] if row["absences"] else "—"

        # Имитация исправления/зачёркивания на спорных строках
        if row["confidence"] < 0.75 and score_str:
            dr.text((cols_x[2] + 50, y + 10 + dy), score_str, fill=(60, 80, 150), font=f_ink)
            dr.line([(cols_x[2] + 48, y + 26), (cols_x[2] + 95, y + 22)], fill=(60, 80, 150), width=2)
        elif row["score"] is not None and row["score"] > sample["max_score"]:
            dr.text((cols_x[2] + 45, y + 10 + dy), score_str, fill=(160, 30, 30), font=f_ink)
            dr.line([(cols_x[2] + 42, y + 32), (cols_x[2] + 92, y + 16)], fill=ink, width=2)
        elif score_str:
            dr.text((cols_x[2] + 55, y + 10 + dy), score_str, fill=ink, font=f_ink)

        dr.text((cols_x[3] + 40, y + 10 + dy), abs_str.strip(), fill=ink, font=f_ink)
        if row["confidence"] < 0.75:
            dr.text((cols_x[4] + 12, y + 12), "?", fill=(180, 83, 9), font=f_ink)

    # Лёгкий поворот и мягкое размытие как у фото со смартфона
    img = img.rotate(rng.uniform(-0.8, 0.8), expand=False, fillcolor=(238, 234, 224))
    img = img.filter(ImageFilter.GaussianBlur(radius=0.35))
    img.save(out_path, quality=88)


def save_reference_files(sample: dict):
    df = pd.DataFrame(
        [{"№": i + 1, "ФИО": fio, "Текущий балл": sc} for i, (fio, sc) in enumerate(sample["reference"])]
    )
    sid = sample["id"]
    df.to_excel(OUT / f"{sid}_group.xlsx", index=False)
    df.to_csv(OUT / f"{sid}_group.csv", index=False, sep=";", encoding="utf-8-sig")

    # Для первого примера создадим также DOCX и TXT для проверки мультиформатного парсинга
    if sid == "sample_1":
        d = docx.Document()
        d.add_heading(f"Список группы {sample['group']}", level=2)
        t = d.add_table(rows=1 + len(df), cols=3)
        for ci, col in enumerate(df.columns):
            t.rows[0].cells[ci].text = col
        for ri, r in df.iterrows():
            t.rows[ri + 1].cells[0].text = str(r["№"])
            t.rows[ri + 1].cells[1].text = str(r["ФИО"])
            t.rows[ri + 1].cells[2].text = str(r["Текущий балл"])
        d.save(OUT / f"{sid}_group.docx")

        txt_lines = [f"{r['№']}. {r['ФИО']} {r['Текущий балл']}" for _, r in df.iterrows()]
        (OUT / f"{sid}_group.txt").write_text("\n".join(txt_lines), encoding="utf-8")


def main():
    catalog = []
    for s in SAMPLES:
        draw_journal_image(s, OUT / f"{s['id']}.jpg")
        save_reference_files(s)
        (OUT / f"{s['id']}.json").write_text(json.dumps(s["journal"], ensure_ascii=False, indent=2), encoding="utf-8")
        catalog.append({k: s[k] for k in ("id", "title", "discipline", "group", "module", "max_score", "pass_threshold")})
    (OUT / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {len(SAMPLES)} samples in {OUT}")


if __name__ == "__main__":
    main()
