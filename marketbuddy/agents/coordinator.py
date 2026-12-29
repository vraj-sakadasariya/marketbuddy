"""
Coordinator Agent for MarketBuddy.
Orchestrates user queries, dispatches tasks to the 3 simple specialized agents,
and synthesizes clean financial reports using Groq LLM.
Accurately honors user negations (e.g. 'not give news', 'no news', 'stock detail only').
"""
import os
import re
import json
from typing import Dict, Any, List, Optional
from groq import Groq

from marketbuddy.agents.base import Agent
from marketbuddy.agents.stock_agent import StockDataAgent
from marketbuddy.agents.news_agent import NewsAgent
from marketbuddy.agents.trending_agent import TrendingAgent
from marketbuddy.models import AgentPlan
from marketbuddy.config import (
    GROQ_API_KEY,
    DEFAULT_MODEL,
    INDIAN_API_KEY,
    call_groq_with_recovery,
)

# Common Indian Stock Aliases for high-accuracy entity resolution
INDIAN_STOCK_ALIASES = {
    "JPL": "Reliance (Jio Platforms)",
    "JIO": "Reliance (Jio Platforms)",
    "JIO PLATFORMS": "Reliance (Jio Platforms)",
    "JIOFIN": "Jio Financial Services",
    "JIO FINANCIAL": "Jio Financial Services",
    "RELIANCE": "Reliance Industries",
    "RELIANCE INDUSTRIES": "Reliance Industries",
    "TCS": "Tata Consultancy Services",
    "TATA CONSULTANCY SERVICES": "Tata Consultancy Services",
    "INFY": "Infosys",
    "INFOSYS": "Infosys",
    "TATAMOTORS": "Tata Motors",
    "TATA MOTORS": "Tata Motors",
    "BHEL": "BHEL",
    "BHARAT HEAVY ELECTRICALS": "BHEL",
    "SBI": "State Bank of India",
    "SBIN": "State Bank of India",
    "STATE BANK OF INDIA": "State Bank of India",
    "HDFC": "HDFCBANK",
    "HDFC BANK": "HDFC Bank",
    "ICICI": "ICICI Bank",
    "ICICI BANK": "ICICI Bank",
    "WIPRO": "Wipro",
    "ITC": "ITC",
    "BHARTI AIRTEL": "Bharti Airtel",
    "AIRTEL": "Bharti Airtel",
    "MARUTI": "Maruti Suzuki",
    "BAJAJ": "Bajaj Finance",
    "ADANI": "Adani Enterprises",
    "L&T": "Larsen & Toubro",
    "LT": "LT",
    "TMPV": "TMPV",
    "TATA STEEL": "Tata Steel",
    "JSW STEEL": "JSW Steel",
    "ZOMATO": "Zomato",
    "PAYTM": "Paytm",
}


