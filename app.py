"""МРСфера — ИИ-ассистент оцифровки бумажных журналов модульно-рейтинговой системы (МРС)."""
from __future__ import annotations

import datetime
import html
import inspect
import json
import re

import pandas as pd
import streamlit as st

from core import config, db, export, llm, parsing, reconcile, univ_api
import ui_theme

st.set_page_config(
    page_title="МРСфера — Оцифровка журналов МРС",
    layout="wide",
    initial_sidebar_state="collapsed",
)

db.init()

MULTI_COL_OPTIONS = [
    "Среднее по занятиям (н = 0)",
    "Среднее по оценкам (без н)",
    "Сумма баллов",
]

RISK_RULE_OPTIONS = [
    "По каждому занятию (ниже порога по всем датам)",
    "По итоговому баллу",
]

WORK_MODE_OPTIONS = [
    "Перенос текущих занятий (только даты и пропуски)",
    "Контроль порога модуля (расчёт итога и зоны риска)",
]


def _parse_col_date(label: str) -> datetime.date:
    """Парсит заголовок столбца ('02.12', '02.12.2026', '2026-12-02') в datetime.date для календаря."""
    today = datetime.date.today()
    s = str(label).strip()
    m = re.match(r"^(\d{1,2})[./-](\d{1,2})(?:[./-](\d{2,4}))?$", s)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        yr_raw = m.group(3)
        year = today.year if not yr_raw else (2000 + int(yr_raw) if len(yr_raw) == 2 else int(yr_raw))
        try:
            return datetime.date(year, month, day)
        except ValueError:
            return today
    try:
        return datetime.date.fromisoformat(s[:10])
    except ValueError:
        return today


def _upgrade_date_columns(df: pd.DataFrame, default_year: int | None = None) -> pd.DataFrame:
    """Переводит короткие заголовки столбцов дат ('02.12') к полному формату 'ДД.ММ.ГГГГ'."""
    if df.empty or not hasattr(reconcile, "get_dynamic_columns") or not hasattr(reconcile, "normalize_date_label"):
        return df
    rename_map: dict[str, str] = {}
    used = set(df.columns)
    for col in reconcile.get_dynamic_columns(df):
        new_col = reconcile.normalize_date_label(col, default_year=default_year)
        if new_col != col and new_col not in used and new_col not in rename_map.values():
            rename_map[col] = new_col
            used.add(new_col)
    return df.rename(columns=rename_map) if rename_map else df


def _filter_date_cols_by_calendar(date_cols: list[str], cal_value) -> list[str]:
    """Фильтрует столбцы дат по выбранному в календаре дню или диапазону дат."""
    if isinstance(cal_value, datetime.date):
        start_d = end_d = cal_value
    elif isinstance(cal_value, (tuple, list)) and len(cal_value) > 0:
        start_d = cal_value[0]
        end_d = cal_value[1] if len(cal_value) > 1 and isinstance(cal_value[1], datetime.date) else start_d
        if not isinstance(start_d, datetime.date):
            return list(date_cols)
    else:
        return list(date_cols)
    if start_d > end_d:
        start_d, end_d = end_d, start_d
    return [c for c in date_cols if start_d <= _parse_col_date(c) <= end_d]


def _recalculate_safe(
    df: pd.DataFrame,
    meta: dict,
    cur_multi: str,
    cur_risk: str,
    active_date_cols: list[str] | None = None,
) -> pd.DataFrame:
    kwargs = dict(
        max_score=meta["max_score"],
        pass_threshold=meta["pass_threshold"],
        conf_threshold=meta["conf_threshold"],
        rounding_rule=meta["rounding"],
        multi_col_rule=cur_multi,
        risk_rule=cur_risk,
    )
    if "active_date_cols" in inspect.signature(reconcile.recalculate_table).parameters:
        kwargs["active_date_cols"] = active_date_cols
    return reconcile.recalculate_table(df, **kwargs)


