from datetime import date, timedelta


def run_quality_checks(conn) -> bool:
    """ตรวจสอบคุณภาพข้อมูลหลังรัน ETL และแจ้งเตือนหากพบความผิดปกติ"""
    print("🔍 กำลังตรวจสอบคุณภาพข้อมูล (Data Quality Checks)...")
    errors = []

    with conn.cursor() as cur:
        # 1. เช็กราคาที่เป็น NULL หรือติดลบ/เป็นศูนย์
        cur.execute("""
            SELECT COUNT(*) FROM price_history
            WHERE close_price IS NULL OR close_price <= 0;
        """)
        invalid_prices = cur.fetchone()[0]
        if invalid_prices > 0:
            errors.append(f"พบราคาที่ผิดปกติ (NULL หรือ <= 0) จำนวน {invalid_prices} แถว")
        else:
            print("  ✅ Check 1/4: ไม่พบราคาที่เป็นค่าว่างหรือติดลบ")

        # 2. เช็กข้อมูลซ้ำ (Duplicate symbol + trade_date)
        cur.execute("""
            SELECT COUNT(*) FROM (
                SELECT symbol, trade_date
                FROM price_history
                GROUP BY symbol, trade_date
                HAVING COUNT(*) > 1
            ) dup;
        """)
        duplicates = cur.fetchone()[0]
        if duplicates > 0:
            errors.append(f"พบข้อมูลซ้ำซ้อนจำนวน {duplicates} รายการ")
        else:
            print("  ✅ Check 2/4: ไม่พบข้อมูลซ้ำ (Idempotency ผ่าน)")

        # 3. เช็กว่าทุกสินทรัพย์ใน assets มีข้อมูลราคาครบ
        cur.execute("""
            SELECT a.symbol
            FROM assets a
            LEFT JOIN price_history p ON a.symbol = p.symbol
            GROUP BY a.symbol
            HAVING COUNT(p.id) = 0;
        """)
        missing_assets = [row[0] for row in cur.fetchall()]
        if missing_assets:
            errors.append(f"ไม่พบข้อมูลราคาของสินทรัพย์: {', '.join(missing_assets)}")
        else:
            print("  ✅ Check 3/4: มีข้อมูลราคาครบทุกสินทรัพย์")

        # 4. เช็กความสดใหม่ของข้อมูล (ต้องอัปเดตไม่เกิน 5 วัน เผื่อวันหยุดตลาด Forex)
        stale_threshold = date.today() - timedelta(days=5)
        cur.execute("""
            SELECT symbol, MAX(trade_date) AS latest_date
            FROM price_history
            GROUP BY symbol
            HAVING MAX(trade_date) < %s;
        """, (stale_threshold,))
        stale_assets = cur.fetchall()
        if stale_assets:
            details = ", ".join([f"{sym} (ล่าสุด {dt})" for sym, dt in stale_assets])
            errors.append(f"พบข้อมูลไม่อัปเดตเกิน 5 วัน: {details}")
        else:
            print("  ✅ Check 4/4: ข้อมูลทุกสินทรัพย์สดใหม่ตามเกณฑ์")

    if errors:
        error_msg = "\n".join([f"  ❌ {e}" for e in errors])
        raise ValueError(f"Data Quality Checks ไม่ผ่าน:\n{error_msg}")

    print("🎉 ผ่าน Data Quality Checks ครบทั้ง 4 ข้อ!")
    return True
