import os
import pandas as pd
import plotly.graph_objects as go
import psycopg2
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Market Price Tracker",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Custom CSS สำหรับแต่งหน้าเว็บสไตล์ Fintech Dashboard ---
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=Noto+Sans+Thai:wght@400;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', 'Noto Sans Thai', sans-serif;
    }

    .block-container {
        padding-top: 1.8rem;
        padding-bottom: 2rem;
        max-width: 1400px;
    }

    /* Header Banner */
    .hero-box {
        background: linear-gradient(135deg, #1E293B 0%, #0F172A 100%);
        border: 1px solid #334155;
        border-radius: 16px;
        padding: 1.4rem 1.8rem;
        margin-bottom: 1.5rem;
    }
    .hero-title {
        font-size: 1.85rem;
        font-weight: 700;
        color: #F8FAFC;
        margin: 0;
    }
    .hero-subtitle {
        font-size: 0.92rem;
        color: #94A3B8;
        margin-top: 0.35rem;
    }
    .live-badge {
        display: inline-block;
        background: rgba(16, 185, 129, 0.15);
        color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35);
        border-radius: 999px;
        padding: 0.2rem 0.75rem;
        font-size: 0.78rem;
        font-weight: 600;
        margin-bottom: 0.6rem;
    }

    /* KPI Card */
    .kpi-card {
        background: #111827;
        border: 1px solid #1F2937;
        border-radius: 14px;
        padding: 1.1rem 1.2rem;
        transition: border-color 0.2s ease, transform 0.2s ease;
        height: 100%;
    }
    .kpi-card:hover {
        border-color: #38BDF8;
        transform: translateY(-2px);
    }
    .kpi-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.5rem;
    }
    .kpi-symbol {
        font-size: 0.78rem;
        font-weight: 600;
        color: #94A3B8;
        background: #1E293B;
        padding: 0.15rem 0.5rem;
        border-radius: 6px;
    }
    .kpi-name {
        font-size: 0.9rem;
        font-weight: 600;
        color: #CBD5E1;
        margin-bottom: 0.35rem;
    }
    .kpi-price {
        font-size: 1.45rem;
        font-weight: 700;
        color: #F8FAFC;
        margin-bottom: 0.45rem;
    }
    .kpi-delta-up {
        color: #34D399;
        background: rgba(16, 185, 129, 0.12);
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        display: inline-block;
    }
    .kpi-delta-down {
        color: #F87171;
        background: rgba(239, 68, 68, 0.12);
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        display: inline-block;
    }
    .kpi-delta-flat {
        color: #94A3B8;
        background: rgba(148, 163, 184, 0.12);
        padding: 0.18rem 0.55rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        display: inline-block;
    }
    .kpi-footer {
        font-size: 0.76rem;
        color: #64748B;
        margin-top: 0.6rem;
    }

    /* Mini Stat Box */
    .stat-box {
        background: #111827;
        border: 1px solid #1F2937;
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
        text-align: center;
    }
    .stat-label {
        font-size: 0.8rem;
        color: #94A3B8;
        margin-bottom: 0.25rem;
    }
    .stat-value {
        font-size: 1.25rem;
        font-weight: 700;
        color: #F8FAFC;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_database_url() -> str:
    """อ่าน DATABASE_URL จาก .env (บนเครื่อง) หรือ st.secrets (บน Streamlit Cloud)"""
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    try:
        return st.secrets["DATABASE_URL"]
    except Exception:
        return ""


@st.cache_data(ttl=300)
def load_data():
    """ดึงข้อมูลจาก SQL Analytics Views บน Neon PostgreSQL"""
    db_url = get_database_url()
    if not db_url:
        raise ValueError("ไม่พบ DATABASE_URL กรุณาตรวจสอบไฟล์ .env หรือ Streamlit Secrets")

    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT * FROM vw_latest_market_summary
                ORDER BY category, symbol;
            """)
            summary_cols = [desc[0] for desc in cur.description]
            summary_df = pd.DataFrame(cur.fetchall(), columns=summary_cols)

            cur.execute("""
                SELECT * FROM vw_daily_price_analytics
                ORDER BY symbol, trade_date;
            """)
            history_cols = [desc[0] for desc in cur.description]
            history_df = pd.DataFrame(cur.fetchall(), columns=history_cols)
    finally:
        conn.close()

    numeric_cols_summary = ["latest_price", "daily_change_pct", "ma_7d", "high_30d", "low_30d"]
    for col in numeric_cols_summary:
        if col in summary_df.columns:
            summary_df[col] = pd.to_numeric(summary_df[col], errors="coerce")

    numeric_cols_history = ["close_price", "ma_7d", "high_30d", "low_30d", "daily_change_pct", "volume"]
    for col in numeric_cols_history:
        if col in history_df.columns:
            history_df[col] = pd.to_numeric(history_df[col], errors="coerce")

    if "trade_date" in history_df.columns:
        history_df["trade_date"] = pd.to_datetime(history_df["trade_date"])

    return summary_df, history_df


# --- โหลดข้อมูล ---
try:
    summary_df, history_df = load_data()
except Exception as e:
    st.error(f"ไม่สามารถเชื่อมต่อฐานข้อมูลได้: {e}")
    st.stop()

if summary_df.empty:
    st.warning("ยังไม่มีข้อมูลในฐานข้อมูล กรุณารัน python src/etl.py ก่อนครับ")
    st.stop()

# --- แถบตัวกรองด้านซ้าย (Sidebar) ---
with st.sidebar:
    st.markdown("### 🎛️ ตัวกรองข้อมูล")
    categories = ["All"] + sorted(summary_df["category"].unique().tolist())
    selected_category = st.selectbox("หมวดหมู่สินทรัพย์", categories)

    filtered_summary = (
        summary_df
        if selected_category == "All"
        else summary_df[summary_df["category"] == selected_category]
    )

    asset_options = filtered_summary["symbol"].tolist()
    selected_symbol = st.selectbox(
        "เลือกสินทรัพย์ดูกราฟ",
        asset_options,
        format_func=lambda s: f"{filtered_summary.loc[filtered_summary['symbol'] == s, 'asset_name'].values[0]} ({s})",
    )

    days_range = st.slider("ช่วงเวลาย้อนหลัง (วัน)", min_value=7, max_value=30, value=30)

    st.divider()
    if st.button("🔄 รีเฟรชข้อมูลล่าสุด", use_container_width=True, type="primary"):
        st.cache_data.clear()
        st.rerun()

    st.markdown(
        """
        <div style='font-size:0.78rem; color:#64748B; margin-top:1rem;'>
            <b>Tech Stack:</b><br>
            • Python REST API ETL<br>
            • Neon PostgreSQL (SQL Views)<br>
            • GitHub Actions (Daily 08:00 ICT)<br>
            • Streamlit + Plotly
        </div>
        """,
        unsafe_allow_html=True,
    )

# --- Hero Header ---
latest_update = summary_df["latest_date"].max()
st.markdown(
    f"""
    <div class="hero-box">
        <div class="live-badge">● LIVE PIPELINE • อัปเดตล่าสุด {latest_update}</div>
        <div class="hero-title">📈 Automated Market Price Tracker</div>
        <div class="hero-subtitle">
            ระบบติดตามราคาทองคำ คริปโต และอัตราแลกเปลี่ยนอัตโนมัติ พร้อมคำนวณค่าเฉลี่ย 7 วันและสัญญาณแนวโน้มด้วย SQL Views
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- ส่วนที่ 1: KPI Cards สไตล์โมเดิร์น ---
st.markdown("#### 📌 สรุปภาพรวมตลาด (Market Snapshot)")
kpi_cols = st.columns(len(filtered_summary))

for idx, (_, row) in enumerate(filtered_summary.iterrows()):
    pct = float(row["daily_change_pct"]) if pd.notna(row["daily_change_pct"]) else 0.0
    if pct > 0:
        delta_class = "kpi-delta-up"
        arrow = "▲"
    elif pct < 0:
        delta_class = "kpi-delta-down"
        arrow = "▼"
    else:
        delta_class = "kpi-delta-flat"
        arrow = "•"

    trend_icon = (
        "🟢"
        if row["trend_signal"] == "Above 7D Avg"
        else ("🔴" if row["trend_signal"] == "Below 7D Avg" else "⚪")
    )

    with kpi_cols[idx]:
        st.markdown(
            f"""
            <div class="kpi-card">
                <div class="kpi-header">
                    <span class="kpi-symbol">{row['category']}</span>
                    <span style="font-size:0.76rem; color:#64748B;">{row['symbol']}</span>
                </div>
                <div class="kpi-name">{row['asset_name']}</div>
                <div class="kpi-price">{row['latest_price']:,.2f} <span style="font-size:0.85rem; color:#94A3B8; font-weight:500;">{row['currency']}</span></div>
                <div class="{delta_class}">{arrow} {pct:+.2f}%</div>
                <div class="kpi-footer">{trend_icon} {row['trend_signal']} • {row['latest_date']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.write("")

# --- ส่วนที่ 2: Tabs แยกมุมมองวิเคราะห์ ---
asset_history = history_df[history_df["symbol"] == selected_symbol].tail(days_range)
asset_info = summary_df[summary_df["symbol"] == selected_symbol].iloc[0]

tab1, tab2, tab3 = st.tabs(["📈 กราฟแนวโน้มราคา", "📊 อัตราเปลี่ยนแปลงรายวัน (%)", "📋 ตารางสรุปทั้งหมด"])

with tab1:
    st.markdown(f"#### {asset_info['asset_name']} ({selected_symbol}) — ย้อนหลัง {days_range} วัน")

    # คำนวณช่วงแกน Y ให้ซูมพอดีกับราคา (ไม่เริ่มจาก 0)
    price_series = pd.concat([asset_history["close_price"], asset_history["ma_7d"]]).dropna()
    y_min = float(price_series.min())
    y_max = float(price_series.max())
    pad = (y_max - y_min) * 0.15 if y_max > y_min else y_max * 0.01

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=asset_history["trade_date"],
            y=asset_history["close_price"],
            mode="lines+markers",
            name="ราคาปิด (Close)",
            line=dict(color="#38BDF8", width=3),
            marker=dict(size=5, color="#38BDF8"),
            fill="tozeroy",
            fillcolor="rgba(56, 189, 248, 0.10)",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=asset_history["trade_date"],
            y=asset_history["ma_7d"],
            mode="lines",
            name="ค่าเฉลี่ย 7 วัน (7D MA)",
            line=dict(color="#F59E0B", width=2, dash="dash"),
        )
    )
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        height=400,
        margin=dict(l=10, r=10, t=20, b=10),
        xaxis=dict(showgrid=False, title=""),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(148,163,184,0.12)",
            title=f"ราคา ({asset_info['currency']})",
            range=[y_min - pad, y_max + pad],
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)

    # Mini Stat Cards ด้านล่างกราฟ
    c1, c2, c3, c4 = st.columns(4)
    stats = [
        ("ราคาล่าสุด", f"{asset_info['latest_price']:,.2f} {asset_info['currency']}"),
        ("สูงสุดในรอบ 30 วัน", f"{asset_info['high_30d']:,.2f} {asset_info['currency']}"),
        ("ต่ำสุดในรอบ 30 วัน", f"{asset_info['low_30d']:,.2f} {asset_info['currency']}"),
        ("ค่าเฉลี่ย 7 วัน (7D MA)", f"{asset_info['ma_7d']:,.2f} {asset_info['currency']}"),
    ]
    for col, (label, val) in zip([c1, c2, c3, c4], stats):
        with col:
            st.markdown(
                f"""
                <div class="stat-box">
                    <div class="stat-label">{label}</div>
                    <div class="stat-value">{val}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

with tab2:
    st.markdown(f"#### ความผันผวนรายวัน (Daily Return %): {asset_info['asset_name']}")
    bar_df = asset_history.dropna(subset=["daily_change_pct"])
    bar_colors = ["#34D399" if v >= 0 else "#F87171" for v in bar_df["daily_change_pct"]]

    fig_bar = go.Figure(
        go.Bar(
            x=bar_df["trade_date"],
            y=bar_df["daily_change_pct"],
            marker_color=bar_colors,
            name="Daily Change (%)",
        )
    )
    fig_bar.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        height=380,
        margin=dict(l=10, r=10, t=20, b=10),
        xaxis=dict(showgrid=False, title=""),
        yaxis=dict(
            showgrid=True,
            gridcolor="rgba(148,163,184,0.12)",
            title="เปลี่ยนแปลง (%)",
            zerolinecolor="#475569",
        ),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

with tab3:
    st.markdown("#### ตารางสรุปตลาดทั้งหมด (Market Summary)")
    display_df = filtered_summary[
        [
            "symbol",
            "asset_name",
            "category",
            "latest_price",
            "currency",
            "daily_change_pct",
            "ma_7d",
            "high_30d",
            "low_30d",
            "trend_signal",
            "latest_date",
        ]
    ].copy()
    display_df["trend_signal"] = display_df["trend_signal"].replace(
        {
            "Above 7D Avg": "🟢 Above 7D Avg",
            "Below 7D Avg": "🔴 Below 7D Avg",
            "Neutral": "⚪ Neutral",
        }
    )

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "symbol": "Symbol",
            "asset_name": "Asset",
            "category": "Category",
            "latest_price": st.column_config.NumberColumn("Latest Price", format="%,.2f"),
            "currency": "Currency",
            "daily_change_pct": st.column_config.NumberColumn("Daily Change (%)", format="%.2f%%"),
            "ma_7d": st.column_config.NumberColumn("7D Moving Avg", format="%,.2f"),
            "high_30d": st.column_config.NumberColumn("30D High", format="%,.2f"),
            "low_30d": st.column_config.NumberColumn("30D Low", format="%,.2f"),
            "trend_signal": "Trend Signal",
            "latest_date": "Latest Date",
        },
    )