def _inject_design_system() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --mr-accent: #2563EB;
            --mr-accent-hover: #1D4ED8;
            --mr-accent-soft: rgba(37, 99, 235, 0.11);
            --mr-accent-border: rgba(37, 99, 235, 0.30);
            --mr-border: rgba(148, 163, 184, 0.20);
            --mr-border-strong: rgba(148, 163, 184, 0.36);
            --mr-surface: var(--secondary-background-color);
            --mr-bg: var(--background-color);
            --mr-text: var(--text-color);
            --mr-ok: #10B981;
            --mr-ok-soft: rgba(16, 185, 129, 0.12);
            --mr-warn: #F59E0B;
            --mr-warn-soft: rgba(245, 158, 11, 0.12);
            --mr-err: #EF4444;
            --mr-err-soft: rgba(239, 68, 68, 0.12);
            --mr-radius-lg: 16px;
            --mr-radius-md: 12px;
            --mr-radius-sm: 9px;
        }

        html, body, [class*="css"], .stApp {
            font-family: 'Manrope', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        code, pre, .mono {
            font-family: 'JetBrains Mono', monospace !important;
        }

        #MainMenu { visibility: hidden; }
        footer { visibility: hidden; }
        header[data-testid="stHeader"] { background: transparent; }

        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 3.2rem;
            max-width: 1360px;
        }

        .mr-hero {
            position: relative;
            overflow: hidden;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1.25rem;
            padding: 1.2rem 1.45rem;
            border: 1px solid var(--mr-border);
            border-radius: var(--mr-radius-lg);
            background: linear-gradient(
                135deg,
                rgba(37, 99, 235, 0.08) 0%,
                var(--mr-surface) 48%,
                var(--mr-surface) 100%
            );
            box-shadow: 0 6px 24px rgba(15, 23, 42, 0.05);
            margin-bottom: 0.85rem;
        }
        .mr-hero-left { display: flex; align-items: center; gap: 1rem; min-width: 0; }
        .mr-logo {
            width: 46px;
            height: 46px;
            border-radius: 13px;
            background: linear-gradient(135deg, #1E40AF 0%, #2563EB 55%, #3B82F6 100%);
            color: #FFFFFF;
            font-weight: 800;
            font-size: 1rem;
            letter-spacing: 0.02em;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
            box-shadow: 0 6px 16px rgba(37, 99, 235, 0.30);
        }
        .mr-title-row { display: flex; align-items: center; gap: 0.55rem; flex-wrap: wrap; }
        .mr-title { font-size: 1.28rem; font-weight: 800; letter-spacing: -0.025em; line-height: 1.2; margin: 0; }
        .mr-subtitle {
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.4rem;
            font-size: 0.84rem;
            opacity: 0.78;
            margin-top: 0.25rem;
        }
        .mr-meta-chip {
            display: inline-flex;
            align-items: center;
            padding: 0.14rem 0.52rem;
            border-radius: 6px;
            background: rgba(148, 163, 184, 0.12);
            font-weight: 600;
            font-size: 0.77rem;
        }
        .mr-hero-right { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; justify-content: flex-end; }
        .mr-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            padding: 0.38rem 0.82rem;
            border-radius: 999px;
            font-size: 0.77rem;
            font-weight: 600;
            border: 1px solid var(--mr-border);
            background: rgba(148, 163, 184, 0.08);
            white-space: nowrap;
        }
        .mr-pill-ro { border-color: rgba(245, 158, 11, 0.38); background: var(--mr-warn-soft); color: #F59E0B; }
        .mr-dot { width: 7px; height: 7px; border-radius: 50%; display: inline-block; }
        .mr-dot-ok { background: var(--mr-ok); box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.22); }
        .mr-dot-warn { background: var(--mr-warn); box-shadow: 0 0 0 3px rgba(245, 158, 11, 0.22); }

        .mr-stepper {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.55rem;
            margin-bottom: 1.1rem;
        }
        @media (max-width: 900px) {
            .mr-stepper { grid-template-columns: repeat(2, minmax(0, 1fr)); }
            .mr-hero { flex-direction: column; align-items: flex-start; }
            .mr-hero-right { justify-content: flex-start; }
        }
        .mr-step {
            display: flex;
            align-items: center;
            gap: 0.6rem;
            padding: 0.58rem 0.8rem;
            border-radius: 11px;
            border: 1px solid var(--mr-border);
            background: var(--mr-surface);
            font-size: 0.8rem;
        }
        .mr-step-done {
            border-color: rgba(16, 185, 129, 0.34);
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.09), var(--mr-surface));
        }
        .mr-step-active {
            border-color: var(--mr-accent-border);
            background: linear-gradient(135deg, var(--mr-accent-soft), var(--mr-surface));
        }
        .mr-step-num {
            width: 22px;
            height: 22px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 0.72rem;
            font-weight: 700;
            flex-shrink: 0;
            background: rgba(148, 163, 184, 0.18);
        }
        .mr-step-done .mr-step-num { background: var(--mr-ok); color: #FFFFFF; }
        .mr-step-active .mr-step-num { background: var(--mr-accent); color: #FFFFFF; }
        .mr-step-label { font-weight: 600; line-height: 1.2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .mr-step-meta { font-size: 0.71rem; opacity: 0.68; line-height: 1.15; }

        .stTabs [data-baseweb="tab-list"] {
            gap: 0.4rem;
            border-bottom: 1px solid var(--mr-border);
            padding-bottom: 0.35rem;
            margin-bottom: 1.1rem;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: var(--mr-radius-sm);
            padding: 0.52rem 1rem;
            font-weight: 600;
            font-size: 0.87rem;
            border: 1px solid transparent;
        }
        .stTabs [aria-selected="true"] {
            background: var(--mr-accent-soft) !important;
            border-color: var(--mr-accent-border) !important;
            color: var(--mr-accent) !important;
        }

        .mr-card {
            border: 1px solid var(--mr-border);
            border-radius: var(--mr-radius-md);
            padding: 1.05rem 1.2rem;
            background: var(--mr-surface);
            margin-bottom: 0.85rem;
        }
        .mr-card-head { display: flex; align-items: center; justify-content: space-between; gap: 0.6rem; margin-bottom: 0.3rem; }
        .mr-card-title { font-size: 0.96rem; font-weight: 700; margin: 0; letter-spacing: -0.01em; }
        .mr-card-desc { font-size: 0.82rem; opacity: 0.74; margin: 0; line-height: 1.45; }
        .mr-badge {
            display: inline-flex;
            align-items: center;
            padding: 0.18rem 0.58rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 700;
            white-space: nowrap;
        }
        .mr-badge-ok { background: var(--mr-ok-soft); color: var(--mr-ok); border: 1px solid rgba(16, 185, 129, 0.28); }
        .mr-badge-warn { background: var(--mr-warn-soft); color: var(--mr-warn); border: 1px solid rgba(245, 158, 11, 0.30); }
        .mr-badge-err { background: var(--mr-err-soft); color: var(--mr-err); border: 1px solid rgba(239, 68, 68, 0.30); }
        .mr-badge-wait { background: rgba(148, 163, 184, 0.12); opacity: 0.8; border: 1px solid var(--mr-border); }
        .mr-badge-blue { background: var(--mr-accent-soft); color: var(--mr-accent); border: 1px solid var(--mr-accent-border); }

        .mr-risk-alert {
            border: 1px solid rgba(245, 158, 11, 0.36);
            border-left: 4px solid var(--mr-warn);
            border-radius: var(--mr-radius-md);
            padding: 0.9rem 1.1rem;
            background: linear-gradient(135deg, rgba(245, 158, 11, 0.09), var(--mr-surface));
            margin-bottom: 0.9rem;
        }
        .mr-risk-title { font-size: 0.88rem; font-weight: 700; margin-bottom: 0.45rem; }
        .mr-risk-chips { display: flex; flex-wrap: wrap; gap: 0.45rem; }
        .mr-risk-chip {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            padding: 0.3rem 0.65rem;
            border-radius: 8px;
            font-size: 0.79rem;
            font-weight: 600;
            border: 1px solid var(--mr-border);
            background: var(--mr-surface);
        }

        .mr-eios-banner {
            border-radius: var(--mr-radius-md);
            border: 1px solid var(--mr-accent-border);
            background: linear-gradient(135deg, rgba(37, 99, 235, 0.10), var(--mr-surface));
            padding: 0.95rem 1.15rem;
            margin-bottom: 0.9rem;
        }
        .mr-eios-head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 0.5rem; margin-bottom: 0.35rem; }
        .mr-eios-title { font-size: 1rem; font-weight: 800; margin: 0; }

        .mr-kpi-grid {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.75rem;
            margin-bottom: 0.9rem;
        }
        .mr-kpi-grid-4 { grid-template-columns: repeat(4, minmax(0, 1fr)); }
        @media (max-width: 900px) { .mr-kpi-grid, .mr-kpi-grid-4 { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
        .mr-kpi {
            border: 1px solid var(--mr-border);
            border-radius: var(--mr-radius-md);
            padding: 0.9rem 1.05rem;
            background: var(--mr-surface);
        }
        .mr-kpi-label { font-size: 0.74rem; font-weight: 700; opacity: 0.68; text-transform: uppercase; letter-spacing: 0.045em; margin-bottom: 0.35rem; }
        .mr-kpi-value { font-size: 1.62rem; font-weight: 800; letter-spacing: -0.025em; line-height: 1.1; }
        .mr-kpi-sub { font-size: 0.76rem; opacity: 0.70; margin-top: 0.32rem; }
        .mr-kpi-ok { border-top: 3px solid var(--mr-ok); }
        .mr-kpi-warn { border-top: 3px solid var(--mr-warn); }
        .mr-kpi-err { border-top: 3px solid var(--mr-err); }
        .mr-kpi-blue { border-top: 3px solid var(--mr-accent); }

        .mr-dist-card {
            border: 1px solid var(--mr-border);
            border-radius: var(--mr-radius-md);
            padding: 0.78rem 1.05rem;
            background: var(--mr-surface);
            margin-bottom: 0.95rem;
        }
        .mr-dist-top { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 0.5rem; font-size: 0.79rem; margin-bottom: 0.48rem; }
        .mr-dist-legend { display: flex; align-items: center; gap: 0.9rem; flex-wrap: wrap; font-weight: 600; }
        .mr-legend-item { display: inline-flex; align-items: center; gap: 0.35rem; }
        .mr-bar-track { width: 100%; height: 9px; border-radius: 999px; background: rgba(148, 163, 184, 0.16); overflow: hidden; display: flex; }
        .mr-bar-ok { background: var(--mr-ok); height: 100%; }
        .mr-bar-warn { background: var(--mr-warn); height: 100%; }
        .mr-bar-err { background: var(--mr-err); height: 100%; }

        .mr-empty {
            border: 1px dashed var(--mr-border-strong);
            border-radius: var(--mr-radius-lg);
            padding: 2.6rem 1.6rem;
            text-align: center;
            background: rgba(148, 163, 184, 0.03);
            margin: 0.85rem 0;
        }
        .mr-empty-icon {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            margin: 0 auto 0.75rem auto;
            display: flex;
            align-items: center;
            justify-content: center;
            background: var(--mr-accent-soft);
            color: var(--mr-accent);
            font-size: 1.15rem;
            font-weight: 800;
        }
        .mr-empty-title { font-size: 1.02rem; font-weight: 700; margin-bottom: 0.35rem; }
        .mr-empty-text { font-size: 0.86rem; opacity: 0.72; max-width: 480px; margin: 0 auto; line-height: 1.5; }

        .mr-privacy-banner {
            border-radius: var(--mr-radius-md);
            border: 1px solid rgba(16, 185, 129, 0.32);
            background: linear-gradient(135deg, rgba(16, 185, 129, 0.10), rgba(16, 185, 129, 0.03));
            padding: 0.95rem 1.15rem;
            margin-bottom: 1rem;
        }
        .mr-privacy-title { font-size: 0.9rem; font-weight: 700; margin-bottom: 0.3rem; display: flex; align-items: center; gap: 0.45rem; }
        .mr-privacy-desc { font-size: 0.83rem; opacity: 0.86; line-height: 1.45; margin-bottom: 0.65rem; }
        .mr-privacy-flow { display: flex; align-items: center; flex-wrap: wrap; gap: 0.45rem; font-size: 0.76rem; font-weight: 600; }
        .mr-flow-node { padding: 0.25rem 0.6rem; border-radius: 7px; background: var(--mr-surface); border: 1px solid var(--mr-border); }
        .mr-flow-arrow { opacity: 0.55; font-weight: 700; }

        .mr-action-bar {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.75rem;
            padding: 0.85rem 1.1rem;
            border-radius: var(--mr-radius-md);
            border: 1px solid var(--mr-border);
            background: var(--mr-surface);
            margin: 0.75rem 0;
            font-size: 0.84rem;
        }

        .stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 600; padding: 0.52rem 1.05rem; }
        .stButton > button[kind="primary"] { box-shadow: 0 4px 14px rgba(37, 99, 235, 0.22); }
        div[data-testid="stFileUploader"] section { border-radius: var(--mr-radius-md); border: 1px dashed var(--mr-border-strong); padding: 0.85rem; }

        section[data-testid="stSidebar"] .block-container { padding-top: 1.1rem; }
        .mr-sb-heading { font-size: 0.73rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; opacity: 0.62; margin: 0.2rem 0 0.55rem 0; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _load_catalog() -> list[dict]:
    cat_path = config.SAMPLES_DIR / "catalog.json"
    if cat_path.exists():
        return json.loads(cat_path.read_text(encoding="utf-8"))
    return []


def _init_session() -> str:
    params = st.query_params
    token = params.get("share")
    if token:
        sid = db.session_by_token(token)
        if sid:
            st.session_state["session_id"] = sid
            st.session_state["read_only_share"] = True
            return sid

    sid = st.session_state.get("session_id")
    if not sid or not db.session_exists(sid):
        sid = db.create_session()
        st.session_state["session_id"] = sid
        st.session_state["read_only_share"] = False
    return sid


def _restore_latest_version(sid: str) -> None:
    if st.session_state.get("restored_sid") == sid:
        return
    st.session_state["restored_sid"] = sid
    payload = db.load_version(sid)
    if not payload:
        return
    if "meta" in payload:
        st.session_state["meta"] = payload["meta"]
    if "table" in payload:
        restored_df = pd.DataFrame(payload["table"])
        meta_year = _parse_col_date(
            payload.get("meta", {}).get("lesson_date", datetime.date.today().isoformat())
        ).year
        st.session_state["table_df"] = _upgrade_date_columns(restored_df, default_year=meta_year)
    if "ai_summary" in payload:
        st.session_state["ai_summary"] = payload["ai_summary"]
    if "mapping_table" in payload:
        st.session_state["mapping_table"] = payload["mapping_table"]


def _current_meta() -> dict:
    return st.session_state.get(
        "meta",
        {
            "discipline": "Математический анализ",
            "group": "ПИ-21",
            "module": "Модуль 1",
            "max_score": 100,
            "pass_threshold": 50,
            "conf_threshold": 0.75,
            "rounding": "Математическое",
            "multi_col_rule": MULTI_COL_OPTIONS[0],
            "risk_rule": RISK_RULE_OPTIONS[0],
            "lesson_date": datetime.date.today().isoformat(),
            "calc_module_status": False,
        },
    )


def _norm_multi_col_option(val: str | None) -> str:
    if val in MULTI_COL_OPTIONS:
        return val
    if val == "Сумма":
        return "Сумма баллов"
    if val == "Среднее":
        return "Среднее по оценкам (без н)"
    return MULTI_COL_OPTIONS[0]


def _norm_risk_option(val: str | None) -> str:
    return val if val in RISK_RULE_OPTIONS else RISK_RULE_OPTIONS[0]


def _check_photo_mismatch(df: pd.DataFrame) -> str | None:
    if df.empty or "В списке вуза" not in df.columns or "На фото" not in df.columns:
        return None
    in_ref = df[df["В списке вуза"] == True]  # noqa: E712
    if in_ref.empty:
        return None
    matched = int((in_ref["На фото"] == True).sum())  # noqa: E712
    total_ref = len(in_ref)
    if matched / total_ref < 0.5:
        return (
            f"Совпало только {matched} из {total_ref} студентов списка группы. "
            "Возможно, загружено фото другой группы или постороннее изображение."
        )
    return None


def _save_snapshot(sid: str, source: str, comment: str) -> int:
    df = st.session_state.get("table_df")
    payload = {
        "meta": _current_meta(),
        "table": df.to_dict(orient="records") if df is not None else [],
        "ai_summary": st.session_state.get("ai_summary", ""),
        "mapping_table": st.session_state.get("mapping_table", []),
    }
    return db.save_version(sid, payload, source, comment)


def _render_empty_state(title: str, text: str, icon: str = "◈") -> None:
    st.markdown(
        f'<div class="mr-empty">'
        f'<div class="mr-empty-icon">{html.escape(icon)}</div>'
        f'<div class="mr-empty-title">{html.escape(title)}</div>'
        f'<div class="mr-empty-text">{html.escape(text)}</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_stepper(
    has_group: bool,
    has_image: bool,
    has_table: bool,
    has_ai: bool,
    version_count: int,
) -> None:
    steps = [
        ("Список вуза", "Загружен" if has_group else "ЭИОС / файл", has_group, not has_group),
        ("Скан журнала", "Загружен" if has_image else "Ожидает фото", has_image, has_group and not has_image),
        ("Сверка и OCR", f"Версий: {version_count}" if has_table else "Не выполнена", has_table, has_group and has_image and not has_table),
        ("ИИ-аналитика", "Сформирована" if has_ai else "Опционально", has_ai, has_table and not has_ai),
        ("ЭИОС и экспорт", "Готов к переносу" if has_table else "После сверки", False, has_table and has_ai),
    ]
    items_html = []
    for idx, (label, sub, done, active) in enumerate(steps, start=1):
        cls = "mr-step-done" if done else ("mr-step-active" if active else "")
        mark = "✓" if done else str(idx)
        items_html.append(
            f'<div class="mr-step {cls}">'
            f'<span class="mr-step-num">{mark}</span>'
            f'<div style="min-width:0;">'
            f'<div class="mr-step-label">{html.escape(label)}</div>'
            f'<div class="mr-step-meta">{html.escape(sub)}</div>'
            f"</div>"
            f"</div>"
        )
    st.markdown(f'<div class="mr-stepper">{"".join(items_html)}</div>', unsafe_allow_html=True)


def _render_distribution_bar(stats: dict) -> None:
    total_eval = max(1, stats["passed"] + stats["risk"] + stats["failed"])
    p_ok = round(stats["passed"] / total_eval * 100, 1)
    p_warn = round(stats["risk"] / total_eval * 100, 1)
    p_err = max(0.0, round(100.0 - p_ok - p_warn, 1))
    st.markdown(
        f'<div class="mr-dist-card">'
        f'<div class="mr-dist-top">'
        f'<span style="font-weight:700;opacity:0.82;">Предварительная оценка по порогу модуля (официальный зачёт выставляет ЭИОС)</span>'
        f'<div class="mr-dist-legend">'
        f'<span class="mr-legend-item"><span class="mr-dot" style="background:var(--mr-ok)"></span>Выше порога: {stats["passed"]} ({p_ok}%)</span>'
        f'<span class="mr-legend-item"><span class="mr-dot" style="background:var(--mr-warn)"></span>Зона риска: {stats["risk"]} ({p_warn}%)</span>'
        f'<span class="mr-legend-item"><span class="mr-dot" style="background:var(--mr-err)"></span>Ниже порога: {stats["failed"]} ({p_err}%)</span>'
        f"</div>"
        f"</div>"
        f'<div class="mr-bar-track">'
        f'<div class="mr-bar-ok" style="width:{p_ok}%"></div>'
        f'<div class="mr-bar-warn" style="width:{p_warn}%"></div>'
        f'<div class="mr-bar-err" style="width:{p_err}%"></div>'
        f"</div>"
        f"</div>",
        unsafe_allow_html=True,
    )


def _style_underperformers(
    df: pd.DataFrame,
    status_col: str = "Статус зачёта",
    only_full_absences: bool = False,
    lesson_count: int = 0,
):
    """Подсвечивает строки прямо в таблице:
    - в режиме переноса текущих дат (only_full_absences=True): только при пропуске всех занятий;
    - в режиме контроля порога модуля: «Незачёт» красным, «Зона риска» янтарным."""
    def _row_style(row: pd.Series) -> list[str]:
        if "В списке вуза" in row.index and not bool(row.get("В списке вуза", True)):
            return [""] * len(row.index)

        if only_full_absences:
            abs_raw = row.get("Пропуски")
            try:
                abs_cnt = 0 if abs_raw is None or pd.isna(abs_raw) else int(abs_raw)
            except (TypeError, ValueError):
                abs_cnt = 0
            if lesson_count > 0 and abs_cnt >= lesson_count:
                base_bg = "background-color: rgba(239, 68, 68, 0.18);"
                strong_bg = "background-color: rgba(239, 68, 68, 0.30); font-weight: 700;"
                return [strong_bg if col in ("ФИО", "Пропуски") else base_bg for col in row.index]
            return [""] * len(row.index)

        status = str(row.get(status_col, ""))
        if status == "Незачёт":
            base_bg = "background-color: rgba(239, 68, 68, 0.18);"
            strong_bg = "background-color: rgba(239, 68, 68, 0.30); font-weight: 700;"
        elif status == "Зона риска":
            base_bg = "background-color: rgba(245, 158, 11, 0.18);"
            strong_bg = "background-color: rgba(245, 158, 11, 0.30); font-weight: 700;"
        else:
            return [""] * len(row.index)
        return [strong_bg if col in ("ФИО", status_col) else base_bg for col in row.index]

    return df.style.apply(_row_style, axis=1)


_inject_design_system()
ui_theme.apply_edtech_theme()
sid = _init_session()
if not st.session_state.get("eios_cleared") and hasattr(univ_api, "seed_demo_gradebook"):
    univ_api.seed_demo_gradebook(force=False)
_restore_latest_version(sid)
read_only = bool(st.session_state.get("read_only_share", False))
catalog = _load_catalog()

# ---------- Боковая панель ----------
with st.sidebar:
    st.markdown('<div class="mr-sb-heading">Параметры дисциплины</div>', unsafe_allow_html=True)
    meta = _current_meta()
    discipline = st.text_input("Дисциплина", value=meta["discipline"], disabled=read_only)
    col_sb1, col_sb2 = st.columns(2)
    with col_sb1:
        group_name = st.text_input("Группа", value=meta["group"], disabled=read_only)
    with col_sb2:
        module_name = st.text_input("Модуль", value=meta["module"], disabled=read_only)

    default_lesson_date = _parse_col_date(meta.get("lesson_date", datetime.date.today().isoformat()))
    lesson_date = st.date_input(
        "Дата занятия (для 1 столбца)",
        value=default_lesson_date,
        format="DD.MM.YYYY",
        disabled=read_only,
        help="Используется, если на фото журнала один столбец без дат в шапке.",
    )

    st.divider()
    st.markdown('<div class="mr-sb-heading">Правила расчёта и OCR</div>', unsafe_allow_html=True)
    col_sb3, col_sb4 = st.columns(2)
    with col_sb3:
        max_score = st.number_input(
            "Макс. балл",
            min_value=10,
            max_value=200,
            value=int(meta["max_score"]),
            disabled=read_only,
        )
    with col_sb4:
        pass_threshold = st.number_input(
            "Порог балла",
            min_value=1,
            max_value=200,
            value=int(meta["pass_threshold"]),
            disabled=read_only,
            help="Порог зачёта за модуль или пороговый балл на каждом занятии.",
        )

    conf_threshold = st.slider(
        "Порог уверенности OCR",
        min_value=0.50,
        max_value=0.95,
        value=float(meta["conf_threshold"]),
        step=0.05,
        disabled=read_only,
    )
    rounding = st.selectbox(
        "Округление итогового балла",
        options=["Математическое", "В пользу студента"],
        index=0 if meta.get("rounding", "Математическое") == "Математическое" else 1,
        disabled=read_only,
    )

    cur_multi = _norm_multi_col_option(meta.get("multi_col_rule"))
    multi_col_rule = st.selectbox(
        "Расчёт по нескольким датам",
        options=MULTI_COL_OPTIONS,
        index=MULTI_COL_OPTIONS.index(cur_multi),
        disabled=read_only,
    )

    cur_risk = _norm_risk_option(meta.get("risk_rule"))
    risk_rule = st.selectbox(
        "Проверка порога риска",
        options=RISK_RULE_OPTIONS,
        index=RISK_RULE_OPTIONS.index(cur_risk),
        disabled=read_only,
    )

    st.session_state["meta"] = {
        "discipline": discipline,
        "group": group_name,
        "module": module_name,
        "max_score": int(max_score),
        "pass_threshold": int(pass_threshold),
        "conf_threshold": float(conf_threshold),
        "rounding": rounding,
        "multi_col_rule": multi_col_rule,
        "risk_rule": risk_rule,
        "lesson_date": lesson_date.isoformat(),
        "calc_module_status": bool(meta.get("calc_module_status", False)),
    }

    st.divider()
    st.markdown('<div class="mr-sb-heading">Сессия и доступ</div>', unsafe_allow_html=True)
    used_calls = db.llm_calls_used(sid)
    limit_calls = max(1, config.LLM_LIMIT_PER_SESSION)
    st.caption(f"Квота ИИ в сессии: **{used_calls} из {limit_calls}**")
    st.progress(min(1.0, used_calls / limit_calls))

    token = db.share_token(sid)
    base_url = config.APP_BASE_URL
    try:
        headers = st.context.headers
        host = headers.get("x-forwarded-host") or headers.get("host")
        if host and (not base_url or "localhost" in base_url or "127.0.0.1" in base_url):
            proto = headers.get("x-forwarded-proto") or (
                "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
            )
            base_url = f"{proto}://{host}"
    except Exception:
        pass
    share_url = f"{base_url.rstrip('/')}/?share={token}"
    with st.expander("Гостевая ссылка (только чтение)", expanded=read_only):
        st.caption("Передайте ссылку коллеге или в деканат для просмотра актуальной версии:")
        st.code(share_url, language=None)

    if st.button("Начать новую сессию", use_container_width=True):
        st.query_params.clear()
        new_sid = db.create_session()
        st.session_state.clear()
        st.session_state["session_id"] = new_sid
        st.session_state["restored_sid"] = new_sid
        st.rerun()

# ---------- Шапка продукта ----------
active_meta = _current_meta()
is_gigachat = config.llm_mode() == "gigachat"
versions_now = db.list_versions(sid)

ui_theme.render_edtech_hero(
    active_meta,
    is_gigachat=is_gigachat,
    version_no=(versions_now[0]["version_no"] if versions_now else None),
    read_only=read_only,
)

has_group = "group_df" in st.session_state
has_image = "image_bytes" in st.session_state
has_table = "table_df" in st.session_state
has_ai = bool(st.session_state.get("ai_summary"))

ui_theme.render_edtech_stepper(
    has_group=has_group or has_table,
    has_image=has_image or has_table,
    has_table=has_table,
    has_ai=has_ai,
    version_count=len(versions_now),
)

TAB_NAMES = [
    "1. Загрузка и сверка",
    "2. Ведомость",
    "3. Аналитика и ФЗ-152",
    "4. ЭИОС и экспорт",
    "5. Версии и аудит",
]


def _go_tab(idx: int, success_msg: str | None = None) -> None:
    """Переключает активный раздел и перерисовывает экран."""
    st.session_state["_nav_target"] = TAB_NAMES[idx]
    if success_msg:
        st.session_state["_flash_success"] = success_msg
    st.rerun()


if "_nav_target" in st.session_state:
    st.session_state["active_tab"] = st.session_state.pop("_nav_target")
elif "active_tab" not in st.session_state:
    st.session_state["active_tab"] = TAB_NAMES[1] if (read_only and "table_df" in st.session_state) else TAB_NAMES[0]

with st.container(key="ed_nav_bar"):
    active_tab = st.radio(
        "Раздел",
        options=TAB_NAMES,
        horizontal=True,
        label_visibility="collapsed",
        key="active_tab",
    )

if "_flash_success" in st.session_state:
    st.success(st.session_state.pop("_flash_success"))

# ---------- Вкладка 1: Загрузка и сверка ----------
if active_tab == TAB_NAMES[0]:
    if catalog and not read_only:
        with st.expander("Быстрый старт на встроенных примерах", expanded=False):
            sample_titles = {s["title"]: s for s in catalog}
            sc1, sc2 = st.columns([3, 1], vertical_alignment="bottom")
            with sc1:
                chosen_title = st.selectbox(
                    "Выберите демонстрационный комплект (список деканата + фото журнала)",
                    list(sample_titles.keys()),
                )
            with sc2:
                if st.button("Подставить пример", type="secondary", use_container_width=True):
                    s = sample_titles[chosen_title]
                    sid_name = s["id"]
                    grp_path = config.SAMPLES_DIR / f"{sid_name}_group.xlsx"
                    img_path = config.SAMPLES_DIR / f"{sid_name}.jpg"
                    try:
                        group_df, _, _ = univ_api.fetch_group_api(sid_name, connector=univ_api.EIOS_CONNECTORS[0])
                        parse_desc = f"Демо-комплект · {univ_api.EIOS_CONNECTORS[0]}"
                    except Exception:
                        group_df, parse_desc = parsing.parse_group_list(grp_path.name, grp_path.read_bytes())
                    st.session_state["group_df"] = group_df
                    st.session_state["group_parse_desc"] = parse_desc
                    st.session_state["image_bytes"] = img_path.read_bytes()
                    st.session_state["image_name"] = img_path.name
                    st.session_state["sample_id"] = sid_name
                    st.session_state["meta"] = {
                        "discipline": s["discipline"],
                        "group": s["group"],
                        "module": s["module"],
                        "max_score": s["max_score"],
                        "pass_threshold": s["pass_threshold"],
                        "conf_threshold": float(conf_threshold),
                        "rounding": rounding,
                        "multi_col_rule": multi_col_rule,
                        "risk_rule": risk_rule,
                        "lesson_date": lesson_date.isoformat(),
                    }
                    st.rerun()

    col_left, col_right = st.columns(2, gap="large")

    with col_left:
        grp_badge = (
            f'<span class="mr-badge mr-badge-ok">✓ {len(st.session_state["group_df"])} студ.</span>'
            if "group_df" in st.session_state
            else '<span class="mr-badge mr-badge-wait">Шаг 1 · Выберите источник</span>'
        )
        st.markdown(
            f'<div class="mr-card">'
            f'<div class="mr-card-head">'
            f'<div class="mr-card-title">1. Список группы (ЭИОС вуза или файл)</div>'
            f"{grp_badge}"
            f"</div>"
            f'<p class="mr-card-desc">Загрузите список группы напрямую из ЭИОС вуза или из файла деканата (XLSX, CSV, PDF, DOCX, PPTX, TXT).</p>'
            f"</div>",
            unsafe_allow_html=True,
        )

        if not read_only:
            src_mode = st.radio(
                "Источник списка группы",
                options=["Из ЭИОС вуза", "Из файла деканата"],
                horizontal=True,
                label_visibility="collapsed",
                key="group_source_mode",
            )

            if src_mode.startswith("Из ЭИОС"):
                eios_groups = univ_api.list_eios_groups()
                if eios_groups:
                    connector_1 = univ_api.EIOS_CONNECTORS[0]
                    st.session_state["eios_connector"] = connector_1
                    eios_map = {g["label"]: g for g in eios_groups}
                    ec1, ec2 = st.columns([2.2, 1], vertical_alignment="bottom")
                    with ec1:
                        chosen_eios = st.selectbox(
                            "Учебная группа в ЭИОС",
                            list(eios_map.keys()),
                            key="eios_group_select",
                        )
                    with ec2:
                        if st.button("Загрузить из ЭИОС", type="secondary", use_container_width=True, key="btn_eios_get"):
                            g_item = eios_map[chosen_eios]
                            gdf, gmeta, resp = univ_api.fetch_group_api(g_item["id"], connector=connector_1)
                            st.session_state["group_df"] = gdf
                            st.session_state["group_parse_desc"] = (
                                f"{connector_1} · группа {gmeta['group']}"
                            )
                            st.session_state["sample_id"] = None
                            st.session_state["eios_get_notice"] = (
                                f"Список группы {gmeta['group']} загружен из «{connector_1}» · "
                                f"студентов: {resp['students_count']}"
                            )
                            st.session_state["meta"] = {
                                "discipline": gmeta["discipline"],
                                "group": gmeta["group"],
                                "module": gmeta["module"],
                                "max_score": gmeta["max_score"],
                                "pass_threshold": gmeta["pass_threshold"],
                                "conf_threshold": float(conf_threshold),
                                "rounding": rounding,
                                "multi_col_rule": multi_col_rule,
                                "risk_rule": risk_rule,
                                "lesson_date": lesson_date.isoformat(),
                            }
                            st.rerun()
            else:
                group_file = st.file_uploader(
                    "Загрузить список группы",
                    type=["xlsx", "xls", "csv", "txt", "docx", "pdf", "pptx"],
                    disabled=read_only,
                    label_visibility="collapsed",
                )
                if group_file is not None:
                    try:
                        gdf, desc = parsing.parse_group_list(group_file.name, group_file.getvalue())
                        st.session_state["group_df"] = gdf
                        st.session_state["group_parse_desc"] = desc
                        st.session_state["sample_id"] = None
                    except parsing.ParseError as exc:
                        st.error(f"Ошибка разбора файла: {exc}")

        if st.session_state.get("eios_get_notice"):
            st.success(st.session_state.pop("eios_get_notice"))

        if "group_df" in st.session_state:
            st.caption(
                f"Источник: **{st.session_state.get('group_parse_desc', '—')}** · "
                f"студентов в эталонном списке: **{len(st.session_state['group_df'])}**"
            )
            st.dataframe(
                st.session_state["group_df"],
                use_container_width=True,
                hide_index=True,
                height=290,
            )

    with col_right:
        img_badge = (
            f'<span class="mr-badge mr-badge-ok">✓ {html.escape(st.session_state.get("image_name", "Снимок"))}</span>'
            if "image_bytes" in st.session_state
            else '<span class="mr-badge mr-badge-wait">Шаг 2 · Ожидает фото</span>'
        )
        st.markdown(
            f'<div class="mr-card">'
            f'<div class="mr-card-head">'
            f'<div class="mr-card-title">2. Фото или скан бумажного журнала</div>'
            f"{img_badge}"
            f"</div>"
            f'<p class="mr-card-desc">На телефоне нажмите Upload → Снять фото (откроется основная задняя камера), на ПК — выберите файл (JPG/PNG).</p>'
            f"</div>",
            unsafe_allow_html=True,
        )
        img_file = st.file_uploader(
            "Загрузить фото журнала",
            type=["jpg", "jpeg", "png"],
            disabled=read_only,
            label_visibility="collapsed",
        )
        if img_file is not None:
            img_sig = (img_file.name, img_file.size)
            if st.session_state.get("_uploaded_img_sig") != img_sig:
                st.session_state["_uploaded_img_sig"] = img_sig
                raw_bytes = img_file.getvalue()
                if hasattr(llm, "normalize_image_orientation"):
                    raw_bytes = llm.normalize_image_orientation(raw_bytes)
                st.session_state["image_bytes"] = raw_bytes
                st.session_state["image_name"] = img_file.name
                st.session_state["sample_id"] = None

        if "image_bytes" in st.session_state:
            st.image(
                st.session_state["image_bytes"],
                caption=f"Загруженный лист: {st.session_state.get('image_name', 'Журнал')}",
                use_container_width=True,
            )
            if hasattr(llm, "assess_image_quality"):
                qual = llm.assess_image_quality(st.session_state["image_bytes"])
                if qual["warnings"]:
                    st.warning("Обратите внимание на качество фото:\n- " + "\n- ".join(qual["warnings"]))
                else:
                    st.caption(f"Качество фото: {qual['width']}×{qual['height']} px · подходит для распознавания.")
            st.checkbox(
                "Автоулучшение чёткости и контраста перед распознаванием",
                value=True,
                disabled=read_only,
                key="enhance_photo_ocr",
                help="Усиливает контраст ручки на бумаге и резкость цифр с сохранением исходной ориентации снимка.",
            )

    can_run = ("group_df" in st.session_state) and ("image_bytes" in st.session_state) and not read_only
    readiness_hint = (
        "Оба источника готовы — можно запускать OCR-распознавание и сверку со списком вуза."
        if can_run
        else (
            "Сессия открыта по гостевой ссылке (режим только для чтения)."
            if read_only
            else "Загрузите список группы (из ЭИОС или из файла) и фото журнала, чтобы начать сверку."
        )
    )
    st.markdown(
        f'<div class="mr-action-bar">'
        f'<span>{html.escape(readiness_hint)}</span>'
        f'<span class="mono" style="font-size:0.78rem;opacity:0.72;">'
        f'OCR ≥ {int(active_meta["conf_threshold"] * 100)}% · '
        f'{html.escape(_norm_multi_col_option(active_meta.get("multi_col_rule")))}'
        f"</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    if st.button(
        "Распознать журнал и сверить со списком",
        type="primary",
        disabled=not can_run,
        use_container_width=True,
    ):
        meta = _current_meta()
        group_df = st.session_state["group_df"]
        try:
            with st.spinner("Распознавание рукописной таблицы и локальная сверка ФИО со списком вуза..."):
                rec_call_kwargs = dict(
                    session_id=sid,
                    image_bytes=st.session_state["image_bytes"],
                    filename=st.session_state.get("image_name", "journal.jpg"),
                    group_names=group_df["ФИО"].tolist(),
                    max_score=meta["max_score"],
                    sample_id=st.session_state.get("sample_id"),
                )
                if "enhance_image" in inspect.signature(llm.recognize_journal).parameters:
                    rec_call_kwargs["enhance_image"] = bool(st.session_state.get("enhance_photo_ocr", True))
                rec_rows, ocr_source = llm.recognize_journal(**rec_call_kwargs)
                rec_kwargs = dict(
                    group_df=group_df,
                    recognized_rows=rec_rows,
                    max_score=meta["max_score"],
                    pass_threshold=meta["pass_threshold"],
                    conf_threshold=meta["conf_threshold"],
                    rounding_rule=meta["rounding"],
                    multi_col_rule=_norm_multi_col_option(meta.get("multi_col_rule")),
                    risk_rule=_norm_risk_option(meta.get("risk_rule")),
                )
                if "default_year" in inspect.signature(reconcile.reconcile).parameters:
                    rec_kwargs["default_year"] = lesson_date.year
                result_df = reconcile.reconcile(**rec_kwargs)
            st.session_state["table_df"] = result_df
            st.session_state["ocr_source"] = ocr_source
            dyn_after = reconcile.get_dynamic_columns(result_df) if hasattr(reconcile, "get_dynamic_columns") else []
            st.session_state["active_dates_filter"] = dyn_after
            auto_eval = not bool(dyn_after)
            st.session_state["meta"]["calc_module_status"] = auto_eval
            st.session_state["work_mode_radio"] = WORK_MODE_OPTIONS[1 if auto_eval else 0]
            ver_no = _save_snapshot(sid, "recognition", f"Распознавание: {ocr_source}")
            mismatch_msg = _check_photo_mismatch(result_df)
            if mismatch_msg:
                st.session_state["photo_mismatch_msg"] = mismatch_msg
                st.error(mismatch_msg)
            else:
                st.session_state.pop("photo_mismatch_msg", None)
                _go_tab(1, f"Сверка завершена ({ocr_source}). Сохранена версия v{ver_no}.")
        except llm.RateLimitError as exc:
            st.error(str(exc))

    if st.session_state.get("photo_mismatch_msg") and "table_df" in st.session_state:
        if st.button("Всё равно перейти к ведомости →", use_container_width=True, key="btn_force_goto_vedomost"):
            st.session_state.pop("photo_mismatch_msg", None)
            _go_tab(1)

# ---------- Вкладка 2: Ведомость ----------
elif active_tab == TAB_NAMES[1]:
    if "table_df" not in st.session_state:
        _render_empty_state(
            "Ведомость ещё не сформирована",
            "Загрузите список группы и фото журнала на вкладке «1. Загрузка и сверка», затем запустите распознавание.",
            icon="▤",
        )
        if st.button("← Перейти к загрузке журнала", use_container_width=True, key="btn_empty_to_upload_2"):
            _go_tab(0)
    else:
        meta = _current_meta()
        df = st.session_state["table_df"]
        upgraded_df = _upgrade_date_columns(df, default_year=lesson_date.year)
        if list(upgraded_df.columns) != list(df.columns):
            df = upgraded_df
            st.session_state["table_df"] = df
            if "active_dates_filter" in st.session_state:
                st.session_state["active_dates_filter"] = [
                    reconcile.normalize_date_label(c, default_year=lesson_date.year)
                    for c in st.session_state["active_dates_filter"]
                ]
        stats = reconcile.compute_stats(df, meta["pass_threshold"])
        date_cols = reconcile.get_dynamic_columns(df) if hasattr(reconcile, "get_dynamic_columns") else []
        cur_multi = _norm_multi_col_option(meta.get("multi_col_rule"))
        cur_risk = _norm_risk_option(meta.get("risk_rule"))

        # Инициализируем выбранные даты для сверки
        saved_active = [c for c in st.session_state.get("active_dates_filter", date_cols) if c in date_cols]
        if date_cols and not saved_active:
            saved_active = list(date_cols)

        default_mode_idx = 1 if meta.get("calc_module_status", not bool(date_cols)) else 0
        work_mode = st.radio(
            "Режим работы с ведомостью",
            options=WORK_MODE_OPTIONS,
            index=default_mode_idx,
            horizontal=True,
            disabled=read_only,
            key="work_mode_radio",
            help="Для переноса текущих занятий достаточно дат и пропусков; оценку порога модуля включайте по полному листу модуля.",
        )
        show_module_eval = work_mode == WORK_MODE_OPTIONS[1]
        st.session_state["meta"]["calc_module_status"] = show_module_eval

        check_cls = "mr-kpi-warn" if stats["need_check"] > 0 else "mr-kpi-ok"
        err_cls = "mr-kpi-err" if stats["mismatches"] > 0 else "mr-kpi-ok"

        if show_module_eval:
            st.markdown(
                f'<div class="mr-kpi-grid">'
                f'<div class="mr-kpi mr-kpi-blue"><div class="mr-kpi-label">В списке вуза</div><div class="mr-kpi-value">{stats["total"]}</div><div class="mr-kpi-sub">Порог: {int(meta["pass_threshold"])} б.</div></div>'
                f'<div class="mr-kpi mr-kpi-blue"><div class="mr-kpi-label">Средний балл</div><div class="mr-kpi-value">{stats["avg_score"]}</div><div class="mr-kpi-sub">Из максимума {int(meta["max_score"])} б.</div></div>'
                f'<div class="mr-kpi mr-kpi-ok"><div class="mr-kpi-label">Выше порога</div><div class="mr-kpi-value">{stats["pass_rate"]}%</div><div class="mr-kpi-sub">Порог: {stats["passed"]} · Риск: {stats["risk"]} · Ниже: {stats["failed"]}</div></div>'
                f'<div class="mr-kpi {check_cls}"><div class="mr-kpi-label">Проверить OCR</div><div class="mr-kpi-value">{stats["need_check"]}</div><div class="mr-kpi-sub">Низкая уверенность / аномалии</div></div>'
                f'<div class="mr-kpi {err_cls}"><div class="mr-kpi-label">Расхождения</div><div class="mr-kpi-value">{stats["mismatches"]}</div><div class="mr-kpi-sub">Нет на фото или в деканате</div></div>'
                f"</div>",
                unsafe_allow_html=True,
            )
            _render_distribution_bar(stats)
        else:
            on_photo_cnt = int(((df["В списке вуза"] == True) & (df["На фото"] == True)).sum()) if ("В списке вуза" in df.columns and "На фото" in df.columns) else stats["total"]  # noqa: E712
            dates_val = len(saved_active) if date_cols else 1
            dates_sub = ", ".join(saved_active) if date_cols else lesson_date.strftime("%d.%m.%Y")
            st.markdown(
                f'<div class="mr-kpi-grid mr-kpi-grid-4">'
                f'<div class="mr-kpi mr-kpi-blue"><div class="mr-kpi-label">В списке вуза</div><div class="mr-kpi-value">{stats["total"]}</div><div class="mr-kpi-sub">Найдено на фото: {on_photo_cnt}</div></div>'
                f'<div class="mr-kpi mr-kpi-blue"><div class="mr-kpi-label">Даты в переносе</div><div class="mr-kpi-value">{dates_val}</div><div class="mr-kpi-sub">{html.escape(dates_sub)}</div></div>'
                f'<div class="mr-kpi {check_cls}"><div class="mr-kpi-label">Проверить OCR</div><div class="mr-kpi-value">{stats["need_check"]}</div><div class="mr-kpi-sub">Низкая уверенность / аномалии</div></div>'
                f'<div class="mr-kpi {err_cls}"><div class="mr-kpi-label">Расхождения</div><div class="mr-kpi-value">{stats["mismatches"]}</div><div class="mr-kpi-sub">Нет на фото или в деканате</div></div>'
                f"</div>",
                unsafe_allow_html=True,
            )

        mismatch_msg = _check_photo_mismatch(df)
        if mismatch_msg:
            st.error(mismatch_msg)

        # ---- Панель выбора и настройки дат при сверке ----
        selected_reconcile_dates = saved_active
        if date_cols and not read_only:
            with st.container(border=True):
                parsed_dates = [_parse_col_date(c) for c in date_cols]
                min_d, max_d = min(parsed_dates), max(parsed_dates)
                dc_cal, dc_ms, dc_btn = st.columns([1.4, 2.0, 1.1], vertical_alignment="bottom")
                with dc_cal:
                    picked_range = st.date_input(
                        "Период в календаре (ДД.ММ.ГГГГ)",
                        value=(min_d, max_d),
                        format="DD.MM.YYYY",
                        key=f"rec_cal_{'_'.join(date_cols)}",
                        help="Выберите одну дату (дважды кликнув по дню) или диапазон дат в календаре.",
                    )
                cal_sig = (tuple(date_cols), picked_range)
                cur_ms = st.session_state.get("rec_dates_ms")
                if not isinstance(cur_ms, list) or any(x not in date_cols for x in cur_ms):
                    st.session_state["rec_dates_ms"] = list(saved_active)
                    st.session_state["_rec_cal_sig"] = cal_sig
                elif st.session_state.get("_rec_cal_sig") != cal_sig:
                    st.session_state["_rec_cal_sig"] = cal_sig
                    st.session_state["rec_dates_ms"] = _filter_date_cols_by_calendar(date_cols, picked_range)

                with dc_ms:
                    selected_reconcile_dates = st.multiselect(
                        "Даты, участвующие в сверке и расчёте итогов",
                        options=date_cols,
                        key="rec_dates_ms",
                        help="Снимите уже перенесённые даты, чтобы посчитать средний балл и риск только по новым занятиям.",
                    )
                with dc_btn:
                    apply_dates_clicked = st.button(
                        "Пересчитать по выбранным датам",
                        use_container_width=True,
                        disabled=len(selected_reconcile_dates) == 0,
                    )
                if apply_dates_clicked and selected_reconcile_dates:
                    st.session_state["active_dates_filter"] = list(selected_reconcile_dates)
                    recalc = _recalculate_safe(
                        df,
                        meta=meta,
                        cur_multi=cur_multi,
                        cur_risk=cur_risk,
                        active_date_cols=selected_reconcile_dates,
                    )
                    st.session_state["table_df"] = recalc
                    ver_no = _save_snapshot(
                        sid,
                        "edit",
                        f"Сверка по датам: {', '.join(selected_reconcile_dates)}",
                    )
                    st.success(f"Ведомость пересчитана по датам {', '.join(selected_reconcile_dates)} (версия v{ver_no}).")
                    st.rerun()

        tb_c1, tb_c2 = st.columns([2.2, 1.05], vertical_alignment="center")
        with tb_c1:
            compact_mode = st.toggle(
                "Компактный вид таблицы (для телефона)",
                value=False,
                key="compact_table_mode",
                help="Скрывает технические столбцы и оставляет только №, ФИО, оценки по датам, Итог (в режиме модуля) и Статус проверки.",
            )
        with tb_c2:
            if not read_only and len(df) > 0:
                with st.popover("Удалить / очистить студента", use_container_width=True):
                    st.caption("Если модель перепутала фамилию или добавила лишнего человека:")
                    row_indices = list(df.index)
                    picked_idx = st.selectbox(
                        "Выберите строку",
                        options=row_indices,
                        format_func=lambda ix: f"{df.at[ix, '№']}. {df.at[ix, 'ФИО']} · {df.at[ix, 'Статус проверки']}",
                        key="select_remove_student_idx",
                    )
                    picked_fio = str(df.at[picked_idx, "ФИО"])
                    rm_b1, rm_b2 = st.columns(2)
                    with rm_b1:
                        if st.button("Снять баллы с фото", use_container_width=True, key="btn_clear_student_ocr"):
                            cleared_df = df.copy()
                            for dcol in date_cols:
                                cleared_df.at[picked_idx, dcol] = ""
                            cleared_df.at[picked_idx, "Балл с фото"] = None
                            cleared_df.at[picked_idx, "Пропуски"] = 0
                            cleared_df.at[picked_idx, "Уверенность OCR"] = 0.0
                            cleared_df.at[picked_idx, "На фото"] = False
                            active_for_save = selected_reconcile_dates or date_cols
                            recalc = _recalculate_safe(
                                cleared_df,
                                meta=meta,
                                cur_multi=cur_multi,
                                cur_risk=cur_risk,
                                active_date_cols=active_for_save,
                            )
                            st.session_state["table_df"] = recalc
                            ver_no = _save_snapshot(sid, "edit", f"Сняты баллы с фото: {picked_fio}")
                            st.session_state["_flash_success"] = (
                                f"Баллы с фото для «{picked_fio}» очищены (версия v{ver_no})."
                            )
                            st.rerun()
                    with rm_b2:
                        if st.button("Удалить из таблицы", type="primary", use_container_width=True, key="btn_drop_student_row"):
                            trimmed_df = df.drop(index=picked_idx).reset_index(drop=True)
                            if "№" in trimmed_df.columns:
                                trimmed_df["№"] = range(1, len(trimmed_df) + 1)
                            st.session_state["table_df"] = trimmed_df
                            ver_no = _save_snapshot(sid, "edit", f"Удалён студент: {picked_fio}")
                            st.session_state["_flash_success"] = (
                                f"Строка «{picked_fio}» удалена из ведомости (версия v{ver_no})."
                            )
                            st.rerun()

        active_lesson_count = len(selected_reconcile_dates or date_cols) if date_cols else 1
        if compact_mode:
            if date_cols:
                compact_order = (
                    ["№", "ФИО", *date_cols, "Итоговый балл", "Статус проверки"]
                    if show_module_eval
                    else ["№", "ФИО", *date_cols, "Статус проверки"]
                )
            else:
                compact_order = (
                    ["№", "ФИО", "Балл с фото", "Итоговый балл", "Статус проверки"]
                    if show_module_eval
                    else ["№", "ФИО", "Балл с фото", "Статус проверки"]
                )
            visible_cols = [c for c in compact_order if c in df.columns]
        elif show_module_eval:
            visible_cols = None
        elif date_cols:
            base_order = ["№", "ФИО", *date_cols, "Пропуски", "Уверенность OCR", "В списке вуза", "На фото", "Статус проверки", "Комментарий ИИ"]
            visible_cols = [c for c in base_order if c in df.columns]
        else:
            base_order = ["№", "ФИО", "Балл с фото", "Пропуски", "Уверенность OCR", "В списке вуза", "На фото", "Статус проверки", "Комментарий ИИ"]
            visible_cols = [c for c in base_order if c in df.columns]

        if (stats["need_check"] > 0 or stats["mismatches"] > 0) and "Статус проверки" in df.columns:
            flagged_df = df[df["Статус проверки"].astype(str) != "Норма"]
            if not flagged_df.empty:
                with st.expander(f"Требуют внимания преподавателя ({len(flagged_df)} стр.)", expanded=False):
                    st.caption("Строки с низкой уверенностью OCR, превышением максимума или расхождением со списком деканата:")
                    st.dataframe(
                        _style_underperformers(
                            flagged_df,
                            status_col="Статус зачёта",
                            only_full_absences=(not show_module_eval),
                            lesson_count=active_lesson_count,
                        ),
                        use_container_width=True,
                        hide_index=True,
                        column_order=visible_cols,
                        column_config={
                            "№": st.column_config.NumberColumn("№", width="small", format="%d", pinned=True),
                            "ФИО": st.column_config.TextColumn("ФИО студента", width="medium", pinned=True),
                            "Статус зачёта": st.column_config.TextColumn("Порог модуля"),
                        },
                    )

        if date_cols:
            editable_cols = ["Текущий балл", *date_cols] if show_module_eval else [*date_cols]
            active_lbl = ", ".join(selected_reconcile_dates or date_cols)
            if show_module_eval:
                editable_hint = (
                    f"Редактируемые: **Текущий**, **{', '.join(date_cols)}** · "
                    f"В расчёте: **{active_lbl}** ({cur_multi}) · "
                    f"Подсветка: красный — Ниже порога, жёлтый — Зона риска"
                )
            else:
                editable_hint = (
                    f"Режим переноса дат · Редактируемые: **{', '.join(date_cols)}** · "
                    f"Подсветка: красный — пропущены все занятия"
                )
        else:
            editable_cols = ["Текущий балл", "Балл с фото", "Пропуски"] if show_module_eval else ["Балл с фото", "Пропуски"]
            if show_module_eval:
                editable_hint = (
                    f"Редактируемые: **Текущий**, **С фото**, **Проп.** · "
                    f"Дата: **{lesson_date.strftime('%d.%m.%Y')}** · "
                    f"Подсветка: красный — Ниже порога, жёлтый — Зона риска"
                )
            else:
                editable_hint = (
                    f"Режим переноса дат · Редактируемые: **С фото**, **Проп.** · "
                    f"Дата: **{lesson_date.strftime('%d.%m.%Y')}**"
                )

        if date_cols and not read_only:
            info_left, info_right, info_dates = st.columns([1.8, 2.2, 1.15], vertical_alignment="center")
            with info_left:
                if st.session_state.get("ocr_source"):
                    st.caption(f"Источник распознавания: **{st.session_state['ocr_source']}**")
            with info_right:
                st.caption(editable_hint)
            with info_dates:
                with st.popover("Изменить даты столбцов", use_container_width=True):
                    st.caption("Выберите даты для столбцов таблицы:")
                    pop_cols = st.columns(min(2, max(1, len(date_cols))))
                    new_names_map: dict[str, str] = {}
                    for idx_c, col_lbl in enumerate(date_cols):
                        with pop_cols[idx_c % len(pop_cols)]:
                            picked = st.date_input(
                                f"Столбец «{col_lbl}»",
                                value=_parse_col_date(col_lbl),
                                format="DD.MM.YYYY",
                                key=f"cal_rename_{idx_c}_{col_lbl}",
                            )
                            new_names_map[col_lbl] = picked.strftime("%d.%m.%Y")

                    if st.button("Применить", type="primary", use_container_width=True, key="btn_apply_col_dates"):
                        if len(set(new_names_map.values())) < len(new_names_map):
                            st.error("Даты разных столбцов совпадают — выберите уникальные даты для каждого столбца.")
                        else:
                            renamed_df = df.rename(columns=new_names_map)
                            new_active = [new_names_map.get(c, c) for c in (selected_reconcile_dates or date_cols)]
                            st.session_state["active_dates_filter"] = new_active
                            st.session_state.pop("rec_dates_ms", None)
                            recalc = _recalculate_safe(
                                renamed_df,
                                meta=meta,
                                cur_multi=cur_multi,
                                cur_risk=cur_risk,
                                active_date_cols=new_active,
                            )
                            st.session_state["table_df"] = recalc
                            ver_no = _save_snapshot(sid, "edit", f"Уточнены даты столбцов: {', '.join(new_active)}")
                            st.success(f"Даты обновлены и сохранены в версии v{ver_no}.")
                            st.rerun()
        else:
            info_left, info_right = st.columns([2.2, 2.8])
            with info_left:
                if st.session_state.get("ocr_source"):
                    st.caption(f"Источник распознавания: **{st.session_state['ocr_source']}**")
            with info_right:
                st.caption(editable_hint)

        disabled_cols = [c for c in df.columns if c not in editable_cols]

        editor_cfg = {
            "№": st.column_config.NumberColumn("№", width="small", format="%d", pinned=not compact_mode),
            "ФИО": st.column_config.TextColumn(
                "ФИО студента",
                width="medium",
                pinned=not compact_mode,
            ),
            "Текущий балл": st.column_config.NumberColumn("Текущий", format="%.1f", min_value=0),
            **{
                c: st.column_config.TextColumn(
                    c,
                    width="small" if compact_mode else None,
                    help="Число (балл) или «н» для отметки пропуска",
                )
                for c in date_cols
            },
            "Балл с фото": st.column_config.NumberColumn("С фото", format="%.1f", min_value=0),
            "Пропуски": st.column_config.NumberColumn("Проп.", width="small", format="%d", min_value=0),
            "Уверенность OCR": st.column_config.ProgressColumn(
                "Уверенность OCR",
                min_value=0.0,
                max_value=1.0,
                format="%.2f",
            ),
            "Итоговый балл": st.column_config.NumberColumn("Итог", width="small" if compact_mode else None, format="%.0f"),
            "Статус зачёта": st.column_config.TextColumn(
                "Порог модуля",
                help="Предварительный прогноз по порогу; официальный зачёт выставляет ЭИОС вуза",
            ),
            "Статус проверки": st.column_config.TextColumn(
                "Статус" if compact_mode else "Статус проверки",
                width="small" if compact_mode else None,
            ),
            "В списке вуза": st.column_config.CheckboxColumn("Деканат", width="small"),
            "На фото": st.column_config.CheckboxColumn("На фото", width="small"),
        }

        editor_height = min(640, 44 + max(1, len(df)) * 36)
        edited_df = st.data_editor(
            _style_underperformers(
                df,
                status_col="Статус зачёта",
                only_full_absences=(not show_module_eval),
                lesson_count=active_lesson_count,
            ),
            use_container_width=True,
            height=editor_height,
            hide_index=True,
            disabled=df.columns.tolist() if read_only else disabled_cols,
            column_order=visible_cols,
            column_config=editor_cfg,
            key="grade_editor",
        )

        if not read_only:
            st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
            c1, c2 = st.columns([2.2, 1], vertical_alignment="bottom")
            with c1:
                edit_comment = st.text_input(
                    "Комментарий к новой версии ведомости",
                    value="Ручная корректировка / пересчёт преподавателем",
                    placeholder="Укажите причину изменения баллов или правил расчёта...",
                )
            with c2:
                if st.button("Пересчитать и сохранить версию", type="primary", use_container_width=True):
                    active_for_save = selected_reconcile_dates or date_cols
                    st.session_state["active_dates_filter"] = list(active_for_save)
                    recalc = _recalculate_safe(
                        edited_df,
                        meta=meta,
                        cur_multi=cur_multi,
                        cur_risk=cur_risk,
                        active_date_cols=active_for_save,
                    )
                    st.session_state["table_df"] = recalc
                    ver_no = _save_snapshot(sid, "edit", edit_comment)
                    st.success(f"Пересчитано и сохранено как версия v{ver_no}.")
                    st.rerun()

        st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
        nav2_1, nav2_2 = st.columns(2)
        with nav2_1:
            if st.button("Далее: Аналитика и ФЗ-152 →", use_container_width=True, key="btn_v_to_ai"):
                _go_tab(2)
        with nav2_2:
            if st.button("Перейти к ЭИОС и экспорту →", use_container_width=True, key="btn_v_to_eios"):
                _go_tab(3)

# ---------- Вкладка 3: Аналитика и ФЗ-152 ----------
elif active_tab == TAB_NAMES[2]:
    if "table_df" not in st.session_state:
        _render_empty_state(
            "Нет данных для аналитики",
            "Сначала выполните распознавание ведомости на вкладке «1. Загрузка и сверка».",
            icon="✦",
        )
        if st.button("← Перейти к загрузке журнала", use_container_width=True, key="btn_empty_to_upload_3"):
            _go_tab(0)
    else:
        meta = _current_meta()
        df = st.session_state["table_df"]
        stats = reconcile.compute_stats(df, meta["pass_threshold"])

        st.markdown(
            """
            <div class="mr-privacy-banner">
                <div class="mr-privacy-title">
                    <span class="mr-dot mr-dot-ok"></span>
                    <span>Контур защиты персональных данных (152-ФЗ)</span>
                </div>
                <div class="mr-privacy-desc">
                    Реальные ФИО студентов никогда не покидают сервер вуза при генерации методических рекомендаций:
                    перед вызовом внешней LLM выполняется локальная токенизация, а обратная подстановка происходит только на стороне приложения.
                </div>
                <div class="mr-privacy-flow">
                    <span class="mr-flow-node">Локальная таблица ФИО</span>
                    <span class="mr-flow-arrow">→</span>
                    <span class="mr-flow-node mono">Студент_01, Студент_02…</span>
                    <span class="mr-flow-arrow">→</span>
                    <span class="mr-flow-node">Внешняя LLM (только баллы и токены)</span>
                    <span class="mr-flow-arrow">→</span>
                    <span class="mr-flow-node">Локальное восстановление ФИО</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        _render_distribution_bar(stats)

        if not read_only:
            btn_label = (
                "Обновить методическую сводку и рекомендации"
                if st.session_state.get("ai_summary")
                else "Сформировать методическую сводку и рекомендации"
            )
            if st.button(btn_label, type="primary"):
                try:
                    with st.spinner("Обезличивание списка, анализ успеваемости и формирование рекомендаций..."):
                        summary_text, mapping, src_desc = llm.generate_analytics(
                            session_id=sid,
                            table_rows=df.to_dict(orient="records"),
                            stats=stats,
                            module_name=meta["module"],
                            max_score=meta["max_score"],
                            pass_threshold=meta["pass_threshold"],
                        )
                    st.session_state["ai_summary"] = summary_text
                    st.session_state["mapping_table"] = mapping
                    st.session_state["analytics_source"] = src_desc
                    _save_snapshot(sid, "edit", "Добавлена ИИ-аналитика")
                except llm.RateLimitError as exc:
                    st.error(str(exc))

        if st.session_state.get("ai_summary"):
            with st.container(border=True):
                head_c1, head_c2 = st.columns([3, 1])
                with head_c1:
                    st.markdown("#### Методическое заключение по итогам модуля")
                with head_c2:
                    if st.session_state.get("analytics_source"):
                        st.caption(f"Модель: {st.session_state['analytics_source']}")
                st.markdown(st.session_state["ai_summary"])

        if st.session_state.get("mapping_table"):
            with st.expander("Аудит обезличивания 152-ФЗ (таблица соответствия токенов и ФИО)"):
                st.caption("Подтверждение того, в каком виде записи были переданы в языковой промпт:")
                st.dataframe(
                    pd.DataFrame(st.session_state["mapping_table"]),
                    use_container_width=True,
                    hide_index=True,
                )

        if st.session_state.get("ai_summary") or read_only:
            st.markdown("<div style='height:0.35rem'></div>", unsafe_allow_html=True)
            if st.button("Далее: ЭИОС и экспорт →", type="primary", use_container_width=True, key="btn_ai_to_eios"):
                _go_tab(3)

# ---------- Вкладка 4: ЭИОС и экспорт ----------
elif active_tab == TAB_NAMES[3]:
    if "table_df" not in st.session_state:
        _render_empty_state(
            "Перенос в ЭИОС и экспорт пока недоступны",
            "После распознавания и проверки ведомости здесь откроется отправка выбранных дат в ЭИОС и выгрузка в XLSX, PDF, CSV.",
            icon="⤓",
        )
        if st.button("← Перейти к загрузке журнала", use_container_width=True, key="btn_empty_to_upload_4"):
            _go_tab(0)
    else:
        meta = _current_meta()
        df = st.session_state["table_df"]
        upgraded_df = _upgrade_date_columns(df, default_year=lesson_date.year)
        if list(upgraded_df.columns) != list(df.columns):
            df = upgraded_df
            st.session_state["table_df"] = df
            if "active_dates_filter" in st.session_state:
                st.session_state["active_dates_filter"] = [
                    reconcile.normalize_date_label(c, default_year=lesson_date.year)
                    for c in st.session_state["active_dates_filter"]
                ]
        stats = reconcile.compute_stats(df, meta["pass_threshold"])
        date_cols = reconcile.get_dynamic_columns(df) if hasattr(reconcile, "get_dynamic_columns") else []
        ai_summary = st.session_state.get("ai_summary", "")

        # ---- 1. Перенос оценок в ЭИОС вуза с выбором дат ----
        default_send_dates = [c for c in st.session_state.get("active_dates_filter", date_cols) if c in date_cols] or list(date_cols)
        badge_txt = (
            f"Доступно дат: {', '.join(date_cols)}"
            if date_cols
            else f"Дата занятия: {lesson_date.strftime('%d.%m.%Y')}"
        )
        st.markdown(
            f'<div class="mr-eios-banner">'
            f'<div class="mr-eios-head">'
            f'<div class="mr-eios-title">Перенос оценок в ЭИОС вуза</div>'
            f'<span class="mr-badge mr-badge-ok">● {html.escape(badge_txt)}</span>'
            f"</div>"
            f'<p class="mr-card-desc">Выберите нужные даты для переноса в электронный журнал вуза — '
            f'ранее сохранённые занятия <b>не перезаписываются</b>.</p>'
            f"</div>",
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            connector_4 = univ_api.EIOS_CONNECTORS[0]
            st.session_state["eios_connector"] = connector_4

            selected_push_dates: list[str] | None = None
            single_push_label: str | None = None
            if date_cols:
                push_parsed = [_parse_col_date(c) for c in date_cols]
                min_pd, max_pd = min(push_parsed), max(push_parsed)
                pc_cal, pc_ms = st.columns([1.15, 2.05], vertical_alignment="bottom")
                with pc_cal:
                    picked_push_range = st.date_input(
                        "Период отправки (календарь)",
                        value=(min_pd, max_pd),
                        format="DD.MM.YYYY",
                        disabled=read_only,
                        key=f"eios_push_cal_{'_'.join(date_cols)}",
                    )
                push_sig = (tuple(date_cols), picked_push_range)
                cur_push_ms = st.session_state.get("eios_push_dates_select")
                if not isinstance(cur_push_ms, list) or any(x not in date_cols for x in cur_push_ms):
                    st.session_state["eios_push_dates_select"] = list(default_send_dates)
                    st.session_state["_eios_push_cal_sig"] = push_sig
                elif st.session_state.get("_eios_push_cal_sig") != push_sig:
                    st.session_state["_eios_push_cal_sig"] = push_sig
                    st.session_state["eios_push_dates_select"] = _filter_date_cols_by_calendar(date_cols, picked_push_range)
                with pc_ms:
                    selected_push_dates = st.multiselect(
                        "Даты для переноса в ЭИОС",
                        options=date_cols,
                        disabled=read_only,
                        key="eios_push_dates_select",
                    )
            else:
                picked_push_date = st.date_input(
                    "Дата занятия для записи в электронный журнал ЭИОС",
                    value=lesson_date,
                    format="DD.MM.YYYY",
                    disabled=read_only,
                    key="eios_single_push_date",
                )
                single_push_label = picked_push_date.strftime("%d.%m.%Y")

            can_push = (not read_only) and (bool(selected_push_dates) if date_cols else True)
            btn_c1, btn_c2, btn_c3 = st.columns([2.1, 0.85, 0.75], vertical_alignment="center")
            with btn_c1:
                push_label = (
                    f"Перенести оценки в ЭИОС ({', '.join(selected_push_dates)})"
                    if selected_push_dates
                    else (
                        f"Перенести оценки за {single_push_label} в ЭИОС"
                        if single_push_label
                        else "Выберите хотя бы одну дату для переноса"
                    )
                )
                push_clicked = st.button(
                    push_label,
                    type="primary",
                    disabled=not can_push,
                    use_container_width=True,
                )
            with btn_c2:
                reseed_clicked = (
                    st.button(
                        "Прошлые (демо)",
                        use_container_width=True,
                        help="Восстановить в ЭИОС исходные прошлые занятия (25.11 и 28.11) для повторного показа.",
                    )
                    if not read_only
                    else False
                )
            with btn_c3:
                clear_clicked = (
                    st.button("Очистить", use_container_width=True, help="Очистить записи демонстрационного журнала")
                    if not read_only
                    else False
                )

            if reseed_clicked:
                st.session_state.pop("eios_cleared", None)
                univ_api.seed_demo_gradebook(force=True)
                st.info("В ЭИОС восстановлены прошлые занятия (25.11.2026 и 28.11.2026).")
                st.rerun()

            if clear_clicked:
                st.session_state["eios_cleared"] = True
                univ_api.clear_demo_gradebook()
                st.info("Демо-журнал ЭИОС очищен.")
                st.rerun()

            if push_clicked:
                resp = univ_api.push_grades_api(
                    df,
                    meta,
                    connector=connector_4,
                    selected_dates=selected_push_dates,
                    single_date_label=single_push_label,
                )
                st.success(f"{resp['message']} · записей: {resp['synced_count']} · {resp['synced_at']}")

            # Фильтр отображения электронного журнала ЭИОС (по текущей группе и датам)
            f_c1, f_c2 = st.columns([1.2, 2.0], vertical_alignment="bottom")
            with f_c1:
                scope_choice = st.radio(
                    "Показать в журнале ЭИОС",
                    options=[f"Только группа {meta['group']}", "Все группы"],
                    horizontal=True,
                    key="eios_scope_radio",
                )
            filter_group = meta["group"] if scope_choice.startswith("Только группа") else None
            _, avail_eios_dates = univ_api.list_gradebook(group=filter_group)

            chosen_view_dates: list[str] | None = None
            with f_c2:
                if avail_eios_dates:
                    view_parsed = [_parse_col_date(c) for c in avail_eios_dates]
                    min_ed, max_ed = min(view_parsed), max(view_parsed)
                    scope_key = filter_group or "all"
                    view_ms_key = f"eios_view_dates_{scope_key}"
                    view_sig_key = f"_eios_view_cal_sig_{scope_key}"
                    vc_cal, vc_ms = st.columns([1.05, 1.55], vertical_alignment="bottom")
                    with vc_cal:
                        picked_view_range = st.date_input(
                            "Период в журнале ЭИОС (календарь)",
                            value=(min_ed, max_ed),
                            format="DD.MM.YYYY",
                            key=f"eios_view_cal_{scope_key}_{'_'.join(avail_eios_dates)}",
                        )
                    view_sig = (tuple(avail_eios_dates), picked_view_range)
                    cur_view_ms = st.session_state.get(view_ms_key)
                    if not isinstance(cur_view_ms, list) or any(x not in avail_eios_dates for x in cur_view_ms):
                        st.session_state[view_ms_key] = list(avail_eios_dates)
                        st.session_state[view_sig_key] = view_sig
                    elif st.session_state.get(view_sig_key) != view_sig:
                        st.session_state[view_sig_key] = view_sig
                        st.session_state[view_ms_key] = _filter_date_cols_by_calendar(avail_eios_dates, picked_view_range)
                    with vc_ms:
                        chosen_view_dates = st.multiselect(
                            "Фильтр дат в электронном журнале ЭИОС",
                            options=avail_eios_dates,
                            key=view_ms_key,
                        )

            gb_df, _ = univ_api.list_gradebook(group=filter_group, selected_dates=chosen_view_dates)
            if gb_df.empty:
                st.info(
                    "В электронном журнале ЭИОС по выбранной группе пока пусто — "
                    "нажмите кнопку переноса выше, чтобы записать оценки по датам."
                )
            else:
                show_eios_eval = bool(meta.get("calc_module_status", not bool(date_cols)))
                eios_order = None if show_eios_eval else [c for c in gb_df.columns if c not in ("Итог", "Статус")]
                eios_lesson_cnt = len(chosen_view_dates or avail_eios_dates) if avail_eios_dates else 1
                st.caption(f"Электронный журнал ЭИОС (строк: **{len(gb_df)}**):")
                st.dataframe(
                    _style_underperformers(
                        gb_df,
                        status_col="Статус",
                        only_full_absences=(not show_eios_eval),
                        lesson_count=eios_lesson_cnt,
                    ),
                    use_container_width=True,
                    hide_index=True,
                    column_order=eios_order,
                    column_config={
                        "ФИО": st.column_config.TextColumn("ФИО", width="medium", pinned=True),
                        "Итог": st.column_config.NumberColumn("Итог", format="%.0f"),
                        "Пропуски": st.column_config.NumberColumn("Пропуски", width="small", format="%d"),
                        "Статус": st.column_config.TextColumn("Порог модуля"),
                    },
                )

            logs = univ_api.list_api_logs(limit=5)
            if logs:
                with st.expander("Технический журнал обмена (для ИТ-отдела · последние 5 запросов)"):
                    for item in logs:
                        st.markdown(
                            f"**{item['ts']}** — `{item['method']} {item['path']}` → HTTP `{item['status_code']}`"
                        )
                        lc1, lc2 = st.columns(2)
                        with lc1:
                            st.caption("Request JSON:")
                            st.json(json.loads(item["request"]))
                        with lc2:
                            st.caption("Response JSON:")
                            st.json(json.loads(item["response"]))

        # ---- 2. Автономная выгрузка файлов (работает в любом вузе без API) ----
        st.divider()
        xlsx_bytes = export.export_xlsx(df, meta, stats)
        csv_bytes = export.export_csv(df)
        pdf_bytes = export.export_pdf(df, meta, stats, ai_summary)
        base_name = f"vedomost_{meta['group']}_{meta['module']}".replace(" ", "_")

        st.markdown("#### Выгрузка ведомости файлом")
        st.caption(
            f"Пакет документов сформирован для группы **{meta['group']}** ({meta['discipline']}, {meta['module']}) · "
            f"строк в ведомости: **{len(df)}**"
        )

        e1, e2, e3 = st.columns(3, gap="medium")

        with e1:
            st.markdown(
                """
                <div class="mr-card">
                    <div class="mr-card-head">
                        <div class="mr-card-title">Excel-ведомость</div>
                        <span class="mr-badge mr-badge-blue">.XLSX</span>
                    </div>
                    <p class="mr-card-desc">Живые формулы Excel для итогового балла, статуса зачёта и сводной статистики деканата.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.download_button(
                "Скачать XLSX",
                data=xlsx_bytes,
                file_name=f"{base_name}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            ):
                db.log_export(sid, "xlsx")

        with e2:
            st.markdown(
                """
                <div class="mr-card">
                    <div class="mr-card-head">
                        <div class="mr-card-title">Печатный протокол</div>
                        <span class="mr-badge mr-badge-blue">.PDF</span>
                    </div>
                    <p class="mr-card-desc">Официальный бланк с реквизитами дисциплины, ИИ-сводкой и строкой подписи преподавателя.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.download_button(
                "Скачать PDF",
                data=pdf_bytes,
                file_name=f"{base_name}.pdf",
                mime="application/pdf",
                use_container_width=True,
            ):
                db.log_export(sid, "pdf")

        with e3:
            st.markdown(
                """
                <div class="mr-card">
                    <div class="mr-card-head">
                        <div class="mr-card-title">Таблица обмена</div>
                        <span class="mr-badge mr-badge-blue">.CSV</span>
                    </div>
                    <p class="mr-card-desc">Кодировка UTF-8 с разделителем «;» для пакетного импорта в 1С:Университет и внешние АСУ.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.download_button(
                "Скачать CSV",
                data=csv_bytes,
                file_name=f"{base_name}.csv",
                mime="text/csv",
                use_container_width=True,
            ):
                db.log_export(sid, "csv")

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown("##### Персональная гостевая ссылка для деканата (только чтение)")
            st.caption("Скопируйте ссылку и отправьте заведующему кафедрой или в деканат — они увидят актуальную ведомость без права редактирования.")
            st.code(share_url, language=None)

# ---------- Вкладка 5: Версии и аудит ----------
elif active_tab == TAB_NAMES[4]:
    col_v, col_l = st.columns(2, gap="large")

    with col_v:
        st.markdown("#### История версий ведомости")
        st.caption("Автоматические снимки состояния после каждого OCR-распознавания, правки или отката.")
        versions = db.list_versions(sid)
        if not versions:
            _render_empty_state(
                "Версий пока нет",
                "Каждое распознавание, ручная правка и откат автоматически фиксируются в журнале версий.",
                icon="↺",
            )
        else:
            st.dataframe(pd.DataFrame(versions), use_container_width=True, hide_index=True)
            if not read_only:
                ver_options = [v["version_no"] for v in versions]
                rc1, rc2 = st.columns([2, 1], vertical_alignment="bottom")
                with rc1:
                    target_ver = st.selectbox(
                        "Откатиться к выбранной версии",
                        ver_options,
                        format_func=lambda v: f"Версия v{v}",
                    )
                with rc2:
                    if st.button("Восстановить", use_container_width=True):
                        old_payload = db.load_version(sid, int(target_ver))
                        if old_payload:
                            st.session_state["meta"] = old_payload.get("meta", _current_meta())
                            old_yr = _parse_col_date(
                                st.session_state["meta"].get("lesson_date", datetime.date.today().isoformat())
                            ).year
                            st.session_state["table_df"] = _upgrade_date_columns(
                                pd.DataFrame(old_payload.get("table", [])), default_year=old_yr
                            )
                            st.session_state["ai_summary"] = old_payload.get("ai_summary", "")
                            st.session_state["mapping_table"] = old_payload.get("mapping_table", [])
                            _save_snapshot(sid, "rollback", f"Откат к версии v{target_ver}")
                            _go_tab(1, f"Восстановлена версия v{target_ver}.")

    with col_l:
        st.markdown("#### Журнал обращений к LLM")
        st.caption("Телеметрия вызовов модели: тип операции, задержка отклика и статус выполнения.")
        llm_rows = db.llm_stats(sid)
        if not llm_rows:
            _render_empty_state(
                "Обращений к LLM ещё не было",
                "После запуска распознавания журнала или генерации аналитики здесь появится телеметрия запросов.",
                icon="⚡",
            )
        else:
            st.dataframe(pd.DataFrame(llm_rows), use_container_width=True, hide_index=True)