class CoordinatorAgent(Agent):
    name = "CoordinatorAgent"
    color = Agent.MAGENTA
    hex_color = "#C084FC"  # Vibrant Purple

    def __init__(
        self,
        groq_api_key: Optional[str] = None,
        indian_api_key: Optional[str] = None,
        model: Optional[str] = None,
        demo_mode: bool = False,
    ):
        self.demo_mode = demo_mode
        self.groq_api_key = "" if demo_mode else (groq_api_key or GROQ_API_KEY or os.environ.get("GROQ_API_KEY", ""))
        self.indian_api_key = "" if demo_mode else (indian_api_key or INDIAN_API_KEY or os.environ.get("INDIAN_API_KEY", ""))
        self.model = model or DEFAULT_MODEL

        self.client = None
        if not demo_mode and self.groq_api_key and self.groq_api_key != "your_groq_api_key_here":
            try:
                self.client = Groq(api_key=self.groq_api_key)
            except Exception as e:
                self.log(f"Notice: Groq client init: {e}")

        # Initialize the 3 single-endpoint specialized agents
        self.stock_agent = StockDataAgent(api_key=self.indian_api_key, demo_mode=demo_mode)
        self.news_agent = NewsAgent(api_key=self.indian_api_key, demo_mode=demo_mode)
        self.trending_agent = TrendingAgent(api_key=self.indian_api_key, demo_mode=demo_mode)

    def _extract_company_names(self, text: str) -> List[str]:
        """Extracts Indian company names with alias mapping and stopword filtering."""
        text_upper = text.upper()
        found = []

        # 1. Match known aliases first (longest match priority)
        sorted_aliases = sorted(INDIAN_STOCK_ALIASES.keys(), key=len, reverse=True)
        for alias in sorted_aliases:
            pattern = r'\b' + re.escape(alias) + r'\b'
            if re.search(pattern, text_upper):
                mapped_name = INDIAN_STOCK_ALIASES[alias]
                if mapped_name not in found:
                    found.append(mapped_name)

        if found:
            return found

        # 2. Fallback to clean tokens excluding query/command stopwords
        stopwords = {
            "SHOW", "TELL", "GIVE", "WHAT", "IS", "ANALYZE", "ANALYSIS", "NEWS", "STOCK",
            "PRICE", "PRICES", "DETAIL", "DETAILS", "INFO", "INFORMATION", "TRENDING",
            "TODAY", "FOR", "ME", "COMPARE", "AND", "VS", "VERSUS", "NOT", "NO", "PLEASE",
            "WITHOUT", "DONT", "DO", "THE", "ABOUT", "OF", "WITH", "ONLY", "EXCLUDE", "IGNORE"
        }
        words = [w.strip(",.?!'\"") for w in text.split()]
        for w in words:
            if len(w) >= 3 and w.upper() not in stopwords:
                found.append(w.title())
                break

        return found if found else ["Reliance"]

    def plan_query(self, query: str) -> AgentPlan:
        """Determines the user's intent and selects agents, respecting negations."""
        self.log(f"Understanding Indian stock market query: '{query}'")
        q_upper = query.upper()

        # Check for explicit negation: user requests NO news
        negation_patterns = [
            r'\bNOT\s+(GIVE\s+)?NEWS\b',
            r'\bNO\s+NEWS\b',
            r'\bWITHOUT\s+NEWS\b',
            r'\bDONT\s+(GIVE\s+)?NEWS\b',
            r'\bDON\'T\s+(GIVE\s+)?NEWS\b',
            r'\bONLY\s+(STOCK|PRICE|DETAIL|INFO)\b',
            r'\b(STOCK|PRICE|DETAIL|INFO)\s+ONLY\b',
            r'\bEXCLUDE\s+NEWS\b',
            r'\bIGNORE\s+NEWS\b',
        ]
        wants_no_news = any(re.search(pat, q_upper) for pat in negation_patterns)

        # 1. LLM Planning (if Groq client available)
        if self.client:
            prompt = f"""You are the Coordinator Agent for MarketBuddy (Indian Stock Market Assistant).
Analyze this user query: "{query}"

Available 3 Simple Agents:
1. "StockDataAgent": Retrieves stock price, 52W range, and P/E ratio for an Indian company (GET /stock).
2. "NewsAgent": Fetches latest Indian stock market news and headlines (GET /news).
3. "TrendingAgent": Fetches top trending stocks on NSE/BSE (GET /trending).

Instructions:
- If user explicitly asks for NO news (e.g. "not give news", "no news", "without news", "stock detail only", "only price"): select ONLY ["StockDataAgent"] and do NOT include "NewsAgent".
- If user asks for trending stocks, gainers, or market movers: select ["TrendingAgent"] and intent='trending'.
- If user asks for general market news: select ["NewsAgent"] and intent='news'.
- If user asks to compare two companies: select ["StockDataAgent"] and intent='comparison'.
- If user asks to analyze a specific company:
  - If user excluded news: select ONLY ["StockDataAgent"] and intent='stock_analysis'.
  - If user did not exclude news: select ["StockDataAgent", "NewsAgent"] and intent='stock_analysis'.
- Extract all mentioned Indian company names into 'company_names'. Note: 'JPL' refers to Reliance (Jio Platforms).

Respond strictly in valid JSON:
{{
  "intent": "stock_analysis",
  "company_names": ["Company Name"],
  "agents_required": ["StockDataAgent"],
  "rationale": "Brief reason"
}}
"""
            messages = [
                {"role": "system", "content": "You are a precise JSON query router for the Indian stock market."},
                {"role": "user", "content": prompt},
            ]
            content, used_model = call_groq_with_recovery(self.client, messages, preferred_model=self.model, temperature=0.0, json_mode=True)
            if content:
                try:
                    data = json.loads(content)
                    raw_agents = data.get("agents_required", ["StockDataAgent"])
                    # Strictly enforce negation in post-processing
                    if wants_no_news:
                        raw_agents = [ag for ag in raw_agents if ag != "NewsAgent"]
                        if not raw_agents:
                            raw_agents = ["StockDataAgent"]

                    plan = AgentPlan(
                        query=query,
                        intent=data.get("intent", "stock_analysis"),
                        company_names=data.get("company_names", self._extract_company_names(query)),
                        agents_required=raw_agents,
                        rationale=data.get("rationale", "LLM-formulated plan."),
                    )
                    self.log(f"[Router ({used_model})] Intent: {plan.intent} | Targets: {plan.company_names} | Agents: {plan.agents_required}")
                    return plan
                except Exception:
                    pass

        # 2. Deterministic Rule-Based Fallback
        if any(w in q_upper for w in ["TRENDING", "TOP MOVER", "HOT", "GAINERS", "LOSERS", "ACTIVE"]):
            intent = "trending"
            agents = ["TrendingAgent"]
            companies = []
        elif any(w in q_upper for w in ["COMPARE", "VS", "VERSUS", "BETWEEN"]):
            intent = "comparison"
            agents = ["StockDataAgent"]
            companies = self._extract_company_names(query)
            if len(companies) < 2:
                companies = ["TCS", "Infosys"]
        elif "NEWS" in q_upper and not wants_no_news and not any(c in q_upper for c in ["TATA", "RELIANCE", "TCS", "INFY", "SBI", "BHEL", "JPL"]):
            intent = "news"
            agents = ["NewsAgent"]
            companies = []
        else:
            intent = "stock_analysis"
            # If user explicitly asked NOT to give news, trigger ONLY StockDataAgent!
            if wants_no_news:
                agents = ["StockDataAgent"]
            else:
                agents = ["StockDataAgent", "NewsAgent"]
            companies = self._extract_company_names(query)

        plan = AgentPlan(
            query=query,
            intent=intent,
            company_names=companies,
            agents_required=agents,
            rationale=f"Rule router identified '{intent}' intent for {companies or 'Market'}.",
        )
        self.log(f"[Rule Router] Intent: {plan.intent} | Targets: {plan.company_names} | Agents: {plan.agents_required}")
        return plan

    def synthesize_report(self, gathered_data: Dict[str, Any], plan: AgentPlan) -> str:
        """Synthesizes structured agent results into a clean, targeted Markdown report."""
        # Never ask the LLM to synthesize missing/failed live data
        if plan.intent == "trending" and gathered_data.get("trending", {}).get("error"):
            err = gathered_data["trending"]["error"]
            self.log("Skipping LLM synthesis because live trending data returned an error.")
            return f"""# ⚠️ MarketBuddy: Unable to Load Live Trending Stocks

**Reason:** {err}

Please check your IndianAPI key, quota, or endpoint status and try again.
"""

        if plan.intent == "news" and gathered_data.get("news", {}).get("error"):
            err = gathered_data["news"]["error"]
            self.log("Skipping LLM synthesis because live news returned an error.")
            return f"""# ⚠️ MarketBuddy: Unable to Load Live Market News

**Reason:** {err}

Please check your IndianAPI key, quota, or network connection and try again.
"""

        if plan.intent == "stock_analysis" and gathered_data.get("stock", {}).get("error"):
            err = gathered_data["stock"]["error"]
            self.log("Skipping LLM synthesis because live stock data returned an error.")
            msg = f"""# ⚠️ MarketBuddy: Unable to Load Live Stock Data

**Reason:** {err}

No simulated or placeholder prices were shown. Please check the stock symbol (e.g. `TMPV`, `LT`, `TCS`) and your IndianAPI key.
"""
            news_items = gathered_data.get("news", {}).get("items", [])
            if news_items:
                news_lines = [f"- **{a['title']}** *({a.get('publisher')})*" for a in news_items[:3]]
                msg += "\n## Live News Headlines Retrieved\n" + "\n".join(news_lines) + "\n"
            return msg

        if plan.intent == "comparison" and "comparison" in gathered_data:
            valid_comp = [s for s in gathered_data["comparison"] if not s.get("error")]
            failed_comp = [s for s in gathered_data["comparison"] if s.get("error")]
            if not valid_comp:
                errs = "\n".join(f"- **{s.get('company_name', 'Stock')}**: {s['error']}" for s in failed_comp)
                self.log("Skipping LLM synthesis because all live comparison lookups failed.")
                return f"""# ⚠️ MarketBuddy: Unable to Load Live Comparison Data

{errs}

No simulated or placeholder prices were shown. Please verify your IndianAPI key and stock symbols.
"""

        if self.client:
            # Exclude failed items from LLM context so it never hallucinates missing values
            llm_data = dict(gathered_data)
            if plan.intent == "comparison" and "comparison" in llm_data:
                llm_data["comparison"] = [s for s in llm_data["comparison"] if not s.get("error")]
            if plan.intent == "stock_analysis" and llm_data.get("news", {}).get("error"):
                llm_data.pop("news", None)

            prompt = f"""You are MarketBuddy's Senior Indian Equity Research Coordinator.
Synthesize the structured data gathered by the specialized agents into a clean, insightful Indian Market Report.
User Query: "{plan.query}"
Intent: {plan.intent}
Triggered Agents: {plan.agents_required}

Gathered Structured Data:
{json.dumps(llm_data, indent=2)}

Guidelines:
- If 'NewsAgent' was NOT run (user asked for no news), do NOT fabricate or include any news section! Focus 100% on stock price, metrics, valuation, and 52-week boundaries.
- If intent is 'trending', highlight top NSE/BSE movers, momentum drivers, and sector themes.
- If intent is 'comparison', highlight differences in valuation, price performance, and strengths.
- Output clean GitHub Markdown. Do not fabricate figures.
"""
            messages = [
                {"role": "system", "content": "You are a professional Indian equity research analyst."},
                {"role": "user", "content": prompt},
            ]
            content, used_model = call_groq_with_recovery(self.client, messages, preferred_model=self.model, temperature=0.3)
            if content:
                self.log(f"Successfully synthesized research report using '{used_model}'.")
                return content

        # Deterministic Algorithmic Synthesis Fallback
        self.log("Using algorithmic report synthesis.")
        if plan.intent == "trending" and "trending" in gathered_data:
            items = gathered_data["trending"].get("items", [])
            lines = []
            for it in items:
                price_str = f"₹{it['price']:,.2f}" if it.get("price") is not None else "N/A"
                pct_str = f"{it['change_pct']:+.2f}%" if it.get("change_pct") is not None else "N/A"
                chg_str = f" ({it['change']:+.2f})" if it.get("change") is not None else ""
                lines.append(f"- **{it['name']}**: {price_str}{chg_str} | {pct_str} [{it.get('trend_type')}]")
            return f"""# 🔥 MarketBuddy: Top Trending Stocks on NSE & BSE

### Market Status: **{gathered_data['trending'].get('market_status', 'Active')}**
The following Indian equities are exhibiting high market interest and volume today:

{chr(10).join(lines) if lines else "- No trending data currently available."}

---
*Data retrieved via IndianAPI `/trending`.*
"""
        elif plan.intent == "news" and "news" in gathered_data:
            articles = gathered_data["news"].get("items", [])
            lines = [f"- **{a['title']}** *({a.get('publisher')})*\n  {a.get('summary', '')}" for a in articles]
            return f"""# 📰 MarketBuddy: Latest Indian Stock Market News

### Overall Market Sentiment: **{gathered_data['news'].get('overall_sentiment', 'Active')}**

{chr(10).join(lines) if lines else "- No news items available."}

---
*News retrieved via IndianAPI `/news`.*
"""
        elif plan.intent == "comparison" and "comparison" in gathered_data:
            stocks = gathered_data["comparison"]
            lines = []
            for s in stocks:
                if s.get("error"):
                    lines.append(f"### {s.get('company_name', 'Stock')}\n- **Error:** {s['error']}")
                else:
                    price_str = f"₹{s['current_price']:,.2f}" if s.get("current_price") is not None else "N/A"
                    lines.append(f"### {s['company_name']} ({s.get('symbol')})\n- **Price:** {price_str} ({s.get('day_change_pct', 0):+.2f}%)\n- **Trailing P/E:** {s.get('pe_ratio') or 'N/A'}\n- **Market Cap:** {s.get('market_cap', 'N/A')}\n- **52W Range:** ₹{s.get('low_52w')} – ₹{s.get('high_52w')}")
            return f"""# ⚖️ MarketBuddy: Stock Comparison

{chr(10).join(lines)}

---
*Data retrieved via IndianAPI `/stock`.*
"""
        else:
            stock = gathered_data.get("stock", {})
            news = gathered_data.get("news", {})
            has_news = bool(news and news.get("items"))
            price_str = f"₹{stock['current_price']:,.2f}" if stock.get("current_price") is not None else "N/A"

            report = f"""# 📊 MarketBuddy Stock Snapshot: {stock.get('company_name', 'Company')}

## 1. Live Market & Valuation Data
- **Current Trading Price:** {price_str} ({stock.get('day_change_pct', 0):+.2f}%)
- **52-Week Range:** ₹{stock.get('low_52w')} – ₹{stock.get('high_52w')}
- **Valuation Multiple (P/E):** {stock.get('pe_ratio') or 'N/A'}
- **Estimated Market Cap:** {stock.get('market_cap', 'N/A')}
- **Sector:** {stock.get('sector', 'Indian Equities')}
"""
            if has_news:
                news_lines = [f"- **{a['title']}** *({a.get('publisher')})*" for a in news.get("items", [])[:3]]
                report += f"""
## 2. Recent Market Headlines & Sentiment
{chr(10).join(news_lines)}
"""
            elif news and news.get("error"):
                report += f"""
## 2. Recent Market Headlines
- *Could not retrieve live news:* {news['error']}
"""
            report += f"""
## {'3' if (has_news or (news and news.get('error'))) else '2'}. Summary
{stock.get('company_name', 'The company')} is currently trading at **{price_str}** with day change of **{stock.get('day_change_pct', 0):+.2f}%**.
"""
            return report

    def execute_plan(self, plan: AgentPlan) -> Dict[str, Any]:
        """Dispatches work to the required simple agents and returns combined results."""
        self.log(f"=== Starting MarketBuddy Workflow ({plan.intent}) ===")
        results: Dict[str, Any] = {"plan": plan.model_dump()}

        # Case 1: Trending
        if "TrendingAgent" in plan.agents_required:
            trending_res = self.trending_agent.run()
            results["trending"] = trending_res

        # Case 2: Comparison
        elif plan.intent == "comparison":
            comp_list = []
            for name in plan.company_names:
                s_res = self.stock_agent.run(name)
                comp_list.append(s_res)
            results["comparison"] = comp_list

        # Case 3: Stock Analysis
        else:
            target = plan.company_names[0] if plan.company_names else None
            stock_raw = None
            if "StockDataAgent" in plan.agents_required and target:
                stock_res = self.stock_agent.run(target)
                results["stock"] = stock_res
                stock_raw = stock_res.get("raw_data")

            # Only run NewsAgent if explicitly in agents_required (NOT negated by user)
            if "NewsAgent" in plan.agents_required:
                news_res = self.news_agent.run(company_name=target, stock_raw_data=stock_raw)
                results["news"] = news_res

        # Synthesize final report
        self.log("All agent data gathered. Sending to LLM for synthesis...")
        report = self.synthesize_report(results, plan)
        results["final_report"] = report
        self.log("=== MarketBuddy Workflow Completed ===")
        return results
