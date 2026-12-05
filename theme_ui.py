"""Light / Dark switcher shared by market_app.py and app.py.

Usage (after the app's own BASE_CSS has been injected, so these rules win the cascade):
    st.markdown(theme_css(accent="#0D9488", light_hover="#CCFBF1"), unsafe_allow_html=True)
    ...
    render_theme_toggle(st.sidebar)      # first thing in the sidebar

Light mode keeps each app's palette and only forces light surfaces + dark text on native widgets (so a browser / Streamlit
dark preference can never turn single inputs black).  Dark mode is one uniform palette: dark slate surfaces, white text.
st.dataframe / st.data_editor are canvas-drawn (they only follow the Streamlit theme, not CSS), so in dark mode they get a CSS
invert filter instead.
"""
import streamlit as st

LIGHT = "☀️ בהיר"
DARK = "🌙 כהה"
THEME_KEY = "opt_theme"


def current_theme() -> str:
    return DARK if st.session_state.get(THEME_KEY) == DARK else LIGHT


def render_theme_toggle(container) -> str:
    """Radio at the top of the sidebar; defaults to light. Returns the active mode."""
    container.radio("ערכת נושא", [LIGHT, DARK], horizontal=True, key=THEME_KEY, label_visibility="collapsed")
    return current_theme()


_LIGHT = """
:root, .stApp { color-scheme: light; }
.stApp [data-testid="stTextInputRootElement"], .stApp [data-testid="stTextAreaRootElement"], .stApp [data-testid="stMultiSelect"] [role="group"] { background-color: #F1F5F9 !important; }
.stApp [data-testid="stSelectbox"] [role="group"], .stApp [data-testid="stNumberInput"] [role="group"], .stApp [data-testid="stDateInput"] [role="group"] { background-color: #FFFFFF !important; }
.stApp div[data-baseweb="input"], .stApp div[data-baseweb="base-input"], .stApp div[data-baseweb="textarea"],
.stApp div[data-baseweb="select"] > div, .stApp div[data-baseweb="datepicker"] { background-color: #FFFFFF !important; border-color: #CBD5E1 !important; }
.stApp input, .stApp textarea, .stApp div[data-testid="stTextInput"] input, .stApp div[data-testid="stNumberInput"] input {
  color: #0F172A !important; -webkit-text-fill-color: #0F172A !important; caret-color: #0F172A !important; background-color: transparent !important; }
.stApp div[data-testid="stSelectbox"] *, .stApp div[data-testid="stMultiSelect"] *, .stApp div[data-baseweb="select"] *,
.stApp div[data-baseweb="input"] * { color: #0F172A !important; -webkit-text-fill-color: #0F172A !important; }
.stApp div[data-testid="stMultiSelect"] span[data-baseweb="tag"], .stApp div[data-testid="stMultiSelect"] span[data-baseweb="tag"] * { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
.stApp input::placeholder, .stApp textarea::placeholder { color: #64748B !important; -webkit-text-fill-color: #64748B !important; opacity: 1 !important; }
.stApp div[data-baseweb="select"] svg { fill: #475569 !important; }
body div[data-baseweb="popover"], body div[data-baseweb="popover"] > div, body div[data-baseweb="popover"] ul, body div[data-baseweb="popover"] [role="listbox"],
body [role="listbox"], body div[data-testid="stSelectboxVirtualDropdown"], body [data-baseweb="menu"] { background-color: #FFFFFF !important; }
body div[data-baseweb="popover"] *, body [role="listbox"] *, body [role="option"] *, body div[data-testid="stSelectboxVirtualDropdown"] * {
  color: #0F172A !important; -webkit-text-fill-color: #0F172A !important; }
body [role="option"]:hover, body [role="option"][aria-selected="true"], body [role="option"][data-focused="true"],
body div[data-baseweb="popover"] li:hover, body div[data-baseweb="popover"] li[aria-selected="true"] { background-color: __HOVER__ !important; }
.stApp [data-testid="stExpander"], .stApp [data-testid="stExpander"] details, .stApp [data-testid="stExpander"] summary {
  background-color: #F8FAFC !important; border-color: #E2E8F0 !important; }
.stApp [data-testid="stExpander"] summary, .stApp [data-testid="stExpander"] summary * { color: #0F172A !important; -webkit-text-fill-color: #0F172A !important; }
.stApp [data-testid="stDataFrame"], .stApp [data-testid="stDataFrameResizable"] { color-scheme: light; filter: none; }
"""

