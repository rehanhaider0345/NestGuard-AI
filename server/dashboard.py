"""NestGuard AI parent dashboard. Run with: streamlit run dashboard.py"""
from __future__ import annotations

import base64
import hmac
import html
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from nestguard.config import load_config
from nestguard.db import Database

cfg = load_config()
ASSETS = Path(__file__).resolve().parent / "assets"
LOGO_URI = "data:image/png;base64," + base64.b64encode((ASSETS / "logo-mark.png").read_bytes()).decode()
LOGO_FULL_URI = "data:image/png;base64," + base64.b64encode((ASSETS / "logo-full.png").read_bytes()).decode()

st.set_page_config(page_title="NestGuard AI · Parent Dashboard", page_icon=str(ASSETS / "favicon.png"), layout="wide")

# ---------------------------------------------------------------- theme ---
INK, BLUE, RED, AMBER, GREEN, VIOLET, MUTED = "#0b1b3f", "#2f5bea", "#ef4444", "#f59e0b", "#10b981", "#8b5cf6", "#7a869f"
GOLD = "#f2a63b"  # logo amber, used only for the "AI" wordmark
CATEGORY_COLORS = {
    "gambling": "#f59e0b", "adult": "#ec4899", "violence": "#ef4444", "weapons": "#475569",
    "drugs": "#8b5cf6", "scam": "#14b8a6", "hate": "#f43f5e", "self-harm": "#f97316",
    "other": "#94a3b8", "none": "#cbd5e1",
}
ICON_PATHS = {
    "search": '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    "ban": '<circle cx="12" cy="12" r="9"/><path d="m5.7 5.7 12.6 12.6"/>',
    "alert": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
    "gambling": '<rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="8.5" cy="8.5" r="1.2"/><circle cx="15.5" cy="15.5" r="1.2"/><circle cx="12" cy="12" r="1.2"/>',
    "adult": '<path d="M3 3l18 18"/><path d="M10.6 5.1A10 10 0 0 1 12 5c6 0 10 7 10 7a17 17 0 0 1-3.2 3.9M6.6 6.6C3.9 8.4 2 12 2 12s4 7 10 7a9.7 9.7 0 0 0 5.4-1.6"/>',
    "violence": '<path d="M13 2 3 14h9l-1 8 10-12h-9l1-8z"/>',
    "weapons": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/><path d="M22 12h-4M6 12H2M12 6V2M12 22v-4"/>',
    "drugs": '<path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z"/><path d="m8.5 8.5 7 7"/>',
    "scam": '<path d="M4 4h16v12H5.2L4 17.2V4z"/><path d="M12 7v4M12 13.5h.01"/>',
    "hate": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="m14.5 7.5-5 5M9.5 7.5l5 5"/>',
    "self-harm": '<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7Z"/>',
    "other": '<circle cx="12" cy="12" r="9"/><path d="M12 8v4M12 16h.01"/>',
}


def svg_icon(name: str, color: str = "currentColor", size: int = 16) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
            f'stroke-linecap="round" stroke-linejoin="round">{ICON_PATHS.get(name, ICON_PATHS["other"])}</svg>')

