"""
Stock Data Tool for MarketBuddy.
Fetches stock price and key financial metrics via IndianAPI GET /stock.
Robustly parses nested exchange dictionaries like currentPrice: {"BSE": "...", "NSE": "..."}.
Never silently substitutes fake mock data in live mode.
"""
import requests
from typing import Any, Optional
from marketbuddy.config import INDIAN_API_KEY, INDIAN_API_BASE_URL
from marketbuddy.models import StockDataResult


def _extract_price(val: Any) -> float:
    """Safely extracts a float price whether val is a dict {'NSE': ..., 'BSE': ...}, string, or number."""
    if val is None:
        return 0.0
    if isinstance(val, dict):
        p = val.get("NSE") or val.get("nse") or val.get("BSE") or val.get("bse")
        if p is None and len(val) > 0:
            p = next(iter(val.values()), 0.0)
        return _extract_price(p)
    try:
        clean_str = str(val).replace(",", "").replace("₹", "").strip()
        return float(clean_str)
    except Exception:
        return 0.0


def _extract_float(val: Any) -> Optional[float]:
    """Safely converts string, number, or exchange dict to a float."""
    if val is None or val == "":
        return None
    if isinstance(val, dict):
        p = val.get("NSE") or val.get("nse") or val.get("BSE") or val.get("bse")
        if p is None and len(val) > 0:
            p = next(iter(val.values()), None)
        return _extract_float(p)
    try:
        clean_str = str(val).replace(",", "").replace("%", "").replace("₹", "").replace("+", "").strip()
        return float(clean_str)
    except Exception:
        return None


