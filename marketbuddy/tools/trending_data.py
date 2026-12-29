"""
Trending Tool for MarketBuddy.
Fetches top trending stocks on NSE/BSE via IndianAPI GET /trending.
Accurately parses IndianAPI's nested `trending_stocks` schema (`top_gainers` / `top_losers`).
Never silently substitutes fake mock data in live mode.
"""
import requests
from typing import Any, List, Optional
from marketbuddy.config import INDIAN_API_KEY, INDIAN_API_BASE_URL
from marketbuddy.models import TrendingResult, TrendingItem


def _parse_float(val: Any) -> Optional[float]:
    """Safely parses strings (with commas, %, +, ₹), numbers, or exchange dicts to float."""
    if val is None or val == "":
        return None
    if isinstance(val, dict):
        nested = val.get("NSE") or val.get("nse") or val.get("BSE") or val.get("bse")
        if nested is None and len(val) > 0:
            nested = next(iter(val.values()), None)
        return _parse_float(nested)
    try:
        cleaned = (
            str(val)
            .replace(",", "")
            .replace("%", "")
            .replace("₹", "")
            .replace("+", "")
            .strip()
        )
        return float(cleaned)
    except Exception:
        return None


def _parse_trending_item(raw: dict, default_type: str = "Top Mover") -> Optional[TrendingItem]:
    """Maps one raw IndianAPI trending entry into a TrendingItem."""
    if not isinstance(raw, dict):
        return None

    name = (
        raw.get("company_name")
        or raw.get("companyName")
        or raw.get("name")
        or raw.get("symbol")
        or raw.get("ticker_id")
        or raw.get("tickerId")
    )
    if not name:
        return None

    price = _parse_float(
        raw.get("price")
        if raw.get("price") is not None
        else (raw.get("currentPrice") or raw.get("current_price") or raw.get("ltp"))
    )
    change = _parse_float(
        raw.get("net_change")
        if raw.get("net_change") is not None
        else (raw.get("change") or raw.get("dayChange"))
    )
    change_pct = _parse_float(
        raw.get("percent_change")
        if raw.get("percent_change") is not None
        else (
            raw.get("p_change")
            or raw.get("percentChange")
            or raw.get("changePercent")
            or raw.get("pChange")
        )
    )
    symbol = raw.get("ticker_id") or raw.get("tickerId") or raw.get("symbol")
    exchange = raw.get("exchange_type") or raw.get("exchange")
    trend_type = raw.get("type") or default_type

    return TrendingItem(
        name=str(name).strip(),
        symbol=str(symbol).strip() if symbol else None,
        price=price,
        change=change,
        change_pct=change_pct,
        exchange=str(exchange).strip() if exchange else None,
        trend_type=str(trend_type).strip(),
    )