CSS = """
<style>
:root { --ink:#0b1b3f; --ink2:#334366; --muted:#7a869f; --blue:#2f5bea; --amber:#f2a63b; --card:rgba(255,255,255,.86); --border:#e5e9f2;
  --shadow: 0 1px 2px rgba(16,24,40,.04), 0 10px 30px -14px rgba(16,24,40,.18); --ease: cubic-bezier(.22,1,.36,1); }
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"], .stMarkdown, button, input, textarea {
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Segoe UI", Roboto, sans-serif !important; -webkit-font-smoothing: antialiased; }
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(800px 420px at 0% -10%, rgba(199,213,255,.75), transparent 60%),
    radial-gradient(700px 420px at 100% -5%, rgba(255,226,184,.6), transparent 60%),
    radial-gradient(700px 500px at 60% 110%, rgba(220,211,255,.45), transparent 60%),
    #f4f6fb;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display: none !important; }
.block-container { padding-top: 1.6rem; max-width: 1400px; }
[data-testid="stSidebar"] { background: rgba(255,255,255,.75); backdrop-filter: blur(16px); border-right: 1px solid var(--border); }

@keyframes rise { from { opacity:0; transform: translateY(14px); } }
@keyframes float { 50% { transform: translateY(-5px); } }
@keyframes ping { to { transform: scale(2.6); opacity: 0; } }
@keyframes grow { from { width: 0; } }
@keyframes sheen { 60%, 100% { transform: translateX(120%); } }
@keyframes gradient { to { background-position: 200% center; } }

/* Hero */
.ng-hero { display:flex; align-items:center; gap:22px; padding: 22px 28px; border-radius: 26px; margin-bottom: 18px; position: relative; overflow: hidden;
  background: var(--card); border: 1px solid rgba(255,255,255,.9); box-shadow: var(--shadow); backdrop-filter: blur(16px);
  animation: rise .6s var(--ease) both; }
.ng-hero::before { content:""; position:absolute; inset:0; background: linear-gradient(110deg, rgba(47,91,234,.07), transparent 40%, rgba(242,166,59,.08)); pointer-events:none; }
.ng-hero::after { content:""; position:absolute; left:0; right:0; top:0; height:3px; background: linear-gradient(90deg, #0b1b3f, #2f5bea, #8aa4ff, #f2a63b, #2f5bea);
  background-size: 200% auto; animation: gradient 6s linear infinite; }
.ng-logo { width:88px; height:88px; flex:none; border-radius: 24px; background:#fff; display:grid; place-items:center; box-shadow: var(--shadow); }
.ng-logo img { width:76px; height:76px; animation: float 5s ease-in-out infinite; }
.ng-title { margin:0; font-size: 2.15rem; font-weight: 800; letter-spacing: -.035em; color: var(--ink); line-height: 1.1; }
.ng-title .ai { color: var(--amber); }
.ng-sub { margin: 4px 0 0; color: var(--muted); font-size: .98rem; }
.ng-live { margin-left: auto; display:flex; align-items:center; gap:8px; padding: 8px 14px; border-radius: 999px; z-index: 1;
  background: #ecfdf5; border: 1px solid #a7f3d0; color: #047857; font-weight: 700; font-size: .82rem; white-space: nowrap; }
.ng-dot { width:8px; height:8px; border-radius:50%; background:#10b981; position: relative; }
.ng-dot::after { content:""; position:absolute; inset:0; border-radius:50%; background:inherit; animation: ping 1.8s ease-out infinite; }

/* KPI cards */
.ng-kpis { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap: 14px; margin-bottom: 14px; }
.ng-kpi { padding: 16px 18px; border-radius: 20px; background: var(--card); border: 1px solid rgba(255,255,255,.9); box-shadow: var(--shadow);
  position: relative; overflow: hidden; transition: transform .25s var(--ease), box-shadow .25s; animation: rise .6s var(--ease) both; }
.ng-kpi:hover { transform: translateY(-3px); box-shadow: 0 18px 36px -18px rgba(47,91,234,.45); }
.ng-kpi .ic { width: 34px; height: 34px; border-radius: 11px; display:grid; place-items:center; color: var(--accent);
  background: color-mix(in srgb, var(--accent) 12%, white); }
.ng-kpi .lbl { color: var(--muted); font-size: .78rem; font-weight: 650; margin-top: 10px; }
.ng-kpi .val { font-size: 2rem; font-weight: 800; letter-spacing: -.035em; color: var(--ink); line-height: 1.1; }
.ng-kpi .delta { font-size: .76rem; font-weight: 650; margin-top: 2px; }
.ng-kpi .up { color: #dc2626; } .ng-kpi .down { color: #059669; } .ng-kpi .flat { color: var(--muted); }
.ng-kpi svg.spark { position:absolute; right: 16px; top: 18px; width: 84px; height: 30px; }

/* Section headers & chart cards */
.ng-h { display:flex; align-items:center; gap:10px; margin: 8px 0 4px; color: var(--ink); font-size: 1.05rem; font-weight: 750; letter-spacing: -.015em; }
.ng-h small { color: var(--muted); font-weight: 500; font-size: .82rem; }
[data-testid="stPlotlyChart"] { background: var(--card); border: 1px solid rgba(255,255,255,.9); box-shadow: var(--shadow); border-radius: 20px;
  padding: 8px 8px 0; animation: rise .7s var(--ease) both; }

/* Activity feed */
.ng-feed { display:flex; flex-direction:column; gap:10px; }
.ng-item { display:flex; gap:14px; align-items:flex-start; padding: 12px 14px; border-radius: 16px; background: var(--card);
  border: 1px solid rgba(255,255,255,.9); box-shadow: var(--shadow); animation: rise .5s var(--ease) both; transition: transform .2s var(--ease), box-shadow .2s; }
.ng-item:hover { transform: translateX(4px); box-shadow: 0 14px 30px -16px rgba(47,91,234,.4); }
.ng-ic { width:40px; height:40px; flex:none; border-radius: 12px; display:grid; place-items:center; }
.ng-item .top { display:flex; gap:8px; align-items:center; flex-wrap: wrap; }
.ng-item .dom { color: var(--ink); font-weight: 700; }
.ng-chip { padding: 2px 9px; border-radius: 999px; font-size: .68rem; font-weight: 800; text-transform: uppercase; letter-spacing: .06em; }
.ng-chip.block { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
.ng-chip.warn { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
.ng-item .why { color: var(--ink2); font-size: .88rem; margin-top: 2px; }
.ng-item .when { margin-left: auto; color: var(--muted); font-size: .78rem; white-space: nowrap; }

/* Category bars */
.ng-bars { display:flex; flex-direction:column; gap: 13px; padding: 18px 20px; border-radius: 20px; background: var(--card);
  border: 1px solid rgba(255,255,255,.9); box-shadow: var(--shadow); }
.ng-bar .row { display:flex; justify-content: space-between; align-items:center; font-size: .9rem; color: var(--ink2); margin-bottom: 6px; }
.ng-bar .row span { display:flex; align-items:center; gap:8px; font-weight: 600; }
.ng-bar .track { height: 8px; border-radius: 999px; background: #edf0f6; overflow: hidden; }
.ng-bar .fill { height: 100%; border-radius: 999px; animation: grow 1.1s var(--ease) both; }

/* Login */
.ng-login { max-width: 440px; margin: 7vh auto 10px; text-align:center; animation: rise .7s var(--ease) both; }
.ng-login img { width: 300px; max-width: 80%; animation: float 5s ease-in-out infinite; filter: drop-shadow(0 18px 30px rgba(11,27,63,.18)); }
.ng-login p { color: var(--muted); margin: 14px 0 0; }
[data-testid="stForm"] { background: var(--card); border: 1px solid rgba(255,255,255,.9); border-radius: 22px; padding: 22px; box-shadow: var(--shadow); }

/* Widgets */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  position: relative; overflow: hidden; border-radius: 12px; font-weight: 700; border: 0; color: #fff !important;
  background: linear-gradient(135deg, #0b1b3f, #2f5bea); box-shadow: 0 12px 24px -12px rgba(47,91,234,.8); transition: transform .15s, box-shadow .25s; }
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover {
  transform: translateY(-1px); box-shadow: 0 16px 30px -12px rgba(47,91,234,.9); }
.stButton > button::after, [data-testid="stFormSubmitButton"] > button::after { content:""; position:absolute; inset:0; transform: translateX(-120%);
  background: linear-gradient(100deg, transparent 30%, rgba(255,255,255,.3), transparent 70%); animation: sheen 3.2s ease-in-out infinite; }
[data-testid="stButtonGroup"] button { border-radius: 12px !important; font-weight: 650; }
.st-key-ng_del_sel button, .st-key-ng_del_all button, .st-key-ng_confirm_del button {
  background: linear-gradient(135deg, #b91c1c, #ef4444) !important; box-shadow: 0 12px 24px -12px rgba(239,68,68,.8) !important; }
.st-key-ng_del_sel button:disabled { background: #e5e9f2 !important; color: #9aa4b8 !important; box-shadow: none !important; }
.st-key-ng_cancel button { background: #fff !important; color: #0b1b3f !important; border: 1px solid #e5e9f2 !important; box-shadow: none !important; }
.st-key-ng_cancel button::after { display: none; }
[data-testid="stDataFrame"] { border-radius: 16px; overflow: hidden; border: 1px solid var(--border); box-shadow: var(--shadow); }
.ng-side-logo { display:flex; justify-content:center; margin: -10px 0 6px; }
.ng-side-logo img { width: 180px; }
.ng-empty { text-align:center; padding: 60px 20px; border-radius: 24px; background: var(--card); border: 1px dashed #c9d4f5; color: var(--muted); }
.ng-empty img { width: 110px; animation: float 5s ease-in-out infinite; }

@media (max-width: 1100px) { .ng-kpis { grid-template-columns: repeat(2, minmax(0,1fr)); } }
@media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def esc(value: object) -> str:
    return html.escape(str(value))


# ----------------------------------------------------------------- auth ---
def require_password() -> None:
    if not cfg.dashboard_password or st.session_state.get("authed"):
        return
    st.markdown(
        f'<div class="ng-login"><img src="{LOGO_FULL_URI}" alt="NestGuard AI">'
        f"<p>Parent dashboard · sign in to continue</p></div>",
        unsafe_allow_html=True,
    )
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid, st.form("login"):
        pw = st.text_input("Parent password", type="password", placeholder="Enter password")
        if st.form_submit_button("Unlock dashboard", width="stretch"):
            if hmac.compare_digest(pw.encode(), cfg.dashboard_password.encode()):
                st.session_state["authed"] = True
                st.rerun()
            st.error("Wrong password.")
    st.stop()


# ----------------------------------------------------------------- data ---
def query(sql: str) -> pd.DataFrame:
    if not cfg.db_path.exists():
        return pd.DataFrame()
    with sqlite3.connect(f"file:{cfg.db_path}?mode=ro", uri=True) as conn:
        try:
            return pd.read_sql_query(sql, conn)
        except pd.errors.DatabaseError:
            return pd.DataFrame()


def load_events() -> pd.DataFrame:
    df = query("SELECT * FROM events ORDER BY time DESC, id DESC")
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"])
    return df


def load_checks() -> pd.DataFrame:
    df = query("SELECT day, hour, decision, n FROM check_stats")
    if not df.empty:
        df["day"] = pd.to_datetime(df["day"])
    return df


# --------------------------------------------------------------- charts ---
def style(fig: go.Figure, height: int = 330) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=12, r=12, t=16, b=12),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif", color="#334366", size=12),
        legend=dict(orientation="h", y=-0.15, x=0, bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#0b1b3f", bordercolor="#0b1b3f", font_color="#fff"),
        transition=dict(duration=600, easing="cubic-in-out"),
    )
    fig.update_xaxes(gridcolor="rgba(11,27,63,.05)", zeroline=False, showline=False)
    fig.update_yaxes(gridcolor="rgba(11,27,63,.06)", zeroline=False, showline=False, rangemode="tozero")
    return fig


def sparkline(values: list[float], color: str) -> str:
    if len(values) < 2 or max(values) == 0:
        return ""
    hi = max(values)
    pts = " ".join(f"{i * 90 / (len(values) - 1):.1f},{30 - v / hi * 26:.1f}" for i, v in enumerate(values))
    return (f'<svg class="spark" viewBox="0 0 90 32"><polyline points="{pts}" fill="none" stroke="{color}" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def kpi(label: str, value: str, icon: str, accent: str, delta: str = "", trend: str = "flat", spark: str = "", delay: float = 0) -> str:
    return (f'<div class="ng-kpi" style="--accent:{accent};animation-delay:{delay}s">'
            f'<div class="ic">{svg_icon(icon, accent, 18)}</div><div class="lbl">{esc(label)}</div><div class="val">{esc(value)}</div>'
            f'<div class="delta {trend}">{esc(delta)}</div>{spark}</div>')


def time_ago(t: pd.Timestamp) -> str:
    secs = (datetime.now() - t.to_pydatetime()).total_seconds()
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{int(secs // 60)} min ago"
    if secs < 86400:
        return f"{int(secs // 3600)} h ago"
    return t.strftime("%d %b, %H:%M")


# ------------------------------------------------------------------ app ---
require_password()

events_all = load_events()
checks_all = load_checks()

with st.sidebar:
    st.markdown(f'<div class="ng-side-logo"><img src="{LOGO_FULL_URI}" alt="NestGuard AI"></div>', unsafe_allow_html=True)
    st.caption("Filters")
    today = datetime.now().date()
    if events_all.empty:
        first = today
    else:
        first = min(events_all["time"].min().date(), today)
    preset = st.segmented_control("Period", ["Today", "7 days", "30 days", "All"], default="7 days")
    start = {"Today": today, "7 days": today - timedelta(days=6), "30 days": today - timedelta(days=29)}.get(preset or "All", first)
    cats_available = sorted(events_all["category"].unique()) if not events_all.empty else []
    cats = st.multiselect("Categories", cats_available, default=cats_available,
                          format_func=lambda c: c.title())
    decisions = st.pills("Decision", ["block", "warn"], default=["block", "warn"], selection_mode="multi")
    search = st.text_input("Search site", placeholder="e.g. casino")
    st.divider()
    if cfg.dashboard_password and st.button("Lock dashboard", width="stretch"):
        st.session_state["authed"] = False
        st.rerun()
    st.caption(f"Database: `{cfg.db_path.name}`")

st.markdown(
    f"""<div class="ng-hero">
      <div class="ng-logo"><img src="{LOGO_URI}" alt="NestGuard AI logo"></div>
      <div><h1 class="ng-title">NestGuard <span class="ai">AI</span></h1>
      <p class="ng-sub">Parent dashboard · what the AI flagged, when, and why</p></div>
      <div class="ng-live"><span class="ng-dot"></span>Live · updates every 15 s</div>
    </div>""",
    unsafe_allow_html=True,
)


@st.fragment(run_every="15s")
def live(start, cats, decisions, search) -> None:
    events = load_events()
    checks = load_checks()

    if events.empty and checks.empty:
        st.markdown(f'<div class="ng-empty"><img src="{LOGO_URI}"><h3 style="color:#0b1b3f">All quiet so far</h3>'
                    "<p>When NestGuard checks pages, activity shows up here.</p></div>", unsafe_allow_html=True)
        return

    ev = events.copy()
    if not ev.empty:
        ev = ev[(ev["time"].dt.date >= start) & ev["category"].isin(cats or ev["category"].unique())
                & ev["decision"].isin(decisions or ["block", "warn"])]
        if search:
            ev = ev[ev["domain"].str.contains(search, case=False, na=False) | ev["url"].str.contains(search, case=False, na=False)]
    ck = checks[checks["day"].dt.date >= start] if not checks.empty else checks

    # ---- KPIs ----
    today = pd.Timestamp(datetime.now().date())
    days7 = pd.date_range(today - pd.Timedelta(days=6), today, freq="D")

    def daily(df: pd.DataFrame, col: str, mask=None) -> list[float]:
        if df.empty:
            return [0] * 7
        d = df if mask is None else df[mask]
        s = (d.groupby(d[col].dt.normalize())["n"].sum() if "n" in d else d.groupby(d[col].dt.normalize()).size())
        return s.reindex(days7, fill_value=0).tolist()

    checked = int(ck["n"].sum()) if not ck.empty else 0
    safe = int(ck.loc[ck["decision"] == "safe", "n"].sum()) if not ck.empty else 0
    blocked = int((ev["decision"] == "block").sum()) if not ev.empty else 0
    warned = int((ev["decision"] == "warn").sum()) if not ev.empty else 0
    rate = f"{safe / checked * 100:.1f}%" if checked else "—"

    fl_series = daily(events, "time")
    today_flags, yday_flags = fl_series[-1], fl_series[-2]
    diff = today_flags - yday_flags
    trend = "up" if diff > 0 else "down" if diff < 0 else "flat"
    delta_txt = f"{'+' if diff > 0 else '-' if diff < 0 else '±'}{abs(diff)} vs yesterday"

    st.markdown(
        '<div class="ng-kpis">'
        + kpi("Pages checked", f"{checked:,}", "search", BLUE, "by the AI in this period", "flat",
              sparkline(daily(checks, "day"), BLUE), 0)
        + kpi("Blocked", f"{blocked:,}", "ban", RED, delta_txt, trend,
              sparkline(daily(events, "time", events["decision"] == "block") if not events.empty else [], RED), .06)
        + kpi("Warned", f"{warned:,}", "alert", AMBER, "blurred with a banner", "flat",
              sparkline(daily(events, "time", events["decision"] == "warn") if not events.empty else [], AMBER), .12)
        + kpi("Safe browsing", rate, "shield", GREEN, "of checked pages were safe", "flat", "", .18)
        + kpi("Flagged sites", f"{ev['domain'].nunique() if not ev.empty else 0:,}", "globe", VIOLET,
              "unique domains", "flat", "", .24)
        + "</div>",
        unsafe_allow_html=True,
    )

    if ev.empty:
        st.info("No flagged pages match these filters.")
        return

    view = st.segmented_control("View", ["Overview", "Patterns", "Activity log"], default="Overview",
                                key="ng_view", label_visibility="collapsed") or "Overview"

    # ---- Overview ----
    if view.endswith("Overview"):
        left, right = st.columns([1.7, 1])
        with left:
            st.markdown('<div class="ng-h">Activity over time <small>flagged pages</small></div>', unsafe_allow_html=True)
            span_days = (ev["time"].max() - ev["time"].min()).days
            freq = "h" if span_days < 2 else "D"
            tl = (ev.pivot_table(index=pd.Grouper(key="time", freq=freq), columns="decision", values="id",
                                 aggfunc="count", fill_value=0)
                  .asfreq(freq, fill_value=0).reset_index().melt(id_vars="time", var_name="decision", value_name="pages"))
            fig = px.area(tl, x="time", y="pages", color="decision", line_shape="spline",
                          color_discrete_map={"block": RED, "warn": AMBER})
            fig.update_traces(line_width=2.5, hovertemplate="%{y} pages<extra>%{fullData.name}</extra>")
            for tr in fig.data:
                tr.fillcolor = "rgba(239,68,68,.14)" if tr.name == "block" else "rgba(245,158,11,.16)"
            fig = style(fig)
            fig.update_layout(legend_title_text="", xaxis_title=None, yaxis_title=None)
            st.plotly_chart(fig, config={"displayModeBar": False})
        with right:
            st.markdown('<div class="ng-h">By category</div>', unsafe_allow_html=True)
            cat_counts = ev["category"].value_counts()
            fig = go.Figure(go.Pie(
                labels=[c.title() for c in cat_counts.index], values=cat_counts.values, hole=.68,
                marker=dict(colors=[CATEGORY_COLORS.get(c, MUTED) for c in cat_counts.index], line=dict(color="#ffffff", width=3)),
                textinfo="none", sort=False, hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
            ))
            fig.add_annotation(text=f"<b style='font-size:30px;color:#0b1b3f'>{len(ev)}</b><br><span style='color:{MUTED}'>flagged</span>",
                               showarrow=False, font=dict(size=13))
            fig = style(fig)
            fig.update_layout(legend=dict(orientation="v", x=1, y=.5))
            st.plotly_chart(fig, config={"displayModeBar": False})

        left, right = st.columns([1, 1.4])
        with left:
            st.markdown('<div class="ng-h">Category breakdown</div>', unsafe_allow_html=True)
            top = cat_counts.max()
            bars = "".join(
                f'<div class="ng-bar"><div class="row"><span>{svg_icon(c, CATEGORY_COLORS.get(c, MUTED), 15)} {esc(c.title())}</span><b>{n}</b></div>'
                f'<div class="track"><div class="fill" style="width:{n / top * 100:.0f}%;background:{CATEGORY_COLORS.get(c, MUTED)};'
                f'animation-delay:{i * .08:.2f}s"></div></div></div>'
                for i, (c, n) in enumerate(cat_counts.items())
            )
            st.markdown(f'<div class="ng-bars">{bars}</div>', unsafe_allow_html=True)
        with right:
            st.markdown('<div class="ng-h">Latest alerts</div>', unsafe_allow_html=True)
            items = []
            for i, r in enumerate(ev.head(5).itertuples()):
                color = CATEGORY_COLORS.get(r.category, MUTED)
                items.append(
                    f'<div class="ng-item" style="animation-delay:{i * .06:.2f}s">'
                    f'<div class="ng-ic" style="background:{color}1a;border:1px solid {color}40">{svg_icon(r.category, color, 18)}</div>'
                    f'<div style="flex:1;min-width:0"><div class="top"><span class="dom">{esc(r.domain)}</span>'
                    f'<span class="ng-chip {esc(r.decision)}">{esc(r.decision)}</span></div>'
                    f'<div class="why">{esc(r.reason or r.category)}</div></div>'
                    f'<div class="when">{esc(time_ago(r.time))}</div></div>'
                )
            st.markdown(f'<div class="ng-feed">{"".join(items)}</div>', unsafe_allow_html=True)

    # ---- Patterns ----
    elif view.endswith("Patterns"):
        left, right = st.columns([1.5, 1])
        with left:
            st.markdown('<div class="ng-h">When risky pages appear <small>day × hour</small></div>', unsafe_allow_html=True)
            days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            heat = (ev.assign(day=ev["time"].dt.dayofweek, hour=ev["time"].dt.hour)
                    .pivot_table(index="day", columns="hour", values="id", aggfunc="count", fill_value=0)
                    .reindex(index=range(7), columns=range(24), fill_value=0))
            fig = go.Figure(go.Heatmap(
                z=heat.values, x=[f"{h:02d}:00" for h in range(24)], y=days, xgap=3, ygap=3,
                colorscale=[[0, "#f1f4fa"], [.2, "#c7d5ff"], [.5, "#6d8bf5"], [.8, "#2f5bea"], [1, "#0b1b3f"]],
                hovertemplate="%{y} %{x}: %{z} flagged<extra></extra>", showscale=False,
            ))
            fig = style(fig, 330)
            fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
            fig.update_xaxes(gridcolor="rgba(0,0,0,0)", dtick=3)
            st.plotly_chart(fig, config={"displayModeBar": False})
        with right:
            st.markdown('<div class="ng-h">Safe browsing score</div>', unsafe_allow_html=True)
            score = safe / checked * 100 if checked else 100
            fig = go.Figure(go.Indicator(
                mode="gauge+number", value=score, number=dict(suffix="%", font=dict(size=46, color=INK), valueformat=".1f"),
                gauge=dict(
                    axis=dict(range=[0, 100], tickcolor=MUTED, tickwidth=1),
                    bar=dict(color=GREEN if score >= 90 else AMBER if score >= 75 else RED, thickness=.28),
                    bgcolor="#f1f4fa", borderwidth=0,
                    steps=[dict(range=[0, 75], color="rgba(239,68,68,.08)"), dict(range=[75, 90], color="rgba(245,158,11,.08)"),
                           dict(range=[90, 100], color="rgba(16,185,129,.08)")],
                ),
            ))
            fig = style(fig, 330)
            fig.update_layout(margin=dict(l=40, r=40, t=30, b=10))
            st.plotly_chart(fig, config={"displayModeBar": False})

        left, right = st.columns([1, 1])
        with left:
            st.markdown('<div class="ng-h">Top flagged sites</div>', unsafe_allow_html=True)
            sites = ev.groupby(["domain", "category"]).size().rename("pages").reset_index()
            order = sites.groupby("domain")["pages"].sum().nlargest(8).index
            sites = sites[sites["domain"].isin(order)]
            fig = px.bar(sites, y="domain", x="pages", color="category", orientation="h",
                         color_discrete_map=CATEGORY_COLORS, category_orders={"domain": list(order)})
            fig.update_traces(marker_line_width=0, hovertemplate="%{y}: %{x}<extra>%{fullData.name}</extra>")
            fig = style(fig, 360)
            fig.update_layout(bargap=.35, showlegend=False)
            fig.update_yaxes(title=None, gridcolor="rgba(0,0,0,0)")
            fig.update_xaxes(title=None)
            st.plotly_chart(fig, config={"displayModeBar": False})
        with right:
            st.markdown('<div class="ng-h">Drill down <small>click a ring to zoom</small></div>', unsafe_allow_html=True)
            sb = ev.assign(decision=ev["decision"].str.title())
            fig = px.sunburst(sb, path=["decision", "category", "domain"], color="category",
                              color_discrete_map={**CATEGORY_COLORS, "(?)": "#c7d5ff"})
            fig.update_traces(marker=dict(line=dict(color="#ffffff", width=2)), insidetextorientation="radial",
                              hovertemplate="%{label}: %{value}<extra></extra>")
            st.plotly_chart(style(fig, 360), config={"displayModeBar": False})

        if not ck.empty:
            st.markdown('<div class="ng-h">Checked vs flagged per day</div>', unsafe_allow_html=True)
            per_day = ck.pivot_table(index="day", columns="decision", values="n", aggfunc="sum", fill_value=0)
            fig = go.Figure()
            for name, color in [("safe", "#c7d5ff"), ("warn", AMBER), ("block", RED)]:
                if name in per_day:
                    fig.add_bar(x=per_day.index, y=per_day[name], name=name, marker_color=color, marker_line_width=0)
            fig.update_layout(barmode="stack", bargap=.3)
            st.plotly_chart(style(fig, 300), config={"displayModeBar": False})

    # ---- Activity log ----
    else:
        table = ev[["id", "time", "decision", "category", "domain", "reason", "url", "age"]].reset_index(drop=True)
        st.markdown('<div class="ng-h">Activity log <small>tick rows to select them, then delete</small></div>',
                    unsafe_allow_html=True)
        picked = st.dataframe(
            table, hide_index=True, width="stretch", height=480, key="ng_log",
            on_select="rerun", selection_mode="multi-row",
            column_config={
                "id": None,  # hidden; used to delete rows
                "time": st.column_config.DatetimeColumn("Time", format="DD MMM, HH:mm"),
                "decision": st.column_config.TextColumn("Decision"),
                "category": st.column_config.TextColumn("Category"),
                "domain": st.column_config.TextColumn("Site"),
                "reason": st.column_config.TextColumn("Why", width="large"),
                "url": st.column_config.LinkColumn("Link", display_text="open ↗"),
                "age": st.column_config.NumberColumn("Age", format="%d"),
            },
        )
        selected_ids = table.iloc[picked.selection.rows]["id"].tolist() if picked.selection.rows else []

        b1, b2, b3, _ = st.columns([1.1, 1.1, 1, 2])
        with b1:
            if st.button(f"Delete selected ({len(selected_ids)})", key="ng_del_sel", disabled=not selected_ids,
                         icon=":material/delete:", width="stretch"):
                confirm_delete(selected_ids, f"{len(selected_ids)} selected log entr{'y' if len(selected_ids) == 1 else 'ies'}")
        with b2:
            if st.button(f"Clear all shown ({len(table)})", key="ng_del_all", icon=":material/delete_sweep:", width="stretch"):
                confirm_delete(table["id"].tolist(), f"all {len(table)} log entries that match the current filters")
        with b3:
            st.download_button("Download CSV", table.drop(columns="id").to_csv(index=False).encode(),
                               "nestguard-activity.csv", "text/csv", icon=":material/download:", width="stretch")


@st.dialog("Delete activity logs")
def confirm_delete(ids: list[int], what: str) -> None:
    st.markdown(f"You are about to permanently delete **{esc(what)}**.")
    st.caption("This cannot be undone. Tip: download a CSV first if you want a copy.")
    c1, c2 = st.columns(2)
    if c1.button("Cancel", key="ng_cancel", width="stretch"):
        st.rerun()
    if c2.button("Delete permanently", key="ng_confirm_del", icon=":material/delete_forever:", width="stretch"):
        removed = Database(cfg.db_path).delete_events(ids)
        st.session_state.pop("ng_log", None)
        st.toast(f"Deleted {removed} log entr{'y' if removed == 1 else 'ies'}", icon=":material/check_circle:")
        st.rerun()

live(start, cats, decisions, search)
