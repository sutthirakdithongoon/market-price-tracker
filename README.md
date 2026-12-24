# 📈 Automated Market Price Tracker (End-to-End Data Pipeline)

An automated, multi-source ETL pipeline and interactive Fintech dashboard that tracks daily prices of Gold, Cryptocurrencies, and Foreign Exchange rates (USD/THB, EUR/THB), computes technical indicators via SQL Views, enforces automated data quality checks, and sends volatility alerts.

🔗 **Live Dashboard:** [Open Live Dashboard](https://market-price-tracker-ustc35d6utvwduqmugiv2h.streamlit.app/)

![Dashboard Preview](assets/dashboard.png)

---

## 🏗️ Architecture & Data Flow

```text
[Binance Public API] + [Frankfurter Forex API]
                     │
                     ▼  (Python: requests + psycopg2)
         [ETL Pipeline: src/etl.py]
       • Idempotent Upsert (ON CONFLICT)
                     │
                     ▼
     [Neon Cloud PostgreSQL Database]
       • Tables: assets, price_history
       • Views: vw_daily_price_analytics, vw_latest_market_summary
                     │
       ┌─────────────┴─────────────┐
       ▼                           ▼
[Data Quality Checks]      [Discord Webhook Alerts]
(4 Automated Rules)        (Flags ±2% Daily Moves)
       │
       ▼  (Scheduled Daily 08:00 ICT via GitHub Actions)
[Streamlit Cloud Interactive Dashboard (Plotly)]
```

---

## 🛠️ Tech Stack

- **Language & ETL:** Python 3.11 (`requests`, `pandas`, `psycopg2-binary`, `python-dotenv`)
- **Database & SQL Analytics:** PostgreSQL on Neon Cloud (CTEs, `JOIN`, Window Functions: `LAG`, `AVG OVER`, `ROW_NUMBER`)
- **Orchestration & CI/CD:** GitHub Actions (Cron schedule daily at 08:00 ICT + manual trigger)
- **Data Visualization:** Streamlit & Plotly (Deployed on Streamlit Community Cloud)
- **Alerting:** Discord Webhook API

---

## ✨ Key Engineering Highlights

- **Multi-Source REST API Ingestion:** Replaced unstable scraping libraries with direct Public REST API calls (Binance Vision & Frankfurter) with timeout and HTTP error handling.
- **Idempotent Data Loading:** Implemented PostgreSQL `INSERT ... ON CONFLICT (symbol, trade_date) DO UPDATE` to guarantee zero duplicate records even when pipelines are re-run.
- **SQL Analytics Layer:** Built reusable SQL Views using CTEs and Window Functions to calculate daily percentage change (`LAG`), 7-day moving average (`AVG OVER`), 30-day High/Low, and automated trend signals (`Above/Below 7D Avg`).
- **Automated Data Quality Checks:** Validates 4 rules after every load (no null/negative prices, no duplicates, asset completeness, and data freshness within 5 days) before triggering alerts.
- **Secure Credential Management:** Zero hardcoded credentials; managed via `.env` locally, GitHub Actions Secrets for automation, and Streamlit Secrets in production.

---

## 📁 Project Structure

```text
market-price-tracker/
├── .github/workflows/daily_etl.yml   # Daily automated schedule (08:00 ICT)
├── .streamlit/config.toml            # Dark mode theme configuration
├── assets/dashboard.png              # Dashboard preview screenshot
├── sql/
│   ├── init_db.sql                   # Schema & table definitions
│   └── analytics_views.sql           # SQL Views (Window Functions & CTEs)
├── src/
│   ├── etl.py                        # Main ETL orchestrator
│   ├── quality_checks.py             # Automated 4-point data validation
│   └── alerts.py                     # Daily summary & volatility alerts
├── app.py                            # Interactive Streamlit dashboard
└── requirements.txt                  # Python dependencies
```

---

## 🚀 Run Locally

```bash
# 1. Clone the repository
git clone https://github.com/YOUR_GITHUB_USERNAME/market-price-tracker.git
cd market-price-tracker

# 2. Install dependencies
python -m pip install -r requirements.txt

# 3. Configure environment variables
# Create a .env file with:
# DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
# DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/... (optional)

# 4. Run ETL pipeline & quality checks
python src/etl.py

# 5. Launch dashboard
python -m streamlit run app.py
```
