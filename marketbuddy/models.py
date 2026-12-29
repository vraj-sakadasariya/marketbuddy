"""
Pydantic Data Models for MarketBuddy.
Standardizes data passing between IndianAPI, Agents, and Streamlit UI.
"""
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class StockDataResult(BaseModel):
    """Structured data returned by Stock Data Agent via GET /stock."""
    company_name: str
    symbol: Optional[str] = None
    current_price: Optional[float] = 0.0
    nse_price: Optional[float] = None
    bse_price: Optional[float] = None
    day_change: Optional[float] = 0.0
    day_change_pct: Optional[float] = 0.0
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    pe_ratio: Optional[float] = None
    market_cap: Optional[str] = None
    sector: Optional[str] = None
    raw_data: Dict[str, Any] = Field(default_factory=dict)
    is_demo: bool = False
    error: Optional[str] = None


class NewsItem(BaseModel):
    """Single Indian market news article."""
    title: str
    publisher: Optional[str] = "Market Wire"
    published_at: Optional[str] = None
    link: Optional[str] = None
    summary: Optional[str] = None


class NewsResult(BaseModel):
    """Structured data returned by News Agent via GET /news."""
    total_articles: int = 0
    items: List[NewsItem] = Field(default_factory=list)
    overall_sentiment: Optional[str] = "Neutral"
    is_demo: bool = False
    error: Optional[str] = None


class TrendingItem(BaseModel):
    """Single trending stock returned via GET /trending."""
    name: str
    symbol: Optional[str] = None
    price: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    exchange: Optional[str] = None
    trend_type: Optional[str] = "Top Mover"  # e.g. Top Gainer, Top Loser


class TrendingResult(BaseModel):
    """Structured data returned by Trending Agent via GET /trending."""
    total_trending: int = 0
    items: List[TrendingItem] = Field(default_factory=list)
    market_status: Optional[str] = "Active"
    is_demo: bool = False
    error: Optional[str] = None


class AgentPlan(BaseModel):
    """Coordinator Agent's execution plan."""
    query: str
    intent: str  # 'stock_analysis', 'trending', 'news', 'comparison'
    company_names: List[str] = Field(default_factory=list)
    agents_required: List[str] = Field(default_factory=list)
    rationale: str = ""