def fetch_stock_data(company_name: str, api_key: Optional[str] = None, demo_mode: bool = False) -> StockDataResult:
    """
    Fetches real-time stock details for an Indian company from IndianAPI /stock.
    In live mode (demo_mode=False), returns an explicit error instead of fake data on failure.
    In demo mode (demo_mode=True), skips live API calls and returns simulated data.
    """
    if demo_mode:
        clean_name = company_name.upper().strip()
        mock_profiles = {
            "TATA CONSULTANCY": {"name": "Tata Consultancy Services Ltd", "sym": "TCS", "price": 2460.00, "chg": 14.50, "chg_pct": 0.59, "pe": 26.8, "h52": 4585.0, "l52": 2350.0, "mcap": "₹9.1 Lakh Cr"},
            "TCS": {"name": "Tata Consultancy Services Ltd", "sym": "TCS", "price": 2460.00, "chg": 14.50, "chg_pct": 0.59, "pe": 26.8, "h52": 4585.0, "l52": 2350.0, "mcap": "₹9.1 Lakh Cr"},
            "RELIANCE": {"name": "Reliance Industries Limited", "sym": "RELIANCE", "price": 2980.00, "chg": -12.40, "chg_pct": -0.41, "pe": 26.8, "h52": 3217.0, "l52": 2220.0, "mcap": "₹20.1 Lakh Cr"},
            "JIO": {"name": "Reliance Industries (Jio Platforms)", "sym": "RELIANCE", "price": 2980.00, "chg": 18.50, "chg_pct": 0.62, "pe": 26.8, "h52": 3217.0, "l52": 2220.0, "mcap": "₹20.1 Lakh Cr"},
            "INFY": {"name": "Infosys Limited", "sym": "INFY", "price": 1890.25, "chg": 15.60, "chg_pct": 0.83, "pe": 25.1, "h52": 1990.0, "l52": 1358.0, "mcap": "₹7.8 Lakh Cr"},
            "INFOSYS": {"name": "Infosys Limited", "sym": "INFY", "price": 1890.25, "chg": 15.60, "chg_pct": 0.83, "pe": 25.1, "h52": 1990.0, "l52": 1358.0, "mcap": "₹7.8 Lakh Cr"},
            "TATA MOTORS": {"name": "Tata Motors Limited", "sym": "TATAMOTORS", "price": 975.40, "chg": -8.10, "chg_pct": -0.82, "pe": 10.5, "h52": 1179.0, "l52": 665.0, "mcap": "₹3.6 Lakh Cr"},
            "BHEL": {"name": "Bharat Heavy Electricals Ltd", "sym": "BHEL", "price": 265.80, "chg": 4.30, "chg_pct": 1.64, "pe": 38.2, "h52": 335.0, "l52": 115.0, "mcap": "₹92,500 Cr"},
        }

        matched = None
        for k, v in mock_profiles.items():
            if k in clean_name:
                matched = v
                break

        if not matched:
            matched = {
                "name": f"{company_name.title()} Ltd",
                "sym": company_name.upper()[:6],
                "price": 1450.00,
                "chg": 12.50,
                "chg_pct": 0.87,
                "pe": 22.5,
                "h52": 1650.0,
                "l52": 1120.0,
                "mcap": "₹45,000 Cr",
            }

        return StockDataResult(
            company_name=matched["name"],
            symbol=matched["sym"],
            current_price=matched["price"],
            nse_price=matched["price"],
            bse_price=matched["price"],
            day_change=matched["chg"],
            day_change_pct=matched["chg_pct"],
            high_52w=matched["h52"],
            low_52w=matched["l52"],
            pe_ratio=matched["pe"],
            market_cap=matched["mcap"],
            sector="Indian Equity (Demo)",
            raw_data={"source": "simulation", "note": "Demo mode simulation (no live API call)."},
            is_demo=True,
        )

    active_key = (api_key or INDIAN_API_KEY or "").strip()
    if not active_key:
        return StockDataResult(
            company_name=company_name,
            symbol=company_name.upper(),
            current_price=None,
            is_demo=False,
            error="Missing IndianAPI key. Please enter your key in the sidebar.",
        )

    url = f"{INDIAN_API_BASE_URL}/stock"
    headers = {"x-api-key": active_key}
    params = {"name": company_name.strip()}

    try:
        resp = requests.get(url, headers=headers, params=params, timeout=12)
    except Exception as exc:
        return StockDataResult(
            company_name=company_name,
            symbol=company_name.upper(),
            current_price=None,
            is_demo=False,
            error=f"Network error calling IndianAPI /stock for '{company_name}': {exc}",
        )

    if resp.status_code != 200:
        snippet = (resp.text or "").strip()[:180]
        return StockDataResult(
            company_name=company_name,
            symbol=company_name.upper(),
            current_price=None,
            is_demo=False,
            error=f"IndianAPI /stock returned HTTP {resp.status_code} for '{company_name}': {snippet}",
        )

    try:
        data = resp.json()
    except Exception as exc:
        return StockDataResult(
            company_name=company_name,
            symbol=company_name.upper(),
            current_price=None,
            is_demo=False,
            error=f"Invalid JSON received from IndianAPI /stock for '{company_name}': {exc}",
        )

    if not isinstance(data, dict) or not data:
        return StockDataResult(
            company_name=company_name,
            symbol=company_name.upper(),
            current_price=None,
            is_demo=False,
            error=f"Empty or unexpected response from IndianAPI /stock for '{company_name}'.",
        )

    # 1. Parse current price from dict {'NSE': ..., 'BSE': ...} or flat number
    raw_price_obj = data.get("currentPrice") or data.get("price") or data.get("current_price")
    nse_p = None
    bse_p = None
    if isinstance(raw_price_obj, dict):
        nse_p = _extract_float(raw_price_obj.get("NSE") or raw_price_obj.get("nse"))
        bse_p = _extract_float(raw_price_obj.get("BSE") or raw_price_obj.get("bse"))

    main_price = nse_p if nse_p is not None else (bse_p if bse_p is not None else _extract_float(raw_price_obj))

    if main_price is None:
        keys_info = list(data.keys())[:10]
        return StockDataResult(
            company_name=str(data.get("companyName") or company_name),
            symbol=str(data.get("tickerId") or data.get("symbol") or company_name.upper()),
            current_price=None,
            raw_data=data,
            is_demo=False,
            error=f"Could not find a valid stock price for '{company_name}' in IndianAPI /stock response (keys: {keys_info}).",
        )

    # 2. Parse percentage change and day change
    pct_chg = _extract_float(
        data.get("percentChange")
        or data.get("percent_change")
        or data.get("changePercent")
        or data.get("dayChangePercent")
        or data.get("pChange")
    ) or 0.0

    chg = _extract_float(
        data.get("netChange")
        or data.get("net_change")
        or data.get("change")
        or data.get("dayChange")
    )
    if chg is None and main_price and pct_chg:
        chg = round(main_price * (pct_chg / 100.0), 2)

    # 3. Parse 52-week High & Low
    h52 = _extract_float(data.get("yearHigh") or data.get("high52") or data.get("52WeekHigh") or data.get("high_52w"))
    l52 = _extract_float(data.get("yearLow") or data.get("low52") or data.get("52WeekLow") or data.get("low_52w"))

    # 4. Parse Valuation (P/E) & Market Cap
    pe = _extract_float(
        data.get("pe")
        or data.get("peRatio")
        or data.get("pe_ratio")
        or (data.get("ratios", {}).get("pe") if isinstance(data.get("ratios"), dict) else None)
    )
    mcap = str(data.get("marketCap") or data.get("market_cap") or "N/A")
    sym = str(data.get("tickerId") or data.get("symbol") or data.get("ticker") or company_name.upper())
    comp_name = str(data.get("companyName") or company_name)
    sec = str(data.get("industry") or data.get("sector") or "Indian Equity")

    return StockDataResult(
        company_name=comp_name,
        symbol=sym,
        current_price=main_price,
        nse_price=nse_p,
        bse_price=bse_p,
        day_change=chg or 0.0,
        day_change_pct=pct_chg,
        high_52w=h52,
        low_52w=l52,
        pe_ratio=pe,
        market_cap=mcap,
        sector=sec,
        raw_data=data,
        is_demo=False,
    )
