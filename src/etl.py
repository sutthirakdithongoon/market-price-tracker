import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import psycopg2
import requests
from dotenv import load_dotenv
from quality_checks import run_quality_checks
from alerts import send_market_alerts


# โหลดค่าตัวแปรจากไฟล์ .env
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# รายการสินทรัพย์ที่ต้องการติดตาม (ดึงจาก 2 REST APIs)
BINANCE_ASSETS = [
    ("PAXGUSDT", "Gold (PAX Gold)", "Commodity", "USD"),
    ("BTCUSDT", "Bitcoin", "Crypto", "USD"),
    ("ETHUSDT", "Ethereum", "Crypto", "USD"),
]

FOREX_ASSETS = [
    ("USD/THB", "USD/THB Exchange Rate", "Forex", "THB", "USD", "THB"),
    ("EUR/THB", "EUR/THB Exchange Rate", "Forex", "THB", "EUR", "THB"),
]


def get_connection():
    if not DATABASE_URL:
        raise ValueError("ไม่พบ DATABASE_URL กรุณาตรวจสอบไฟล์ .env")
    return psycopg2.connect(DATABASE_URL)


def execute_sql_file(conn, filename: str):
    """รันคำสั่ง SQL จากไฟล์ในโฟลเดอร์ sql/"""
    sql_path = Path(__file__).resolve().parent.parent / "sql" / filename
    with open(sql_path, "r", encoding="utf-8") as file:
        sql_script = file.read()

    with conn.cursor() as cur:
        cur.execute(sql_script)
    conn.commit()


def load_assets(conn):
    """บันทึกข้อมูลพื้นฐานของสินทรัพย์ลงตาราง assets"""
    all_assets = BINANCE_ASSETS + [
        (sym, name, cat, curr) for sym, name, cat, curr, _, _ in FOREX_ASSETS
    ]
    query = """
        INSERT INTO assets (symbol, asset_name, category, currency)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (symbol) DO UPDATE SET
            asset_name = EXCLUDED.asset_name,
            category = EXCLUDED.category,
            currency = EXCLUDED.currency;
    """
    with conn.cursor() as cur:
        cur.executemany(query, all_assets)
    conn.commit()


def extract_binance_prices(symbol: str, days: int = 30) -> list:
    """ดึงข้อมูลราคาย้อนหลังจาก Binance Public Data API"""
    url = "https://data-api.binance.vision/api/v3/klines"
    params = {"symbol": symbol, "interval": "1d", "limit": days}
    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()

    records = []
    for item in response.json():
        trade_date = datetime.fromtimestamp(item[0] / 1000, tz=timezone.utc).date()
        records.append((
            symbol,
            trade_date,
            float(item[1]),        # open
            float(item[2]),        # high
            float(item[3]),        # low
            float(item[4]),        # close
            int(float(item[5])),   # volume
        ))
    return records


def extract_forex_prices(symbol: str, base: str, target: str, days: int = 30) -> list:
    """ดึงข้อมูลอัตราแลกเปลี่ยนย้อนหลังจาก Frankfurter API"""
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    url = f"https://api.frankfurter.app/{start_date}..{end_date}"
    params = {"from": base, "to": target}
    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()

    rates = response.json().get("rates", {})
    records = []
    for date_str, rate_dict in rates.items():
        if target in rate_dict:
            records.append((
                symbol,
                date.fromisoformat(date_str),
                None,
                None,
                None,
                float(rate_dict[target]),
                0,
            ))
    return records


def load_prices(conn, records: list):
    """บันทึกข้อมูลราคาลงตาราง price_history แบบ Upsert (กันข้อมูลซ้ำ)"""
    if not records:
        return

    query = """
        INSERT INTO price_history (
            symbol, trade_date, open_price, high_price, low_price, close_price, volume
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (symbol, trade_date) DO UPDATE SET
            open_price = EXCLUDED.open_price,
            high_price = EXCLUDED.high_price,
            low_price = EXCLUDED.low_price,
            close_price = EXCLUDED.close_price,
            volume = EXCLUDED.volume,
            updated_at = CURRENT_TIMESTAMP;
    """
    with conn.cursor() as cur:
        cur.executemany(query, records)
    conn.commit()


def run_pipeline():
    print("🚀 เริ่มรัน Multi-Source Market Data ETL Pipeline...")
    conn = get_connection()
    try:
        # 1. สร้างตารางฐานข้อมูล
        execute_sql_file(conn, "init_db.sql")
        print("✅ ตรวจสอบและสร้างตารางฐานข้อมูลเรียบร้อย")
        load_assets(conn)

        # 2. ดึงและบันทึกข้อมูลราคา
        total_rows = 0
        for symbol, name, _, _ in BINANCE_ASSETS:
            print(f"📥 กำลังดึงข้อมูล: {name} ({symbol})")
            records = extract_binance_prices(symbol, days=30)
            load_prices(conn, records)
            total_rows += len(records)

        for symbol, name, _, _, base, target in FOREX_ASSETS:
            print(f"📥 กำลังดึงข้อมูล: {name} ({symbol})")
            records = extract_forex_prices(symbol, base, target, days=30)
            load_prices(conn, records)
            total_rows += len(records)

        print(f"💾 บันทึก/อัปเดตข้อมูลทั้งหมด {total_rows} แถวเรียบร้อย")

        # 3. สร้าง/อัปเดต SQL Analytics Views
        execute_sql_file(conn, "analytics_views.sql")
        print("📊 สร้าง SQL Analytics Views เรียบร้อย")

        # 4. ตรวจสอบคุณภาพข้อมูล
        run_quality_checks(conn)

        # 5. ส่งแจ้งเตือนสรุปตลาดและราคาผันผวน
        send_market_alerts(conn)


    finally:
        conn.close()


if __name__ == "__main__":
    run_pipeline()
