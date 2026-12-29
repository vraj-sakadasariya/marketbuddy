"""
News Agent for MarketBuddy.
Single responsibility: Retrieves company-specific or general Indian market news.
Filters out irrelevant entertainment/lifestyle articles to ensure 100% financial relevance.
"""
from typing import Dict, Any, Optional
from marketbuddy.agents.base import Agent
from marketbuddy.models import NewsResult
from marketbuddy.tools.news_data import fetch_market_news


class NewsAgent(Agent):
    name = "NewsAgent"
    color = Agent.YELLOW
    hex_color = "#FBBF24"  # Amber / Gold

    def __init__(self, api_key: Optional[str] = None, demo_mode: bool = False):
        self.api_key = api_key
        self.demo_mode = demo_mode

    def run(
        self,
        company_name: Optional[str] = None,
        stock_raw_data: Optional[Dict[str, Any]] = None,
        max_items: int = 4,
    ) -> Dict[str, Any]:
        """Fetches financial news tailored to the company or broad Indian market."""
        target_label = f"'{company_name}'" if company_name else "Indian stock market"
        if self.demo_mode:
            self.log(f"[DEMO] Simulating financial headlines for {target_label}...")
        else:
            self.log(f"Retrieving verified financial headlines for {target_label}...")

        result: NewsResult = fetch_market_news(
            company_name=company_name,
            api_key=self.api_key,
            stock_raw_data=stock_raw_data,
            max_items=max_items,
            demo_mode=self.demo_mode,
        )
        if result.error:
            self.log(f"ERROR: {result.error}")
        else:
            self.log(f"Successfully gathered {result.total_articles} verified financial headlines for {target_label}.")
        return result.model_dump()
