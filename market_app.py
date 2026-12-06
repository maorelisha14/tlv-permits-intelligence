import html
import inspect
import io
import json
import os
import re
import time
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from dotenv import load_dotenv
from supabase import create_client

from nb_display import normalize_neighborhood_column
from theme_ui import render_theme_toggle, theme_css
from transit_scope import in_whitelist as transit_in_scope
from transit_ui import TRANSIT_COLUMNS, render_transit_panel
from utils import (dev_contact_index, dev_name_index, developer_contact_links, grid_whatsapp_value, resolve_dev_contact,
                   resolve_dev_display_name)

# ---------------------------------------------------------
# 0. Design tokens (Emerald / Deep Teal)
# ---------------------------------------------------------
TEAL = "#0D9488"
EMERALD = "#059669"
TEAL_HOVER = "#0F766E"
MINT = "#ECFDF5"
NAVY = "#0F172A"
SLATE = "#334155"
SLATE_SOFT = "#64748B"
AMBER = "#D97706"

REFRESH_OPTIONS = {"כבוי": 0, "כל שעה": 3600, "כל 6 שעות": 6 * 3600, "פעם ביום": 24 * 3600}
VIEW_OPTIONS = ["טבלה", "כרטיסים"]
SORT_OPTIONS = {
    "שם פרויקט (א-ת)": ("project_name", True),
    "יזם (א-ת)": ("developer_name", True),
    "עיר (א-ת)": ("city", True),
    "מספר יח״ד (גבוה לנמוך)": ("total_units", False),
    "מספר יח״ד (נמוך לגבוה)": ("total_units", True),
    "מחיר מינימום (נמוך לגבוה)": ("price_min", True),
    "מחיר מינימום (גבוה לנמוך)": ("price_min", False),
}
SIZE_ALL = "הכל"
SIZE_TARGET = "יעד בוטיק: 15–30 יח״ד"
SIZE_UNKNOWN = "ללא מספר יח״ד ידוע"
SIZE_BIG = "גדולים: 31+ יח״ד"
SOURCE_ALL, SOURCE_MERGED, SOURCE_MADLAN, SOURCE_YAD2 = "הכל", "מאוחד (מדלן + יד 2)", "מדלן", "יד 2"
PRICE_FLOOR, PRICE_CEIL = 2_000_000, 3_000_000
CARDS_PER_PAGE = 60

_ST_VERSION = tuple(int(p) for p in st.__version__.split(".")[:2] if p.isdigit())
STRETCH = {"width": "stretch"} if _ST_VERSION >= (1, 50) else {"use_container_width": True}
VBOTTOM = {"vertical_alignment": "bottom"} if _ST_VERSION >= (1, 36) else {}


def col_width(px: int, named: str):
    return px if _ST_VERSION >= (1, 50) else named


ALIGN_RIGHT = {"alignment": "right"} if "alignment" in inspect.signature(st.column_config.TextColumn).parameters else {}

# ---------------------------------------------------------
# 1. Page setup
# ---------------------------------------------------------
st.set_page_config(
    page_title="מאגר פרויקטי מגורים — מדלן ויד 2",
    page_icon="🏘️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------
# 2. CSS - RTL, responsive, emerald palette
# ---------------------------------------------------------
BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;600;700;800&display=swap');

:root {
  --navy: #0F172A; --slate: #334155; --slate-soft: #64748B;
  --teal: #0D9488; --emerald: #059669; --teal-hover: #0F766E; --mint: #ECFDF5;
  --card: #FFFFFF; --canvas: #F1F5F9; --border: #E2E8F0;
}

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
  background-color: var(--canvas) !important; color: var(--navy) !important; color-scheme: light;
}
[data-testid="stMain"], [data-testid="stSidebarContent"] { direction: rtl; text-align: right; }
.stApp, .stApp :where(p, label, h1, h2, h3, h4, h5, h6, li, a, button, input, textarea, th, td) {
  font-family: Heebo, 'Segoe UI', Arial, sans-serif;
}
.block-container { padding: 1.4rem 2rem 4rem 2rem !important; max-width: 1400px; }

.stApp :where(h1, h2, h3, h4, h5, h6, p, span, label, li, small, div[data-testid="stMarkdownContainer"]) { color: var(--navy) !important; }
.stApp :where([data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] *) { color: var(--slate-soft) !important; }