_DARK = """
:root { --navy: #FFFFFF; --slate: #E2E8F0; --slate-soft: #F8FAFC; --card: #1E293B; --canvas: #0F172A; --border: #334155; --mint: #1E293B; --indigo-soft: #1E293B; }
:root, .stApp { color-scheme: dark; }
html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stBottom"] { background-color: #0F172A !important; color: #FFFFFF !important; color-scheme: dark; }
header[data-testid="stHeader"] { background: transparent !important; }
.stApp [data-testid="stSidebar"], .stApp [data-testid="stSidebarContent"] { background: #111827 !important; border-color: #334155 !important; }

/* typography: strictly white on dark surfaces */
.stApp :where(h1, h2, h3, h4, h5, h6, p, span, label, li, small, div[data-testid="stMarkdownContainer"]) { color: #FFFFFF !important; }
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] * { color: #F8FAFC !important; }
.stApp [data-testid="stWidgetLabel"], .stApp [data-testid="stWidgetLabel"] *, .stApp [data-testid="stRadio"] label *, .stApp [data-testid="stCheckbox"] label *,
.stApp [data-testid="stToggle"] label * { color: #FFFFFF !important; }
.stApp [data-testid="stMetricValue"], .stApp [data-testid="stMetricValue"] *, .stApp [data-testid="stMetricLabel"], .stApp [data-testid="stMetricLabel"] *,
.stApp [data-testid="stMetricDelta"], .stApp [data-testid="stMetricDelta"] * { color: #FFFFFF !important; }
.stApp [data-testid="stSidebarCollapsedControl"] *, .stApp [data-testid="stExpandSidebarButton"] *, .stApp [data-testid="stSidebarCollapseButton"] * { color: #FFFFFF !important; }
.stApp [data-testid="stMarkdownContainer"] a, .stApp [data-testid="stMarkdownContainer"] a * { color: #FFFFFF !important; text-decoration: underline; }
.stApp .sb-section, .stApp .card-title, .stApp .panel-head .ph-title, .stApp .pcard .p-name, .stApp .pcard .p-units, .stApp .pcard .p-price,
.stApp .pcard .p-price.none, .stApp .pcard .p-dev, .stApp .kv-row .v, .stApp .detail-box .d-value, .stApp .kpi-card .kpi-value { color: #FFFFFF !important; }
.stApp .kpi-card .kpi-title, .stApp .kpi-card .kpi-sub, .stApp .card-sub, .stApp .table-caption, .stApp .pcard .p-loc, .stApp .kv-row .k,
.stApp .panel-head .ph-sub, .stApp .detail-box .d-label { color: #F8FAFC !important; }
.stApp .hero .hero-sub, .stApp .hero .chip, .stApp .sb-hero .sb-hero-sub { color: #FFFFFF !important; }

/* surfaces */
.stApp .kpi-card, .stApp .pcard, .stApp .panel-head, .stApp .detail-box, .stApp [data-testid="stVerticalBlockBorderWrapper"] {
  background: #1E293B !important; border-color: #334155 !important; box-shadow: 0 1px 2px rgba(0,0,0,.4), 0 8px 20px rgba(0,0,0,.25); }
.stApp .kpi-card { border-top-color: var(--accent, #0D9488) !important; }
.stApp .pcard { border-top-color: #0D9488 !important; }
.stApp .pcard.is-target { background: #1E293B !important; border-top-color: #059669 !important; }
.stApp .sb-divider { background: #334155 !important; }
.stApp .kv-row { border-bottom-color: #334155 !important; }

/* badges / chips / link buttons: dark tinted pills, white text */
.stApp .badge.ok { background: #065F46 !important; border-color: #10B981 !important; color: #FFFFFF !important; }
.stApp .badge.warn { background: #92400E !important; border-color: #F59E0B !important; color: #FFFFFF !important; }
.stApp .badge.grey { background: #334155 !important; border-color: #475569 !important; color: #FFFFFF !important; }
.stApp .badge.merged, .stApp .chip-tag { background: #0F766E !important; border-color: #14B8A6 !important; color: #FFFFFF !important; }
.stApp a.src-link, .stApp a.src-link:visited, .stApp a.act-btn.tel, .stApp a.act-btn.tel:visited, .stApp a.act-btn.mail, .stApp a.act-btn.mail:visited,
.stApp span.act-btn.off { background: #1E293B !important; color: #FFFFFF !important; }
.stApp a.src-link:hover, .stApp a.act-btn.tel:hover, .stApp a.act-btn.mail:hover { background: #334155 !important; color: #FFFFFF !important; }
.stApp a.mail-addr, .stApp a.mail-addr:visited { color: #FFFFFF !important; }

/* inline-styled HTML (transit cards etc.): override the hard-coded light colours.  Streamlit's sanitizer rewrites inline hex into
   rgb(...) (e.g. "background: rgb(255, 255, 255)"), so both spellings are matched. */
.stApp [style*="background:#FFFFFF"], .stApp [style*="background: #FFFFFF"], .stApp [style*="background:#F1F5F9"], .stApp [style*="background:#F8FAFC"],
.stApp [style*="background: rgb(255, 255, 255)"], .stApp [style*="background: rgb(241, 245, 249)"], .stApp [style*="background: rgb(248, 250, 252)"] { background: #1E293B !important; }
.stApp [style*="border: 1px solid rgb(226, 232, 240)"], .stApp [style*="border:1px solid #E2E8F0"] { border-left-color: #334155 !important; border-right-color: #334155 !important; border-bottom-color: #334155 !important; }
.stApp [style*="color:#0F172A"], .stApp [style*="color:#64748B"], .stApp [style*="color:#334155"], .stApp [style*="color:#94A3B8"], .stApp [style*="color:#475569"],
.stApp [style*="color: rgb(15, 23, 42)"], .stApp [style*="color: rgb(100, 116, 139)"], .stApp [style*="color: rgb(51, 65, 85)"], .stApp [style*="color: rgb(148, 163, 184)"],
.stApp [style*="color: rgb(71, 85, 105)"], .stApp [style*="font-size: 1.9rem"], .stApp [style*="font-size:1.9rem"] { color: #FFFFFF !important; }

.stApp [style*="background: rgba("][style*="border-radius: 999px"] { color: #FFFFFF !important; }
/* transit pills (transit_ui.py): every pastel pill becomes a deep surface + white text. Classes first, rgb()/hex inline matches as a fallback. */
.stApp .tp.tp-t1, .stApp [style*="background: rgb(209, 250, 229)"], .stApp [style*="background:#D1FAE5"] { background: #064E3B !important; border: 1px solid #10B981 !important; color: #FFFFFF !important; }
.stApp .tp.tp-t2, .stApp [style*="background: rgb(204, 251, 241)"], .stApp [style*="background:#CCFBF1"] { background: #134E4A !important; border: 1px solid #14B8A6 !important; color: #FFFFFF !important; }
.stApp .tp.tp-t3, .stApp .tp.tp-status, .stApp [style*="background: rgb(254, 243, 199)"], .stApp [style*="background:#FEF3C7"] { background: #78350F !important; border: 1px solid #D97706 !important; color: #FFFFFF !important; }
.stApp .tp.tp-t4, .stApp [style*="background: rgb(226, 232, 240)"], .stApp [style*="background:#E2E8F0"] { background: #334155 !important; border: 1px solid #475569 !important; color: #FFFFFF !important; }
.stApp .tp.tp-red { background: #7F1D1D !important; border: 1px solid #DC2626 !important; color: #FFFFFF !important; }
.stApp .tp.tp-green { background: #14532D !important; border: 1px solid #16A34A !important; color: #FFFFFF !important; }
.stApp .tp.tp-purple { background: #4C1D95 !important; border: 1px solid #7C3AED !important; color: #FFFFFF !important; }
.stApp .tp.tp-blue { background: #1E3A8A !important; border: 1px solid #2563EB !important; color: #FFFFFF !important; }

/* tabs */
.stApp .stTabs [role="tablist"] { background: #1E293B !important; border: 1px solid #334155 !important; }
.stApp .stTabs [role="tab"], .stApp .stTabs [role="tab"] *, .stApp .stTabs [role="tab"]:hover, .stApp .stTabs [role="tab"]:hover * { color: #FFFFFF !important; }
.stApp .stTabs [role="tab"]:hover { background: #334155 !important; }
.stApp .stTabs [role="tab"][aria-selected="true"] { background: __ACCENT__ !important; }

/* inputs, selects, multiselects */
.stApp [data-testid="stTextInputRootElement"], .stApp [data-testid="stTextAreaRootElement"], .stApp [data-testid="stNumberInput"] [role="group"], .stApp [data-testid="stSelectbox"] [role="group"], .stApp [data-testid="stMultiSelect"] [role="group"], .stApp [data-testid="stDateInput"] [role="group"] { background-color: #1E293B !important; border-color: #334155 !important; }
.stApp div[data-baseweb="input"], .stApp div[data-baseweb="base-input"], .stApp div[data-baseweb="textarea"],
.stApp div[data-baseweb="select"] > div, .stApp div[data-baseweb="datepicker"], .stApp [data-testid="stNumberInput"] > div { background-color: #1E293B !important; border-color: #334155 !important; }
.stApp input, .stApp textarea, .stApp div[data-testid="stTextInput"] input, .stApp div[data-testid="stNumberInput"] input {
  color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; caret-color: #FFFFFF !important; background-color: transparent !important; }
.stApp div[data-testid="stSelectbox"] *, .stApp div[data-testid="stMultiSelect"] *, .stApp div[data-baseweb="select"] *, .stApp div[data-baseweb="input"] * {
  color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
.stApp span[data-baseweb="tag"] { background-color: #0D9488 !important; }
.stApp input::placeholder, .stApp textarea::placeholder, .stApp div[data-baseweb="select"] ::placeholder { color: #E2E8F0 !important; -webkit-text-fill-color: #E2E8F0 !important; opacity: 1 !important; }
.stApp div[data-baseweb="select"] svg, .stApp [data-testid="stExpander"] summary svg, .stApp [data-testid="stSelectbox"] svg { fill: #FFFFFF !important; color: #FFFFFF !important; }

/* dropdown menus / popovers / calendar (rendered in portals) */
body div[data-baseweb="popover"], body div[data-baseweb="popover"] > div, body div[data-baseweb="popover"] ul, body div[data-baseweb="popover"] [role="listbox"],
body [role="listbox"], body div[data-testid="stSelectboxVirtualDropdown"], body [data-baseweb="menu"], body div[data-baseweb="calendar"],
body div[data-baseweb="datepicker"] { background-color: #1E293B !important; border-color: #334155 !important; }
body div[data-baseweb="popover"] *, body [role="listbox"] *, body [role="option"] *, body div[data-testid="stSelectboxVirtualDropdown"] *, body div[data-baseweb="calendar"] * {
  color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
body [role="option"]:hover, body [role="option"][aria-selected="true"], body [role="option"][data-focused="true"],
body div[data-baseweb="popover"] li:hover, body div[data-baseweb="popover"] li[aria-selected="true"] { background-color: #334155 !important; }
body div[data-baseweb="calendar"] [aria-selected="true"] { background-color: __ACCENT__ !important; }
body [data-testid="stTooltipContent"], body [data-testid="stTooltipContent"] * { background-color: #334155 !important; color: #FFFFFF !important; }

/* expanders */
.stApp [data-testid="stExpander"], .stApp [data-testid="stExpander"] details, .stApp [data-testid="stExpander"] summary { background-color: #1E293B !important; border-color: #334155 !important; }
.stApp [data-testid="stExpander"] summary, .stApp [data-testid="stExpander"] summary *, .stApp [data-testid="stExpander"] details * { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }

/* buttons */
.stApp button[kind="secondary"], .stApp [data-testid="stBaseButton-secondary"], .stApp [data-testid="stDownloadButton"] button { background: #1E293B !important; border-color: __ACCENT__ !important; }
.stApp button[kind="secondary"] *, .stApp [data-testid="stBaseButton-secondary"] *, .stApp [data-testid="stDownloadButton"] button * { color: #FFFFFF !important; }
.stApp button[kind="secondary"]:hover, .stApp [data-testid="stBaseButton-secondary"]:hover, .stApp [data-testid="stDownloadButton"] button:hover { background: __ACCENT__ !important; }
.stApp button[kind="primary"] *, .stApp [data-testid="stBaseButton-primary"] * { color: #FFFFFF !important; }

/* alerts, slider, radio / checkbox */
.stApp [data-testid="stAlert"], .stApp [data-testid="stAlert"] > div, .stApp [data-testid="stAlertContainer"] { background-color: #1E293B !important; border: 1px solid #334155; }
.stApp [data-testid="stAlert"] *, .stApp [data-testid="stAlertContainer"] * { color: #FFFFFF !important; }
.stApp [data-testid="stSlider"] [data-testid="stTickBarMin"], .stApp [data-testid="stSlider"] [data-testid="stTickBarMax"],
.stApp [data-testid="stSlider"] [data-testid="stSliderThumbValue"] { color: #FFFFFF !important; }

/* tables (canvas-drawn): invert + keep hues, contrast tuned to land on dark charcoal / near-white text */
.stApp [data-testid="stDataFrame"] { filter: invert(1) hue-rotate(180deg) contrast(0.9); border-color: #334155 !important; }

/* plotly charts: transparent background -> labels must turn white */
.stApp .js-plotly-plot text, .stApp .js-plotly-plot .legendtext, .stApp .js-plotly-plot .xtick text, .stApp .js-plotly-plot .ytick text { fill: #FFFFFF !important; }
.stApp .js-plotly-plot .gridlayer path, .stApp .js-plotly-plot .zerolinelayer path { stroke: #334155 !important; }
"""


def theme_css(accent: str = "#0D9488", light_hover: str = "#CCFBF1") -> str:
    """<style> block for the active mode. Inject AFTER the app's own CSS."""
    css = _DARK.replace("__ACCENT__", accent) if current_theme() == DARK else _LIGHT.replace("__HOVER__", light_hover)
    return "<style>" + css + "</style>"
