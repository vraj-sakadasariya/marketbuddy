# 🇮🇳 MarketBuddy: Indian Stock Market Multi-Agent AI Assistant
# optional add : /statement ,/stock_target_price,/ipo

MarketBuddy is a lightweight, multi-agent AI stock research assistant specifically built for the **Indian stock market (NSE & BSE)** using **IndianAPI** (`stock.indianapi.in`) and **Groq LLM**.

---

## 🚀 Key Features

* **1 Coordinator + 3 Simple Single-Endpoint Agents:**
  * **🧠 Coordinator Agent:** Understands natural language queries, routes tasks, and synthesizes reports with Groq LLM.
  * **📈 Stock Data Agent:** Retrieves real-time stock price, 52W range, and P/E ratio in 1 call via `GET /stock?name=...`.
  * **📰 News Agent:** Retrieves latest Indian stock market news via `GET /news`.
  * **🔥 Trending Agent:** Fetches top trending stocks and volume movers on NSE/BSE via `GET /trending`.
* **Zero Clutter:** No complex API chaining — each agent has 1 simple responsibility.
* **Modern Streamlit Dashboard:** Live orchestration status cards, active agent ticker, and real-time ANSI colored terminal console.
* **Dual Execution:** Run via interactive web dashboard (`app.py`) or step-by-step Jupyter Notebook (`MarketBuddy.ipynb`).

---

## 🔑 API Key Setup

1. **IndianAPI Key:**
   * Get your key from [https://indianapi.in/indian-stock-market](https://indianapi.in/indian-stock-market)
   * Enter it in the Streamlit sidebar or set in your environment:
     ```bash
     export INDIAN_API_KEY="your_indian_api_key_here"
     ```

2. **Groq API Key:**
   * Get your free API key from [https://console.groq.com/keys](https://console.groq.com/keys)
   * Enter it in the Streamlit sidebar or set in your environment:
     ```bash
     export GROQ_API_KEY="your_groq_api_key_here"
     ```

---

## 💻 Running the Project

### 1. Web Dashboard (Streamlit)
```powershell
cd marketbuddy
streamlit run app.py
```
Open [http://localhost:8501](http://localhost:8501) in your browser.

### 2. Standalone Jupyter Notebook
Open `MarketBuddy.ipynb` in VS Code or JupyterLab and run all cells sequentially.
