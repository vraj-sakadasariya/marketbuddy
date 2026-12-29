"""
News Tool for MarketBuddy.
Fetches Indian stock market news via IndianAPI GET /news with company-specific filtering.
Falls back to live Google News RSS only for real company-specific financial articles.
Never silently substitutes fake mock headlines in live mode.
"""
import requests
import feedparser
from typing import Optional, Dict, Any, List
from marketbuddy.config import INDIAN_API_KEY, INDIAN_API_BASE_URL
from marketbuddy.models import NewsResult, NewsItem


def fetch_market_news(
    company_name: Optional[str] = None,
    api_key: Optional[str] = None,
    stock_raw_data: Optional[Dict[str, Any]] = None,
    max_items: int = 4,
    demo_mode: bool = False,
) -> NewsResult:
    """
    Fetches company-specific news for an Indian stock or broad Indian market news.
    In live mode (demo_mode=False), returns an explicit error instead of fake headlines if all live sources fail.
    In demo mode (demo_mode=True), skips live API and RSS calls and returns simulated headlines.
    """
    if demo_mode:
        mock_news = [
            NewsItem(
                title=f"{company_name or 'Indian Markets'}: Institutional buying and quarterly earnings drive trading sentiment",
                publisher="LiveMint (Demo)",
                published_at="Today",
                summary=f"Demo headline showing how MarketBuddy presents news for {company_name or 'Indian equities'}.",
            ),
            NewsItem(
                title="Nifty 50 and Sensex maintain positive momentum supported by robust domestic liquidity",
                publisher="Economic Times (Demo)",
                published_at="Today",
                summary="Demo macro headline (no live API or RSS call was made).",
            ),
        ]
        return NewsResult(
            total_articles=len(mock_news[:max_items]),
            items=mock_news[:max_items],
            overall_sentiment="Demo Simulation",
            is_demo=True,
        )

    active_key = (api_key or INDIAN_API_KEY or "").strip()
    items: List[NewsItem] = []
    errors: List[str] = []

    # 1. Check if the live /stock response already bundled company-specific 'recentNews'
    if stock_raw_data and isinstance(stock_raw_data, dict):
        raw_stock_news = stock_raw_data.get("recentNews") or stock_raw_data.get("news") or []
        if isinstance(raw_stock_news, list) and len(raw_stock_news) > 0:
            for a in raw_stock_news[:max_items]:
                if not isinstance(a, dict):
                    continue
                items.append(NewsItem(
                    title=a.get("title") or a.get("headline") or "Company Update",
                    publisher=a.get("source") or a.get("publisher") or "Market Wire",
                    published_at=a.get("date") or a.get("pubDate") or a.get("time"),
                    link=a.get("url") or a.get("link"),
                    summary=a.get("description") or a.get("summary"),
                ))
            if items:
                return NewsResult(total_articles=len(items), items=items, overall_sentiment="Active", is_demo=False)

    # 2. Query IndianAPI GET /news (passing query if company specified)
    if active_key:
        try:
            url = f"{INDIAN_API_BASE_URL}/news"
            headers = {"x-api-key": active_key}
            params = {"query": company_name.strip()} if company_name else {}
            resp = requests.get(url, headers=headers, params=params, timeout=12)

            if resp.status_code == 200:
                data = resp.json()
                raw_articles = data if isinstance(data, list) else (data.get("news") or data.get("articles") or [])

                # Filter articles if company_name was requested so unrelated entertainment/local news is discarded
                search_terms = []
                if company_name:
                    search_terms = [t.upper() for t in company_name.split() if len(t) >= 2]

                for a in raw_articles:
                    if not isinstance(a, dict):
                        continue
                    t = a.get("title") or a.get("headline") or ""
                    s = a.get("description") or a.get("summary") or ""
                    combined = f"{t} {s}".upper()

                    if search_terms:
                        is_relevant = any(term in combined for term in search_terms) or any(
                            k in combined for k in ["NIFTY", "SENSEX", "STOCK", "SHARE", "QUARTER", "PROFIT", "REVENUE"]
                        )
                        if not is_relevant:
                            continue

                    items.append(NewsItem(
                        title=t,
                        publisher=a.get("source") or a.get("publisher") or "NDTV Profit",
                        published_at=a.get("date") or a.get("pubDate") or a.get("time"),
                        link=a.get("url") or a.get("link"),
                        summary=s,
                    ))
                    if len(items) >= max_items:
                        break

                if items:
                    return NewsResult(total_articles=len(items), items=items, overall_sentiment="Live / Active", is_demo=False)
                else:
                    errors.append("IndianAPI /news returned no matching financial headlines.")
            else:
                snippet = (resp.text or "").strip()[:140]
                errors.append(f"IndianAPI /news returned HTTP {resp.status_code}: {snippet}")
        except Exception as exc:
            errors.append(f"IndianAPI /news error: {exc}")
    else:
        errors.append("Missing IndianAPI key.")

    # 3. Live fallback via Google News RSS (real live financial news, NOT mock data)
    if company_name:
        try:
            clean_q = f"{company_name} stock NSE BSE"
            rss_url = f"https://news.google.com/rss/search?q={clean_q.replace(' ', '+')}&hl=en-IN&gl=IN&ceid=IN:en"
            feed = feedparser.parse(rss_url)
            for entry in feed.entries[:max_items]:
                pub = entry.get("source", {}).get("title") or "Google News"
                items.append(NewsItem(
                    title=entry.title,
                    publisher=pub,
                    published_at=entry.get("published", "Recent"),
                    link=entry.get("link"),
                    summary=f"Live headline from {pub} regarding {company_name}.",
                ))
            if items:
                return NewsResult(total_articles=len(items), items=items, overall_sentiment="Live (Google News RSS)", is_demo=False)
            errors.append(f"Google News RSS returned no headlines for '{company_name}'.")
        except Exception as exc:
            errors.append(f"Google News RSS error: {exc}")

    return NewsResult(
        total_articles=0,
        items=[],
        overall_sentiment="Unavailable",
        is_demo=False,
        error=" | ".join(errors) if errors else "No live financial news could be retrieved.",
    )
