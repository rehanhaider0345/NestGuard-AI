"""NestGuard AI parent dashboard. Run with: streamlit run dashboard.py"""
from __future__ import annotations

import hmac
import sqlite3

import pandas as pd
import streamlit as st

from nestguard.config import load_config

cfg = load_config()
st.set_page_config(page_title="NestGuard AI", page_icon="🛡", layout="wide")


def require_password() -> None:
    if not cfg.dashboard_password:
        st.warning("DASHBOARD_PASSWORD is not set in server/.env. Anyone on this computer can open this page.")
        return
    if st.session_state.get("authed"):
        return
    st.title("🛡 NestGuard AI")
    with st.form("login"):
        pw = st.text_input("Parent password", type="password")
        if st.form_submit_button("Unlock"):
            if hmac.compare_digest(pw.encode(), cfg.dashboard_password.encode()):
                st.session_state["authed"] = True
                st.rerun()
            st.error("Wrong password.")
    st.stop()


def load_events() -> pd.DataFrame:
    if not cfg.db_path.exists():
        return pd.DataFrame()
    with sqlite3.connect(f"file:{cfg.db_path}?mode=ro", uri=True) as conn:
        try:
            df = pd.read_sql_query("SELECT * FROM events ORDER BY time DESC, id DESC", conn)
        except pd.errors.DatabaseError:
            return pd.DataFrame()
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"])
    return df


require_password()
st.title("🛡 NestGuard AI — Parent dashboard")


@st.fragment(run_every="10s")
def live_view() -> None:
    df = load_events()
    if df.empty:
        st.info("No flagged pages yet. Pages the AI blocks or warns about will appear here.")
        return

    c1, c2, c3 = st.columns(3)
    categories = sorted(df["category"].unique())
    picked = c1.multiselect("Category", categories, default=categories)
    decisions = c2.multiselect("Decision", ["block", "warn"], default=["block", "warn"])
    first, last = df["time"].min().date(), df["time"].max().date()
    span = c3.date_input("Dates", value=(first, last), min_value=first, max_value=last)

    view = df[df["category"].isin(picked) & df["decision"].isin(decisions)]
    if isinstance(span, tuple) and len(span) == 2:
        view = view[(view["time"].dt.date >= span[0]) & (view["time"].dt.date <= span[1])]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Flagged pages", len(view))
    m2.metric("Blocked", int((view["decision"] == "block").sum()))
    m3.metric("Warned", int((view["decision"] == "warn").sum()))
    m4.metric("Sites", view["domain"].nunique())

    left, right = st.columns(2)
    with left:
        st.subheader("By category")
        st.bar_chart(view["category"].value_counts())
    with right:
        st.subheader("Per day")
        st.bar_chart(view.set_index("time").resample("D").size())

    st.subheader("Top sites")
    st.dataframe(view["domain"].value_counts().head(10).rename("flags"), width="stretch")

    st.subheader("All flagged pages")
    st.dataframe(
        view[["time", "decision", "category", "domain", "reason", "url", "age"]],
        width="stretch",
        hide_index=True,
        column_config={"url": st.column_config.LinkColumn("url")},
    )
    st.caption("Refreshes every 10 seconds.")


live_view()
