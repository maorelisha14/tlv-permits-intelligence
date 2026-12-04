"""Shared Streamlit renderer for the LRT (active / future) + Metro proximity panel. Used by app.py and market_app.py.

Distances are stored raw (metres) in Supabase; this module applies the display rule: > 5,000 m -> "לא רלוונטי (מעל 5 ק״מ)".
"""
from __future__ import annotations

import html
import math

import streamlit as st

MAX_RELEVANT_M = 5000
MSG_FAR = "לא רלוונטי (מעל 5 ק״מ)"
MSG_OUTSIDE = "נתוני רק״ל ומטרו אינם רלוונטיים לאזור זה"
MSG_NO_LOCATION = "אין מיקום מדויק לנכס — לא ניתן לחשב קרבה לתחבורה עתירת נוסעים"
WALK_M_PER_MIN = 80

TRANSIT_COLUMNS = {
    "geo_lat": None, "geo_lon": None,
    "active_lrt_distance_m": None, "active_lrt_station": None, "active_lrt_line": None, "active_lrt_proximity_tier": None,
    "future_lrt_distance_m": None, "future_lrt_station": None, "future_lrt_line": None, "future_lrt_proximity_tier": None,
    "metro_station": None, "metro_line": None, "metro_status": None, "metro_distance_m": None, "metro_proximity_tier": None,
}

_TIER_STYLE = {            # (background, text) - AA contrast on the light cards
    "עד 300 מ'": ("#D1FAE5", "#065F46"),
    "300-600 מ'": ("#CCFBF1", "#0F766E"),
    "600-1000 מ'": ("#FEF3C7", "#92400E"),
    "מעל 1,000 מ'": ("#E2E8F0", "#334155"),
}
_LINE_ACCENT = {"הקו האדום": "#DC2626", "הקו הירוק": "#16A34A", "הקו הסגול": "#7C3AED"}
_METRO_ACCENT = "#2563EB"


def _clean(v):
    if v is None:
        return None
    try:
        if isinstance(v, float) and math.isnan(v):
            return None
    except TypeError:
        pass
    s = str(v).strip()
    return None if s in ("", "None", "nan", "NaN", "<NA>") else v


def _dist(v):
    v = _clean(v)
    try:
        return None if v is None else int(round(float(v)))
    except (TypeError, ValueError):
        return None


def _tier_of(d: int) -> str:
    return "עד 300 מ'" if d <= 300 else "300-600 מ'" if d <= 600 else "600-1000 מ'" if d <= 1000 else "מעל 1,000 מ'"


def _card(title: str, accent: str, *, station=None, line=None, status=None, dist=None, tier=None, empty=None) -> str:
    e = html.escape
    head = (f'<div style="color:#64748B;font-size:0.84rem;font-weight:600">{e(title)}</div>')
    body = ""
    if empty is not None:
        body = f'<div style="color:#64748B;font-size:0.95rem;margin-top:14px;line-height:1.5">{e(empty)}</div>'
    elif dist is not None and dist > MAX_RELEVANT_M:
        body = (f'<div style="color:#64748B;font-size:1.05rem;font-weight:700;margin-top:14px">{e(MSG_FAR)}</div>')
    else:
        pills = ""
        if line:
            pills += (f'<span style="display:inline-block;border-radius:999px;padding:2px 10px;font-size:0.76rem;font-weight:700;'
                      f'background:{accent}1A;color:{accent};border:1px solid {accent}55;margin-inline-end:6px">{e(str(line))}</span>')
        if status:
            pills += (f'<span style="display:inline-block;border-radius:999px;padding:2px 10px;font-size:0.76rem;font-weight:700;'
                      f'background:#FEF3C7;color:#92400E;border:1px solid #FCD34D">{e(str(status))}</span>')
        bg, fg = _TIER_STYLE.get(tier or _tier_of(dist), _TIER_STYLE["מעל 1,000 מ'"])
        walk = max(1, math.ceil(dist / WALK_M_PER_MIN))
        body = (f'<div style="color:#0F172A;font-size:1.25rem;font-weight:800;margin-top:6px;line-height:1.3">{e(str(station))}</div>'
                f'<div style="margin-top:6px">{pills}</div>'
                f'<div style="color:{accent};font-size:1.9rem;font-weight:800;line-height:1.2;margin-top:10px;white-space:nowrap">{dist:,} מ\'</div>'
                f'<div style="margin-top:6px"><span style="display:inline-block;border-radius:999px;padding:2px 10px;font-size:0.76rem;'
                f'font-weight:700;background:{bg};color:{fg}">🚶 {e(tier or _tier_of(dist))}</span>'
                f'<span style="color:#64748B;font-size:0.78rem;margin-inline-start:8px">≈ {walk} דק׳ הליכה</span></div>')
    return (f'<div style="background:#FFFFFF;border:1px solid #E2E8F0;border-top:5px solid {accent};border-radius:14px;'
            f'padding:14px 16px;direction:rtl;text-align:right;min-height:190px">{head}{body}</div>')


def render_transit_panel(row, *, in_scope: bool = True) -> None:
    """row: dict / pandas Series with the LRT + Metro columns. in_scope=False -> region not covered (outside Gush Dan)."""
    g = row.get
    if not in_scope:
        st.info(MSG_OUTSIDE)
        return
    a_d, f_d, m_d = _dist(g("active_lrt_distance_m")), _dist(g("future_lrt_distance_m")), _dist(g("metro_distance_m"))
    if a_d is None and m_d is None:
        st.info(MSG_NO_LOCATION)
        return
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(_card('🚆 רק״ל · תחנה פעילה קרובה', _LINE_ACCENT["הקו האדום"], station=_clean(g("active_lrt_station")),
                          line=_clean(g("active_lrt_line")), dist=a_d, tier=_clean(g("active_lrt_proximity_tier"))) if a_d is not None
                    else _card('🚆 רק״ל · תחנה פעילה קרובה', _LINE_ACCENT["הקו האדום"], empty="אין נתון"), unsafe_allow_html=True)
    with c2:
        fl = _clean(g("future_lrt_line"))
        st.markdown(_card('🚧 רק״ל · תחנה עתידית קרובה (בהקמה)', _LINE_ACCENT.get(fl, "#16A34A"), station=_clean(g("future_lrt_station")),
                          line=fl, dist=f_d, tier=_clean(g("future_lrt_proximity_tier"))) if f_d is not None
                    else _card('🚧 רק״ל · תחנה עתידית קרובה (בהקמה)', "#16A34A", empty="אין תחנה עתידית קרובה יותר מהתחנה הפעילה"),
                    unsafe_allow_html=True)
    with c3:
        st.markdown(_card('🚇 מטרו · תחנה קרובה', _METRO_ACCENT, station=_clean(g("metro_station")), line=_clean(g("metro_line")),
                          status=_clean(g("metro_status")), dist=m_d, tier=_clean(g("metro_proximity_tier"))) if m_d is not None
                    else _card('🚇 מטרו · תחנה קרובה', _METRO_ACCENT, empty="אין נתון"), unsafe_allow_html=True)
    st.markdown(
        '<div style="color:#64748B;font-size:0.8rem;direction:rtl;text-align:right;margin-top:8px">'
        "מרחק בקו אווירי מנקודת הנכס · מרחקים מעל 5 ק״מ מוצגים כ״לא רלוונטי״ · תחנות מטרו כולן בתכנון (טרם הופעלו) · "
        "מקורות: משרד התחבורה / נת״ע (data.gov.il) ועיריית תל אביב-יפו</div>",
        unsafe_allow_html=True)
