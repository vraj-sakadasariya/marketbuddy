"""
Base Agent class for MarketBuddy.
Provides ANSI colored logging in terminal and live streaming logs for Streamlit UI.
"""
from datetime import datetime
from typing import List, Dict, Any, Callable, Optional


class Agent:
    """
    Abstract superclass for all MarketBuddy agents.
    """
    # Foreground terminal ANSI colors
    CYAN = "\033[36m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    MAGENTA = "\033[35m"
    WHITE = "\033[37m"
    RESET = "\033[0m"

    name: str = "BaseAgent"
    color: str = WHITE
    hex_color: str = "#94A3B8"

    _execution_logs: List[Dict[str, Any]] = []
    _log_listener: Optional[Callable[[Dict[str, Any]], None]] = None

    @classmethod
    def clear_logs(cls):
        """Clears logged activity for a new analysis run."""
        cls._execution_logs = []

    @classmethod
    def get_logs(cls) -> List[Dict[str, Any]]:
        """Returns the list of execution log entries."""
        return list(cls._execution_logs)

    @classmethod
    def set_listener(cls, callback: Optional[Callable[[Dict[str, Any]], None]]):
        """Sets a live listener for streaming agent logs to Streamlit."""
        cls._log_listener = callback

    def log(self, message: str):
        """Log message with agent name and unique color tag."""
        prefix = f"{self.color}[{self.name}]{self.RESET}"
        print(f"{prefix} {message}")

        timestamp = datetime.now().strftime("%H:%M:%S")
        entry = {
            "time": timestamp,
            "agent": self.name,
            "color": self.hex_color,
            "message": message,
        }
        Agent._execution_logs.append(entry)

        if Agent._log_listener:
            try:
                Agent._log_listener(entry)
            except Exception:
                pass