def fetch_trending_stocks(api_key: Optional[str] = None, max_items: int = 6, demo_mode: bool = False) -> TrendingResult:
    """
    Fetches trending and top moving stocks in India from IndianAPI /trending.
    In live mode (demo_mode=False), returns an explicit error instead of fake data on failure.
    In demo mode (demo_mode=True), skips live API calls and returns simulated trending stocks.
    """
    if demo_mode:
        mock_trending = [
            TrendingItem(name="Tata Motors Ltd", symbol="TATAMOTORS", price=390.60, change=-4.35, change_pct=-1.10, exchange="NSE", trend_type="Top Loser (Demo)"),
            TrendingItem(name="Bharat Heavy Electricals Ltd", symbol="BHEL", price=455.75, change=2.35, change_pct=0.52, exchange="NSE", trend_type="Top Gainer (Demo)"),
            TrendingItem(name="Reliance Industries Ltd", symbol="RELIANCE", price=1216.30, change=-14.10, change_pct=-1.15, exchange="NSE", trend_type="Heavyweight (Demo)"),
            TrendingItem(name="State Bank of India", symbol="SBIN", price=1083.80, change=-18.00, change_pct=-1.63, exchange="NSE", trend_type="Banking Mover (Demo)"),
            TrendingItem(name="Infosys Ltd", symbol="INFY", price=1082.80, change=-10.50, change_pct=-0.96, exchange="NSE", trend_type="IT Mover (Demo)"),
            TrendingItem(name="Tata Power Company Ltd", symbol="TATAPOWER", price=314.80, change=-2.90, change_pct=-0.91, exchange="NSE", trend_type="Power Mover (Demo)"),
        ]
        return TrendingResult(
            total_trending=len(mock_trending[:max_items]),
            items=mock_trending[:max_items],
            market_status="Demo Simulation",
            is_demo=True,
        )

    active_key = (api_key or INDIAN_API_KEY or "").strip()
    if not active_key:
        return TrendingResult(
            total_trending=0,
            items=[],
            market_status="Unavailable",
            error="Missing IndianAPI key. Please enter your key in the sidebar.",
        )

    url = f"{INDIAN_API_BASE_URL}/trending"
    headers = {"x-api-key": active_key}

    try:
        resp = requests.get(url, headers=headers, timeout=12)
    except Exception as exc:
        return TrendingResult(
            total_trending=0,
            items=[],
            market_status="Unavailable",
            error=f"Network error calling IndianAPI /trending: {exc}",
        )

    if resp.status_code != 200:
        snippet = (resp.text or "").strip()[:180]
        return TrendingResult(
            total_trending=0,
            items=[],
            market_status="Unavailable",
            error=f"IndianAPI /trending returned HTTP {resp.status_code}: {snippet}",
        )

    try:
        data = resp.json()
    except Exception as exc:
        return TrendingResult(
            total_trending=0,
            items=[],
            market_status="Unavailable",
            error=f"Invalid JSON received from IndianAPI /trending: {exc}",
        )

    items: List[TrendingItem] = []

    # 1. Primary IndianAPI schema: {"trending_stocks": {"top_gainers": [...], "top_losers": [...]}}
    if isinstance(data, dict) and isinstance(data.get("trending_stocks"), dict):
        ts = data["trending_stocks"]
        gainers = [
            it for it in (_parse_trending_item(x, "Top Gainer") for x in (ts.get("top_gainers") or []))
            if it is not None
        ]
        losers = [
            it for it in (_parse_trending_item(x, "Top Loser") for x in (ts.get("top_losers") or []))
            if it is not None
        ]

        gainer_quota = (max_items + 1) // 2
        loser_quota = max_items - gainer_quota
        selected_gainers = gainers[:gainer_quota]
        selected_losers = losers[:loser_quota]

        # Backfill if one bucket has fewer entries than its quota
        if len(selected_gainers) < gainer_quota:
            extra = gainer_quota - len(selected_gainers)
            selected_losers = losers[: loser_quota + extra]
        elif len(selected_losers) < loser_quota:
            extra = loser_quota - len(selected_losers)
            selected_gainers = gainers[: gainer_quota + extra]

        items = (selected_gainers + selected_losers)[:max_items]

    # 2. Secondary schemas: flat list or {"trending": [...]} or {"stocks": [...]}
    else:
        raw_list = (
            data
            if isinstance(data, list)
            else (data.get("trending") or data.get("stocks") or []) if isinstance(data, dict) else []
        )
        for raw_entry in raw_list:
            parsed = _parse_trending_item(raw_entry, "Top Mover")
            if parsed is not None:
                items.append(parsed)
                if len(items) >= max_items:
                    break

    if not items:
        keys_info = list(data.keys()) if isinstance(data, dict) else type(data).__name__
        return TrendingResult(
            total_trending=0,
            items=[],
            market_status="Unavailable",
            error=f"No trending stocks could be parsed from IndianAPI /trending response (keys: {keys_info}).",
        )

    return TrendingResult(
        total_trending=len(items),
        items=items,
        market_status="Live (NSE/BSE)",
        is_demo=False,
    )
