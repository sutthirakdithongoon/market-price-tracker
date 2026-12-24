import os
import requests

# เกณฑ์ความผันผวน (%) ที่จะไฮไลต์แจ้งเตือนพิเศษ
ALERT_THRESHOLD_PCT = 2.0


def send_market_alerts(conn):
    """ดึงสรุปตลาดล่าสุดและส่งแจ้งเตือนเข้า Discord Webhook (ถ้าตั้งค่าไว้)"""
    webhook_url = os.getenv("DISCORD_WEBHOOK_URL")

    query = """
        SELECT
            asset_name,
            symbol,
            latest_date,
            latest_price,
            currency,
            daily_change_pct,
            trend_signal
        FROM vw_latest_market_summary
        ORDER BY category, symbol;
    """
    with conn.cursor() as cur:
        cur.execute(query)
        rows = cur.fetchall()

    if not rows:
        print("⚠️ ไม่มีข้อมูลสำหรับส่งแจ้งเตือน")
        return

    lines = ["📊 **Daily Market Summary & Price Alerts**\n"]
    alert_count = 0

    for name, symbol, dt, price, currency, change_pct, signal in rows:
        pct = float(change_pct) if change_pct is not None else 0.0
        is_alert = abs(pct) >= ALERT_THRESHOLD_PCT

        if is_alert:
            alert_count += 1
            icon = "🚨"
        elif pct > 0:
            icon = "🟢"
        elif pct < 0:
            icon = "🔴"
        else:
            icon = "⚪"

        lines.append(
            f"{icon} **{name} ({symbol})**: {price:,.2f} {currency} "
            f"({pct:+.2f}%) | {signal} *(ณ {dt})*"
        )

    if alert_count > 0:
        lines.append(f"\n⚠️ พบสินทรัพย์ผันผวนเกิน ±{ALERT_THRESHOLD_PCT}% จำนวน {alert_count} รายการ")
    else:
        lines.append(f"\n✅ ตลาดปกติ ไม่มีสินทรัพย์ผันผวนเกิน ±{ALERT_THRESHOLD_PCT}%")

    message = "\n".join(lines)

    if not webhook_url:
        print("ℹ️ ยังไม่ได้ตั้งค่า DISCORD_WEBHOOK_URL (แสดงสรุปบนหน้าจอแทน):")
        print(message)
        return

    response = requests.post(webhook_url, json={"content": message}, timeout=15)
    response.raise_for_status()
    print("🔔 ส่งแจ้งเตือนสรุปตลาดเข้า Discord เรียบร้อย!")
