"""
MarketBuddy - Streamlit Dashboard
Indian Stock Market Multi-Agent AI Assistant
Powered by IndianAPI (stock.indianapi.in) & Groq LLM
"""
import os
import streamlit as st
import pandas as pd

from marketbuddy.agents.base import Agent
from marketbuddy.agents.coordinator import CoordinatorAgent
from marketbuddy.config import (
    INDIAN_API_KEY,
    GROQ_API_KEY,
    DEFAULT_MODEL,
    POPULAR_GROQ_MODELS,
)

# -----------------------------------------------------------------------------
# Streamlit Page Configuration
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="MarketBuddy | Indian Stock AI",
    page_icon="🇮🇳",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .main-title { font-size: 2.2rem; font-weight: 700; color: #0F172A; margin-bottom: 0.2rem; }
    .sub-title { font-size: 1.0rem; color: #475569; margin-bottom: 1.5rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def safe_fmt(val, fmt_spec=",.2f", prefix="", suffix="", default="N/A") -> str:
    """Safely formats numbers without NoneType errors."""
    if val is None:
        return default
    try:
        return f"{prefix}{val:{fmt_spec}}{suffix}"
    except Exception:
        return f"{prefix}{val}{suffix}"


# -----------------------------------------------------------------------------
# UI Component Builders: Agent Status Cards, Ticker, and Terminal Console
# -----------------------------------------------------------------------------
def build_agent_card(icon: str, name: str, role: str, border_color: str, status: str, endpoint: str, desc: str) -> str:
    if status == "ACTIVE":
        badge = f'<span style="background: {border_color}25; color: {border_color}; border: 1px solid {border_color}; padding: 3px 9px; border-radius: 9999px; font-weight: 800; font-size: 0.70rem; letter-spacing: 0.5px;">⚡ WORKING</span>'
        shadow = f"0 0 16px {border_color}44, 0 4px 12px rgba(0,0,0,0.25)"
        top = f"4px solid {border_color}"
    elif status == "COMPLETED":
        badge = '<span style="background: rgba(16, 185, 129, 0.2); color: #34D399; border: 1px solid #10B981; padding: 3px 9px; border-radius: 9999px; font-weight: 700; font-size: 0.70rem;">✔ COMPLETED</span>'
        shadow = "0 2px 8px rgba(0,0,0,0.2)"
        top = "4px solid #10B981"
    elif status == "PENDING":
        badge = '<span style="background: rgba(245, 158, 11, 0.18); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.4); padding: 3px 9px; border-radius: 9999px; font-weight: 600; font-size: 0.70rem;">⏳ QUEUED</span>'
        shadow = "0 2px 6px rgba(0,0,0,0.15)"
        top = "4px solid #F59E0B"
    else:  # IDLE
        badge = '<span style="background: rgba(100, 116, 139, 0.15); color: #94A3B8; border: 1px solid rgba(100, 116, 139, 0.3); padding: 3px 9px; border-radius: 9999px; font-weight: 600; font-size: 0.70rem;">○ IDLE</span>'
        shadow = "none"
        top = "4px solid #334155"

    return f"""
    <div style="background: #0F172A; border-radius: 12px; padding: 14px; border: 1px solid #1E293B; border-top: {top}; box-shadow: {shadow}; min-height: 150px; display: flex; flex-direction: column; justify-content: space-between;">
        <div>
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <span style="font-weight: 700; color: #F8FAFC; font-size: 0.92rem;">{icon} {name}</span>
                {badge}
            </div>
            <p style="margin: 0; font-size: 0.78rem; color: #94A3B8;"><b>Endpoint:</b> <code style="color: {border_color};">{endpoint}</code></p>
            <p style="margin: 4px 0 0 0; font-size: 0.74rem; color: #64748B; line-height: 1.35;">{desc}</p>
        </div>
        <div style="margin-top: 8px; font-size: 0.72rem; color: #94A3B8; border-top: 1px solid #1E293B; padding-top: 5px;">
            Role: <b style="color: {border_color};">{role}</b>
        </div>
    </div>
    """


def build_orchestration_hub(plan, states: dict) -> str:
    card_coord = build_agent_card(
        icon="🧠",
        name="Coordinator",
        role="Intent Router & Synthesizer",
        border_color="#C084FC",
        status=states.get("CoordinatorAgent", "ACTIVE"),
        endpoint="Groq LLM",
        desc=f"Intent: <b>{plan.intent if plan else 'Routing...'}</b>",
    )
    card_stock = build_agent_card(
        icon="📈",
        name="Stock Data Agent",
        role="Prices & Valuation",
        border_color="#38BDF8",
        status=states.get("StockDataAgent", "PENDING"),
        endpoint="GET /stock?name=...",
        desc="Live price, 52W high/low, and trailing P/E in 1 call.",
    )
    card_news = build_agent_card(
        icon="📰",
        name="News Agent",
        role="Market Intelligence",
        border_color="#FBBF24",
        status=states.get("NewsAgent", "PENDING"),
        endpoint="GET /news",
        desc="Latest Indian stock market news & macro updates.",
    )
    card_trending = build_agent_card(
        icon="🔥",
        name="Trending Agent",
        role="Market Movers Watch",
        border_color="#34D399",
        status=states.get("TrendingAgent", "PENDING"),
        endpoint="GET /trending",
        desc="Top moving stocks and volume gainers on NSE/BSE.",
    )

    return f"""
    <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 12px;">
        {card_coord}
        {card_stock}
        {card_news}
        {card_trending}
    </div>
    """


def build_ticker_banner(active_agent: str, current_action: str, is_live: bool = True) -> str:
    color_map = {
        "CoordinatorAgent": "#C084FC",
        "StockDataAgent": "#38BDF8",
        "NewsAgent": "#FBBF24",
        "TrendingAgent": "#34D399",
    }
    color = color_map.get(active_agent, "#38BDF8")
    if is_live:
        return f"""
        <div style="background: linear-gradient(90deg, #0F172A 0%, #1E293B 100%); border: 1px solid #334155; border-left: 5px solid {color}; border-radius: 8px; padding: 10px 16px; margin: 12px 0 14px 0; display: flex; align-items: center; justify-content: space-between;">
            <div style="display: flex; align-items: center; gap: 10px; overflow: hidden;">
                <span style="display: inline-block; width: 10px; height: 10px; min-width: 10px; border-radius: 50%; background: {color}; box-shadow: 0 0 10px {color};"></span>
                <span style="color: #94A3B8; font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.8px; white-space: nowrap;">CURRENTLY WORKING:</span>
                <span style="color: #F8FAFC; font-weight: 600; font-size: 0.86rem; text-overflow: ellipsis; overflow: hidden; white-space: nowrap;">{current_action}</span>
            </div>
            <span style="background: rgba(255,255,255,0.06); color: {color}; border: 1px solid {color}55; font-weight: 700; font-size: 0.74rem; padding: 3px 10px; border-radius: 6px; font-family: monospace;">{active_agent}</span>
        </div>
        """
    else:
        return f"""
        <div style="background: linear-gradient(90deg, #064E3B 0%, #065F46 100%); border: 1px solid #10B981; border-radius: 8px; padding: 10px 16px; margin: 12px 0 14px 0; display: flex; align-items: center; justify-content: space-between;">
            <div style="display: flex; align-items: center; gap: 10px;">
                <span style="display: inline-block; width: 10px; height: 10px; min-width: 10px; border-radius: 50%; background: #34D399; box-shadow: 0 0 10px #34D399;"></span>
                <span style="color: #A7F3D0; font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.8px;">WORKFLOW COMPLETED:</span>
                <span style="color: #FFFFFF; font-weight: 600; font-size: 0.86rem;">{current_action}</span>
            </div>
            <span style="background: rgba(255,255,255,0.15); color: #FFFFFF; font-weight: 700; font-size: 0.74rem; padding: 3px 10px; border-radius: 6px; font-family: monospace;">✔ DONE</span>
        </div>
        """


def build_terminal_console(logs: list, is_live: bool = True) -> str:
    color_map = {
        "CoordinatorAgent": "#C084FC",
        "StockDataAgent": "#38BDF8",
        "NewsAgent": "#FBBF24",
        "TrendingAgent": "#34D399",
    }
    status_label = "● LIVE STREAMING" if is_live else "● EXECUTION COMPLETE"
    status_color = "#10B981" if is_live else "#94A3B8"

    lines = []
    for entry in logs:
        t = entry.get("time", "")
        ag = entry.get("agent", "Agent")
        c = entry.get("color") or color_map.get(ag, "#94A3B8")
        msg = str(entry.get("message", "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f"""<div style="margin-bottom: 4px; word-break: break-word;">
            <span style="color: #64748B; font-size: 0.78rem;">[{t}]</span>
            <span style="color: {c}; font-weight: 700; background: {c}22; border: 1px solid {c}44; padding: 1px 6px; border-radius: 4px; margin: 0 4px; font-size: 0.78rem;">[{ag}]</span>
            <span style="color: #E2E8F0;">{msg}</span>
        </div>""")

    content = "".join(lines) if lines else "<div style='color: #64748B; font-style: italic;'>Waiting for agent execution stream...</div>"

    return f"""
    <div style="background: #090D16; border-radius: 10px; border: 1px solid #1E293B; overflow: hidden; margin-top: 6px; margin-bottom: 22px; box-shadow: 0 4px 20px rgba(0,0,0,0.35);">
        <div style="background: #111827; padding: 8px 14px; border-bottom: 1px solid #1F2937; display: flex; align-items: center; justify-content: space-between;">
            <div style="display: flex; align-items: center; gap: 7px;">
                <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #EF4444;"></span>
                <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #F59E0B;"></span>
                <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: #10B981;"></span>
                <span style="color: #94A3B8; font-family: monospace; font-size: 0.78rem; font-weight: 600; margin-left: 8px;">marketbuddy@stream: ~</span>
            </div>
            <span style="color: {status_color}; font-size: 0.72rem; font-weight: 700; letter-spacing: 0.8px; font-family: monospace;">{status_label}</span>
        </div>
        <div style="padding: 12px 16px; max-height: 240px; overflow-y: auto; font-family: monospace; font-size: 0.82rem; line-height: 1.6; color: #E2E8F0; background: #090D16;">
            {content}
        </div>
    </div>
    """


# -----------------------------------------------------------------------------
# Sidebar: Settings & API Keys
# -----------------------------------------------------------------------------
st.sidebar.image("https://img.icons8.com/fluency/96/rupee.png", width=64)
st.sidebar.title("MarketBuddy Settings")

st.sidebar.markdown("### 🇮🇳 IndianAPI Configuration")
indian_key_input = st.sidebar.text_input(
    "IndianAPI Key:",
    value=INDIAN_API_KEY,
    type="password",
    placeholder="Paste your key here...",
    help="Get your key from https://indianapi.in/indian-stock-market",
)
if indian_key_input.strip():
    st.sidebar.success("✅ IndianAPI Key entered")
else:
    st.sidebar.warning("⚠️ IndianAPI Key required")
st.sidebar.markdown("[👉 Get IndianAPI Key](https://indianapi.in/indian-stock-market)")

st.sidebar.markdown("### 🔑 Groq LLM Configuration")
groq_key_input = st.sidebar.text_input(
    "Groq API Key:",
    value=GROQ_API_KEY,
    type="password",
    placeholder="gsk_...",
    help="Get free Groq key from https://console.groq.com/keys",
)
if groq_key_input.strip():
    st.sidebar.success("✅ Groq API Key entered")
else:
    st.sidebar.warning("⚠️ Groq API Key required")
st.sidebar.markdown("[👉 Get Free Groq Key](https://console.groq.com/keys)")

selected_model = st.sidebar.selectbox(
    "LLM Model:",
    options=POPULAR_GROQ_MODELS,
    index=0,
)

indian_key = indian_key_input.strip()
groq_key = groq_key_input.strip()
keys_ready = bool(indian_key and groq_key)

# -----------------------------------------------------------------------------
# Main Header
# -----------------------------------------------------------------------------
st.info("💡 For better results, prefer writing the stock symbol (e.g., **TMPV**, **LT**, **TCS**).")
st.markdown("<div class='main-title'>🇮🇳 MarketBuddy: Indian Stock Market AI Assistant</div>", unsafe_allow_html=True)
st.markdown("<div class='sub-title'>Powered by 1 Coordinator Agent & 3 Simple Specialized Agents (Stock Data, News, Trending)</div>", unsafe_allow_html=True)

if not keys_ready:
    missing = []
    if not indian_key:
        missing.append("IndianAPI Key")
    if not groq_key:
        missing.append("Groq API Key")
    st.warning(
        f"🔒 **Both API keys are required first:** Please enter your **{' and '.join(missing)}** "
        "in the sidebar to unlock queries and **Run Analysis**. "
        "Or click **show demo-how its work** below to preview with simulated data."
    )

if "mb_query" not in st.session_state:
    st.session_state["mb_query"] = "What are the trending stocks today?"

# Sample query buttons for quick exploration (locked until both API keys are entered)
col_q1, col_q2, col_q3, col_q4 = st.columns(4)
if col_q1.button("🔥 Trending Stocks", disabled=not keys_ready, width="stretch"):
    st.session_state["mb_query"] = "Which stocks are trending today on NSE?"
if col_q2.button("📈 Analyze LT", disabled=not keys_ready, width="stretch"):
    st.session_state["mb_query"] = "Analyze LT"
if col_q3.button("⚖️ Compare TCS & Infosys", disabled=not keys_ready, width="stretch"):
    st.session_state["mb_query"] = "Compare TCS and Infosys"
if col_q4.button("📰 Latest Market News", disabled=not keys_ready, width="stretch"):
    st.session_state["mb_query"] = "What is the latest Indian stock market news?"

query_input = st.text_input(
    "Enter your Indian stock query:",
    key="mb_query",
    disabled=not keys_ready,
    placeholder="e.g. Analyze LT, TMPV, TCS or Which stocks are trending today?",
)

col_run, col_demo, _ = st.columns([2, 2.5, 5.5])
run_button = col_run.button("🚀 Run Analysis", type="primary", disabled=not keys_ready, width="stretch")
demo_button = col_demo.button("show demo-how its work", width="stretch")

# -----------------------------------------------------------------------------
# Execution Workflow
# -----------------------------------------------------------------------------
if run_button or demo_button:
    is_demo = bool(demo_button)

    if not is_demo and not keys_ready:
        st.error("🚨 **Both IndianAPI Key and Groq API Key are required!** Please enter both in the sidebar first.")
        st.stop()

    Agent.clear_logs()

    if is_demo:
        st.info(
            "🎭 **Demo Mode (Simulated Data):** Previewing how MarketBuddy works using a sample query (`Analyze TCS`). "
            "No real API calls are made. Enter both API keys in the sidebar to run live analysis."
        )
        active_query = "Analyze TCS"
    else:
        active_query = query_input

    # Dynamic UI Placeholders
    st.markdown("### 🤖 Multi-Agent Orchestration Hub")
    deck_ph = st.empty()
    ticker_ph = st.empty()
    console_ph = st.empty()

    agent_states = {
        "CoordinatorAgent": "ACTIVE",
        "StockDataAgent": "PENDING",
        "NewsAgent": "PENDING",
        "TrendingAgent": "PENDING",
    }
    current_plan = None

    def refresh_ui(current_agent: str = "CoordinatorAgent", current_action: str = "Initializing...", is_live: bool = True):
        if is_live:
            if current_plan:
                req = current_plan.agents_required
                for ag in ["StockDataAgent", "NewsAgent", "TrendingAgent"]:
                    if ag not in req:
                        agent_states[ag] = "IDLE"
                    elif ag == current_agent:
                        agent_states[ag] = "ACTIVE"
                    elif agent_states.get(ag) == "ACTIVE":
                        agent_states[ag] = "COMPLETED"
            if current_agent == "CoordinatorAgent":
                agent_states["CoordinatorAgent"] = "ACTIVE"
        else:
            if current_plan:
                req = current_plan.agents_required
                for ag in ["StockDataAgent", "NewsAgent", "TrendingAgent"]:
                    agent_states[ag] = "COMPLETED" if ag in req else "IDLE"
            agent_states["CoordinatorAgent"] = "COMPLETED"

        deck_ph.markdown(build_orchestration_hub(current_plan, agent_states), unsafe_allow_html=True)
        ticker_ph.markdown(build_ticker_banner(current_agent, current_action, is_live=is_live), unsafe_allow_html=True)
        console_ph.markdown(build_terminal_console(Agent.get_logs(), is_live=is_live), unsafe_allow_html=True)

    # Initial render
    refresh_ui("CoordinatorAgent", "Planning execution path for query...", is_live=True)

    def on_log(entry):
        refresh_ui(entry.get("agent", "CoordinatorAgent"), entry.get("message", ""), is_live=True)

    Agent.set_listener(on_log)

    coordinator = CoordinatorAgent(
        groq_api_key="" if is_demo else groq_key,
        indian_api_key="" if is_demo else indian_key,
        model=selected_model,
        demo_mode=is_demo,
    )

    # Plan and execute
    plan = coordinator.plan_query(active_query)
    current_plan = plan

    results = coordinator.execute_plan(plan)

    Agent.set_listener(None)
    done_message = (
        "Demo simulation completed using simulated data (no live API calls)."
        if is_demo
        else "All intelligence retrieved from IndianAPI and report synthesized."
    )
    refresh_ui("CoordinatorAgent", done_message, is_live=False)

    # -------------------------------------------------------------------------
    # Render Output Based on User Intent
    # -------------------------------------------------------------------------
    st.markdown("---")

    # 1. Trending View
    if "trending" in results:
        trend_data = results["trending"]
        st.markdown(f"## 🔥 Top Trending Stocks on NSE & BSE ({trend_data.get('market_status')})")
        if trend_data.get("error"):
            st.error(f"⚠️ **Live Trending Data Failed:** {trend_data['error']}")
        else:
            items = trend_data.get("items", [])
            if items:
                t_cols = st.columns(min(len(items), 3))
                for i, it in enumerate(items):
                    col = t_cols[i % 3]
                    price_val = safe_fmt(it.get("price"), ",.2f", prefix="₹")
                    delta_val = safe_fmt(it.get("change_pct"), "+.2f", suffix="%", default="") or None
                    label = f"{it['name']} ({it['trend_type']})" if it.get("trend_type") else it["name"]
                    col.metric(label, price_val, delta_val)

                t_rows = [
                    {
                        "Stock": it.get("name"),
                        "Symbol": it.get("symbol") or "N/A",
                        "Price": safe_fmt(it.get("price"), ",.2f", prefix="₹"),
                        "Change": safe_fmt(it.get("change"), "+.2f", prefix="₹"),
                        "Change %": safe_fmt(it.get("change_pct"), "+.2f", suffix="%"),
                        "Exchange": it.get("exchange") or "NSE/BSE",
                        "Type": it.get("trend_type") or "Top Mover",
                    }
                    for it in items
                ]
                st.dataframe(pd.DataFrame(t_rows), width="stretch", hide_index=True)

            st.markdown(results.get("final_report", ""))

        with st.expander("📦 Structured JSON"):
            st.json(results)

    # 2. Stock Analysis View
    elif "stock" in results:
        stock = results["stock"]
        news = results.get("news", {})

        if stock.get("error"):
            st.error(f"⚠️ **Live Stock Data Failed:** {stock['error']}")
        else:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Current Price", safe_fmt(stock.get("current_price"), ",.2f", prefix="₹"), safe_fmt(stock.get("day_change_pct"), "+.2f", suffix="%", default="") or None)
            m2.metric("P/E Ratio", safe_fmt(stock.get("pe_ratio"), ".2f"))
            m3.metric("52-Week High", safe_fmt(stock.get("high_52w"), ",.2f", prefix="₹"))
            m4.metric("52-Week Low", safe_fmt(stock.get("low_52w"), ",.2f", prefix="₹"))

            if stock.get("nse_price") and stock.get("bse_price"):
                st.caption(f"📍 **Exchange Breakdown:** NSE: **₹{stock.get('nse_price'):,.2f}** | BSE: **₹{stock.get('bse_price'):,.2f}**")

        if news and news.get("error"):
            st.error(f"⚠️ **Live News Failed:** {news['error']}")

        has_news_data = bool(news and news.get("items"))
        tab_titles = ["📑 Research Report"]
        if has_news_data:
            tab_titles.append("📰 Recent News")
        tab_titles.append("📦 Structured JSON")

        tabs = st.tabs(tab_titles)
        with tabs[0]:
            st.markdown(results.get("final_report", "Report not available."))

        idx = 1
        if has_news_data:
            with tabs[idx]:
                for item in news.get("items", []):
                    with st.expander(f"📰 {item.get('title')}"):
                        st.write(f"**Publisher:** {item.get('publisher')} | **Date:** {item.get('published_at')}")
                        st.write(item.get("summary"))
            idx += 1

        with tabs[idx]:
            st.json(results)

    # 3. Comparison View
    elif "comparison" in results:
        valid_rows = [s for s in results["comparison"] if not s.get("error")]
        failed_rows = [s for s in results["comparison"] if s.get("error")]
        for f in failed_rows:
            st.error(f"⚠️ **Live Stock Data Failed ({f.get('company_name', 'Stock')}):** {f['error']}")
        st.markdown(results.get("final_report", ""))
        if valid_rows:
            comp_df = pd.DataFrame(valid_rows)
            cols_to_show = [c for c in ["company_name", "symbol", "current_price", "day_change_pct", "pe_ratio", "market_cap"] if c in comp_df.columns]
            st.dataframe(comp_df[cols_to_show], width="stretch", hide_index=True)
        with st.expander("📦 Structured JSON"):
            st.json(results)

    # 4. News View
    elif "news" in results:
        news_data = results["news"]
        if news_data.get("error"):
            st.error(f"⚠️ **Live News Failed:** {news_data['error']}")
        st.markdown(results.get("final_report", ""))
        for item in news_data.get("items", []):
            with st.expander(f"📰 {item.get('title')}"):
                st.write(f"**Publisher:** {item.get('publisher')} | **Date:** {item.get('published_at')}")
                st.write(item.get("summary"))
        with st.expander("📦 Structured JSON"):
            st.json(results)