header[data-testid="stHeader"] { background: transparent !important; }
#MainMenu, footer, [data-testid="stDeployButton"], [data-testid="stToolbar"] { visibility: hidden !important; }
[data-testid="collapsedControl"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {
  display: flex !important; visibility: visible !important; opacity: 1 !important; z-index: 1000;
}
[data-testid="stSidebarCollapsedControl"] *, [data-testid="stExpandSidebarButton"] *,
[data-testid="stSidebarCollapseButton"] * { color: var(--navy) !important; }

/* hero */
.stApp .hero {
  background: linear-gradient(135deg, #064E3B 0%, #0F766E 55%, #0D9488 130%);
  border-radius: 18px; padding: 26px 30px; margin-bottom: 18px; box-shadow: 0 10px 30px rgba(6, 78, 59, 0.20);
}
.stApp .hero .hero-title { color: #FFFFFF !important; font-size: 1.9rem; font-weight: 800; line-height: 1.25; margin: 0; }
.stApp .hero .hero-sub { color: #D1FAE5 !important; font-size: 0.98rem; margin-top: 6px; }
.stApp .hero .chips { margin-top: 14px; display: flex; flex-wrap: wrap; gap: 8px; }
.stApp .hero .chip {
  color: #ECFDF5 !important; background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.22);
  border-radius: 999px; padding: 4px 12px; font-size: 0.8rem; font-weight: 500;
}

/* KPI cards */
.stApp .kpi-card {
  background: var(--card); border: 1px solid var(--border); border-radius: 14px; border-top: 4px solid var(--accent, #0D9488);
  padding: 16px 20px 14px 20px; height: 100%; min-height: 118px;
  box-shadow: 0 1px 2px rgba(15,23,42,0.05), 0 8px 20px rgba(15,23,42,0.06); text-align: right; direction: rtl;
}
.stApp .kpi-card .kpi-title { color: #64748B !important; font-size: 0.86rem; font-weight: 600; }
.stApp .kpi-card .kpi-value { color: var(--accent, #0D9488) !important; font-size: 1.85rem; font-weight: 800; line-height: 1.2; margin: 6px 0 2px 0; white-space: nowrap; }
.stApp .kpi-card .kpi-sub { color: #64748B !important; font-size: 0.78rem; font-weight: 500; }

[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--card) !important; border: 1px solid var(--border) !important; border-radius: 16px !important;
  box-shadow: 0 1px 2px rgba(15,23,42,0.05), 0 8px 20px rgba(15,23,42,0.05);
}
.stApp .card-title { color: #0F172A !important; font-size: 1.02rem; font-weight: 700; margin: 2px 0 0 0; }
.stApp .card-sub { color: #64748B !important; font-size: 0.8rem; margin: 0 0 4px 0; }
[data-testid="stDataFrame"] { border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }

/* tabs */
.stTabs [role="tablist"] {
  gap: 6px; background: #E2E8F0 !important; padding: 5px !important; border-radius: 14px; width: fit-content; max-width: 100%;
  overflow-x: auto; direction: rtl; border-bottom: none !important; box-shadow: none !important;
}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"], .stTabs .react-aria-SelectionIndicator { display: none !important; }
.stApp .stTabs [role="tab"] { background: transparent !important; border-radius: 10px !important; padding: 8px 18px !important; height: auto !important; border: none !important; }
.stApp .stTabs [role="tab"], .stApp .stTabs [role="tab"] * { color: #334155 !important; font-weight: 600; }
.stApp .stTabs [role="tab"]:hover { background: #CBD5E1 !important; }
.stApp .stTabs [role="tab"][aria-selected="true"] { background: #0D9488 !important; box-shadow: 0 4px 12px rgba(13,148,136,0.30) !important; }
.stApp .stTabs [role="tab"][aria-selected="true"], .stApp .stTabs [role="tab"][aria-selected="true"] * { color: #FFFFFF !important; }
/* project-panel tab bar (the 4-tab list): full width, tabs share it evenly, labels wrap instead of clipping / scrolling */
.stApp .stTabs [role="tablist"]:has(> [role="tab"]:nth-of-type(4)) {
  width: 100% !important; max-width: 100% !important; box-sizing: border-box; overflow: visible !important;
  padding: 6px 8px !important; gap: 6px; justify-content: space-between; display: flex;
}
.stApp .stTabs [role="tablist"]:has(> [role="tab"]:nth-of-type(4)) > [role="tab"] {
  flex: 1 1 0 !important; min-width: 0 !important; width: auto !important; justify-content: center; align-items: center;
  padding-inline: 0.55rem !important; padding-block: 8px !important;
}
.stApp .stTabs [role="tablist"]:has(> [role="tab"]:nth-of-type(4)) > [role="tab"],
.stApp .stTabs [role="tablist"]:has(> [role="tab"]:nth-of-type(4)) > [role="tab"] * {
  font-size: 0.86rem !important; white-space: normal !important; text-align: center !important; line-height: 1.25 !important;
  overflow-wrap: anywhere; overflow: visible !important; text-overflow: clip !important;
}

/* sidebar */
[data-testid="stSidebar"] { background: #FFFFFF !important; border-left: 1px solid var(--border); border-right: 1px solid var(--border); }
.stApp .sb-hero { background: linear-gradient(135deg, #064E3B, #0D9488); border-radius: 14px; padding: 16px 18px; margin-bottom: 6px; }
.stApp .sb-hero .sb-hero-title { color: #FFFFFF !important; font-size: 1.15rem; font-weight: 800; }
.stApp .sb-hero .sb-hero-sub { color: #D1FAE5 !important; font-size: 0.78rem; margin-top: 2px; }
.stApp .sb-section { color: #0F766E !important; font-size: 0.95rem; font-weight: 700; margin: 4px 0 6px 0; }
.sb-divider { height: 1px; background: #E2E8F0; margin: 14px 0 12px 0; }

/* inputs */
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="select"] > div:focus-within { border-color: #0D9488 !important; box-shadow: 0 0 0 3px rgba(13,148,136,0.18); }
.stApp span[data-baseweb="tag"] { background-color: #0D9488 !important; border-radius: 8px !important; }
[data-testid="stSlider"] [data-testid="stTickBarMin"], [data-testid="stSlider"] [data-testid="stTickBarMax"],
[data-testid="stSlider"] [data-testid="stSliderThumbValue"] { color: #0F766E !important; font-weight: 700; }
[data-testid="stExpander"] { border: 1px solid #E2E8F0 !important; border-radius: 12px !important; background: #F8FAFC !important; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * { color: #0F172A !important; font-weight: 600; }

/* buttons */
.stApp button[kind="secondary"], .stApp [data-testid="stBaseButton-secondary"],
.stApp [data-testid="stDownloadButton"] button {
  background: #FFFFFF !important; border: 1px solid #0D9488 !important; border-radius: 10px !important;
}
.stApp button[kind="secondary"] p, .stApp [data-testid="stBaseButton-secondary"] p,
.stApp [data-testid="stDownloadButton"] button p { color: #0D9488 !important; font-weight: 700; }
.stApp button[kind="secondary"]:hover, .stApp [data-testid="stBaseButton-secondary"]:hover,
.stApp [data-testid="stDownloadButton"] button:hover { background: #0F766E !important; border-color: #0F766E !important; }
.stApp button[kind="secondary"]:hover p, .stApp [data-testid="stBaseButton-secondary"]:hover p,
.stApp [data-testid="stDownloadButton"] button:hover p { color: #FFFFFF !important; }
.stApp [data-testid="stAlert"] { border-radius: 12px; }

/* RTL strictness */
.stApp .hero, .stApp .hero * { direction: rtl; text-align: right; }
.stApp .card-title, .stApp .card-sub, .stApp .table-caption, .stApp .kpi-card, .stApp .kpi-card * { direction: rtl; text-align: right; }
.stApp .table-caption { color: #64748B !important; font-size: 0.82rem; margin: 8px 0 0 0; padding-right: 4px; width: 100%; display: block; }
[data-testid="stMain"] [data-testid="stWidgetLabel"], [data-testid="stMain"] [data-testid="stWidgetLabel"] * { direction: rtl; text-align: right; }
[data-testid="stSidebar"] [data-testid="stWidgetLabel"], [data-testid="stSidebar"] [data-testid="stWidgetLabel"] * { direction: rtl; text-align: right; width: 100%; }
[data-testid="stMain"] [data-testid="stAlert"], [data-testid="stMain"] [data-testid="stExpander"] summary { direction: rtl; text-align: right; }
[data-testid="stMain"] [data-testid="stRadio"] label { direction: rtl; }
[data-testid="stSidebar"] :where(label, p, h1, h2, h3, h4, small, [data-testid="stWidgetLabel"], [data-testid="stCaptionContainer"],
  div[data-testid="stMarkdownContainer"]) { direction: rtl; text-align: right; }
[data-testid="stSidebar"] [data-baseweb="select"], [data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-baseweb="select"] input, [data-testid="stSidebar"] [data-testid="stTextInput"] input { direction: rtl; text-align: right; }
[data-testid="stSidebar"] [data-baseweb="select"] > div { justify-content: flex-start; }
[data-testid="stSidebar"] [data-testid="stMultiSelect"], [data-testid="stSidebar"] [data-testid="stSelectbox"],
[data-testid="stMain"] [data-testid="stSelectbox"] { direction: rtl; text-align: right; }
[data-testid="stMultiSelectTagsContainer"] { direction: rtl; justify-content: flex-start; }
[data-testid="stSlider"] { direction: ltr; }
[role="listbox"], [role="listbox"] [role="option"], [role="listbox"] [role="option"] * { direction: rtl !important; text-align: right; }

/* ---------- project cards ---------- */
.stApp .cards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; direction: rtl; }
.stApp .pcard {
  background: #FFFFFF; border: 1px solid var(--border); border-radius: 16px; padding: 16px 18px; direction: rtl; text-align: right;
  border-top: 4px solid #0D9488; box-shadow: 0 1px 2px rgba(15,23,42,0.05), 0 8px 20px rgba(15,23,42,0.06);
  display: flex; flex-direction: column; gap: 6px;
}
.stApp .pcard.is-target { border-top-color: #059669; background: linear-gradient(180deg, #ECFDF5 0%, #FFFFFF 38%); }
.stApp .pcard .p-name { color: #0F172A !important; font-size: 1.08rem; font-weight: 800; line-height: 1.3; }
.stApp .pcard .p-dev { color: #334155 !important; font-size: 0.9rem; font-weight: 600; }
.stApp .pcard .p-loc { color: #64748B !important; font-size: 0.85rem; }
.stApp .pcard .p-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 2px; }
.stApp .pcard .p-units { color: #0F172A !important; font-size: 0.9rem; font-weight: 600; }
.stApp .pcard .p-price { color: #0F766E !important; font-size: 1rem; font-weight: 800; }
.stApp .pcard .p-price.none { color: #94A3B8 !important; font-weight: 600; }
.stApp .badge { display: inline-block; border-radius: 999px; padding: 2px 10px; font-size: 0.74rem; font-weight: 700; }
.stApp .badge.target { background: #059669; color: #FFFFFF !important; }
.stApp .badge.merged { background: #CCFBF1; color: #0F766E !important; border: 1px solid #5EEAD4; }
.stApp .badge.ok { background: #D1FAE5; color: #065F46 !important; border: 1px solid #6EE7B7; }
.stApp .badge.warn { background: #FEF3C7; color: #92400E !important; border: 1px solid #FCD34D; }
.stApp .badge.grey { background: #E2E8F0; color: #334155 !important; border: 1px solid #CBD5E1; }
.stApp .chip-tag { display: inline-block; background: #CCFBF1; color: #0F766E !important; border: 1px solid #5EEAD4; border-radius: 999px;
  padding: 3px 12px; margin: 0 0 6px 6px; font-size: 0.85rem; font-weight: 700; }
.stApp .kv-row { display: flex; justify-content: space-between; gap: 12px; padding: 5px 0; border-bottom: 1px dashed #E2E8F0; direction: rtl; }
.stApp .kv-row:last-child { border-bottom: none; }
.stApp .kv-row .k { color: #64748B !important; font-size: 0.85rem; font-weight: 600; }
.stApp .kv-row .v { color: #0F172A !important; font-size: 0.92rem; font-weight: 700; text-align: left; }
.stApp .panel-head { background: #FFFFFF; border: 1px solid var(--border); border-radius: 16px; border-right: 6px solid #0D9488; padding: 16px 22px;
  direction: rtl; text-align: right; margin-top: 8px; }
.stApp .panel-head .ph-title { color: #0F172A !important; font-size: 1.3rem; font-weight: 800; }
.stApp .panel-head .ph-sub { color: #475569 !important; font-size: 0.92rem; margin-top: 4px; }

/* st.metric: smaller value font + no ellipsis so full prices (e.g. ₪6,467,500) and long KPI labels are always readable */
[data-testid="stMetric"] { padding: 4px 0 6px 0 !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] > div, [data-testid="stMetricValue"] * {
  font-size: clamp(1.1rem, 1.55vw, 1.5rem) !important; line-height: 1.25 !important; font-weight: 800 !important;
  overflow: visible !important; text-overflow: clip !important; white-space: nowrap !important; max-width: none !important;
}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] *, [data-testid="stMetricLabel"] p {
  font-size: 0.82rem !important; line-height: 1.25 !important; font-weight: 600 !important;
  overflow: visible !important; text-overflow: clip !important; white-space: normal !important; max-width: none !important;
}
.stApp a.src-link, .stApp a.src-link:visited {
  display: inline-block; border: 1px solid #0D9488; color: #0D9488 !important; background: #FFFFFF; border-radius: 8px;
  padding: 2px 10px; font-size: 0.8rem; font-weight: 700; text-decoration: none;
}
.stApp a.src-link:hover { background: #0F766E; border-color: #0F766E; color: #FFFFFF !important; }
.stApp a.act-btn, .stApp a.act-btn:visited, .stApp span.act-btn {
  display: inline-block; border-radius: 8px; padding: 3px 11px; font-size: 0.8rem; font-weight: 700; text-decoration: none;
}
.stApp a.act-btn.wa, .stApp a.act-btn.wa:visited { background: #16A34A; border: 1px solid #16A34A; color: #FFFFFF !important; }
.stApp a.act-btn.wa:hover { background: #15803D; border-color: #15803D; }
.stApp a.act-btn.tel, .stApp a.act-btn.tel:visited { background: #FFFFFF; border: 1px solid #0D9488; color: #0D9488 !important; }
.stApp a.act-btn.mail, .stApp a.act-btn.mail:visited { background: #FFFFFF; border: 1px solid #2563EB; color: #2563EB !important; }
.stApp a.act-btn.tel:hover, .stApp a.act-btn.mail:hover { background: #F1F5F9; }
.stApp .c-block { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 4px 0; width: 100%; }
.stApp a.mail-addr, .stApp a.mail-addr:visited { display: inline-block; margin: 0 6px; font-size: 0.8rem; color: #2563EB !important; user-select: all; }
.stApp span.act-btn.off { background: #F1F5F9; border: 1px dashed #CBD5E1; color: #94A3B8 !important; font-weight: 600; }
.stApp .detail-box { background: #FFFFFF; border: 1px solid var(--border); border-radius: 16px; padding: 18px 22px; direction: rtl; text-align: right; }
.stApp .detail-box .d-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px 24px; margin-top: 12px; }
.stApp .detail-box .d-label { color: #64748B !important; font-size: 0.78rem; font-weight: 600; }
.stApp .detail-box .d-value { color: #0F172A !important; font-size: 1rem; font-weight: 600; }

/* responsive */
@media (max-width: 992px) {
  .block-container { padding: 1rem 1rem 3rem 1rem !important; }
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: 0.75rem !important; }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"], [data-testid="stHorizontalBlock"] > [data-testid="column"] { min-width: 100% !important; flex: 1 1 100% !important; }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has(.kpi-card), [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.kpi-card) {
    min-width: calc(50% - 0.5rem) !important; flex: 1 1 calc(50% - 0.5rem) !important;
  }
}
@media (max-width: 560px) {
  .stApp .stTabs [role="tablist"] { width: 100%; }
  .stApp .hero { padding: 18px 18px; border-radius: 14px; }
  .stApp .hero .hero-title { font-size: 1.35rem; }
  .stApp .kpi-card .kpi-value { font-size: 1.5rem; }
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:has(.kpi-card), [data-testid="stHorizontalBlock"] > [data-testid="column"]:has(.kpi-card) { min-width: 100% !important; flex: 1 1 100% !important; }
}

/* Readable inputs: dark text on light controls (placeholders + labels included); tags stay white on teal; tooltips RTL */
.stApp input, .stApp textarea, div[data-testid="stTextInput"] input { color: #0F172A !important; -webkit-text-fill-color: #0F172A !important; caret-color: #0F172A !important; }
div[data-testid="stSelectbox"] *, div[data-testid="stMultiSelect"] *, div[data-baseweb="select"] *, div[data-baseweb="input"] *,
div[data-baseweb="popover"] *, [role="listbox"] *, [role="option"] * { color: #0F172A !important; -webkit-text-fill-color: #0F172A !important; }
div[data-baseweb="input"], div[data-baseweb="select"] > div { background-color: #FFFFFF !important; border-color: #CBD5E1 !important; }
div[data-baseweb="popover"] ul, [role="listbox"] { background-color: #FFFFFF !important; }
[role="option"]:hover, [role="option"][aria-selected="true"],
div[data-baseweb="popover"] li[data-baseweb="option"]:hover, div[data-baseweb="popover"] li[data-baseweb="option"][aria-selected="true"] { background-color: #CCFBF1 !important; }
.stApp input::placeholder, .stApp textarea::placeholder, div[data-baseweb="select"] ::placeholder {
  color: #64748B !important; -webkit-text-fill-color: #64748B !important; opacity: 1 !important;
}
.stApp span[data-baseweb="tag"], .stApp span[data-baseweb="tag"] * { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
[data-testid="stTooltipContent"], [data-testid="stTooltipContent"] * { direction: rtl !important; text-align: right !important; unicode-bidi: plaintext; }
</style>
"""
st.markdown(BASE_CSS, unsafe_allow_html=True)
st.markdown(theme_css(accent="#0F766E", light_hover="#CCFBF1"), unsafe_allow_html=True)   # Light / Dark layer (after BASE_CSS so it wins)

# ---------------------------------------------------------
# 3. Supabase connection + cached data loading
# ---------------------------------------------------------
load_dotenv(Path(__file__).resolve().parent / ".env")

MARKET_TABLE = "market_target_projects"
PAGE_SIZE = 1000


def get_config(key: str) -> str:
    value = os.getenv(key)
    if not value:
        try:
            if key in st.secrets:
                value = str(st.secrets[key])
        except Exception:
            value = ""
    return (value or "").strip().strip('"').strip("'")


def normalize_supabase_url(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    for suffix in ("/rest/v1", "/rest", "/v1"):
        if url.endswith(suffix):
            url = url[: -len(suffix)].rstrip("/")
    if url and not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


SUPABASE_URL = normalize_supabase_url(get_config("SUPABASE_URL"))
SUPABASE_KEY = get_config("SUPABASE_KEY")

_missing = [k for k, v in (("SUPABASE_URL", SUPABASE_URL), ("SUPABASE_KEY", SUPABASE_KEY)) if not v]
if _missing:
    st.error(
        "חסרים מפתחות התחברות: " + ", ".join(_missing) + ". "
        "הגדר אותם בקובץ .env (מקומית) או ב-Secrets של Streamlit Cloud."
    )
    st.stop()


@st.cache_resource
def init_supabase():
    return create_client(SUPABASE_URL, SUPABASE_KEY)


# ---------------------------------------------------------
# Favorites ("❤️ אהבתי") + editable developer deal terms.
# GUARDRAIL: these helpers touch ONLY public.project_favorites. market_target_projects is read-only here.
# ---------------------------------------------------------
FAV_TABLE = "project_favorites"
FAV_FIELDS = {  # db column -> Hebrew grid label
    "payment_terms": "תנאי תשלום",
    "indexation_exemption": "פטור מהצמדות",
    "lawyer_fee_exemption": 'פטור שכ"ט עו"ד יזם',
    "parking": "חניה",
    "storage": "מחסן",
    "air_conditioning": "מזגן",
    "mamad": 'ממ"ד',
}


FAV_BOOL = ("indexation_exemption", "lawyer_fee_exemption", "storage", "air_conditioning", "mamad")
FAV_CHOICES = {"payment_terms": ["", "10-90", "15-85", "20-80"], "parking": ["", "תת קרקעית", "מתקן", "אין"]}
FAV_DEFAULTS = {k: (False if k in FAV_BOOL else "") for k in FAV_FIELDS}   # a newly liked project starts with these


def fav_bool(v) -> bool:
    """Legacy-safe: bool / '' / None / NaN / 'true' / 'כן' ... -> clean python bool."""
    if isinstance(v, str):
        return v.strip().lower() in ("true", "t", "1", "yes", "y", "כן", "v", "✓", "✔")
    try:
        return False if v is None or pd.isna(v) else bool(v)
    except (TypeError, ValueError):
        return False


def fav_choice(v, options: list) -> str:
    """None / NaN / unexpected legacy value -> '' so SelectboxColumn always renders."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return ""
    s = str(v).strip()
    return s if s in options else ""


def _native(v):
    """numpy / pandas scalar -> plain python (supabase-py JSON-encodes the payload)."""
    return v.item() if hasattr(v, "item") else v


def load_favorites() -> dict:
    """{str(project_id): row} for every is_favorite = true row. Never cached: it must reflect the latest save."""
    try:
        rows = init_supabase().table(FAV_TABLE).select("*").eq("is_favorite", True).execute().data or []
    except Exception as e:  # noqa: BLE001
        st.session_state["_fav_error"] = str(e)[:200]
        return {}
    st.session_state.pop("_fav_error", None)
    return {str(r["project_id"]): r for r in rows}


def _now() -> str:
    return pd.Timestamp.now("UTC").isoformat()


def set_favorite_flags(likes: list, unlikes: list) -> None:
    """Soft like / unlike. NEVER deletes a project_favorites row and never touches the 7 deal-term columns of an existing row.
    like   -> existing row: update ONLY is_favorite=True (+updated_at, saved terms reappear); no row yet: insert with empty terms.
    unlike -> update ONLY is_favorite=False (+updated_at); terms stay in the DB."""
    sb_client = init_supabase()
    wanted = {str(_native(p)): _native(p) for p in list(likes) + list(unlikes)}
    if not wanted:
        return
    existing = {str(r["project_id"]) for r in (sb_client.table(FAV_TABLE).select("project_id").execute().data or [])}
    now = _now()
    inserts = [{"project_id": _native(p), "is_favorite": True, **FAV_DEFAULTS, "updated_at": now}
               for p in likes if str(_native(p)) not in existing]
    if inserts:
        sb_client.table(FAV_TABLE).insert(inserts).execute()
    for p in likes:
        if str(_native(p)) in existing:
            sb_client.table(FAV_TABLE).update({"is_favorite": True, "updated_at": now}).eq("project_id", _native(p)).execute()
    for p in unlikes:
        if str(_native(p)) in existing:
            sb_client.table(FAV_TABLE).update({"is_favorite": False, "updated_at": now}).eq("project_id", _native(p)).execute()


def like_project(project_id) -> None:
    set_favorite_flags([project_id], [])


def unlike_project(project_id) -> None:
    set_favorite_flags([], [project_id])


def toggle_favorite(label, project_id, currently_fav: bool) -> None:
    """Soft toggle + toast + clean rerun. The table selection is reset (rows re-pin, positions shift) and the project stays open via `_sel_label`."""
    try:
        (unlike_project if currently_fav else like_project)(project_id)
    except Exception as exc:  # noqa: BLE001
        st.error(f"עדכון המועדפים נכשל: {exc}")
        return
    st.session_state["_sel_label"] = label
    st.session_state["_tbl_ver"] = st.session_state.get("_tbl_ver", 0) + 1
    st.session_state["_fav_toast"] = "הוסר מהמועדפים" if currently_fav else "נוסף למועדפים ❤️"
    st.rerun()


def save_favorite_edits(edits: list) -> tuple[int, int]:
    """edits: [{'project_id', 'is_favorite', <7 fields>}] -> (liked, soft-unliked). One upsert: edited terms are saved for every row;
    an unchecked row gets is_favorite=False but is never deleted and keeps its terms."""
    now = _now()
    rows = [{"project_id": _native(e["project_id"]), "is_favorite": bool(e.get("is_favorite", True)), "updated_at": now,
             **{k: (fav_bool(e.get(k)) if k in FAV_BOOL else fav_choice(e.get(k), FAV_CHOICES[k])) for k in FAV_FIELDS}} for e in edits]
    for r, e in zip(rows, edits):
        for k in FAV_CHOICES:
            if not r[k] and e.get("_keep_" + k):
                r[k] = e["_keep_" + k]
    if rows:
        init_supabase().table(FAV_TABLE).upsert(rows, on_conflict="project_id").execute()
    n_on = sum(r["is_favorite"] for r in rows)
    return n_on, len(rows) - n_on


EXPECTED_COLUMNS = {
    "id": None, "project_name": "", "developer_name": "", "city": "", "address": "",
    "total_units": None, "is_target_unit_count": False, "price_min": None, "price_max": None, "source_urls": None,
    "price_per_sqm": None, "sold_units_count": None, "neighborhood": None, "developer_id": None,
    # project-level sales / marketing contact (contact_scope.sql): separate from the corporate developer contact
    "project_sales_phone": None, "project_sales_email": None, "project_marketing_firm": None, "project_contact_source": None, "contact_scope": None,
    # LRT + Metro proximity (enrich_transit.py): shown only in the project panel's transit tab, never as table columns
    **TRANSIT_COLUMNS,
}


_URL_RE = re.compile(r"https?://[^\s\"'<>,\]\[{}]+", re.I)


def _classify_url(url: str, out: dict) -> None:
    low = url.lower()
    if "madlan" in low:
        out.setdefault("madlan", url)
    elif "yad2" in low:
        out.setdefault("yad2", url)


def parse_source_urls(raw) -> dict:
    """Return {'madlan': url|None, 'yad2': url|None} from a dict / list / JSON string / plain string."""
    out: dict = {}

    def walk(obj, key_hint: str = "") -> None:
        if obj is None:
            return
        if isinstance(obj, dict):
            for k, v in obj.items():
                walk(v, str(k).lower())
        elif isinstance(obj, (list, tuple, set)):
            for v in obj:
                walk(v, key_hint)
        elif isinstance(obj, str):
            text = obj.strip()
            if not text:
                return
            if text[:1] in "{[":
                try:
                    walk(json.loads(text), key_hint)
                    return
                except (ValueError, TypeError):
                    pass
            urls = _URL_RE.findall(text) or ([text] if text.startswith("www.") else [])
            for u in urls:
                u = "https://" + u if u.startswith("www.") else u
                before = len(out)
                _classify_url(u, out)
                if len(out) == before and key_hint in ("madlan", "yad2") and key_hint not in out:
                    out[key_hint] = u

    try:
        walk(raw)
    except Exception:
        pass
    return {"madlan": out.get("madlan"), "yad2": out.get("yad2")}


def fetch_developers(supabase) -> dict:
    """{developer_id: {is_placeholder, email, phone_mobile, phone_landline}} - {} if the table is unavailable."""
    out, offset = {}, 0
    try:
        while True:
            batch = (supabase.table("developers").select("id,canonical_name,normalized_key,is_placeholder,email,phone_mobile,phone_landline")
                     .order("id").range(offset, offset + PAGE_SIZE - 1).execute().data)
            out.update({d["id"]: d for d in batch})
            if len(batch) < PAGE_SIZE:
                return out
            offset += PAGE_SIZE
    except Exception:
        return {}


def fetch_developer_aliases(supabase) -> dict:
    """{raw developer_name: developer_id} - {} if the table is unavailable."""
    out, offset = {}, 0
    try:
        while True:
            batch = (supabase.table("developer_aliases").select("alias,developer_id")
                     .order("alias").range(offset, offset + PAGE_SIZE - 1).execute().data)
            out.update({a["alias"]: a["developer_id"] for a in batch})
            if len(batch) < PAGE_SIZE:
                return out
            offset += PAGE_SIZE
    except Exception:
        return {}


# ---------------------------------------------------------
# 3b. Stage 3 helpers - Channel A data (neighborhood_metrics, audience / deal signals) with Hebrew display labels
# ---------------------------------------------------------
METRICS_TABLE = "neighborhood_metrics"
TOWN_LABEL = "כלל היישוב"
# STRICT FIELD POLICY: these two are stored for internal use only and are dropped at load time -> they can never reach the UI.
INTERNAL_METRIC_COLUMNS = ("internal_price_yoy_3r", "internal_price_change_idx")

# stored tag (raw_data.audience_signals.tags[]) -> natural Hebrew label.  Filtering always uses the stored tag.
AUDIENCE_LABELS = {
    "shabbat_elevator": "מעלית שבת",
    "sukkah_balcony": "מרפסת סוכה",
    "double_sink": "כיור כפול",
    "synagogue": "בית כנסת",
    "hightech": "הייטק",
    "light_rail": "רכבת קלה",
    "urban_renewal": "פינוי בינוי",
    "tama38": 'תמ"א 38',
    "price_for_resident_program": "מחיר למשתכן",
}
PROFILE_ORDER = ["חילוני", "חילוני-מסורתי", "מסורתי", "דתי / דתי-לאומי", "דתי-חרדי", "חרדי", "מעורב", "ערבי"]
STREAM_ORDER = ["חרדי - ליטאי", "חרדי - חסידי", "חרדי - ספרדי", 'חרדי - חב"ד', "חרדי - אשכנזי (לא מובחן)", "חרדי - מעורב / כלל-חרדי"]
AMENITY_LABELS = {"parking": "חניה", "storage": "מחסן", "balcony": "מרפסת", "garden": "גינה / דירות גן", "pool": "בריכה", "gym": "חדר כושר",
                  "lobby": "לובי", "concierge": "שמירה / קבלה", "safe_room": 'ממ"ד', "view": "נוף", "rooftop": "גג / פנטהאוז", "smart_home": "בית חכם",
                  "park_nearby": "ליד פארק", "duplex": "דופלקס", "elevator": "מעלית"}
STAGE_LABELS = {"planning": "בתכנון", "pre_construction": "לפני תחילת בנייה", "under_construction": "בבנייה", "completed": "הושלם",
                "on_hold": "מוקפא", "rejected": "נדחה", "sales_completed": "המכירות הושלמו"}
SIZE_LABELS = {"small": "פרויקט קטן (עד 14 יח״ד)", "boutique": "בוטיק (15 עד 30 יח״ד)", "mid": "בינוני (31 עד 60 יח״ד)", "large": "גדול (מעל 60 יח״ד)"}
PROMO_LABELS = {"on_sale": "במבצע", "new_project": "פרויקט חדש", "last_units": "דירות אחרונות", "marketing_discount_banner": "באנר הטבה שיווקי"}
PROFILE_LEVEL_LABELS = {"stat_area": "האזור הסטטיסטי של הפרויקט", "neighborhood": "השכונה", "ballot_interpolated": "קלפיות סמוכות (אינטרפולציה)", "locality": "היישוב"}
STREAM_BASIS_LABELS = {"ballot_box_votes": "לפי יחס ג׳ (יהדות התורה) מול ש״ס בקלפיות", "name_marker": "לפי סימון בשם השכונה", "verified_source": "לפי מקור מאומת"}
SECTOR_LABELS = {"secular": "חילוני", "traditional": "מסורתי", "religious_national": "דתי-לאומי", "haredi": "חרדי", "arab": "ערבי", "mixed": "מעורב"}
MAYA_STATUS_LABELS = {"pipeline": "בתכנון (צנרת)", "pre_construction": "לפני תחילת בנייה", "under_construction": "בבנייה", "sales_completed": "המכירות הושלמו"}
DELIVERY_HORIZON_LABELS = {
    "immediate_or_delivered": "אכלוס מיידי / נמסר", "under_2y": "עד שנתיים", "2_to_4y": "שנתיים עד 4 שנים (חלון ~3 שנים)", "over_4y": "מעל 4 שנים",
}
COORD_PRECISION_LABELS = {"exact": "כתובת מדויקת", "interpolated": "הערכה לאורך הרחוב", "street": "רמת רחוב"}
COORD_SOURCE_LABELS = {"google_geocode": "גיאוקוד גוגל", "listing_record": "קואורדינטות מודעה", "location_enrichment": "העשרת מיקום",
                       "neighborhood_enrichment": "העשרת שכונה"}


def _s(v) -> str:
    """None / NaN / 'None' -> ''."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return ""
    s = str(v).strip()
    return "" if s.lower() in ("none", "nan", "null", "<na>") else s


def project_contact(phone, email, firm, source, pname, city, addr) -> dict:
    """Project-level sales / marketing contact -> the same link shapes developer_contact_links gives for corporate contacts.
    Sales lines such as '*3456' are not parseable as Israeli numbers, so they fall back to a raw tel: link."""
    phone, email, firm, source = _s(phone), _s(email), _s(firm), _s(source)
    links = developer_contact_links({"phone_mobile": phone, "phone_landline": phone, "email": email}, pname, city, addr)
    wa_url, kind, label = links["whatsapp"], links["wa_kind"], links["landline"] or phone
    if not kind and phone:
        dial = re.sub(r"[^\d*+]", "", phone)
        if len(dial) >= 3:
            wa_url, kind, label = "tel:" + dial, "tel", phone
    return {"phone": phone, "email": email, "firm": firm, "source": source, "wa_url": wa_url, "wa_kind": kind, "phone_label": label,
            "mail_url": links["email"], "gmail_url": links["gmail"], "email_addr": links["email_addr"],
            "has": bool(phone or email or firm)}


def raw_dict(raw) -> dict:
    """raw_data may arrive as a dict or a JSON string -> dict ({} when unusable)."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return {}
    return raw if isinstance(raw, dict) else {}


def signal_block(raw, key: str) -> dict:
    v = raw_dict(raw).get(key)
    return v if isinstance(v, dict) else {}


def audience_tags(raw) -> list:
    """Stored tags of a project; missing / null / non-list -> [] (never raises)."""
    tags = signal_block(raw, "audience_signals").get("tags")
    return [str(t) for t in tags if t] if isinstance(tags, (list, tuple)) else []


def tag_label(tag: str) -> str:
    return AUDIENCE_LABELS.get(tag, tag)


def delivery_label(d: dict) -> str:
    y, m, prec = d.get("delivery_year"), d.get("delivery_month"), d.get("delivery_precision")
    if d.get("immediate_occupancy") or prec == "immediate":
        return "אכלוס מיידי"
    if not y:
        return ""
    try:
        y = int(y)
        if prec == "quarter" and m:
            return f"רבעון {(int(m) + 1) // 3} {y}"
        if prec == "month" and m:
            return f"{int(m):02d}/{y}"
        return str(y)
    except (TypeError, ValueError):
        return ""


def deal_text(d: dict) -> str:
    """One readable Hebrew line out of raw_data.deal_signals (empty when there is nothing to say)."""
    if not d:
        return ""
    parts = []
    if d.get("payment_split"):
        parts.append(f"תנאי תשלום {d['payment_split']}")
    elif d.get("installments"):
        parts.append("תנאי תשלום גמישים")
    if d.get("no_index_linkage"):
        parts.append("ללא הצמדה למדד")
    if d.get("financing_benefit"):
        parts.append("הטבת מימון")
    if d.get("contractor_loan"):
        parts.append("הלוואת קבלן")
    if d.get("balance_near_delivery"):
        parts.append("יתרה בסמוך לאכלוס")
    if isinstance(d.get("equity_required_nis"), (int, float)):
        parts.append(f"הון עצמי מ-₪{int(d['equity_required_nis']):,}")
    dl = delivery_label(d)
    if dl:
        parts.append(f"אכלוס: {dl}")
    if d.get("in_3y_window"):
        parts.append("בחלון ~3 שנים")
    if isinstance(d.get("remaining_units"), (int, float)):
        parts.append(f"נותרו {int(d['remaining_units'])} יח״ד")
    return " · ".join(parts)


@st.cache_data(ttl=300)
def load_neighborhood_metrics(refresh_bucket: int = 0):
    """-> ({(city, neighborhood): row dict}, error text).  Never raises: a missing table just disables the panel.
    The two internal columns are removed HERE so nothing downstream can display them."""
    try:
        supabase = init_supabase()
        rows, offset = [], 0
        while True:
            batch = (supabase.table(METRICS_TABLE).select("*").order("id").range(offset, offset + PAGE_SIZE - 1).execute().data)
            rows.extend(batch)
            if len(batch) < PAGE_SIZE:
                break
            offset += PAGE_SIZE
        out = {}
        for r in rows:
            r = {k: v for k, v in r.items() if k not in INTERNAL_METRIC_COLUMNS}
            out[(r["city"], r["neighborhood"])] = r
        return out, ""
    except Exception as e:  # noqa: BLE001
        return {}, str(e)[:200]


@st.cache_data(ttl=300)
def load_market_data(refresh_bucket: int = 0) -> pd.DataFrame:
    """`refresh_bucket` only exists to bust the cache at the user-selected auto-refresh rate."""
    supabase = init_supabase()
    rows, offset = [], 0
    while True:
        batch = (
            supabase.table(MARKET_TABLE)
            .select("*")
            .order("id")
            .range(offset, offset + PAGE_SIZE - 1)
            .execute()
            .data
        )
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
        offset += PAGE_SIZE

    df = pd.DataFrame(rows)
    for col, default in EXPECTED_COLUMNS.items():
        if col not in df.columns:
            df[col] = default
    for col in ("exact_address", "location", "region", "raw_data", "source_url"):
        if col not in df.columns:
            df[col] = None

    # Real schema (project_merge.py): the address is `exact_address`; `location` is a free-text area/neighbourhood.
    # Fall back to `address` (if it ever exists) and then to a few likely keys inside `raw_data`.
    def pick_address(row) -> str:
        for key in ("exact_address", "address"):
            v = row.get(key)
            if isinstance(v, str) and v.strip():
                return v.strip()
        raw = row.get("raw_data")
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except (ValueError, TypeError):
                raw = None
        if isinstance(raw, dict):
            for key in ("exact_address", "address", "street", "location", "neighborhood"):
                v = raw.get(key)
                if isinstance(v, str) and v.strip():
                    return v.strip()
        loc = row.get("location")
        return loc.strip() if isinstance(loc, str) else ""

    df["address"] = df.apply(pick_address, axis=1) if len(df) else pd.Series(dtype=str)
    # source_urls may be missing/empty on old rows: fall back to the single `source_url`
    df["source_urls"] = [
        su if su not in (None, "", [], {}) and not (isinstance(su, float) and pd.isna(su)) else u
        for su, u in zip(df["source_urls"], df["source_url"])
    ]

    for col in ("project_name", "developer_name", "city", "address", "neighborhood"):
        df[col] = df[col].fillna("").astype(str).str.strip()
    df.loc[df["neighborhood"].str.lower().isin(["none", "nan", "null"]), "neighborhood"] = ""
    # the DB label BEFORE the display-only Tel Aviv normalisation below: this is the join key into neighborhood_metrics
    df["neighborhood_raw"] = df["neighborhood"]
    # display-only: Old North sub-areas -> one label, only for Tel Aviv rows (other cities keep their names)
    _tlv = df["city"].str.startswith("תל אביב")
    df.loc[_tlv, "neighborhood"] = normalize_neighborhood_column(df.loc[_tlv, "neighborhood"])
    df["total_units"] = pd.to_numeric(df["total_units"], errors="coerce").astype("Int64")
    df["price_min"] = pd.to_numeric(df["price_min"], errors="coerce").astype("Int64")
    df["price_max"] = pd.to_numeric(df["price_max"], errors="coerce").astype("Int64")
    df["price_per_sqm"] = pd.to_numeric(df["price_per_sqm"], errors="coerce").round().astype("Int64")
    df["sold_units_count"] = pd.to_numeric(df["sold_units_count"], errors="coerce").round().astype("Int64")
    df["is_target_unit_count"] = df["is_target_unit_count"].fillna(False).astype(bool)

    links = df["source_urls"].map(parse_source_urls)
    df["madlan_url"] = links.map(lambda d: d["madlan"])
    df["yad2_url"] = links.map(lambda d: d["yad2"])
    df["is_merged"] = df["madlan_url"].notna() & df["yad2_url"].notna()

    def _has_maya(raw, src) -> bool:
        if isinstance(src, str) and src.startswith("maya://"):
            return True
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except (ValueError, TypeError):
                return False
        return isinstance(raw, dict) and bool(raw.get("maya"))

    maya_flag = [_has_maya(r, s) for r, s in zip(df["raw_data"], df["source_url"])]
    web_flag = (df["madlan_url"].notna() | df["yad2_url"].notna()).tolist()
    df["source_label"] = [
        ("Yad2 / Madlan + מאיה" if w else "דיווח מאיה") if m else "Yad2 / Madlan"
        for m, w in zip(maya_flag, web_flag)
    ]
    df["is_target"] = df["total_units"].between(15, 30).fillna(False).astype(bool)
    df["has_price"] = df["price_min"].notna() | df["price_max"].notna()

    # Stage 3: Channel A signals stored in raw_data (audience_signals / deal_signals / cbs_stat_area) -> filterable + readable columns
    df["aud_tags"] = [audience_tags(r) for r in df["raw_data"]]
    df["aud_text_available"] = [bool(signal_block(r, "audience_signals").get("text_available")) for r in df["raw_data"]]
    df["audience_text"] = [" · ".join(tag_label(t) for t in tags) for tags in df["aud_tags"]]
    df["deal_signals"] = [signal_block(r, "deal_signals") for r in df["raw_data"]]
    df["deal_text"] = [deal_text(d) for d in df["deal_signals"]]
    df["cbs_stat_area"] = [signal_block(r, "cbs_stat_area") for r in df["raw_data"]]
    # target audience profile (Knesset-25 ballot boxes -> stat area / neighborhood / locality) + Haredi sub-stream
    df["project_features"] = [signal_block(r, "project_features") for r in df["raw_data"]]
    df["aud_profile_info"] = [signal_block(r, "target_audience_profile") for r in df["raw_data"]]
    df["aud_profile"] = [str(p.get("profile") or "") for p in df["aud_profile_info"]]
    df["haredi_stream"] = [str(p.get("haredi_stream") or "") for p in df["aud_profile_info"]]

    # developer contacts (developers table via developer_id); placeholders / unlinked rows -> all empty
    devs = fetch_developers(supabase)
    # unified developer display name (developers.canonical_name); the raw legal / SPV string from the project row is kept for the detail view
    name_index = dev_name_index(devs, fetch_developer_aliases(supabase))
    df["developer_raw"] = df["developer_name"]
    df["developer_name"] = [resolve_dev_display_name(r, did, devs, name_index) for r, did in zip(df["developer_raw"], df["developer_id"])]
    contact_index = dev_contact_index(devs)  # joint-venture strings fall back to their first component that has a contact
    contacts = [developer_contact_links(resolve_dev_contact(devs.get(did), contact_index), pn, c, a)
                for did, pn, c, a in zip(df["developer_id"], df["project_name"], df["city"], df["address"])]
    df["wa_url"] = [c["whatsapp"] for c in contacts]      # wa.me for mobiles, tel: fallback for landlines
    df["wa_kind"] = [c["wa_kind"] for c in contacts]      # 'wa' | 'tel' | ''
    df["mail_url"] = [c["email"] for c in contacts]
    df["dev_mobile"] = [c["mobile"] for c in contacts]
    df["dev_landline"] = [c["landline"] for c in contacts]
    df["dev_email"] = [c["email_addr"] for c in contacts]
    df["gmail_url"] = [c["gmail"] for c in contacts]      # https Gmail compose link (reliable in browser)
    # project-level sales / marketing contact + which sources exist -> "מקור קשר", has_contact, table fallback
    pcs = [project_contact(a, b, c, d, pn, ci, ad) for a, b, c, d, pn, ci, ad in zip(
        df["project_sales_phone"], df["project_sales_email"], df["project_marketing_firm"], df["project_contact_source"],
        df["project_name"], df["city"], df["address"])]
    df["p_contact"] = pcs
    df["has_corp"] = [bool(k or e) for k, e in zip(df["wa_kind"], df["dev_email"])]
    df["has_proj"] = [p["has"] for p in pcs]
    df["has_contact"] = df["has_corp"] | df["has_proj"]
    df["contact_source"] = [("🏢 מטה + 🏗️ שיווק" if c and p else "🏢 מטה יזם" if c else "🏗️ משרד מכירות / שיווק" if p else "—")
                            for c, p in zip(df["has_corp"], df["has_proj"])]
    # table cells: corporate HQ contact where it exists, otherwise the project's own sales / marketing contact
    pick = lambda corp, proj, use_corp: corp if use_corp else proj
    df["t_wa_url"] = [pick(w, p["wa_url"], c) for w, p, c in zip(df["wa_url"], pcs, df["has_corp"])]
    df["t_wa_kind"] = [pick(k, p["wa_kind"], c) for k, p, c in zip(df["wa_kind"], pcs, df["has_corp"])]
    df["t_gmail_url"] = [pick(g, p["gmail_url"], c) for g, p, c in zip(df["gmail_url"], pcs, df["has_corp"])]
    df["t_email"] = [pick(e, p["email_addr"], c) for e, p, c in zip(df["dev_email"], pcs, df["has_corp"])]
    df["t_firm"] = [p["firm"] for p in pcs]
    return df.drop(columns=["source_urls"])


def refresh_bucket_for(seconds: int) -> int:
    return int(time.time() // seconds) if seconds else 0


refresh_label = st.session_state.get("opt_refresh", "כבוי")
refresh_secs = REFRESH_OPTIONS.get(refresh_label, 0)

try:
    df_raw = load_market_data(refresh_bucket_for(refresh_secs))
except Exception as e:
    msg = f"שגיאה בטעינת הנתונים מ-Supabase: {e}"
    if "PGRST125" in str(e):
        msg += (
            "\n\nPGRST125 = נתיב בקשה לא תקין. ודא ש-SUPABASE_URL הוא כתובת הפרויקט בלבד "
            "(https://<project>.supabase.co) – ללא /rest/v1 וללא נתיב נוסף."
        )
    st.error(msg)
    st.stop()

NM, NM_ERROR = load_neighborhood_metrics(refresh_bucket_for(refresh_secs))  # {(city, neighborhood): metrics row}


def metrics_for(city: str, nb_raw: str):
    """-> (metrics row | None, kind).  kind: 'neighborhood' | 'town' (project IS in a 'כלל היישוב' town) |
    'city_fallback' (no row for the neighborhood -> the city-level row) | 'none'."""
    if nb_raw and nb_raw != TOWN_LABEL and (city, nb_raw) in NM:
        return NM[(city, nb_raw)], "neighborhood"
    if (city, TOWN_LABEL) in NM:
        return NM[(city, TOWN_LABEL)], ("town" if nb_raw == TOWN_LABEL else "city_fallback")
    return None, "none"


SECTOR_TO_PROFILE = {"secular": "חילוני", "traditional": "מסורתי", "religious_national": "דתי / דתי-לאומי", "haredi": "חרדי", "arab": "ערבי", "mixed": "מעורב"}


def _profile_fallback(r):
    nbm, _k = metrics_for(r["city"], r["neighborhood_raw"])
    if not nbm:
        return "", ""
    return (nbm.get("target_audience_profile") or SECTOR_TO_PROFILE.get(nbm.get("sector_profile")) or "", nbm.get("haredi_stream") or "")


if not df_raw.empty:
    _miss = df_raw.index[df_raw["aud_profile"] == ""]
    if len(_miss):
        df_raw = df_raw.copy()
        for _i in _miss:
            _p, _st = _profile_fallback(df_raw.loc[_i])
            df_raw.at[_i, "aud_profile"], df_raw.at[_i, "haredi_stream"] = _p, _st

# ---------------------------------------------------------
# 4. Sidebar - filters
# ---------------------------------------------------------
sb = st.sidebar
render_theme_toggle(sb)   # ☀️ בהיר / 🌙 כהה, default light
sb.markdown(
    '<div class="sb-hero"><div class="sb-hero-title">🎛️ מרכז בקרה</div>'
    '<div class="sb-hero-sub">סינון וחיפוש בפרויקטי המגורים</div></div>',
    unsafe_allow_html=True,
)


def counted_options(series: pd.Series) -> tuple[list[str], dict]:
    counts = series[series != ""].value_counts()
    names = sorted(counts.index)
    return names, {n: f"{n} ({int(counts[n]):,})" for n in names}


sb.markdown('<div class="sb-section">🔎 חיפוש חופשי</div>', unsafe_allow_html=True)
search_query = sb.text_input(
    "חיפוש חופשי", "", placeholder="שם פרויקט, יזם, עיר או כתובת",
    help="כל המילים חייבות להופיע באחד השדות. הסינון מתעדכן בלחיצה על Enter.", label_visibility="collapsed",
)
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">🏠 גודל בניין</div>', unsafe_allow_html=True)
size_filter = sb.radio("גודל בניין", [SIZE_ALL, SIZE_TARGET, SIZE_UNKNOWN, SIZE_BIG], index=0, label_visibility="collapsed")
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">📍 עיר</div>', unsafe_allow_html=True)
city_names, city_labels = counted_options(df_raw["city"]) if not df_raw.empty else ([], {})
selected_cities = sb.multiselect(
    "עיר", options=city_names, default=[], format_func=lambda n: city_labels.get(n, n),
    placeholder="כל הערים", label_visibility="collapsed",
)
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">🏘️ שכונה</div>', unsafe_allow_html=True)
# options are scoped to the selected cities (all neighborhoods when no city is selected)
_nb_pool = df_raw[df_raw["city"].isin(selected_cities)] if selected_cities else df_raw
nb_names, nb_labels = counted_options(_nb_pool["neighborhood"]) if not df_raw.empty else ([], {})
# a neighborhood picked earlier may no longer belong to the (changed) city selection -> drop it before the widget renders
if "flt_neighborhood" in st.session_state:
    st.session_state["flt_neighborhood"] = [n for n in st.session_state["flt_neighborhood"] if n in nb_names]
selected_neighborhoods = sb.multiselect(
    "שכונה", options=nb_names, format_func=lambda n: nb_labels.get(n, n), key="flt_neighborhood",  # no default=: state is pruned above
    placeholder="כל השכונות בעיר הנבחרת" if selected_cities else "כל השכונות", label_visibility="collapsed",
)
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">🏗️ יזם / חברה</div>', unsafe_allow_html=True)
dev_names, dev_labels = counted_options(df_raw["developer_name"]) if not df_raw.empty else ([], {})
selected_devs = sb.multiselect(
    "יזם / חברה", options=dev_names, default=[], format_func=lambda n: dev_labels.get(n, n),
    placeholder="כל היזמים", label_visibility="collapsed",
)
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">🎯 סינון לפי אוכלוסיית יעד</div>', unsafe_allow_html=True)
_prof_counts = df_raw["aud_profile"][df_raw["aud_profile"] != ""].value_counts().to_dict() if not df_raw.empty else {}
prof_options = [p for p in PROFILE_ORDER if p in _prof_counts] + sorted(p for p in _prof_counts if p not in PROFILE_ORDER)
selected_profiles = sb.multiselect(
    "פרופיל דמוגרפי-תרבותי", options=prof_options, default=[], format_func=lambda p: f"{p} ({_prof_counts[p]:,})",
    key="flt_profile", placeholder="כל הפרופילים", label_visibility="collapsed",
    help="מבוסס על תוצאות הבחירות לכנסת ה-25 לפי קלפיות, מיושבות לאזור סטטיסטי של למ״ס. קלפי ממוקמת לפי מקום הקלפי ולא לפי מקום מגורי המצביעים.",
)
_stream_counts = df_raw["haredi_stream"][df_raw["haredi_stream"] != ""].value_counts().to_dict() if not df_raw.empty else {}
stream_options = [s for s in STREAM_ORDER if s in _stream_counts] + sorted(s for s in _stream_counts if s not in STREAM_ORDER)
HAREDI_PROFILE = "חרדי"   # exact label only (not "דתי-חרדי")
if "flt_stream" in st.session_state:   # a sub-stream chosen earlier must never survive without its option (e.g. after a data refresh)
    st.session_state["flt_stream"] = [s for s in st.session_state["flt_stream"] if s in stream_options]
if HAREDI_PROFILE in selected_profiles and stream_options:
    # the Haredi sub-stream filter exists only while the "חרדי" profile is selected
    selected_streams = sb.multiselect(
        "זרמים בציבור החרדי", options=stream_options, format_func=lambda s: f"{s} ({_stream_counts[s]:,})",
        key="flt_stream", placeholder="כל הזרמים החרדיים", label_visibility="collapsed",
        help="חרדי - אשכנזי / ספרדי / מעורב נקבעים מיחס ג׳ (יהדות התורה) מול ש״ס בקלפיות. חסידי, ליטאי וחב״ד רק כשיש סימון בשם השכונה או מקור מאומת.",
    )
else:
    st.session_state["flt_stream"] = []   # reset to "כל הזרמים החרדיים": no hidden sub-stream filtering
    selected_streams = []
sb.caption("הסינון לפי פרופיל מבוסס על הצבעה לכנסת ה-25 באזור הסטטיסטי של הפרויקט (או בשכונה / ביישוב כשאין נתון מדויק יותר). הערכה סטטיסטית, לא נתון על דיירי הפרויקט.")
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">💰 טווח מחיר (₪)</div>', unsafe_allow_html=True)
price_range = sb.slider(
    "טווח מחיר", min_value=PRICE_FLOOR, max_value=PRICE_CEIL, value=(PRICE_FLOOR, PRICE_CEIL),
    step=50_000, format="%d", label_visibility="collapsed",
)
include_no_price = sb.checkbox("הצג גם פרויקטים ללא מחיר מפורסם", value=True)
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

sb.markdown('<div class="sb-section">🔗 מקור</div>', unsafe_allow_html=True)
source_filter = sb.radio("מקור", [SOURCE_ALL, SOURCE_MERGED, SOURCE_MADLAN, SOURCE_YAD2], index=0, label_visibility="collapsed")
sb.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)
has_contact_only = sb.checkbox("📞 הצג רק פרויקטים עם איש קשר", value=False, key="flt_has_contact",
                               help="איש קשר = איש קשר מאומת של היזם (מטה) או טלפון / אימייל / חברת שיווק ברמת הפרויקט.")
fav_only = sb.checkbox("❤️ הצג רק פרויקטים שאהבתי", value=False, key="flt_fav_only")

# ---------------------------------------------------------
# 5. Filtering
# ---------------------------------------------------------
df = df_raw.copy()

if search_query and search_query.strip() and not df.empty:
    _haystack = (df["project_name"] + " " + df["developer_name"] + " " + df["developer_raw"] + " " + df["city"] + " " + df["neighborhood"] + " " + df["address"]).str.lower()
    for term in search_query.lower().split():
        df = df[_haystack.loc[df.index].str.contains(term, na=False, regex=False)]

if size_filter == SIZE_TARGET:
    df = df[df["is_target"]]
elif size_filter == SIZE_UNKNOWN:
    df = df[df["total_units"].isna()]
elif size_filter == SIZE_BIG:
    df = df[(df["total_units"] >= 31).fillna(False)]

if selected_cities:
    df = df[df["city"].isin(selected_cities)]
if selected_neighborhoods:
    df = df[df["neighborhood"].isin(selected_neighborhoods)]
if selected_devs:
    df = df[df["developer_name"].isin(selected_devs)]
if selected_profiles and not df.empty:
    df = df[df["aud_profile"].isin(selected_profiles)]
if selected_streams and not df.empty:
    df = df[df["haredi_stream"].isin(selected_streams)]

# price: a project matches when its [price_min, price_max] interval overlaps the chosen range
_lo = df["price_min"].fillna(df["price_max"])
_hi = df["price_max"].fillna(df["price_min"])
_in_range = (_hi >= price_range[0]).fillna(False) & (_lo <= price_range[1]).fillna(False)
df = df[_in_range | (~df["has_price"] & include_no_price)]

if source_filter == SOURCE_MERGED:
    df = df[df["is_merged"]]
elif source_filter == SOURCE_MADLAN:
    df = df[df["madlan_url"].notna()]
elif source_filter == SOURCE_YAD2:
    df = df[df["yad2_url"].notna()]

# favorites: reloaded from public.project_favorites on every run -> persists across sessions / reloads
FAVS = load_favorites()
df = df.copy()
df["is_favorite"] = df["id"].map(lambda i: str(i) in FAVS).astype(bool) if len(df) else pd.Series(dtype=bool)
if fav_only:
    df = df[df["is_favorite"]]
if has_contact_only and not df.empty:
    df = df[df["has_contact"]]


# ---------------------------------------------------------
# 6. Presentation helpers
# ---------------------------------------------------------
def kpi_card(title: str, value: str, sub: str, accent: str) -> str:
    return (
        '<div class="kpi-card" style="--accent:' + accent + ';">'
        '<div class="kpi-title">' + html.escape(title) + "</div>"
        '<div class="kpi-value">' + html.escape(value) + "</div>"
        '<div class="kpi-sub">' + html.escape(sub) + "</div></div>"
    )


def fmt_nis(v) -> str:
    return f"₪{int(v):,}"


def fmt_price(pmin, pmax) -> str:
    a = None if pd.isna(pmin) else int(pmin)
    b = None if pd.isna(pmax) else int(pmax)
    if a is None and b is None:
        return "לא פורסם מחיר"
    if a is None or b is None or a == b:
        return fmt_nis(a if a is not None else b)
    return f"{fmt_nis(a)} – {fmt_nis(b)}"


def fmt_units(v, with_badge: bool = False) -> str:
    if pd.isna(v):
        return "לא צוין"
    n = int(v)
    return f"{n} יח״ד" + (" · יעד בוטיק" if with_badge and 15 <= n <= 30 else "")


def fmt_ppsqm(v) -> str:
    """מחיר למ"ר -> ₪XX,XXX, or — when unknown."""
    return "—" if pd.isna(v) else fmt_nis(v)


def fmt_sales(sold, total) -> str:
    """קצב מכירות: '14 מתוך 23 (60.9%)' | '14 עסקאות' | '—'."""
    if pd.isna(sold) or int(sold) <= 0:
        return "—"
    sold = int(sold)
    if pd.isna(total) or int(total) <= 0:
        return f"{sold} עסקאות"
    return f"{sold} מתוך {int(total)} ({round(sold / int(total) * 100, 1)}%)"


def sold_deals_info(row) -> dict:
    """raw_data['project_sold_deals'] (dict or JSON string) -> dict, {} when absent."""
    raw = row.get("raw_data")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return {}
    info = raw.get("project_sold_deals") if isinstance(raw, dict) else None
    return info if isinstance(info, dict) else {}


def dev_name(v: str) -> str:
    return v if v else "יזם לא צוין"


def location(row) -> str:
    return " · ".join(p for p in (row["city"], row["address"]) if p) or "—"


def safe_href(url) -> str:
    return html.escape(url, quote=True) if isinstance(url, str) and url.startswith(("http://", "https://")) else ""


def links_html(row) -> str:
    parts = []
    for label, key in (("מדלן", "madlan_url"), ("יד 2", "yad2_url")):
        href = safe_href(row[key])
        if href:
            parts.append(f'<a class="src-link" href="{href}" target="_blank" rel="noopener noreferrer">{label}</a>')
    if row["is_merged"]:
        parts.append('<span class="badge merged">מאוחד</span>')
    if "מאיה" in row["source_label"]:
        parts.append(f'<span class="badge merged">{html.escape(row["source_label"])}</span>')
    return "".join(parts)


def _action_buttons(wa_url, kind, phone_label, mail_url, gmail_url, addr) -> str:
    """WhatsApp / phone + email buttons (muted '—' placeholders when a channel is missing)."""
    if kind == "wa" and wa_url.startswith("https://wa.me/"):
        wa = f'<a class="act-btn wa" href="{html.escape(wa_url, quote=True)}" target="_blank" rel="noopener noreferrer">💬 וואטסאפ</a>'
    elif kind == "tel" and wa_url.startswith("tel:"):
        wa = f'<a class="act-btn tel" href="{html.escape(wa_url, quote=True)}">📞 {html.escape(phone_label)}</a>'
    else:
        wa = '<span class="act-btn off" title="אין מספר נייד">💬 —</span>'
    if mail_url.startswith("mailto:") and gmail_url.startswith("https://mail.google.com/"):
        # Gmail web compose opens in a new tab; the address stays visible/copyable with a plain mailto: fallback (no target)
        mail = (f'<a class="act-btn mail" href="{html.escape(gmail_url, quote=True)}" target="_blank" rel="noopener noreferrer">✉️ Gmail</a>'
                f'<a class="mail-addr" dir="ltr" href="{html.escape(mail_url, quote=True)}">{html.escape(addr)}</a>')
    else:
        mail = '<span class="act-btn off" title="אין אימייל">✉️ —</span>'
    return wa + mail


def contact_html(row) -> str:
    """Corporate HQ block (🏢 מטה החברה) and/or project sales / marketing block (🏗️ משרד מכירות / שיווק); both when both exist.
    Placeholder developers, unlinked rows and empty contacts render muted '—'."""
    p = row["p_contact"]
    blocks = []
    if row["has_corp"]:
        blocks.append('<div class="c-block"><span class="badge merged">🏢 מטה החברה</span>'
                      + _action_buttons(row["wa_url"], row["wa_kind"], row["dev_landline"], row["mail_url"], row["gmail_url"], row["dev_email"]) + "</div>")
    if row["has_proj"]:
        src = p["source"]
        src_html = (f'<a class="src-link" href="{safe_href(src)}" target="_blank" rel="noopener noreferrer">🔗 מקור הפרטים</a>' if safe_href(src)
                    else (f'<span class="p-loc">מקור: {html.escape(src)}</span>' if src else ""))
        firm = f'<span class="p-units">🏢 {html.escape(p["firm"])}</span>' if p["firm"] else ""
        blocks.append('<div class="c-block"><span class="badge warn">🏗️ משרד מכירות / שיווק</span>'
                      + _action_buttons(p["wa_url"], p["wa_kind"], p["phone_label"], p["mail_url"], p["gmail_url"], p["email_addr"])
                      + firm + src_html + "</div>")
    return "".join(blocks) or _action_buttons("", "", "", "", "", "")


def card_html(row) -> str:
    target = bool(row["is_target"])
    badge = '<span class="badge target">יעד בוטיק</span>' if target else ""
    price_cls = "p-price" if row["has_price"] else "p-price none"
    return (
        f'<div class="pcard{" is-target" if target else ""}">'
        f'<div class="p-name">{html.escape(row["project_name"] or "פרויקט ללא שם")}</div>'
        f'<div class="p-dev">🏗️ {html.escape(dev_name(row["developer_name"]))}</div>'
        f'<div class="p-loc">📍 {html.escape(location(row))}</div>'
        f'<div class="p-row"><span class="p-units">🏠 {html.escape(fmt_units(row["total_units"]))}</span>{badge}</div>'
        f'<div class="{price_cls}">{html.escape(fmt_price(row["price_min"], row["price_max"]))}</div>'
        f'<div class="p-row">{links_html(row) or "<span class=\'p-loc\'>אין קישור למקור</span>"}</div>'
        f'<div class="p-row">{contact_html(row)}</div>'
        "</div>"
    )


def detail_html(row) -> str:
    def cell(label: str, value: str) -> str:
        return f'<div><div class="d-label">{html.escape(label)}</div><div class="d-value">{value}</div></div>'

    badge = ' <span class="badge target">יעד בוטיק</span>' if row["is_target"] else ""
    return (
        '<div class="detail-box">'
        f'<div class="card-title" style="font-size:1.3rem">{html.escape(row["project_name"] or "פרויקט ללא שם")}</div>'
        '<div class="d-grid">'
        + cell("יזם", html.escape(dev_name(row["developer_name"])))
        + (cell("רשום בהיתר / במקור", f'<span style="color:#94A3B8;font-size:0.85em">{html.escape(row["developer_raw"])}</span>')
           if row["developer_raw"] and row["developer_raw"] != row["developer_name"] else "")
        + cell("עיר", html.escape(row["city"] or "—"))
        + cell("שכונה", html.escape(row["neighborhood"] or "—"))
        + cell("כתובת", html.escape(row["address"] or "—"))
        + cell("מספר יחידות דיור", html.escape(fmt_units(row["total_units"])) + badge)
        + cell("טווח מחירים", html.escape(fmt_price(row["price_min"], row["price_max"])))
        + cell('מחיר למ"ר', html.escape(fmt_ppsqm(row["price_per_sqm"])))
        + cell("קצב מכירות / נמכרו", html.escape(fmt_sales(row["sold_units_count"], row["total_units"])))
        + cell("מזהה", html.escape(str(row["id"])))
        + cell("מקור נתונים", html.escape(row["source_label"]))
        + cell("מקורות", links_html(row) or "אין קישור למקור")
        + cell("פרטי קשר", contact_html(row))
        + "</div></div>"
    )


def build_export(data: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame({
        "שם פרויקט": data["project_name"],
        "יזם": data["developer_name"].map(dev_name),
        "יזם רשום במקור": data["developer_raw"],
        "עיר": data["city"],
        "שכונה": data["neighborhood"],
        "כתובת": data["address"],
        "יח״ד": data["total_units"],
        "יעד בוטיק": data["is_target"].map({True: "כן", False: "לא"}),
        "מחיר מינימום": data["price_min"],
        "מחיר מקסימום": data["price_max"],
        'מחיר למ"ר': data["price_per_sqm"].map(fmt_ppsqm),
        "קצב מכירות / נמכרו": [fmt_sales(s, t) for s, t in zip(data["sold_units_count"], data["total_units"])],
        "מאפייני פרויקט": data["audience_text"],   # physical / lifestyle tags (NOT a demographic target audience)
        "תנאי עסקה ואכלוס": data["deal_text"],
        "מדלן": data["madlan_url"],
        "יד 2": data["yad2_url"],
        "מאוחד": data["is_merged"].map({True: "כן", False: "לא"}),
        "מקור נתונים": data["source_label"],
        "וואטסאפ": data["wa_url"].where(data["wa_kind"] == "wa", ""),   # wa.me link with pre-filled Hebrew message
        "מקור קשר": data["contact_source"],
        "טלפון משרד מכירות": data["p_contact"].map(lambda p: p["phone"]),
        "אימייל משרד מכירות": data["p_contact"].map(lambda p: p["email"]),
        "חברת שיווק": data["t_firm"],
        "מקור פרטי משרד מכירות": data["p_contact"].map(lambda p: p["source"]),
        "טלפון נייד": data["dev_mobile"],
        "טלפון קווי": data["dev_landline"],
        "אימייל": data["dev_email"],
    })
    return out


@st.cache_data(show_spinner=False)
def to_csv_bytes(data: pd.DataFrame) -> bytes:
    return data.to_csv(index=False).encode("utf-8-sig")  # BOM so Excel opens Hebrew correctly


@st.cache_data(show_spinner=False)
def to_excel_bytes(data: pd.DataFrame):
    try:
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            data.to_excel(writer, index=False, sheet_name="פרויקטים")
            ws = writer.sheets["פרויקטים"]
            ws.sheet_view.rightToLeft = True
            for col_cells in ws.columns:
                width = max((len(str(c.value)) for c in col_cells[:200] if c.value is not None), default=8)
                ws.column_dimensions[col_cells[0].column_letter].width = min(max(width + 2, 10), 50)
        return buf.getvalue()
    except Exception:
        return None


# ---------------------------------------------------------
# 7. Main dashboard
# ---------------------------------------------------------
CHART_FONT = "Heebo, 'Segoe UI', Arial, sans-serif"
DEV_PLACEHOLDERS = {"", "יזמות פרטית", "None", "none", "nan", "לא צוין"}
DEV_METRIC_COUNT = "מספר פרויקטים"
DEV_METRIC_UNITS = "מספר יח״ד"


def ranking_chart(data: pd.DataFrame, col: str, metric: str, height: int = 400):
    # Top-10 horizontal bar ranking of `col` (developer_name / city) over the filtered data.
    # Returns None when there is nothing to rank.
    ranked = data[~data[col].astype(str).str.strip().isin(DEV_PLACEHOLDERS)]
    if ranked.empty:
        return None
    by_units = metric == DEV_METRIC_UNITS
    if by_units:
        agg = ranked.groupby(col)["total_units"].sum()
        agg = agg[agg > 0]
    else:
        agg = ranked.groupby(col).size()
    if agg.empty:
        return None
    top = agg.astype(int).sort_values(ascending=False).head(10).sort_values(ascending=True)
    unit_lbl = "יח״ד" if by_units else "פרויקטים"
    fig = go.Figure(go.Bar(
        x=top.values, y=top.index, orientation="h",
        marker=dict(color=top.values, colorscale=[[0.0, "#99F6E4"], [1.0, TEAL_HOVER]], line=dict(width=0)),
        text=top.values, texttemplate="%{x:,}", textposition="outside",
        textfont=dict(color=NAVY, size=12), cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x:,} " + unit_lbl + "<extra></extra>",
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=CHART_FONT, color=NAVY, size=13),
        margin=dict(l=8, r=8, t=8, b=8), height=height, bargap=0.35,
        hoverlabel=dict(bgcolor=NAVY, bordercolor=TEAL, font=dict(family=CHART_FONT, color="#FFFFFF", size=13)),
    )
    max_val = float(top.max()) or 1.0
    fig.update_xaxes(range=[max_val * 1.18, 0], visible=False, showgrid=False, zeroline=False, title=None)
    fig.update_yaxes(side="right", showgrid=False, zeroline=False, showline=False, ticks="",
                     automargin=True, tickfont=dict(color=NAVY, size=13), title=None)
    return fig


def render_analytics(data: pd.DataFrame) -> None:
    col_city, col_dev = st.columns(2)
    with col_city:
        with st.container(border=True):
            title_slot = st.empty()
            metric = st.radio("מדד", [DEV_METRIC_COUNT, DEV_METRIC_UNITS], horizontal=True,
                              key="city_chart_metric", label_visibility="collapsed")
            # exactly one city selected -> rank its neighborhoods; otherwise rank cities
            by_nb = len(selected_cities) == 1
            if by_nb:
                title = "מספר פרויקטים לפי שכונה" if metric == DEV_METRIC_COUNT else "יחידות דיור לפי שכונה"
                sub = f"10 השכונות המובילות ב{html.escape(selected_cities[0])} בסינון הנוכחי"
            else:
                title = "מספר פרויקטים לפי עיר" if metric == DEV_METRIC_COUNT else "יחידות דיור לפי עיר"
                sub = "10 הערים המובילות בסינון הנוכחי"
            title_slot.markdown(
                f'<div class="card-title">{title}</div><div class="card-sub">{sub}</div>', unsafe_allow_html=True)
            fig = ranking_chart(data, "neighborhood" if by_nb else "city", metric)
            if fig is None:
                st.info("אין נתוני שכונות להצגה עבור הסינון הנוכחי." if by_nb else "אין נתוני ערים להצגה עבור הסינון הנוכחי.")
            else:
                st.plotly_chart(fig, config={"displayModeBar": False}, **STRETCH)
            if by_nb:
                n_missing = int((data["neighborhood"] == "").sum())
                if n_missing:
                    st.caption(f"{n_missing:,} פרויקטים בסינון ללא שכונה מזוהה אינם מוצגים בגרף.")
    with col_dev:
        with st.container(border=True):
            st.markdown('<div class="card-title">10 היזמים המובילים</div>'
                        '<div class="card-sub">דירוג יזמים בסינון הנוכחי (ללא יזמות פרטית / לא צוין)</div>',
                        unsafe_allow_html=True)
            metric = st.radio("מדד", [DEV_METRIC_COUNT, DEV_METRIC_UNITS], horizontal=True,
                              key="dev_chart_metric", label_visibility="collapsed")
            fig = ranking_chart(data, "developer_name", metric)
            if fig is None:
                st.info("אין נתוני יזמים להצגה עבור הסינון הנוכחי.")
            else:
                st.plotly_chart(fig, config={"displayModeBar": False}, **STRETCH)

# ---------------------------------------------------------
# 7b. Stage 3 - project panel: socio-economic / verified market / buyer-group tabs
# ---------------------------------------------------------
def _num(v):
    try:
        if v is None or (isinstance(v, float) and pd.isna(v)):
            return None
        return float(v)
    except (TypeError, ValueError):
        return None


def money(v) -> str:
    n = _num(v)
    return "—" if n is None else f"₪{int(round(n)):,}"


def ltr(text: str) -> str:
    """Isolate a number as left-to-right so a minus sign renders on its left ('-0.34', not '0.34-') inside RTL Hebrew text."""
    return "\u2066" + text + "\u2069"


def pct_txt(v, digits: int = 1, scale: float = 1.0) -> str:
    n = _num(v)
    if n is None:
        return "—"
    t = f"{n * scale:.{digits}f}%"
    return ltr(t) if n < 0 else t


def plain(v, digits: int = 2) -> str:
    n = _num(v)
    if n is None:
        return "—"
    t = f"{n:.{digits}f}"
    return ltr(t) if n < 0 else t


def kv(k: str, v: str) -> str:
    """Key/value row; both sides are escaped here."""
    return f'<div class="kv-row"><span class="k">{html.escape(k)}</span><span class="v">{html.escape(v)}</span></div>'


def panel_card(title: str, rows: list, empty: str) -> None:
    with st.container(border=True):
        st.markdown(f'<div class="card-title">{html.escape(title)}</div>' + ("".join(rows) if rows else
                    f'<div class="card-sub" style="margin-top:8px">{html.escape(empty)}</div>'), unsafe_allow_html=True)


def cap(text: str) -> None:
    """RTL, right-aligned caption (st.caption inherits LTR alignment inside the panel)."""
    st.markdown('<div class="table-caption">' + html.escape(str(text)) + "</div>", unsafe_allow_html=True)


def rtl_list(lines: list) -> None:
    st.markdown('<ul style="direction:rtl;text-align:right;margin:6px 0 0 0;padding-right:22px;padding-left:0">'
                + "".join(f"<li>{html.escape(l)}</li>" for l in lines) + "</ul>", unsafe_allow_html=True)


def _chart_layout(fig, height: int = 340) -> None:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=dict(family=CHART_FONT, color=NAVY, size=13),
        margin=dict(l=8, r=8, t=40, b=8), height=height, bargap=0.3,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        hoverlabel=dict(bgcolor=NAVY, bordercolor=TEAL, font=dict(family=CHART_FONT, color="#FFFFFF", size=13)),
    )


AGE_CATS = ["0–14", "שאר הגילאים", "25–39", "65+"]  # only 0-14 / 25-39 / 65+ are stored; 'rest' = 15-24 and 40-64


def _age_shares(row):
    a, b, c = _num(row.get("share_0_14")), _num(row.get("share_25_39")), _num(row.get("share_65_plus"))
    if None in (a, b, c):
        return None
    return [a * 100, max(0.0, 1 - a - b - c) * 100, b * 100, c * 100]


def age_chart(nb_row: dict, city_row, nb_name: str):
    s1 = _age_shares(nb_row)
    if s1 is None:
        return None
    fig = go.Figure()
    fig.add_bar(name=nb_name, x=AGE_CATS, y=[round(v, 1) for v in s1], marker_color=TEAL, text=[f"{v:.1f}%" for v in s1],
                textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:.1f}%<extra>" + nb_name + "</extra>")
    s2 = _age_shares(city_row) if city_row else None
    if s2 is not None:
        fig.add_bar(name="כלל היישוב", x=AGE_CATS, y=[round(v, 1) for v in s2], marker_color="#94A3B8", text=[f"{v:.1f}%" for v in s2],
                    textposition="outside", cliponaxis=False, hovertemplate="%{x}: %{y:.1f}%<extra>כלל היישוב</extra>")
    _chart_layout(fig)
    fig.update_xaxes(autorange="reversed", showgrid=False, tickfont=dict(color=NAVY, size=13))
    fig.update_yaxes(visible=False, showgrid=False, range=[0, max(s1 + (s2 or [0])) * 1.25])
    return fig


BLOC_LABELS = {"utj": "יהדות התורה", "shas": 'ש"ס', "relzion": "הציונות הדתית", "likud": "הליכוד", "arab_parties": "מפלגות ערביות",
               "secular_bloc": "מרכז-שמאל וישראל ביתנו"}


def sector_chart(ind: dict):
    vals = {k: _num(ind.get(k)) for k in BLOC_LABELS}
    vals = {k: v for k, v in vals.items() if v is not None}
    if not vals:
        return None
    items = [(BLOC_LABELS[k], v * 100) for k, v in vals.items()] + [("אחרים", max(0.0, 1 - sum(vals.values())) * 100)]
    items.sort(key=lambda t: t[1])
    xs, ys = [v for _, v in items], [l for l, _ in items]
    fig = go.Figure(go.Bar(
        x=xs, y=ys, orientation="h", marker=dict(color=xs, colorscale=[[0.0, "#99F6E4"], [1.0, TEAL_HOVER]], line=dict(width=0)),
        text=[f"{v:.1f}%" for v in xs], textposition="outside", textfont=dict(color=NAVY, size=12), cliponaxis=False,
        hovertemplate="<b>%{y}</b><br>%{x:.1f}% מהקולות הכשרים<extra></extra>",
    ))
    _chart_layout(fig)
    fig.update_layout(margin=dict(l=8, r=8, t=8, b=8), bargap=0.35)
    fig.update_xaxes(range=[max(xs) * 1.2, 0], visible=False, showgrid=False, zeroline=False)
    fig.update_yaxes(side="right", showgrid=False, zeroline=False, ticks="", automargin=True, tickfont=dict(color=NAVY, size=13))
    return fig


def market_chart(nb_row: dict, city_row: dict):
    series = [("האזור", nb_row, TEAL), ("כלל היישוב", city_row, "#94A3B8")]
    vals = [_num(r.get(k)) for _, r, _ in series for k in ("avg_price_3r", "avg_price_4r", "listing_median_ppsqm")]
    if all(v is None for v in vals):
        return None
    # RTL page: the prices subplot is the first thing to read -> it goes on the RIGHT (col 2); the per-sqm subplot on the left (col 1)
    fig = make_subplots(rows=1, cols=2, column_widths=[0.38, 0.62], horizontal_spacing=0.08,
                        subplot_titles=('חציון מחיר למ"ר מהיצע (₪)', "מחיר ממוצע לדירה (₪)"))
    for name, r, color in series:
        p3, p4, pm = (_num(r.get(k)) for k in ("avg_price_3r", "avg_price_4r", "listing_median_ppsqm"))
        fig.add_trace(go.Bar(name=name, x=['חציון ₪/מ"ר'], y=[pm], marker_color=color, legendgroup=name, offsetgroup=name, showlegend=False,
                             text=[money(pm) if pm else ""], textposition="outside", cliponaxis=False,
                             hovertemplate="%{y:,.0f} ₪ למ״ר<extra>" + name + "</extra>"), row=1, col=1)
        fig.add_trace(go.Bar(name=name, x=["3 חדרים", "4 חדרים"], y=[p3, p4], marker_color=color, legendgroup=name, offsetgroup=name,
                             text=[money(p3) if p3 else "", money(p4) if p4 else ""], textposition="outside", cliponaxis=False,
                             hovertemplate="%{x}: %{y:,.0f} ₪<extra>" + name + "</extra>"), row=1, col=2)
    _chart_layout(fig, 380)
    fig.update_layout(margin=dict(l=8, r=8, t=78, b=8), legend=dict(orientation="h", yanchor="bottom", y=1.16, xanchor="right", x=1))
    fig.update_annotations(font=dict(family=CHART_FONT, color=NAVY, size=13))
    fig.update_xaxes(autorange="reversed", showgrid=False, tickfont=dict(color=NAVY, size=13))
    m1 = max([v for v in vals[0::3] + vals[1::3] if v] or [1])
    m2 = max([v for v in vals[2::3] if v] or [1])
    fig.update_yaxes(visible=False, showgrid=False, range=[0, m2 * 1.25], row=1, col=1)
    fig.update_yaxes(visible=False, showgrid=False, range=[0, m1 * 1.25], row=1, col=2)
    return fig


def delta_lines(nb_row: dict, city_row: dict) -> list:
    out = []
    for label, key in (("מחיר ממוצע 3 חד'", "avg_price_3r"), ("מחיר ממוצע 4 חד'", "avg_price_4r"), ('חציון מחיר למ"ר מהיצע', "listing_median_ppsqm")):
        a, b = _num(nb_row.get(key)), _num(city_row.get(key))
        if a and b:
            d = (a / b - 1) * 100
            out.append(f"{label}: " + ("זהה לממוצע היישוב" if abs(d) < 0.5 else f"{abs(d):.0f}% {'מעל' if d > 0 else 'מתחת ל'}ממוצע היישוב"))
    return out


def audience_card(info: dict, nbm) -> None:
    """Tab 1 card: target-audience profile (Knesset-25 ballot boxes -> stat area / neighborhood / locality) + Haredi sub-stream + vote chart.
    Falls back to the older locality-level sector card when a project has no new profile."""
    with st.container(border=True):
        if info.get("profile"):
            lvl = PROFILE_LEVEL_LABELS.get(info.get("level"), "האזור")
            st.markdown('<div class="card-title">אוכלוסיית יעד: ' + html.escape(info["profile"]) + "</div>"
                        f'<div class="card-sub">התפלגות ההצבעה ב{html.escape(lvl)} · בחירות לכנסת ה-25</div>', unsafe_allow_html=True)
            if info.get("haredi_stream"):
                st.markdown('<div style="margin:2px 0 6px 0"><span class="chip-tag">' + html.escape(info["haredi_stream"]) + "</span> "
                            f'<span class="card-sub">{html.escape(STREAM_BASIS_LABELS.get(info.get("haredi_stream_basis"), ""))}</span></div>', unsafe_allow_html=True)
            fig = sector_chart(info.get("shares") or {})
            if fig is None:
                st.info("אין נתוני הצבעה להצגה.")
            else:
                st.plotly_chart(fig, config={"displayModeBar": False}, **STRETCH)
            bits = [f"{int(info['votes']):,} קולות כשרים" if info.get("votes") else "", f"{int(info['boxes'])} קלפיות" if info.get("boxes") else ""]
            cap(" · ".join(b for b in bits if b) + f" · רמת הנתון: {lvl}")
            if info.get("level") == "locality":
                cap("אין נתוני קלפיות ברמת אזור סטטיסטי / שכונה: הפרופיל נקבע ברמת היישוב ואינו מבחין בין שכונות.")
            cap("קלפי ממוקמת לפי מקום הקלפי ולא לפי מקום מגורי המצביעים: הפרופיל הוא הערכה סטטיסטית על האזור, לא נתון על דיירי הפרויקט.")
            ev = info.get("evidence") or {}
            if ev.get("sources") or ev.get("note") or ev.get("hints"):
                with st.expander("מקורות וממצאים לזיהוי הזרם"):
                    if ev.get("note"):
                        cap(ev["note"])
                    for u in ev.get("sources") or []:
                        st.markdown(f"- [{html.escape(str(u))}]({html.escape(str(u), quote=True)})")
                    if ev.get("hints"):
                        cap("ממצאים מצוטטים (אינם קובעים לבדם את הזרם; התווית נשארת לפי הצבעה בקלפיות):")
                        for h in ev["hints"]:
                            st.markdown(f"- {html.escape(str(h.get('note', '')))} · [מקור]({html.escape(str(h.get('url', '')), quote=True)})")
            return
        prof = (nbm or {}).get("sector_profile")
        ind = (nbm or {}).get("sector_indicators") if isinstance((nbm or {}).get("sector_indicators"), dict) else {}
        st.markdown('<div class="card-title">פרופיל מגזרי: ' + html.escape(SECTOR_LABELS.get(prof, "לא זמין")) + "</div>"
                    '<div class="card-sub">התפלגות ההצבעה ביישוב · בחירות לכנסת ה-25</div>', unsafe_allow_html=True)
        fig = sector_chart(ind) if ind else None
        if fig is None:
            st.info("אין נתוני הצבעה ליישוב זה.")
        else:
            st.plotly_chart(fig, config={"displayModeBar": False}, **STRETCH)
        cap("הפרופיל נקבע ברמת היישוב (אין פרופיל קלפיות לפרויקט זה).")


def render_project_panel(row) -> None:
    city, nb_raw = row["city"], row.get("neighborhood_raw", "") or ""
    nbm, kind = metrics_for(city, nb_raw)
    city_row = NM.get((city, TOWN_LABEL))
    cbs = row.get("cbs_stat_area") if isinstance(row.get("cbs_stat_area"), dict) else {}
    own = kind == "neighborhood"  # the metrics row is the project's own neighborhood (vs town / city-level fallback)

    if not NM:
        badge = '<span class="badge warn">טבלת neighborhood_metrics אינה זמינה</span>'
    elif kind == "neighborhood":
        badge = ('<span class="badge ok">מדדי שכונה · אזור סטטיסטי</span>' if nbm.get("cbs_level") == "stat_area"
                 else '<span class="badge warn">אשכול ברמת יישוב (אין התאמה לאזור סטטיסטי)</span>')
    elif kind == "town":
        badge = '<span class="badge grey">יישוב ללא חלוקת שכונות רשמית · נתוני יישוב</span>'
    elif kind == "city_fallback":
        badge = '<span class="badge warn">אין נתוני שכונה · מוצגים נתוני היישוב</span>'
    else:
        badge = '<span class="badge warn">אין נתוני אזור</span>'
    sub = " · ".join(p for p in (
        dev_name(row["developer_name"]), row["city"] or "—", f'שכונה: {row["neighborhood"] or "—"}',
        f'אזור סטטיסטי: {cbs.get("stat_area_code") or "—"}') if p)
    _is_fav = bool(row.get("is_favorite"))
    c_head, c_fav = st.columns([5, 1.4], **VBOTTOM)
    with c_head:
        st.markdown(
            '<div class="panel-head"><div class="ph-title">' + ("❤️ " if _is_fav else "") + html.escape(row["project_name"] or "פרויקט ללא שם") + "</div>"
            '<div class="ph-sub">' + html.escape(sub) + "</div>"
            '<div style="margin-top:8px">' + badge + "</div></div>", unsafe_allow_html=True)
    with c_fav:
        if st.button("💔 הסר ממועדפים" if _is_fav else "❤️ הוסף למועדפים", type="secondary" if _is_fav else "primary",
                     key="fav_hero_toggle", **STRETCH):
            toggle_favorite(row.name, row["id"], _is_fav)
    if NM_ERROR and not NM:
        st.warning("לא ניתן לטעון את נתוני האזור: " + NM_ERROR)

    t_socio, t_market, t_buyer, t_transit = st.tabs([
        "🏙️ פרופיל סוציו-אקונומי ודמוגרפיה", "💹 נתוני שוק ותשואה מאומתים", "🤝 אותות קבוצת רוכשים ופרויקט",
        '🚇 תחבורה עתירת נוסעים (רק"ל ומטרו)'])

    # ---------- tab 4: LRT + Metro proximity (raw metres in the DB; > 5 km shown as "not relevant"; outside Gush Dan -> n/a message)
    with t_transit:
        render_transit_panel(row, in_scope=transit_in_scope(city))

    # ---------- tab 1: socio-economic & demographics
    with t_socio:
        if nbm is None:
            st.info("אין נתונים סוציו-אקונומיים עבור העיר / השכונה של פרויקט זה.")
        else:
            lvl = "אזור סטטיסטי (למ״ס 2021)" if nbm.get("cbs_level") == "stat_area" else "ברמת היישוב (למ״ס 2021)"
            rng = ""
            if nbm.get("cbs_min_cluster") is not None and nbm.get("cbs_max_cluster") is not None:
                lo_c, hi_c = int(nbm["cbs_min_cluster"]), int(nbm["cbs_max_cluster"])
                rng = (f" כל האזורים הסטטיסטיים בשכונה נמצאים באשכול {lo_c}." if lo_c == hi_c
                       else f" האשכולות בשכונה נעים בין {lo_c} ל-{hi_c}.")
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("אשכול חברתי-כלכלי (מתוך 10)", "—" if nbm.get("cbs_cluster") is None else f"{int(nbm['cbs_cluster'])}",
                      help=f"סולם 1 עד 10 (1 הוא הנמוך ביותר ו-10 הוא הגבוה ביותר). רמת הנתון: {lvl}.{rng}")
            k2.metric("מדד חברתי-כלכלי", plain(nbm.get("cbs_index")), help="ערך רציף של הלמ״ס. ערך חיובי מציין רמה גבוהה מהממוצע הארצי, וערך שלילי מציין רמה נמוכה ממנו.")
            own_cluster = cbs.get("cbs_cluster")
            k3.metric("אשכול האזור הסטטיסטי של הפרויקט", "—" if own_cluster is None else f"{int(own_cluster)}",
                      help="האזור הסטטיסטי המדויק לפי מיקום הפרויקט." + (f" מדד האזור: {plain(cbs.get('cbs_index'))}." if cbs.get("cbs_index") is not None else ""))
            k4.metric("שיעור ילדים (גיל 0–14)", pct_txt(nbm.get("share_0_14"), 1, 100))
            k5, k6, k7, k8 = st.columns(4)
            k5.metric("גיל חציוני (הערכה)", plain(nbm.get("median_age_est"), 1))
            k6.metric("בני 25–39", pct_txt(nbm.get("share_25_39"), 1, 100))
            k7.metric("בני 65 ומעלה", pct_txt(nbm.get("share_65_plus"), 1, 100))
            pop = _num(nbm.get("pop_est"))
            k8.metric("אוכלוסייה באזור הנבדק", "—" if pop is None else f"{int(pop):,}",
                      help="אוכלוסיית האזורים הסטטיסטיים שנכללו בחישוב" if nbm.get("demo_level") == "stat_area" else "אוכלוסיית היישוב")
            if nbm.get("demo_level") == "locality":
                cap("הנתונים הדמוגרפיים ברמת היישוב (לא נמצא אזור סטטיסטי תואם).")
            if str(cbs.get("coord_precision")) == "street":
                cap("מיקום הפרויקט נקבע ברמת רחוב, ולכן האזור הסטטיסטי שלו עשוי להיות סמוך בלבד.")
            if city_row:
                auth = [("גיל חציוני", plain(city_row.get("auth_median_age"), 0)),
                        ("משפחות עם 4+ ילדים", pct_txt(city_row.get("auth_families_4plus_children_pct"))),
                        ("בעלי תואר אקדמי", pct_txt(city_row.get("auth_academic_degree_pct"))),
                        ("הכנסה חודשית לנפש", money(city_row.get("auth_income_per_capita")))]
                auth = [f"{k}: {v}" for k, v in auth if v != "—"]
                if auth:
                    cap(f"ביישוב {city}: " + " · ".join(auth))

            ch1, ch2 = st.columns(2)
            with ch1:
                with st.container(border=True):
                    st.markdown('<div class="card-title">מבנה גילאים</div><div class="card-sub">'
                                + ("השוואה בין האזור לכלל היישוב" if own and city_row else "נתוני היישוב") + "</div>", unsafe_allow_html=True)
                    fig = age_chart(nbm, city_row if own else None, row["neighborhood"] or "האזור")
                    if fig is None:
                        st.info("אין נתוני גילאים לאזור זה.")
                    else:
                        st.plotly_chart(fig, config={"displayModeBar": False}, **STRETCH)
                        cap("'שאר הגילאים' = בני 15–24 ו-40–64 (נשמרים רק חלקי 0–14, 25–39 ו-65+).")
            with ch2:
                audience_card(row.get("aud_profile_info") if isinstance(row.get("aud_profile_info"), dict) else {}, nbm)

    # ---------- tab 2: verified market & yield  (ONLY the UI-ready columns; internal_* columns are removed at load time)
    with t_market:
        if nbm is None:
            st.info("אין נתוני שוק עבור העיר / השכונה של פרויקט זה.")
        else:
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("מחיר ממוצע 3 חד'", money(nbm.get("avg_price_3r")))
            m2.metric("מחיר ממוצע 4 חד'", money(nbm.get("avg_price_4r")))
            m3.metric("שכירות ממוצעת 3 חד'", money(nbm.get("avg_rent_3r")))
            m4.metric("תשואת שכירות", pct_txt(nbm.get("rental_yield"), 2))
            ln = nbm.get("listing_n")
            m5.metric('חציון מחיר למ"ר (היצע)', money(nbm.get("listing_median_ppsqm")),
                      help=f"חציון מחיר למ״ר של פרויקטים במאגר שלנו באזור (מבוסס על {int(ln)} פרויקטים)" if ln else "אין פרויקטים עם מחיר למ״ר באזור")
            if not own:
                cap("הערכים הם של היישוב כולו: אין התאמה לשכונת הפרויקט.")
            src = []
            if nbm.get("market_source"):
                src.append(f"מקור מחירים ושכירות: nadlan.gov.il · נכון ל-{nbm.get('market_as_of') or '—'}")
            if own and nbm.get("nadlan_match_type") in ("alias", "prefix") and nbm.get("nadlan_title"):
                src.append(f"האזור הותאם לשכונה \"{nbm['nadlan_title']}\" ב-nadlan ({'לפי כינוי' if nbm['nadlan_match_type'] == 'alias' else 'לפי שם חלקי'}) — ייתכן שהוא רחב מהשכונה עצמה")
            elif own and nbm.get("nadlan_match_type") == "none":
                src.append("לא נמצאה שכונה תואמת ב-nadlan: מחירי השכונה אינם זמינים, ומוצג רק חציון ההיצע שלנו")
            for s in src:
                cap(s)
            with st.container(border=True):
                st.markdown('<div class="card-title">השוואה לממוצע היישוב</div><div class="card-sub">מחירים מאומתים (nadlan) וחציון מחיר למ״ר מההיצע</div>',
                            unsafe_allow_html=True)
                if own and city_row:
                    fig = market_chart(nbm, city_row)
                    if fig is None:
                        st.info("אין נתוני מחיר להשוואה.")
                    else:
                        st.plotly_chart(fig, config={"displayModeBar": False}, **STRETCH)
                        rtl_list(delta_lines(nbm, city_row))
                else:
                    st.info("ההשוואה לממוצע היישוב זמינה כאשר קיימים נתוני שכונה.")

    # ---------- tab 3: buyer-group & deal signals
    with t_buyer:
        aud = signal_block(row["raw_data"], "audience_signals")
        deal = row.get("deal_signals") if isinstance(row.get("deal_signals"), dict) else {}
        tags = row.get("aud_tags") or []
        st.markdown('<div class="card-title" style="font-size:1.15rem;margin:6px 0 8px 0">מידע רלוונטי נוסף ומאפייני פרויקט</div>', unsafe_allow_html=True)
        if not aud.get("text_available"):
            st.info("אין טקסט שיווקי זמין לפרויקט זה: מוצגים רק מאפיינים מבניים ומהשם. היעדר מאפיין אינו אומר שהוא לא קיים.")
        c1, c2, c3 = st.columns(3)
        with c1:
            feat = row.get("project_features") if isinstance(row.get("project_features"), dict) else {}
            rows_f = []
            sz = feat.get("size") or {}
            if sz.get("units"):
                rows_f.append(kv("גודל פרויקט", f"{sz['units']} יח״ד · {SIZE_LABELS.get(sz.get('class'), '')}"))
            pt = feat.get("project_type") or {}
            kinds = [lbl for k, lbl in (("urban_renewal", "התחדשות עירונית (פינוי בינוי / תמ״א)"), ("price_for_resident", "מחיר למשתכן"),
                                        ("tower", "מגדל"), ("villas_cottages", "וילות / קוטג׳ים")) if pt.get(k)]
            if pt.get("plot_or_complex"):
                kinds.append("ידוע כ" + pt["plot_or_complex"])
            if kinds:
                rows_f.append(kv("סוג פרויקט", " · ".join(kinds)))
            if (feat.get("stage") or {}).get("value"):
                rows_f.append(kv("שלב", STAGE_LABELS.get(feat["stage"]["value"], feat["stage"]["value"])))
            if (feat.get("plan_status") or {}).get("value"):
                rows_f.append(kv("סטטוס תכנוני", str(feat["plan_status"]["value"])))
            bld = feat.get("building") or {}
            if bld.get("floors_max") is not None:
                fl = f"{bld['floors_max']} קומות" if bld.get("floors_min") in (None, bld["floors_max"]) else f"{bld['floors_min']} עד {bld['floors_max']} קומות"
                rows_f.append(kv("קומות", fl + (f" · {bld['buildings']} בניינים" if bld.get("buildings") else "")))
            apt = feat.get("apartments") or {}
            if apt.get("rooms_max") is not None:
                rr = f"{apt['rooms_max']:g} חדרים" if apt.get("rooms_min") in (None, apt["rooms_max"]) else f"{apt['rooms_min']:g} עד {apt['rooms_max']:g} חדרים"
                rows_f.append(kv("דירות", rr + (f" · {apt['sqm_min']} עד {apt['sqm_max']} מ״ר" if apt.get("sqm_min") else "")))
            promo = [PROMO_LABELS[k] for k in (feat.get("promotion") or {}) if k in PROMO_LABELS]
            if promo:
                rows_f.append(kv("שיווק", " · ".join(promo)))
            chips = "".join(f'<span class="chip-tag">{html.escape(tag_label(t))}</span>' for t in tags)
            chips += "".join(f'<span class="chip-tag" style="background:#F1F5F9;border-color:#CBD5E1;color:#334155 !important">{html.escape(AMENITY_LABELS.get(a, a))}</span>'
                             for a in (feat.get("amenities") or []))
            with st.container(border=True):
                st.markdown('<div class="card-title">מאפייני פרויקט</div>' + "".join(rows_f)
                            + (f"<div style='margin-top:8px'>{chips}</div>" if chips else "")
                            + ('<div class="card-sub" style="margin-top:8px">אין מאפיינים נוספים בנתונים הזמינים.</div>' if not rows_f and not chips else ""),
                            unsafe_allow_html=True)
        with c2:
            fin = []
            if deal.get("payment_split"):
                fin.append(kv("תנאי תשלום", f"{deal['payment_split']} (מקדמה {deal.get('upfront_pct', '—')}%)"))
            elif deal.get("installments"):
                fin.append(kv("תנאי תשלום", "גמישים / פריסת תשלומים"))
            for key, label in (("no_index_linkage", "ללא הצמדה למדד"), ("financing_benefit", "הטבת מימון"), ("contractor_loan", "הלוואת קבלן"),
                               ("balance_near_delivery", "יתרה בסמוך לאכלוס")):
                if deal.get(key):
                    fin.append(kv(label, "כן"))
            if deal.get("signing_pct") and not deal.get("payment_split"):
                fin.append(kv("מקדמה בחתימת חוזה", f"{deal['signing_pct']}%"))
            if isinstance(deal.get("equity_required_nis"), (int, float)):
                fin.append(kv("הון עצמי נדרש", money(deal["equity_required_nis"])))
            panel_card("תנאי עסקה ומימון", fin, "לא נמצאו תנאי מימון בטקסט הזמין.")
        with c3:
            inv = []
            dl = delivery_label(deal)
            if dl:
                src_lbl = {"maya": "מאיה", "madlan_text": "מדלן"}.get(deal.get("delivery_source"), "")
                inv.append(kv("אכלוס צפוי", dl + (f" · {src_lbl}" if src_lbl else "")))
                inv.append(kv("אופק אכלוס", DELIVERY_HORIZON_LABELS.get(deal.get("delivery_horizon"), "—")))
                inv.append(kv("בחלון ~3 שנים", "כן" if deal.get("in_3y_window") else "לא"))
            if deal.get("remaining_units") is not None:
                if deal.get("total_units") is not None:
                    inv.append(kv("יח״ד: סה״כ / נמכרו", f"{deal['total_units']} / {deal.get('sold_units', '—')}"))
                inv.append(kv("יח״ד שנותרו למכירה", str(int(deal["remaining_units"]))))
            if deal.get("sales_rate_pct") is not None:
                inv.append(kv("קצב מכירות (מאיה)", f"{deal['sales_rate_pct']}%"))
            if deal.get("construction_progress_pct") is not None:
                inv.append(kv("התקדמות בנייה (מאיה)", f"{deal['construction_progress_pct']}%"))
            if deal.get("maya_status"):
                inv.append(kv("סטטוס פרויקט (מאיה)", MAYA_STATUS_LABELS.get(deal["maya_status"], str(deal["maya_status"]))))
            panel_card("אכלוס ומלאי", inv, "אין נתוני אכלוס או מלאי לפרויקט זה.")
        cbs_rows = []
        if cbs.get("stat_area_code"):
            cbs_rows.append(kv("אזור סטטיסטי (למ״ס 2021)", str(cbs["stat_area_code"])))
            cbs_rows.append(kv("אשכול / מדד האזור", f"{cbs.get('cbs_cluster') if cbs.get('cbs_cluster') is not None else '—'} / {plain(cbs.get('cbs_index'))}"))
            cbs_rows.append(kv("דיוק מיקום", COORD_PRECISION_LABELS.get(cbs.get("coord_precision"), "מקור המיקום: " + COORD_SOURCE_LABELS.get(cbs.get("coord_source"), str(cbs.get("coord_source") or "—")))
                               + (" · " + COORD_SOURCE_LABELS.get(cbs.get("coord_source"), "") if cbs.get("coord_precision") else "")))
            if cbs.get("note"):
                cbs_rows.append(kv("הערה", "אין מדד למ״ס לאזור סטטיסטי זה"))
        if nbm is not None and own and nbm.get("cbs_cluster") is not None:
            cbs_rows.append(kv("אשכול השכונה (חציון)", str(int(nbm["cbs_cluster"]))))
        if nbm is not None and nbm.get("sector_profile"):
            cbs_rows.append(kv("פרופיל מגזרי של האזור", SECTOR_LABELS.get(nbm["sector_profile"], "—")))
        panel_card("מיקום סוציו-אקונומי של הפרויקט", cbs_rows, "הפרויקט לא שויך לאזור סטטיסטי (אין קואורדינטות מדויקות).")
        quotes = {**(deal.get("snippets") or {}), **({"payment_split": deal["payment_split_snippet"]} if deal.get("payment_split_snippet") else {}),
                  **{f"תגית: {tag_label(k)}": v for k, v in (aud.get("matched") or {}).items()}}
        if quotes:
            with st.expander("ציטוטי מקור מהטקסט השיווקי"):
                for k, v in quotes.items():
                    cap(f"{k}: …{str(v).strip()}…")


def render_dashboard(data: pd.DataFrame) -> None:
    total_all = len(df_raw)
    if st.session_state.get("_fav_toast"):
        st.toast(st.session_state.pop("_fav_toast"))

    st.markdown(
        '<div class="hero">'
        '<div class="hero-title">🏘️ מאגר פרויקטי מגורים — מדלן ויד 2</div>'
        '<div class="hero-sub">איתור פרויקטי בוטיק (15–30 יח״ד)</div>'
        '<div class="chips">'
        '<span class="chip">🗂️ ' + f"{total_all:,}" + " פרויקטים במאגר</span>"
        '<span class="chip">🔎 ' + f"{len(data):,}" + " לאחר סינון</span>"
        '<span class="chip">📞 ' + f"{int(data['has_contact'].sum()) if len(data) else 0:,}" + " עם איש קשר</span>"
        "</div></div>",
        unsafe_allow_html=True,
    )

    # KPI cards (computed over the filtered view)
    n_total = len(data)
    n_target = int(data["is_target"].sum()) if n_total else 0
    n_merged = int(data["is_merged"].sum()) if n_total else 0
    n_devs = int((data["developer_name"][data["developer_name"] != ""]).nunique()) if n_total else 0
    pct = (n_total / total_all * 100) if total_all else 0
    k1, k2, k3, k4 = st.columns(4)
    k1.markdown(kpi_card("סה״כ פרויקטים", f"{n_total:,}", f"{pct:.0f}% מהמאגר ({total_all:,})", TEAL_HOVER), unsafe_allow_html=True)
    k2.markdown(kpi_card("יעד בוטיק (15–30 יח״ד)", f"{n_target:,}",
                         f"{(n_target / n_total * 100) if n_total else 0:.0f}% מהסינון", EMERALD), unsafe_allow_html=True)
    k3.markdown(kpi_card("מאומתים ב-2 מקורות", f"{n_merged:,}", "קיימים גם במדלן וגם ביד 2", TEAL), unsafe_allow_html=True)
    k4.markdown(kpi_card("יזמים פעילים", f"{n_devs:,}", "יזמים ייחודיים בסינון", SLATE), unsafe_allow_html=True)
    st.markdown("<div style='height: 14px'></div>", unsafe_allow_html=True)

    if data.empty:
        st.info("לא נמצאו פרויקטים המתאימים לקריטריוני הסינון שנבחרו.")
        _settings()
        return

    tab_feed, tab_analytics = st.tabs(["📋 רשימת פרויקטים", "📊 ניתוח מגמות ושוק"])
    with tab_analytics:
        render_analytics(data)

    with tab_feed:
        # controls: view mode + sorting + export
        c_view, c_sort, c_csv, c_xlsx = st.columns([2, 3, 2, 2], **VBOTTOM)
        with c_view:
            view = st.radio("תצוגה", VIEW_OPTIONS, horizontal=True, key="opt_view")
        with c_sort:
            sort_label = st.selectbox("מיון לפי", list(SORT_OPTIONS.keys()), key="opt_sort")
        sort_col, ascending = SORT_OPTIONS[sort_label]
        if sort_col in ("project_name", "developer_name", "city"):
            key = data[sort_col].str.lower()
            data = data.assign(_k=key).sort_values(["_k", "id"], ascending=[ascending, True]).drop(columns="_k")
        else:
            data = data.sort_values([sort_col, "id"], ascending=[ascending, True], na_position="last")
        # favorites pinned to the top (stable: the chosen sort is preserved inside each group)
        data = pd.concat([data[data["is_favorite"]], data[~data["is_favorite"]]])

        export_df = build_export(data)
        with c_csv:
            st.download_button("⬇️ ייצוא CSV", to_csv_bytes(export_df), file_name="market_projects.csv",
                               mime="text/csv; charset=utf-8", **STRETCH)
        with c_xlsx:
            xlsx = to_excel_bytes(export_df)
            if xlsx:
                st.download_button("⬇️ ייצוא Excel", xlsx, file_name="market_projects.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", **STRETCH)
            else:
                st.caption("ייצוא Excel דורש התקנת openpyxl")

        panel_in_exp = fav_only   # editable grids have no row selection -> the 4-tab panel opens inside the detail selector instead
        if view == "טבלה":
            table = pd.DataFrame({
                "❤️": data["is_favorite"].map({True: "❤️", False: ""}),
                "שם פרויקט": data["project_name"],
                "יזם": data["developer_name"].map(dev_name),
                "עיר": data["city"],
                "שכונה": data["neighborhood"],
                "כתובת": data["address"],
                "יח״ד": data["total_units"].map(lambda v: "לא צוין" if pd.isna(v) else (f"{int(v)} · יעד בוטיק" if 15 <= int(v) <= 30 else str(int(v)))),
                "מחיר": [fmt_price(a, b) for a, b in zip(data["price_min"], data["price_max"])],
                'מחיר למ"ר': data["price_per_sqm"].map(fmt_ppsqm),
                "קצב מכירות / נמכרו": [fmt_sales(s, t) for s, t in zip(data["sold_units_count"], data["total_units"])],
                "מדלן": data["madlan_url"],
                "יד 2": data["yad2_url"],
                "מקור קשר": data["contact_source"],
                "וואטסאפ": [grid_whatsapp_value(u, k) for u, k in zip(data["t_wa_url"], data["t_wa_kind"])],   # corporate HQ, else project sales line
                "אימייל": data["t_gmail_url"].map(lambda u: u or None),      # https Gmail compose (mailto: fails w/o a mail client)
                "כתובת אימייל": data["t_email"].map(lambda u: u or None),  # plain text, copyable
                "חברת שיווק": data["t_firm"].map(lambda u: u or None),
                "מאוחד": data["is_merged"].map({True: "מאוחד", False: ""}),
                "מקור נתונים": data["source_label"],
            })
            col_cfg = {
                    "❤️": st.column_config.TextColumn("❤️ אהבתי", width=col_width(70, "small"), **ALIGN_RIGHT),
                    "שם פרויקט": st.column_config.TextColumn("שם פרויקט", width=col_width(210, "large"), **ALIGN_RIGHT),
                    "יזם": st.column_config.TextColumn("יזם", width=col_width(170, "medium"), **ALIGN_RIGHT),
                    "עיר": st.column_config.TextColumn("עיר", width=col_width(110, "small"), **ALIGN_RIGHT),
                    "שכונה": st.column_config.TextColumn("שכונה", width=col_width(130, "small"), **ALIGN_RIGHT),
                    "כתובת": st.column_config.TextColumn("כתובת", width=col_width(190, "medium"), **ALIGN_RIGHT),
                    "יח״ד": st.column_config.TextColumn("יח״ד", width=col_width(120, "small"), **ALIGN_RIGHT),
                    "מחיר": st.column_config.TextColumn("מחיר", width=col_width(170, "medium"), **ALIGN_RIGHT),
                    'מחיר למ"ר': st.column_config.TextColumn('מחיר למ"ר', width=col_width(110, "small"), **ALIGN_RIGHT),
                    "קצב מכירות / נמכרו": st.column_config.TextColumn("קצב מכירות / נמכרו", width=col_width(160, "medium"), **ALIGN_RIGHT),
                    "מדלן": st.column_config.LinkColumn("מדלן", display_text="מדלן 🔗", width=col_width(80, "small"), **ALIGN_RIGHT),
                    "יד 2": st.column_config.LinkColumn("יד 2", display_text="יד 2 🔗", width=col_width(80, "small"), **ALIGN_RIGHT),
                    # link labels: wa.me rows carry "#<label>" in the URL, tel: rows show their digits; empty cell = no contact
                    "מקור קשר": st.column_config.TextColumn("מקור קשר", width=col_width(150, "medium"), **ALIGN_RIGHT),
                    "חברת שיווק": st.column_config.TextColumn("חברת שיווק", width=col_width(130, "small"), **ALIGN_RIGHT),
                    "וואטסאפ": st.column_config.LinkColumn("וואטסאפ", display_text=r"(?:#|tel:)(.+)$", width=col_width(115, "small"), **ALIGN_RIGHT),
                    "אימייל": st.column_config.LinkColumn("אימייל", display_text="✉️ Gmail", width=col_width(90, "small"), **ALIGN_RIGHT),
                    "כתובת אימייל": st.column_config.TextColumn("כתובת אימייל", width=col_width(190, "medium"), **ALIGN_RIGHT),
                    "מאוחד": st.column_config.TextColumn("מאוחד", width=col_width(80, "small"), **ALIGN_RIGHT),
                    "מקור נתונים": st.column_config.TextColumn("מקור נתונים", width=col_width(150, "medium"), **ALIGN_RIGHT),
            }
            tbl_height = int(max(140, min(620, 40 + len(table) * 35)))
            tbl_key = f"projects_table_{st.session_state.get('_tbl_ver', 0)}"   # key bumps after a like/unlike -> selection resets (rows re-pin)
            direct_mode = False

            # label of the currently selected row (selection state of the previous interaction is readable before the widget renders)
            cur_label = None
            if not fav_only:
                try:
                    _rows = list(st.session_state[tbl_key].selection.rows)
                except Exception:  # noqa: BLE001
                    _rows = []
                if _rows and 0 <= _rows[0] < len(data):
                    cur_label = data.index[_rows[0]]
                    st.session_state.pop("_sel_label", None)
                elif st.session_state.get("_sel_label") in set(data.index):
                    cur_label = st.session_state["_sel_label"]

                # ---- action bar right above the table
                c_a, c_b, c_c = st.columns([4, 3, 2], **VBOTTOM)
                with c_b:
                    direct_mode = st.toggle('☑️ מצב סימון "אהבתי" ישירות בטבלה', key="opt_direct_mark")
                if direct_mode:
                    panel_in_exp = True
                    with c_a:
                        st.caption('סמן / בטל סימון בעמודה ❤️ ולחץ ״שמור סימוני אהבתי״ · לפתיחת הפאנל המלא בחר פרויקט ב״פרטי פרויקט״ למטה')
                elif cur_label is not None:
                    _cf = bool(data.at[cur_label, "is_favorite"])
                    _nm = data.at[cur_label, "project_name"] or "ללא שם"
                    with c_a:
                        if st.button((f'💔 הסר מ"אהבתי": {_nm}' if _cf else f'❤️ סמן "אהבתי" לפרויקט הנבחר: {_nm}'),
                                     key="fav_bar_toggle", type="secondary" if _cf else "primary", **STRETCH):
                            toggle_favorite(cur_label, data.at[cur_label, "id"], _cf)
                else:
                    with c_a:
                        st.caption('לחץ על שורה בטבלה כדי לסמן אותה "אהבתי" מכאן')

            if fav_only:
                # editable grid: base columns read-only, ❤️ checkbox + 7 deal-term text columns editable
                ed = table.drop(columns=["❤️"]).copy()
                ed.insert(0, "❤️ אהבתי", True)
                for dbc, label in FAV_FIELDS.items():
                    _vals = [(FAVS.get(str(i)) or {}).get(dbc) for i in data["id"]]
                    ed[label] = [fav_bool(v) for v in _vals] if dbc in FAV_BOOL else [fav_choice(v, FAV_CHOICES[dbc]) for v in _vals]
                ed.index = data.index
                cfg = {k: v for k, v in col_cfg.items() if k != "❤️"}
                cfg["❤️ אהבתי"] = st.column_config.CheckboxColumn("❤️ אהבתי", width=col_width(80, "small"), default=True)
                for dbc, label in FAV_FIELDS.items():
                    if dbc in FAV_BOOL:
                        cfg[label] = st.column_config.CheckboxColumn(label, default=False, width=col_width(110, "small"))
                    else:
                        cfg[label] = st.column_config.SelectboxColumn(label, options=FAV_CHOICES[dbc], default="", width=col_width(130, "small"))
                ed_ver = st.session_state.get("_fav_ed_ver", 0)
                st.button("💾 שמור שינויים", type="primary", key="fav_save_top")   # value read below, after the editor returns its edits
                edited = st.data_editor(
                    ed, key=f"fav_editor_{ed_ver}", column_config=cfg, hide_index=True, height=tbl_height,
                    disabled=[c for c in ed.columns if c != "❤️ אהבתי" and c not in FAV_FIELDS.values()], **STRETCH)
                save_clicked = st.session_state.get("fav_save_top") or st.button("💾 שמור שינויים", type="primary", key="fav_save_bottom")
                if save_clicked:
                    inv = {v: k for k, v in FAV_FIELDS.items()}
                    edits = []
                    for idx, r in edited.iterrows():
                        e = {"project_id": data.at[idx, "id"], "is_favorite": bool(r["❤️ אהבתי"])}
                        e.update({inv[l]: r[l] for l in inv})
                        _old = FAVS.get(str(data.at[idx, "id"])) or {}
                        for k in FAV_CHOICES:   # unexpected legacy DB value (not in the dropdown): keep it unless the user picked something
                            _lv = str(_old.get(k) or "").strip()
                            if _lv and _lv not in FAV_CHOICES[k]:
                                e["_keep_" + k] = _lv
                        edits.append(e)
                    try:
                        save_favorite_edits(edits)
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"שמירת השינויים נכשלה: {exc}")
                    else:
                        st.session_state["_fav_ed_ver"] = ed_ver + 1   # fresh editor state, values re-read from the DB
                        st.session_state["_fav_flash"] = "השינויים נשמרו בהצלחה"
                        st.toast("✅ השינויים נשמרו בהצלחה")
                        st.rerun()
                if st.session_state.get("_fav_flash"):
                    st.success(st.session_state.pop("_fav_flash"))
                st.markdown(
                    '<div class="table-caption">' + f"מוצגים {len(ed):,} פרויקטים מועדפים · ערוך תאים ולחץ ״שמור שינויים״ · הסרת ❤️ ושמירה מוציאה את הפרויקט מהמועדפים אך שומרת את תנאי העסקה שלו (חיבור מחדש ישחזר אותם) · לפתיחת הפאנל המלא בחר פרויקט ב״פרטי פרויקט״ למטה" + "</div>",
                    unsafe_allow_html=True)
            elif direct_mode:
                dm = table.copy()
                dm["❤️"] = data["is_favorite"].astype(bool)
                dm.index = data.index
                dcfg = dict(col_cfg)
                dcfg["❤️"] = st.column_config.CheckboxColumn("❤️ אהבתי", width=col_width(80, "small"))
                d_ver = st.session_state.get("_direct_ver", 0)
                with c_c:
                    direct_save = st.button("💾 שמור סימוני אהבתי", type="primary", key="direct_save", **STRETCH)
                d_edited = st.data_editor(
                    dm, key=f"direct_editor_{d_ver}", column_config=dcfg, hide_index=True, height=tbl_height,
                    disabled=[c for c in dm.columns if c != "❤️"], **STRETCH)
                if direct_save:
                    likes = [data.at[i, "id"] for i in d_edited.index if bool(d_edited.at[i, "❤️"]) and not bool(data.at[i, "is_favorite"])]
                    unlikes = [data.at[i, "id"] for i in d_edited.index if not bool(d_edited.at[i, "❤️"]) and bool(data.at[i, "is_favorite"])]
                    if not likes and not unlikes:
                        st.info("אין שינויים בסימוני ❤️ לשמירה")
                    else:
                        try:
                            set_favorite_flags(likes, unlikes)
                        except Exception as exc:  # noqa: BLE001
                            st.error(f"שמירת הסימונים נכשלה: {exc}")
                        else:
                            st.session_state["_direct_ver"] = d_ver + 1
                            st.session_state["_fav_toast"] = f"הסימונים נשמרו: {len(likes)} נוספו, {len(unlikes)} הוסרו"
                            st.rerun()
            else:
                table_event = st.dataframe(
                    table, key=tbl_key, on_select="rerun", selection_mode="single-row",
                    column_config=col_cfg, hide_index=True, height=tbl_height, **STRETCH)
                st.markdown(
                    '<div class="table-caption">' + f"מוצגים {len(table):,} פרויקטים · לחיצה על כותרת עמודה ממיינת · לחיצה על שורה פותחת פאנל סוציו-אקונומי, שוק ותחבורה" + "</div>",
                    unsafe_allow_html=True,
                )
            if fav_only or direct_mode:
                pass  # data_editor has no row selection: the full panel is opened from the "🔍 פרטי פרויקט" selector below
            elif cur_label is not None:
                if st.session_state.get("_last_table_pick") != cur_label:   # only when the click changed -> the user can still pick manually
                    st.session_state["_last_table_pick"] = cur_label
                    if cur_label in set(data.index[:2000]):
                        st.session_state["opt_detail"] = cur_label           # set BEFORE the selectbox below is created in this run
                render_project_panel(data.loc[cur_label])
            else:
                st.session_state["_last_table_pick"] = None
                st.info("לחץ על שורת פרויקט בטבלה כדי לפתוח את הפאנל הסוציו-אקונומי ונתוני השוק של האזור")
        else:
            pages = max(1, -(-len(data) // CARDS_PER_PAGE))
            if pages > 1:
                page = st.number_input(f"עמוד (מתוך {pages})", min_value=1, max_value=pages, value=1, step=1, key="opt_page")
            else:
                page = 1
            start = (int(page) - 1) * CARDS_PER_PAGE
            chunk = data.iloc[start:start + CARDS_PER_PAGE]
            st.markdown('<div class="cards-grid">' + "".join(card_html(r) for _, r in chunk.iterrows()) + "</div>",
                        unsafe_allow_html=True)
            st.markdown(
                '<div class="table-caption">' + f"מוצגים {start + 1:,}–{start + len(chunk):,} מתוך {len(data):,} פרויקטים" + "</div>",
                unsafe_allow_html=True,
            )

        # detail view
        st.markdown("<div style='height: 10px'></div>", unsafe_allow_html=True)
        with st.expander("🔍 פרטי פרויקט", expanded=panel_in_exp):
            options = list(data.index[:2000])
            labels = {
                i: ("❤️ " if data.at[i, "is_favorite"] else "") + f"{data.at[i, 'project_name'] or 'ללא שם'} — {data.at[i, 'city'] or '—'}"
                for i in options
            }
            if st.session_state.get("opt_detail") not in options:
                st.session_state.pop("opt_detail", None)   # stale pick (e.g. just un-liked in favorites-only mode)
            pick = st.selectbox("בחר פרויקט להצגה", options, format_func=lambda i: labels[i], key="opt_detail")
            if st.session_state.get("_fav_error"):
                st.warning("טבלת project_favorites אינה זמינה: " + st.session_state["_fav_error"])
            if pick is not None:
                st.markdown(detail_html(data.loc[pick]), unsafe_allow_html=True)
            sd = sold_deals_info(data.loc[pick])
            deals = sd.get("deals") or []
            if deals:
                st.markdown(
                    f'<div class="card-sub">עסקאות מאומתות בפרויקט: {len(deals)} · מחיר למ"ר (מינ׳ / חציון / מקס׳): '
                    f'{fmt_ppsqm(sd.get("price_per_sqm_min") or pd.NA)} / {fmt_ppsqm(sd.get("price_per_sqm_median") or pd.NA)} / '
                    f'{fmt_ppsqm(sd.get("price_per_sqm_max") or pd.NA)}</div>',
                    unsafe_allow_html=True,
                )
                st.dataframe(
                    pd.DataFrame({
                        "תאריך עסקה": [d.get("deal_date") for d in deals],
                        "כתובת": [d.get("address") for d in deals],
                        "קומה": [d.get("floor") for d in deals],
                        'מ"ר': [d.get("sqm") for d in deals],
                        "מחיר": [fmt_nis(d["price"]) if d.get("price") else "—" for d in deals],
                        'מחיר למ"ר': [fmt_nis(d["price_per_sqm"]) if d.get("price_per_sqm") else "—" for d in deals],
                        "שנת בנייה": [d.get("build_year") for d in deals],
                    }),
                    hide_index=True, **STRETCH,
                )
            elif sd:
                st.caption("נבדקו עסקאות באזור – לא נמצאו עסקאות מאומתות בכתובת הפרויקט.")
            if panel_in_exp and pick is not None:
                render_project_panel(data.loc[pick])   # the 4 analysis tabs (no row selection in the editable grid)

    _settings()


def _settings() -> None:
    st.markdown("<div style='height: 10px'></div>", unsafe_allow_html=True)
    with st.expander("⚙️ הגדרות / Settings", expanded=False):
        col_freq, col_now = st.columns([3, 2], **VBOTTOM)
        with col_freq:
            st.selectbox("רענון נתונים אוטומטי", list(REFRESH_OPTIONS.keys()), key="opt_refresh")
        with col_now:
            if st.button("רענן נתונים עכשיו", **STRETCH):
                st.cache_data.clear()
                st.rerun()


if refresh_secs:
    st.fragment(run_every=refresh_secs)(render_dashboard)(df)
else:
    render_dashboard(df)
