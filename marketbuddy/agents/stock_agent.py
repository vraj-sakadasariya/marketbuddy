"""
Stock Data Agent for MarketBuddy.
Single responsibility: Retrieves stock quotes & valuation metrics via IndianAPI GET /stock.
"""
from typing import Dict, Any, Optional
from marketbuddy.agents.base import Agent
from marketbuddy.models import StockDataResult
from marketbuddy.tools.stock_data import fetch_stock_data


class StockDataAgent(Agent):
    name = "StockDataAgent"
    color = Agent.CYAN
    hex_color = "#38BDF8"  # Electric Sky Blue

    def __init__(self, api_key: Optional[str] = None, demo_mode: bool = False):
        self.api_key = api_key
        self.demo_mode = demo_mode

    def run(self, company_name: str) -> Dict[str, Any]:
        """Runs stock data lookup for a company."""
        if self.demo_mode:
            self.log(f"[DEMO] Simulating NSE/BSE stock data for '{company_name}' (/stock)...")
        else:
            self.log(f"Fetching live NSE/BSE stock data for '{company_name}' via IndianAPI /stock...")
        result: StockDataResult = fetch_stock_data(company_name, api_key=self.api_key, demo_mode=self.demo_mode)
        if result.error:
            self.log(f"ERROR: {result.error}")
        else:
            price_str = f"₹{result.current_price:,.2f}" if result.current_price is not None else "N/A"
            self.log(
                f"Retrieved {result.company_name} ({result.symbol}) | Price: {price_str} "
                f"({result.day_change_pct:+.2f}%) | P/E: {result.pe_ratio or 'N/A'}"
            )
        return result.model_dump()
