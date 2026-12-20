"""Модуль визуальной темы EdTech Flat Vector + Soft Cards для МРСферы."""
from __future__ import annotations

import html

import streamlit as st


def apply_edtech_theme() -> None:
    """Подключает шрифты, палитру и мягкие карточки поверх базовых стилей Streamlit."""
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

:root {
    --ed-bg: #F2F3F9;
    --ed-surface: #FFFFFF;
    --ed-soft: #F6F7FB;
    --ed-navy: #0F0E33;
    --ed-indigo: #7B74F5;
    --ed-yellow: #F6C344;
    --ed-coral: #F46B6B;
    --ed-muted: #5A5B7A;
    --ed-border: #E4E6F3;
    --ed-shadow: 0 12px 32px rgba(15, 14, 51, 0.06);
    --mr-accent: #7B74F5;
    --mr-accent-hover: #645CE8;
    --mr-accent-soft: rgba(123, 116, 245, 0.12);
    --mr-accent-border: rgba(123, 116, 245, 0.32);
    --mr-border: #E4E6F3;
    --mr-border-strong: #CDD1E7;
    --mr-surface: #FFFFFF;
    --mr-bg: #F2F3F9;
    --mr-text: #0F0E33;
    --mr-ok: #10B981;
    --mr-warn: #F6C344;
    --mr-err: #F46B6B;
}

html, body, [class*="css"], .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
    background-color: var(--ed-bg) !important;
    color: var(--ed-navy) !important;
}

h1, h2, h3, h4, .ed-hero-title, .ed-step-title, .mr-card-title, .mr-kpi-value {
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
}

.stDataFrame, [data-testid="stDataEditor"], .mr-kpi-value, .ed-overview-val, .ed-step-num {
    font-variant-numeric: tabular-nums !important;
}

#MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stDecoration"] {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
}
header[data-testid="stHeader"] {
    background: transparent !important;
}

.block-container {
    padding-top: 1.4rem !important;
    padding-bottom: 3rem !important;
    max-width: 1380px !important;
}

