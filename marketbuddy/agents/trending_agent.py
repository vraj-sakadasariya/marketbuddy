"""
Trending Agent for MarketBuddy.
Single responsibility: Retrieves top trending stocks via IndianAPI GET /trending.
"""
from typing import Dict, Any, Optional
from marketbuddy.agents.base import Agent
from marketbuddy.models import TrendingResult
from marketbuddy.tools.trending_data import fetch_trending_stocks


class TrendingAgent(Agent):
    name = "TrendingAgent"
    color = Agent.GREEN
    hex_color = "#34D399"  # Mint / Emerald Green

    def __init__(self, api_key: Optional[str] = None, demo_mode: bool = False):
        self.api_key = api_key
        self.demo_mode = demo_mode

    def run(self, max_items: int = 6) -> Dict[str, Any]:
        """Fetches top trending stocks on NSE/BSE."""
        if self.demo_mode:
            self.log("[DEMO] Simulating trending stocks and market movers (/trending)...")
        else:
            self.log("Retrieving live trending stocks and market movers via IndianAPI /trending...")
        result: TrendingResult = fetch_trending_stocks(api_key=self.api_key, max_items=max_items, demo_mode=self.demo_mode)
        if result.error:
            self.log(f"ERROR: {result.error}")
        else:
            self.log(f"Successfully retrieved {result.total_trending} trending stocks ({result.market_status}).")
        return result.model_dump()
