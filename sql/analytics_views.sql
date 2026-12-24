CREATE OR REPLACE VIEW vw_daily_price_analytics AS
WITH base_prices AS (
    SELECT
        p.symbol,
        a.asset_name,
        a.category,
        a.currency,
        p.trade_date,
        p.open_price,
        p.high_price,
        p.low_price,
        p.close_price,
        p.volume,
        LAG(p.close_price) OVER (
            PARTITION BY p.symbol
            ORDER BY p.trade_date
        ) AS prev_close_price,
        AVG(p.close_price) OVER (
            PARTITION BY p.symbol
            ORDER BY p.trade_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS ma_7d,
        MAX(p.close_price) OVER (
            PARTITION BY p.symbol
            ORDER BY p.trade_date
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS high_30d,
        MIN(p.close_price) OVER (
            PARTITION BY p.symbol
            ORDER BY p.trade_date
            ROWS BETWEEN 29 PRECEDING AND CURRENT ROW
        ) AS low_30d
    FROM price_history p
    JOIN assets a ON p.symbol = a.symbol
)
SELECT
    symbol,
    asset_name,
    category,
    currency,
    trade_date,
    open_price,
    high_price,
    low_price,
    close_price,
    prev_close_price,
    ROUND(
        ((close_price - prev_close_price) / NULLIF(prev_close_price, 0)) * 100,
        2
    ) AS daily_change_pct,
    ROUND(ma_7d, 4) AS ma_7d,
    high_30d,
    low_30d,
    volume
FROM base_prices;

CREATE OR REPLACE VIEW vw_latest_market_summary AS
WITH ranked_prices AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY symbol
            ORDER BY trade_date DESC
        ) AS rn
    FROM vw_daily_price_analytics
)
SELECT
    symbol,
    asset_name,
    category,
    currency,
    trade_date AS latest_date,
    close_price AS latest_price,
    daily_change_pct,
    ma_7d,
    high_30d,
    low_30d,
    CASE
        WHEN close_price > ma_7d THEN 'Above 7D Avg'
        WHEN close_price < ma_7d THEN 'Below 7D Avg'
        ELSE 'Neutral'
    END AS trend_signal
FROM ranked_prices
WHERE rn = 1;
