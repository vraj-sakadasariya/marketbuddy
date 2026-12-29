# =============================================================================
# MarketBuddy - Configuration File
# Indian Stock Market Multi-Agent AI Assistant
# =============================================================================
import os

# -----------------------------------------------------------------------------
# <<< 1. INDIAN API KEY CONFIGURATION >>>
# Get your API key from: https://indianapi.in/indian-stock-market
# Paste your key below or set in your environment as INDIAN_API_KEY
# -----------------------------------------------------------------------------
INDIAN_API_KEY = os.environ.get("INDIAN_API_KEY", "").strip()
INDIAN_API_BASE_URL = "https://stock.indianapi.in"

# -----------------------------------------------------------------------------
# <<< 2. GROQ API KEY CONFIGURATION >>>
# Get your free Groq API key from: https://console.groq.com/keys
# Paste your key below or set in your environment as GROQ_API_KEY
# -----------------------------------------------------------------------------
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()

# Recommended high-speed models on Groq
DEFAULT_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
BACKUP_MODEL = os.environ.get("GROQ_BACKUP_MODEL", "openai/gpt-oss-120b")

POPULAR_GROQ_MODELS = [
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "qwen/qwen3.8-27b",
    "allam-2-7b",
]


def call_groq_with_recovery(client, messages: list, preferred_model: str = None, temperature: float = 0.2, json_mode: bool = False):
    """
    Executes a Groq chat completion with automatic model discovery and recovery.
    Prevents 404 (model_not_found) errors by dynamically finding active chat models.
    """
    if not client:
        return None, None

    excluded_keywords = ["whisper", "guard", "orpheus", "canopylabs"]

    raw_candidates = []
    if preferred_model:
        raw_candidates.append(preferred_model)

    try:
        live_models = [m.id for m in client.models.list().data if getattr(m, "active", True)]
        chat_live = [m for m in live_models if not any(k in m.lower() for k in excluded_keywords)]
        priority_keywords = ["120b", "20b", "27b", "7b", "chat", "versatile"]
        sorted_live = sorted(chat_live, key=lambda m: -any(k in m.lower() for k in priority_keywords))
        for m in sorted_live:
            if m not in raw_candidates:
                raw_candidates.append(m)
    except Exception:
        pass

    for fb in POPULAR_GROQ_MODELS:
        if fb not in raw_candidates:
            raw_candidates.append(fb)

    candidates = [c for c in raw_candidates if not any(k in c.lower() for k in excluded_keywords)]

    for candidate in candidates:
        try:
            kwargs = {
                "model": candidate,
                "messages": messages,
                "temperature": temperature,
            }
            if json_mode:
                try:
                    resp = client.chat.completions.create(**kwargs, response_format={"type": "json_object"})
                    return resp.choices[0].message.content.strip(), candidate
                except Exception:
                    pass

            resp = client.chat.completions.create(**kwargs)
            return resp.choices[0].message.content.strip(), candidate
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "model_not_found" in err_str or "does not exist" in err_str:
                continue
            elif "429" in err_str or "rate_limit" in err_str:
                continue
            else:
                continue

    return None, None