/* Приветственная карточка */
.ed-hero {
    display: grid;
    grid-template-columns: 1.45fr 1fr;
    gap: 1.2rem;
    align-items: stretch;
    background: var(--ed-surface);
    border: 1px solid var(--ed-border);
    border-radius: 24px;
    padding: 1.35rem 1.5rem;
    box-shadow: var(--ed-shadow);
    margin-bottom: 1rem;
}
@media (max-width: 900px) {
    .ed-hero { grid-template-columns: 1fr; }
}
.ed-hero-main {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 0.75rem;
}
.ed-eyebrow {
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--ed-indigo);
}
.ed-hero-title {
    font-size: 1.75rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    color: var(--ed-navy);
    line-height: 1.15;
    margin: 0.15rem 0 0.25rem 0;
}
.ed-hero-sub {
    font-size: 0.92rem;
    color: var(--ed-muted);
    line-height: 1.45;
    margin: 0;
}
.ed-pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 0.2rem;
}
.ed-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.36rem 0.85rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 700;
    background: var(--ed-soft);
    color: var(--ed-navy);
    border: 1px solid var(--ed-border);
}
.ed-pill-fz {
    background: rgba(123, 116, 245, 0.12);
    color: #4E46C9;
    border-color: rgba(123, 116, 245, 0.32);
}
.ed-pill-warn {
    background: rgba(246, 195, 68, 0.18);
    color: #8A5A00;
    border-color: rgba(246, 195, 68, 0.45);
}
.ed-pill-coral {
    background: rgba(244, 107, 107, 0.14);
    color: #B42323;
    border-color: rgba(244, 107, 107, 0.35);
}
.ed-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
}
.ed-hero-art {
    background: linear-gradient(135deg, #7B74F5 0%, #928CF8 100%);
    border-radius: 20px;
    padding: 0.9rem 1rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    color: #FFFFFF;
    overflow: hidden;
}
.ed-hero-art-text {
    display: flex;
    flex-direction: column;
    gap: 0.35rem;
}
.ed-art-kicker {
    font-size: 0.7rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #F6C344;
}
.ed-art-heading {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 1.05rem;
    font-weight: 700;
    line-height: 1.25;
}
.ed-art-meta {
    font-size: 0.78rem;
    opacity: 0.9;
}

/* Трекер 5 этапов */
.ed-stepper-card {
    background: var(--ed-surface);
    border: 1px solid var(--ed-border);
    border-radius: 24px;
    padding: 1.05rem 1.35rem;
    box-shadow: var(--ed-shadow);
    margin-bottom: 1.15rem;
}
.ed-stepper-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.75rem;
}
.ed-stepper-heading {
    font-family: 'Plus Jakarta Sans', sans-serif;
    font-size: 0.95rem;
    font-weight: 700;
    color: var(--ed-navy);
}
.ed-stepper-list {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 0.75rem;
}
@media (max-width: 960px) {
    .ed-stepper-list { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.ed-step-item {
    background: var(--ed-soft);
    border-radius: 16px;
    padding: 0.72rem 0.85rem;
    border: 1px solid transparent;
}
.ed-step-item-active {
    border-color: rgba(123, 116, 245, 0.45);
    background: #FFFFFF;
}
.ed-step-top {
    display: flex;
    align-items: center;
    gap: 0.55rem;
    margin-bottom: 0.45rem;
}
.ed-step-num {
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: var(--ed-navy);
    color: #FFFFFF;
    font-size: 0.74rem;
    font-weight: 700;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.ed-step-title {
    font-size: 0.81rem;
    font-weight: 700;
    color: var(--ed-navy);
    line-height: 1.2;
}
.ed-step-status {
    font-size: 0.71rem;
    font-weight: 600;
    color: var(--ed-muted);
    margin-bottom: 0.42rem;
}
.ed-progress-track {
    width: 100%;
    height: 6px;
    border-radius: 999px;
    background: #E2E5F3;
    overflow: hidden;
}
.ed-progress-fill {
    height: 100%;
    border-radius: 999px;
    background: var(--ed-yellow);
}

/* Навигационные пилюли с программным переключением */
.st-key-ed_nav_bar [data-testid="stRadio"] > div[role="radiogroup"] {
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 0.45rem !important;
    background: var(--ed-surface) !important;
    padding: 0.42rem !important;
    border-radius: 999px !important;
    border: 1px solid var(--ed-border) !important;
    box-shadow: 0 4px 16px rgba(15, 14, 51, 0.04) !important;
    margin-bottom: 1.05rem !important;
}
.st-key-ed_nav_bar [data-testid="stRadio"] label {
    border-radius: 999px !important;
    padding: 0.48rem 1.05rem !important;
    margin: 0 !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: var(--ed-muted) !important;
    background: transparent !important;
    cursor: pointer !important;
    transition: background 0.15s ease, color 0.15s ease !important;
}
.st-key-ed_nav_bar [data-testid="stRadio"] label > div:not(:has([data-testid="stMarkdownContainer"])):not(:has(p)) {
    display: none !important;
}
.st-key-ed_nav_bar [data-testid="stRadio"] label:has(input:checked) {
    background: var(--ed-navy) !important;
    color: #FFFFFF !important;
}
.st-key-ed_nav_bar [data-testid="stRadio"] label:has(input:checked) p,
.st-key-ed_nav_bar [data-testid="stRadio"] label:has(input:checked) span {
    color: #FFFFFF !important;
}

/* Вкладки */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.45rem !important;
    border-bottom: none !important;
    background: var(--ed-surface);
    padding: 0.42rem !important;
    border-radius: 999px;
    border: 1px solid var(--ed-border);
    box-shadow: 0 4px 16px rgba(15, 14, 51, 0.04);
    margin-bottom: 1.15rem !important;
    flex-wrap: wrap;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 999px !important;
    padding: 0.48rem 1.05rem !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: var(--ed-muted) !important;
    border: none !important;
    background: transparent !important;
}
.stTabs [aria-selected="true"] {
    background: var(--ed-navy) !important;
    color: #FFFFFF !important;
}

/* Мягкие белые карточки 24px */
.mr-card, .mr-dist-card, .mr-eios-banner, .mr-privacy-banner, .mr-action-bar, .mr-kpi {
    background: var(--ed-surface) !important;
    border: 1px solid var(--ed-border) !important;
    border-radius: 24px !important;
    box-shadow: var(--ed-shadow) !important;
}
.mr-card { padding: 1.15rem 1.35rem !important; }
.mr-card-desc { color: var(--ed-muted) !important; opacity: 1 !important; }
.mr-kpi { padding: 1rem 1.15rem !important; border-top-width: 1px !important; }
.mr-kpi-label {
    color: var(--ed-indigo) !important;
    opacity: 1 !important;
    font-size: 0.72rem !important;
    letter-spacing: 0.07em !important;
}
.mr-kpi-warn .mr-kpi-label { color: #B88000 !important; }
.mr-kpi-err .mr-kpi-label { color: var(--ed-coral) !important; }
.mr-kpi-value { color: var(--ed-navy) !important; }
.mr-kpi-sub { color: var(--ed-muted) !important; opacity: 1 !important; }

div[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--ed-surface) !important;
    border: 1px solid var(--ed-border) !important;
    border-radius: 24px !important;
    box-shadow: var(--ed-shadow) !important;
    padding: 0.55rem 0.75rem !important;
}

.mr-empty {
    background: var(--ed-surface) !important;
    border: 1px dashed var(--ed-border-strong) !important;
    border-radius: 24px !important;
}
.mr-empty-icon {
    background: rgba(123, 116, 245, 0.14) !important;
    color: var(--ed-indigo) !important;
}

/* Кнопки-пилюли */
.stButton > button, .stDownloadButton > button {
    border-radius: 999px !important;
    font-weight: 700 !important;
    padding: 0.55rem 1.25rem !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease !important;
}
.stButton > button[kind="primary"] {
    background: var(--ed-navy) !important;
    border-color: var(--ed-navy) !important;
    color: #FFFFFF !important;
    box-shadow: 0 8px 20px rgba(15, 14, 51, 0.18) !important;
}
.stButton > button[kind="primary"]:hover {
    background: #1B1952 !important;
    border-color: #1B1952 !important;
}
.stButton > button[kind="secondary"], .stDownloadButton > button {
    background: var(--ed-surface) !important;
    border: 1px solid var(--ed-border) !important;
    color: var(--ed-navy) !important;
}

/* Внутренние блоки и загрузчик */
div[data-testid="stFileUploader"] section {
    background: var(--ed-soft) !important;
    border: 1.5px dashed #C7CBE3 !important;
    border-radius: 20px !important;
    padding: 1rem !important;
}
div[data-testid="stExpander"] {
    background: var(--ed-surface) !important;
    border: 1px solid var(--ed-border) !important;
    border-radius: 20px !important;
    overflow: hidden;
}
.mr-bar-ok { background: var(--ed-indigo) !important; }
.mr-bar-warn { background: var(--ed-yellow) !important; }
.mr-bar-err { background: var(--ed-coral) !important; }

/* Постоянно видимые горизонтальный и вертикальный ползунки в таблицах Streamlit */
[data-testid="stDataEditor"] .dvn-scroller::-webkit-scrollbar,
.stDataFrame .dvn-scroller::-webkit-scrollbar,
[data-testid="stDataEditor"] *::-webkit-scrollbar,
.stDataFrame *::-webkit-scrollbar {
    width: 10px !important;
    height: 11px !important;
    display: block !important;
}
[data-testid="stDataEditor"] .dvn-scroller::-webkit-scrollbar-track,
.stDataFrame .dvn-scroller::-webkit-scrollbar-track,
[data-testid="stDataEditor"] *::-webkit-scrollbar-track,
.stDataFrame *::-webkit-scrollbar-track {
    background: #EEF1F8 !important;
    border-radius: 999px !important;
}
[data-testid="stDataEditor"] .dvn-scroller::-webkit-scrollbar-thumb,
.stDataFrame .dvn-scroller::-webkit-scrollbar-thumb,
[data-testid="stDataEditor"] *::-webkit-scrollbar-thumb,
.stDataFrame *::-webkit-scrollbar-thumb {
    background: #9AA3BC !important;
    border-radius: 999px !important;
    border: 2px solid #EEF1F8 !important;
}
[data-testid="stDataEditor"] .dvn-scroller::-webkit-scrollbar-thumb:hover,
.stDataFrame .dvn-scroller::-webkit-scrollbar-thumb:hover,
[data-testid="stDataEditor"] *::-webkit-scrollbar-thumb:hover,
.stDataFrame *::-webkit-scrollbar-thumb:hover {
    background: #677294 !important;
}

/* Мобильная адаптация (смартфоны до 640px) */
@media (max-width: 640px) {
    .block-container {
        padding: 0.75rem 0.65rem 2.2rem 0.65rem !important;
    }
    .ed-hero {
        padding: 0.95rem 1rem !important;
        border-radius: 18px !important;
        gap: 0.6rem !important;
        margin-bottom: 0.75rem !important;
    }
    .ed-hero-title {
        font-size: 1.42rem !important;
    }
    .ed-hero-art {
        display: none !important;
    }
    .ed-stepper-card {
        padding: 0.85rem 0.95rem !important;
        border-radius: 18px !important;
        margin-bottom: 0.85rem !important;
    }
    .ed-stepper-list {
        display: flex !important;
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        gap: 0.55rem !important;
        padding-bottom: 0.2rem !important;
        -webkit-overflow-scrolling: touch;
        scroll-snap-type: x mandatory;
    }
    .ed-step-item {
        flex: 0 0 168px !important;
        scroll-snap-align: start;
    }
    .stTabs [data-baseweb="tab-list"] {
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        border-radius: 18px !important;
        padding: 0.32rem !important;
        gap: 0.3rem !important;
        -webkit-overflow-scrolling: touch;
    }
    .stTabs [data-baseweb="tab"],
    .st-key-ed_nav_bar [data-testid="stRadio"] label {
        white-space: nowrap !important;
        flex: 0 0 auto !important;
        padding: 0.44rem 0.85rem !important;
        font-size: 0.82rem !important;
    }
    .st-key-ed_nav_bar [data-testid="stRadio"] > div[role="radiogroup"] {
        flex-wrap: nowrap !important;
        overflow-x: auto !important;
        border-radius: 18px !important;
        padding: 0.32rem !important;
        gap: 0.3rem !important;
        -webkit-overflow-scrolling: touch;
    }
    .mr-card, .mr-dist-card, .mr-eios-banner, .mr-privacy-banner, .mr-action-bar, .mr-kpi,
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 18px !important;
    }
    .mr-card { padding: 0.95rem 1rem !important; }
    .stButton > button, .stDownloadButton > button {
        min-height: 44px !important;
    }
    input, textarea, select {
        font-size: 16px !important;
    }
}
</style>
        """,
        unsafe_allow_html=True,
    )


def _edtech_illustration_svg() -> str:
    """Плоская векторная SVG-иллюстрация (преподаватель, журнал и ноутбук)."""
    return (
        '<svg width="154" height="106" viewBox="0 0 154 106" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<rect x="10" y="14" width="66" height="78" rx="14" fill="#FFFFFF" fill-opacity="0.96"/>'
        '<rect x="20" y="26" width="32" height="6" rx="3" fill="#7B74F5"/>'
        '<rect x="20" y="39" width="46" height="6" rx="3" fill="#E4E6F3"/>'
        '<rect x="20" y="51" width="38" height="6" rx="3" fill="#E4E6F3"/>'
        '<rect x="20" y="63" width="42" height="6" rx="3" fill="#F6C344"/>'
        '<circle cx="64" cy="24" r="9" fill="#F6C344"/>'
        '<path d="M60 24L63 27L68 21" stroke="#0F0E33" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        '<rect x="64" y="42" width="76" height="50" rx="12" fill="#0F0E33"/>'
        '<rect x="72" y="50" width="60" height="30" rx="6" fill="#F6F7FB"/>'
        '<rect x="78" y="57" width="22" height="5" rx="2.5" fill="#7B74F5"/>'
        '<rect x="78" y="66" width="42" height="5" rx="2.5" fill="#F46B6B"/>'
        '<circle cx="122" cy="59" r="5" fill="#F6C344"/>'
        '<path d="M54 94H146" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="3" stroke-linecap="round"/>'
        '<circle cx="136" cy="18" r="6" fill="#F46B6B"/>'
        '<circle cx="96" cy="20" r="4" fill="#F6C344"/>'
        '</svg>'
    )


def render_edtech_hero(
    meta: dict,
    is_gigachat: bool,
    version_no: int | None = None,
    read_only: bool = False,
) -> None:
    """Отрисовывает приветственную карточку «МРСфера» с плоской SVG-графикой и статусом 152-ФЗ."""
    discipline = html.escape(str(meta.get("discipline", "Дисциплина")))
    group = html.escape(str(meta.get("group", "—")))
    module = html.escape(str(meta.get("module", "Модуль")))
    max_sc = int(meta.get("max_score", 100))
    thr_sc = int(meta.get("pass_threshold", 50))

    mode_dot = "#10B981" if is_gigachat else "#F6C344"
    mode_lbl = "GigaChat Vision активен" if is_gigachat else "Демо-режим OCR"
    ver_pill = f'<span class="ed-pill">Версия v{int(version_no)}</span>' if version_no else ""
    ro_pill = '<span class="ed-pill ed-pill-coral">Только чтение</span>' if read_only else ""

    st.markdown(
        f'<div class="ed-hero">'
        f'<div class="ed-hero-main">'
        f'<div>'
        f'<div class="ed-eyebrow">ЦИФРОВАЯ ВЕДОМОСТЬ · {discipline} · ГРУППА {group}</div>'
        f'<div class="ed-hero-title">МРСфера</div>'
        f'<p class="ed-hero-sub">Быстрый перенос оценок и пропусков с бумажного журнала в электронную ведомость и ЭИОС вуза ({module}).</p>'
        f'</div>'
        f'<div class="ed-pill-row">'
        f'<span class="ed-pill ed-pill-fz"><span class="ed-dot" style="background:#7B74F5"></span>ФЗ-152: Обезличивание активно</span>'
        f'<span class="ed-pill"><span class="ed-dot" style="background:{mode_dot}"></span>{mode_lbl}</span>'
        f'<span class="ed-pill ed-pill-warn">Порог {thr_sc} из {max_sc} б.</span>'
        f'{ver_pill}{ro_pill}'
        f'</div>'
        f'</div>'
        f'<div class="ed-hero-art">'
        f'<div class="ed-hero-art-text">'
        f'<div class="ed-art-kicker">МОДУЛЬНО-РЕЙТИНГОВАЯ СИСТЕМА</div>'
        f'<div class="ed-art-heading">Фото журнала → готовая ведомость за 1–2 минуты</div>'
        f'<div class="ed-art-meta">Сверка ФИО 1-к-1 · контроль пропусков · выгрузка в ЭИОС</div>'
        f'</div>'
        f'{_edtech_illustration_svg()}'
        f'</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_edtech_stepper(
    has_group: bool,
    has_image: bool,
    has_table: bool,
    has_ai: bool,
    version_count: int,
) -> None:
    """Отрисовывает трекер 5 этапов с тёмно-синими бейджами и жёлтыми прогресс-линиями."""
    steps = [
        ("Загрузка журнала", "Список и фото готовы" if (has_group and has_image) else "Выбор списка и фото", has_group and has_image, not (has_group and has_image)),
        ("OCR и ИИ-валидация", "Распознано" if has_table else "Ожидает запуска", has_table, has_group and has_image and not has_table),
        ("Сверка Было → Стало", f"Версий: {version_count}" if has_table else "Проверка ячеек", has_table, False),
        ("Аналитика рисков", "Сводка сформирована" if has_ai else "По желанию", has_ai, has_table and not has_ai),
        ("Экспорт и ЭИОС", "Готово к переносу" if has_table else "После сверки", False, has_table and has_ai),
    ]
    cards_html = []
    for idx, (title, status, done, active) in enumerate(steps, start=1):
        pct = 100 if done else (48 if active else 10)
        item_cls = "ed-step-item ed-step-item-active" if active else "ed-step-item"
        cards_html.append(
            f'<div class="{item_cls}">'
            f'<div class="ed-step-top">'
            f'<span class="ed-step-num">{idx}</span>'
            f'<div class="ed-step-title">{html.escape(title)}</div>'
            f'</div>'
            f'<div class="ed-step-status">{html.escape(status)}</div>'
            f'<div class="ed-progress-track"><div class="ed-progress-fill" style="width:{pct}%"></div></div>'
            f'</div>'
        )

    st.markdown(
        f'<div class="ed-stepper-card">'
        f'<div class="ed-stepper-head">'
        f'<div class="ed-stepper-heading">Маршрут оцифровки журнала</div>'
        f'<span class="ed-pill">Этапов: 5</span>'
        f'</div>'
        f'<div class="ed-stepper-list">{"".join(cards_html)}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
