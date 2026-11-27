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

cfg = load_config()
ASSETS = Path(__file__).resolve().parent / "assets"
LOGO_SVG = (ASSETS / "logo.svg").read_text()
LOGO_URI = "data:image/svg+xml;base64," + base64.b64encode(LOGO_SVG.encode()).decode()

st.set_page_config(page_title="NestGuard AI · Parent Dashboard", page_icon=str(ASSETS / "favicon.png"), layout="wide")

# ---------------------------------------------------------------- theme ---
GOLD, BLUE, RED, GREEN, MUTED = "#fbbf24", "#3b82f6", "#f87171", "#34d399", "#8ea0c8"
CATEGORY_COLORS = {
    "gambling": "#fbbf24", "adult": "#f472b6", "violence": "#f87171", "weapons": "#60a5fa",
    "drugs": "#a78bfa", "scam": "#34d399", "hate": "#fb7185", "self-harm": "#fb923c",
    "other": "#94a3b8", "none": "#64748b",
}
CATEGORY_ICONS = {
    "gambling": "🎰", "adult": "🔞", "violence": "🩸", "weapons": "🔫", "drugs": "💊",
    "scam": "🎣", "hate": "💢", "self-harm": "🆘", "other": "⚠️",
}

CSS = """
<style>
:root { --gold:#fbbf24; --gold2:#f59e0b; --blue:#3b82f6; --panel:rgba(255,255,255,.045); --border:rgba(255,255,255,.09); --muted:#8ea0c8; }
html, body, [data-testid="stAppViewContainer"] { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
[data-testid="stAppViewContainer"] {
  background:
    radial-gradient(900px 500px at 0% -10%, rgba(29,78,216,.35), transparent 60%),
    radial-gradient(700px 500px at 100% 0%, rgba(245,158,11,.12), transparent 60%),
    #070f24;
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"], [data-testid="stDecoration"], #MainMenu, footer { display: none !important; }
.block-container { padding-top: 1.6rem; max-width: 1400px; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0c1a3d, #070f24); border-right: 1px solid var(--border); }

@keyframes rise { from { opacity:0; transform: translateY(14px); } }
@keyframes float { 50% { transform: translateY(-5px) rotate(-2deg); } }
@keyframes pulse { 50% { opacity:.35; transform: scale(1.2); } }
@keyframes ping { to { transform: scale(2.6); opacity: 0; } }
@keyframes shine { to { background-position: 200% center; } }
@keyframes grow { from { width: 0; } }

/* Hero */
.ng-hero { display:flex; align-items:center; gap:22px; padding: 22px 26px; border-radius: 24px; margin-bottom: 18px;
  background: linear-gradient(135deg, rgba(29,78,216,.22), rgba(255,255,255,.03) 55%, rgba(245,158,11,.10));
  border: 1px solid var(--border); position: relative; overflow: hidden; animation: rise .6s cubic-bezier(.22,1,.36,1) both; }
.ng-hero::after { content:""; position:absolute; width:340px; height:340px; right:-80px; top:-160px; border-radius:50%;
  background: radial-gradient(circle, rgba(251,191,36,.18), transparent 70%); }
.ng-logo { position:relative; width:84px; height:84px; flex:none; }
.ng-logo::before { content:""; position:absolute; inset:12px; border-radius:50%; background: radial-gradient(circle, rgba(251,191,36,.55), transparent 70%); filter: blur(12px); animation: pulse 3s ease-in-out infinite; }
.ng-logo img { position:relative; width:84px; height:84px; animation: float 4s ease-in-out infinite; }
.ng-title { margin:0; font-size: 2.1rem; font-weight: 800; letter-spacing: -.03em; color: #fff; line-height: 1.1; }
.ng-title .ai { background: linear-gradient(90deg, #fbbf24, #fde68a, #f59e0b); background-size: 200% auto;
  -webkit-background-clip: text; background-clip: text; color: transparent; animation: shine 4s linear infinite; }
.ng-sub { margin: 4px 0 0; color: var(--muted); font-size: .98rem; }
.ng-live { margin-left: auto; display:flex; align-items:center; gap:8px; padding: 8px 14px; border-radius: 999px; z-index: 1;
  background: rgba(52,211,153,.1); border: 1px solid rgba(52,211,153,.35); color: #a7f3d0; font-weight: 700; font-size: .82rem; white-space: nowrap; }
.ng-dot { width:8px; height:8px; border-radius:50%; background:#34d399; position: relative; }
.ng-dot::after { content:""; position:absolute; inset:0; border-radius:50%; background:inherit; animation: ping 1.8s ease-out infinite; }

/* KPI cards */
.ng-kpis { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap: 14px; margin-bottom: 8px; }
.ng-kpi { padding: 16px 18px; border-radius: 20px; background: var(--panel); border: 1px solid var(--border);
  position: relative; overflow: hidden; transition: transform .25s, border-color .25s; animation: rise .6s cubic-bezier(.22,1,.36,1) both; }
.ng-kpi:hover { transform: translateY(-3px); border-color: rgba(255,255,255,.2); }
.ng-kpi::before { content:""; position:absolute; inset:0 0 auto 0; height:3px; background: var(--accent); }
.ng-kpi .lbl { color: var(--muted); font-size: .74rem; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; display:flex; align-items:center; gap:6px; }
.ng-kpi .val { font-size: 2.1rem; font-weight: 800; letter-spacing: -.03em; color: #fff; margin-top: 4px; line-height: 1.1; }
.ng-kpi .delta { font-size: .78rem; font-weight: 700; margin-top: 2px; }
.ng-kpi .up { color: #fca5a5; } .ng-kpi .down { color: #86efac; } .ng-kpi .flat { color: var(--muted); }
.ng-kpi svg.spark { position:absolute; right: 14px; top: 34px; width: 80px; height: 30px; opacity: .9; }

/* Panels */
.ng-h { display:flex; align-items:center; gap:10px; margin: 8px 0 2px; color:#fff; font-size: 1.08rem; font-weight: 800; letter-spacing: -.01em; }
.ng-h small { color: var(--muted); font-weight: 500; font-size: .82rem; }
[data-testid="stPlotlyChart"] { background: var(--panel); border: 1px solid var(--border); border-radius: 20px; padding: 6px 6px 0; animation: rise .7s cubic-bezier(.22,1,.36,1) both; }

/* Activity feed */
.ng-feed { display:flex; flex-direction:column; gap:10px; }
.ng-item { display:flex; gap:14px; align-items:flex-start; padding: 12px 14px; border-radius: 16px; background: var(--panel);
  border: 1px solid var(--border); animation: rise .5s cubic-bezier(.22,1,.36,1) both; transition: border-color .2s, transform .2s; }
.ng-item:hover { border-color: rgba(255,255,255,.2); transform: translateX(3px); }
.ng-ic { width:40px; height:40px; flex:none; border-radius: 12px; display:grid; place-items:center; font-size: 1.2rem; }
.ng-item .top { display:flex; gap:8px; align-items:center; flex-wrap: wrap; }
.ng-item .dom { color:#fff; font-weight: 700; }
.ng-chip { padding: 2px 9px; border-radius: 999px; font-size: .7rem; font-weight: 800; text-transform: uppercase; letter-spacing: .06em; }
.ng-chip.block { background: rgba(248,113,113,.15); color: #fca5a5; border: 1px solid rgba(248,113,113,.35); }
.ng-chip.warn { background: rgba(251,191,36,.14); color: #fde68a; border: 1px solid rgba(251,191,36,.35); }
.ng-item .why { color: #b8c6e8; font-size: .88rem; margin-top: 2px; }
.ng-item .when { margin-left: auto; color: var(--muted); font-size: .78rem; white-space: nowrap; }

/* Category bars */
.ng-bars { display:flex; flex-direction:column; gap: 12px; padding: 16px 18px; border-radius: 20px; background: var(--panel); border: 1px solid var(--border); }
.ng-bar .row { display:flex; justify-content: space-between; font-size: .88rem; color:#dbe5ff; margin-bottom: 5px; }
.ng-bar .track { height: 8px; border-radius: 999px; background: rgba(255,255,255,.06); overflow: hidden; }
.ng-bar .fill { height: 100%; border-radius: 999px; animation: grow 1s cubic-bezier(.22,1,.36,1) both; }

/* Login */
.ng-login { max-width: 420px; margin: 8vh auto 18px; text-align:center; animation: rise .7s cubic-bezier(.22,1,.36,1) both; }
.ng-login img { width: 130px; animation: float 4s ease-in-out infinite; filter: drop-shadow(0 0 24px rgba(251,191,36,.35)); }
.ng-login h1 { color:#fff; font-size: 2rem; font-weight: 800; margin: 10px 0 4px; letter-spacing: -.03em; }
.ng-login p { color: var(--muted); margin: 0; }
[data-testid="stForm"] { background: var(--panel); border: 1px solid var(--border); border-radius: 20px; padding: 20px; }

/* Widgets */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {
  border-radius: 12px; font-weight: 700; border: 0; color: #1a1203; background: linear-gradient(135deg, #fcd34d, #f59e0b);
  box-shadow: 0 8px 22px -8px rgba(245,158,11,.8); transition: transform .15s, box-shadow .25s; }
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stFormSubmitButton"] > button:hover { color:#1a1203; transform: translateY(-1px); box-shadow: 0 10px 28px -6px rgba(245,158,11,.95); }
[data-testid="stButtonGroup"] button { border-radius: 12px !important; font-weight: 700; }
[data-testid="stDataFrame"] { border-radius: 16px; overflow: hidden; border: 1px solid var(--border); }
.ng-side-logo { display:flex; align-items:center; gap:10px; margin-bottom: 8px; }
.ng-side-logo img { width: 44px; }
.ng-side-logo b { color:#fff; font-size: 1.15rem; }
.ng-empty { text-align:center; padding: 60px 20px; border-radius: 24px; background: var(--panel); border: 1px dashed var(--border); color: var(--muted); }
.ng-empty img { width: 90px; opacity: .9; animation: float 4s ease-in-out infinite; }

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
        f'<div class="ng-login"><img src="{LOGO_URI}"><h1>NestGuard <span style="color:{GOLD}">AI</span></h1>'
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
        font=dict(family="Inter, -apple-system, Segoe UI, sans-serif", color="#c7d2ee", size=12),
        legend=dict(orientation="h", y=-0.15, x=0, bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#0f1e45", bordercolor="#334e8a", font_color="#fff"),
        transition=dict(duration=600, easing="cubic-in-out"),
    )
    fig.update_xaxes(gridcolor="rgba(255,255,255,.05)", zeroline=False, showline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.06)", zeroline=False, showline=False, rangemode="tozero")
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
            f'<div class="lbl">{icon} {esc(label)}</div><div class="val">{esc(value)}</div>'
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
    st.markdown(f'<div class="ng-side-logo"><img src="{LOGO_URI}"><b>NestGuard <span style="color:{GOLD}">AI</span></b></div>',
                unsafe_allow_html=True)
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
                          format_func=lambda c: f"{CATEGORY_ICONS.get(c, '•')} {c}")
    decisions = st.pills("Decision", ["block", "warn"], default=["block", "warn"], selection_mode="multi")
    search = st.text_input("Search site", placeholder="e.g. casino")
    st.divider()
    if cfg.dashboard_password and st.button("Lock dashboard", width="stretch"):
        st.session_state["authed"] = False
        st.rerun()
    st.caption(f"Database: `{cfg.db_path.name}`")

st.markdown(
    f"""<div class="ng-hero">
      <div class="ng-logo"><img src="{LOGO_URI}"></div>
      <div><h1 class="ng-title">NestGuard <span class="ai">AI</span></h1>
      <p class="ng-sub">Parent dashboard · what the AI blocked, when, and why</p></div>
      <div class="ng-live"><span class="ng-dot"></span>Live · updates every 15 s</div>
    </div>""",
    unsafe_allow_html=True,
)


@st.fragment(run_every="15s")
def live(start, cats, decisions, search) -> None:
    events = load_events()
    checks = load_checks()

    if events.empty and checks.empty:
        st.markdown(f'<div class="ng-empty"><img src="{LOGO_URI}"><h3 style="color:#fff">All quiet so far</h3>'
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
    delta_txt = f"{'▲' if diff > 0 else '▼' if diff < 0 else '•'} {abs(diff)} vs yesterday"

    st.markdown(
        '<div class="ng-kpis">'
        + kpi("Pages checked", f"{checked:,}", "🔍", BLUE, "by the AI in this period", "flat",
              sparkline(daily(checks, "day"), BLUE), 0)
        + kpi("Blocked", f"{blocked:,}", "⛔", RED, delta_txt, trend,
              sparkline(daily(events, "time", events["decision"] == "block") if not events.empty else [], RED), .06)
        + kpi("Warned", f"{warned:,}", "⚠️", GOLD, "blurred with a banner", "flat",
              sparkline(daily(events, "time", events["decision"] == "warn") if not events.empty else [], GOLD), .12)
        + kpi("Safe browsing", rate, "🛡", GREEN, "of checked pages were safe", "flat", "", .18)
        + kpi("Flagged sites", f"{ev['domain'].nunique() if not ev.empty else 0:,}", "🌐", "#a78bfa",
              "unique domains", "flat", "", .24)
        + "</div>",
        unsafe_allow_html=True,
    )

    if ev.empty:
        st.info("No flagged pages match these filters.")
        return

    view = st.segmented_control("View", ["✨ Overview", "🧭 Patterns", "📜 Activity log"], default="✨ Overview",
                                key="ng_view", label_visibility="collapsed") or "✨ Overview"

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
                          color_discrete_map={"block": RED, "warn": GOLD})
            fig.update_traces(line_width=2.5, hovertemplate="%{y} pages<extra>%{fullData.name}</extra>")
            for tr in fig.data:
                tr.fillcolor = "rgba(248,113,113,.25)" if tr.name == "block" else "rgba(251,191,36,.22)"
            fig = style(fig)
            fig.update_layout(legend_title_text="", xaxis_title=None, yaxis_title=None)
            st.plotly_chart(fig, config={"displayModeBar": False})
        with right:
            st.markdown('<div class="ng-h">By category</div>', unsafe_allow_html=True)
            cat_counts = ev["category"].value_counts()
            fig = go.Figure(go.Pie(
                labels=[f"{CATEGORY_ICONS.get(c, '')} {c}" for c in cat_counts.index], values=cat_counts.values, hole=.68,
                marker=dict(colors=[CATEGORY_COLORS.get(c, MUTED) for c in cat_counts.index], line=dict(color="#070f24", width=3)),
                textinfo="none", sort=False, hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
            ))
            fig.add_annotation(text=f"<b style='font-size:30px;color:#fff'>{len(ev)}</b><br><span style='color:{MUTED}'>flagged</span>",
                               showarrow=False, font=dict(size=13))
            fig = style(fig)
            fig.update_layout(legend=dict(orientation="v", x=1, y=.5))
            st.plotly_chart(fig, config={"displayModeBar": False})

        left, right = st.columns([1, 1.4])
        with left:
            st.markdown('<div class="ng-h">Category breakdown</div>', unsafe_allow_html=True)
            top = cat_counts.max()
            bars = "".join(
                f'<div class="ng-bar"><div class="row"><span>{CATEGORY_ICONS.get(c, "•")} {esc(c.title())}</span><b>{n}</b></div>'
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
                    f'<div class="ng-ic" style="background:{color}22;border:1px solid {color}55">{CATEGORY_ICONS.get(r.category, "⚠️")}</div>'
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
                colorscale=[[0, "#0e1a3a"], [.2, "#1e40af"], [.5, "#7c3aed"], [.75, "#f59e0b"], [1, "#f87171"]],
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
                mode="gauge+number", value=score, number=dict(suffix="%", font=dict(size=46, color="#fff"), valueformat=".1f"),
                gauge=dict(
                    axis=dict(range=[0, 100], tickcolor=MUTED, tickwidth=1),
                    bar=dict(color=GREEN if score >= 90 else GOLD if score >= 75 else RED, thickness=.28),
                    bgcolor="rgba(255,255,255,.04)", borderwidth=0,
                    steps=[dict(range=[0, 75], color="rgba(248,113,113,.10)"), dict(range=[75, 90], color="rgba(251,191,36,.10)"),
                           dict(range=[90, 100], color="rgba(52,211,153,.10)")],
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
                              color_discrete_map={**CATEGORY_COLORS, "(?)": "#334e8a"})
            fig.update_traces(marker=dict(line=dict(color="#070f24", width=2)), insidetextorientation="radial",
                              hovertemplate="%{label}: %{value}<extra></extra>")
            st.plotly_chart(style(fig, 360), config={"displayModeBar": False})

        if not ck.empty:
            st.markdown('<div class="ng-h">Checked vs flagged per day</div>', unsafe_allow_html=True)
            per_day = ck.pivot_table(index="day", columns="decision", values="n", aggfunc="sum", fill_value=0)
            fig = go.Figure()
            for name, color in [("safe", "rgba(59,130,246,.55)"), ("warn", GOLD), ("block", RED)]:
                if name in per_day:
                    fig.add_bar(x=per_day.index, y=per_day[name], name=name, marker_color=color, marker_line_width=0)
            fig.update_layout(barmode="stack", bargap=.3)
            st.plotly_chart(style(fig, 300), config={"displayModeBar": False})

    # ---- Activity log ----
    else:
        table = ev[["time", "decision", "category", "domain", "reason", "url", "age"]]
        st.dataframe(
            table, hide_index=True, width="stretch", height=480,
            column_config={
                "time": st.column_config.DatetimeColumn("Time", format="DD MMM, HH:mm"),
                "decision": st.column_config.TextColumn("Decision"),
                "category": st.column_config.TextColumn("Category"),
                "domain": st.column_config.TextColumn("Site"),
                "reason": st.column_config.TextColumn("Why", width="large"),
                "url": st.column_config.LinkColumn("Link", display_text="open ↗"),
                "age": st.column_config.NumberColumn("Age", format="%d"),
            },
        )
        st.download_button("⬇ Download CSV", table.to_csv(index=False).encode(), "nestguard-activity.csv", "text/csv")


live(start, cats, decisions, search)
