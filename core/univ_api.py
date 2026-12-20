"""Песочница (демо-стенд) ЭИОС вуза: двусторонний REST JSON-API
(GET /api/v1/eios/groups/{id} и POST /api/v1/eios/gradebook) с выборочной
отправкой промежуточных дат и хранением в SQLite."""
from __future__ import annotations

import json
from typing import Any

import pandas as pd

from core import config, db, parsing

EIOS_CONNECTORS = [
    "ЭИОС ИнгГУ (демо-стенд)",
    "1С:Университет (демо-стенд)",
    "Moodle (демо-стенд)",
]

_SYSTEM_COLS = {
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


_DEMO_SEED_ROWS = [
    ("Алиев Магомед Исаевич", {"25.11.2026": "18", "28.11.2026": "22"}, 20.0, 0, "В процессе"),
    ("Барахоева Амина Руслановна", {"25.11.2026": "20", "28.11.2026": "24"}, 22.0, 0, "В процессе"),
    ("Гагиев Тимур Мусаевич", {"25.11.2026": "25", "28.11.2026": "27"}, 26.0, 0, "В процессе"),
    ("Дзортова Лейла Хасановна", {"25.11.2026": "22", "28.11.2026": "24"}, 23.0, 0, "В процессе"),
    ("Евлоев Адам Султанович", {"25.11.2026": "28", "28.11.2026": "26"}, 27.0, 0, "В процессе"),
    ("Кодзоева Залина Башировна", {"25.11.2026": "24", "28.11.2026": "н"}, 12.0, 1, "В процессе"),
    ("Мальсагов Ибрагим Алиевич", {"25.11.2026": "н", "28.11.2026": "10"}, 5.0, 1, "Ниже порога"),
    ("Оздоева Мадина Магомедовна", {"25.11.2026": "26", "28.11.2026": "28"}, 27.0, 0, "В процессе"),
    ("Плиев Хасан Исраилович", {"25.11.2026": "15", "28.11.2026": "н"}, 8.0, 1, "Ниже порога"),
    ("Хамхоева Фатима Юсуповна", {"25.11.2026": "20", "28.11.2026": "22"}, 21.0, 0, "В процессе"),
]


def seed_demo_gradebook(force: bool = False) -> bool:
    """Заполняет песочницу ЭИОС прошлыми занятиями (25.11 и 28.11) для наглядной демонстрации сохранения истории."""
    with db.conn() as c:
        existing_cnt = c.execute("SELECT COUNT(*) FROM univ_gradebook").fetchone()[0]
        if existing_cnt > 0 and not force:
            return False
        if force:
            c.execute("DELETE FROM univ_gradebook")
            c.execute("DELETE FROM univ_requests")
        ts = "2026-11-28T16:40:00"
        for student, dmap, sc, abs_cnt, status in _DEMO_SEED_ROWS:
            c.execute(
                """
                INSERT INTO univ_gradebook(
                    discipline, grp, module, student, score, absences, status, source, synced_at, dates_json
                )
                VALUES (?,?,?,?,?,?,?,'api',?,?)
                ON CONFLICT(discipline, grp, module, student) DO UPDATE SET
                    score=excluded.score,
                    absences=excluded.absences,
                    status=excluded.status,
                    synced_at=excluded.synced_at,
                    dates_json=excluded.dates_json
                """,
                (
                    "Математический анализ",
                    "ПИ-21",
                    "Модуль 1",
                    student,
                    sc,
                    abs_cnt,
                    status,
                    ts,
                    json.dumps(dmap, ensure_ascii=False),
                ),
            )
    return True


def list_eios_groups() -> list[dict[str, Any]]:
    """Возвращает каталог учебных групп, доступных в песочнице ЭИОС."""
    cat_path = config.SAMPLES_DIR / "catalog.json"
    if not cat_path.exists():
        return []
    try:
        items = json.loads(cat_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for item in items:
        grp_file = config.SAMPLES_DIR / f"{item['id']}_group.xlsx"
        if grp_file.exists():
            out.append({
                "id": item["id"],
                "label": f"{item['group']} · {item['discipline']} ({item['module']})",
                "group": item["group"],
                "discipline": item["discipline"],
                "module": item["module"],
                "max_score": int(item.get("max_score", 100)),
                "pass_threshold": int(item.get("pass_threshold", 60)),
            })
    return out


def fetch_group_api(group_id: str, connector: str | None = None) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Симулирует GET /api/v1/eios/groups/{group_id} — получает актуальный список группы
    и уже сохранённые баллы из песочницы ЭИОС (SQLite)."""
    groups = {g["id"]: g for g in list_eios_groups()}
    if group_id not in groups:
        raise ValueError(f"Группа '{group_id}' не найдена в песочнице ЭИОС.")
    gmeta = groups[group_id]
    conn_name = connector or EIOS_CONNECTORS[0]

    grp_path = config.SAMPLES_DIR / f"{group_id}_group.xlsx"
    group_df, _ = parsing.parse_group_list(grp_path.name, grp_path.read_bytes())

    saved_scores: dict[str, float] = {}
    with db.conn() as c:
        rows = c.execute(
            "SELECT student, score FROM univ_gradebook WHERE grp=? AND discipline=?",
            (gmeta["group"], gmeta["discipline"]),
        ).fetchall()
        for r in rows:
            if r["score"] is not None:
                saved_scores[str(r["student"])] = float(r["score"])

    if saved_scores:
        for idx, row in group_df.iterrows():
            fio = str(row["ФИО"])
            if fio in saved_scores:
                group_df.at[idx, "Текущий балл"] = saved_scores[fio]

    ts = db.now()
    path = f"/api/v1/eios/groups/{gmeta['group']}"
    resp_payload = {
        "status": "ok",
        "connector": conn_name,
        "group": gmeta["group"],
        "discipline": gmeta["discipline"],
        "module": gmeta["module"],
        "students_count": len(group_df),
        "restored_scores": len(saved_scores),
        "fetched_at": ts,
    }
    with db.conn() as c:
        c.execute(
            "INSERT INTO univ_requests(ts, method, path, request, response, status_code) VALUES (?,?,?,?,?,?)",
            (
                ts,
                "GET",
                path,
                json.dumps({"connector": conn_name, "group_id": group_id, "group": gmeta["group"]}, ensure_ascii=False),
                json.dumps(resp_payload, ensure_ascii=False),
                200,
            ),
        )
    return group_df, gmeta, resp_payload


def push_grades_api(
    df: pd.DataFrame,
    meta: dict,
    connector: str | None = None,
    selected_dates: list[str] | None = None,
    single_date_label: str | None = None,
) -> dict:
    """Симулирует POST /api/v1/eios/gradebook: сохраняет в электронный журнал ЭИОС
    выбранные даты (или указанную дату занятия для одноколоночной ведомости), не затирая прошлые даты."""
    active = df[df["В списке вуза"] == True].copy()  # noqa: E712
    all_date_cols = [c for c in df.columns if c not in _SYSTEM_COLS]
    if all_date_cols:
        target_dates = [c for c in selected_dates if c in all_date_cols] if selected_dates else all_date_cols
    else:
        target_dates = [single_date_label] if single_date_label else []

    conn_name = connector or EIOS_CONNECTORS[0]

    records = []
    for _, r in active.iterrows():
        dates_map: dict[str, str] = {}
        if all_date_cols:
            for c in target_dates:
                val = r[c]
                dates_map[c] = "" if pd.isna(val) else str(val).strip()
        elif single_date_label:
            rec_score = r.get("Балл с фото")
            abs_cnt = 0 if pd.isna(r.get("Пропуски")) else int(r.get("Пропуски"))
            if rec_score is not None and not pd.isna(rec_score):
                num = float(rec_score)
                dates_map[single_date_label] = str(int(num)) if num.is_integer() else f"{num:.1f}"
            elif abs_cnt > 0:
                dates_map[single_date_label] = "н"
            else:
                dates_map[single_date_label] = ""

        rec: dict[str, Any] = {
            "student": str(r["ФИО"]),
            "dates": dates_map,
            "score": None if pd.isna(r["Итоговый балл"]) else float(r["Итоговый балл"]),
            "absences": 0 if pd.isna(r["Пропуски"]) else int(r["Пропуски"]),
            "status": str(r["Статус зачёта"]),
        }
        records.append(rec)

    req_payload = {
        "connector": conn_name,
        "discipline": meta.get("discipline", "—"),
        "group": meta.get("group", "—"),
        "module": meta.get("module", "—"),
        "date_columns": target_dates,
        "records": records,
    }
    ts = db.now()
    with db.conn() as c:
        for rec in records:
            existing = c.execute(
                "SELECT dates_json FROM univ_gradebook WHERE discipline=? AND grp=? AND module=? AND student=?",
                (req_payload["discipline"], req_payload["group"], req_payload["module"], rec["student"]),
            ).fetchone()
            merged_dates: dict[str, str] = {}
            if existing and existing["dates_json"]:
                try:
                    loaded = json.loads(existing["dates_json"])
                    if isinstance(loaded, dict):
                        merged_dates.update({str(k): str(v) for k, v in loaded.items()})
                except Exception:
                    pass
            merged_dates.update(rec["dates"])

            c.execute(
                """
                INSERT INTO univ_gradebook(
                    discipline, grp, module, student, score, absences, status, source, synced_at, dates_json
                )
                VALUES (?,?,?,?,?,?,?,'api',?,?)
                ON CONFLICT(discipline, grp, module, student) DO UPDATE SET
                    score=excluded.score,
                    absences=excluded.absences,
                    status=excluded.status,
                    source='api',
                    synced_at=excluded.synced_at,
                    dates_json=excluded.dates_json
                """,
                (
                    req_payload["discipline"],
                    req_payload["group"],
                    req_payload["module"],
                    rec["student"],
                    rec["score"],
                    rec["absences"],
                    rec["status"],
                    ts,
                    json.dumps(merged_dates, ensure_ascii=False),
                ),
            )
        dates_info = f" · даты: {', '.join(target_dates)}" if target_dates else ""
        resp_payload = {
            "status": "ok",
            "connector": conn_name,
            "message": f"Оценки перенесены в «{conn_name}»{dates_info}",
            "synced_count": len(records),
            "date_columns": target_dates,
            "synced_at": ts,
        }
        c.execute(
            "INSERT INTO univ_requests(ts, method, path, request, response, status_code) VALUES (?,?,?,?,?,?)",
            (
                ts,
                "POST",
                "/api/v1/eios/gradebook",
                json.dumps(req_payload, ensure_ascii=False),
                json.dumps(resp_payload, ensure_ascii=False),
                200,
            ),
        )
    return resp_payload


def list_gradebook(group: str | None = None, selected_dates: list[str] | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Возвращает (DataFrame электронного журнала с колонками дат, полный список доступных дат)."""
    with db.conn() as c:
        if group:
            raw_rows = [dict(r) for r in c.execute(
                "SELECT discipline, grp, module, student, dates_json, score, absences, status, source, synced_at "
                "FROM univ_gradebook WHERE grp=? ORDER BY student ASC",
                (group,),
            )]
        else:
            raw_rows = [dict(r) for r in c.execute(
                "SELECT discipline, grp, module, student, dates_json, score, absences, status, source, synced_at "
                "FROM univ_gradebook ORDER BY grp ASC, student ASC"
            )]

    if not raw_rows:
        return pd.DataFrame(), []

    all_dates: list[str] = []
    parsed_dates_list: list[dict[str, str]] = []
    for r in raw_rows:
        dmap: dict[str, str] = {}
        if r.get("dates_json"):
            try:
                loaded = json.loads(r["dates_json"])
                if isinstance(loaded, dict):
                    for k, v in loaded.items():
                        ks = str(k).strip()
                        if ks:
                            dmap[ks] = str(v).strip()
                            if ks not in all_dates:
                                all_dates.append(ks)
            except Exception:
                pass
        parsed_dates_list.append(dmap)

    all_dates.sort(key=lambda s: tuple(reversed(s.split("."))) if len(s.split(".")) == 3 else (s,))
    visible_dates = [d for d in selected_dates if d in all_dates] if selected_dates is not None else list(all_dates)

    out_rows = []
    for r, dmap in zip(raw_rows, parsed_dates_list):
        row_out: dict[str, Any] = {
            "Группа": r["grp"],
            "Дисциплина": r["discipline"],
            "ФИО": r["student"],
        }
        for dcol in visible_dates:
            row_out[dcol] = dmap.get(dcol, "")
        row_out["Итог"] = r["score"]
        row_out["Пропуски"] = r["absences"]
        row_out["Статус"] = r["status"]
        row_out["Синхронизировано"] = r["synced_at"]
        out_rows.append(row_out)

    return pd.DataFrame(out_rows), all_dates


def clear_demo_gradebook() -> None:
    """Очищает песочницу ЭИОС (удобно перед демонстрацией «До / После»)."""
    with db.conn() as c:
        c.execute("DELETE FROM univ_gradebook")
        c.execute("DELETE FROM univ_requests")


def list_api_logs(limit: int = 10) -> list[dict]:
    with db.conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT ts, method, path, request, response, status_code "
            "FROM univ_requests ORDER BY id DESC LIMIT ?",
            (limit,),
        )]