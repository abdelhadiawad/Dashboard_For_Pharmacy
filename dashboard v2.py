import os
import pandas as pd
import streamlit as st
import plotly.express as px


# =====================================================
# =====================================================

st.set_page_config(
    page_title="Pharmacy Purchases Dashboard",
    page_icon="📊",
    layout="wide"
)


# =====================================================
# Custom CSS
# =====================================================

st.markdown("""
<style>
    .main {
        background-color: #0B1220;
    }

    h1, h2, h3 {
        color: #F8FAFC;
    }

    .stApp {
        background: linear-gradient(135deg, #0B1220 0%, #111827 55%, #1E293B 100%);
    }

    [data-testid="stMetric"] {
        background-color: #111827;
        border: 1px solid #334155;
        padding: 18px;
        border-radius: 18px;
        box-shadow: 0px 4px 20px rgba(0,0,0,0.25);
    }

    [data-testid="stMetricLabel"] {
        color: #CBD5E1;
    }

    [data-testid="stMetricValue"] {
        color: #FACC15;
        font-weight: 800;
    }

    .section-card {
        background-color: rgba(17, 24, 39, 0.88);
        border: 1px solid #334155;
        border-radius: 18px;
        padding: 18px;
        margin-bottom: 18px;
    }

    .small-note {
        color: #CBD5E1;
        font-size: 15px;
    }
</style>
""", unsafe_allow_html=True)


# =====================================================
# Helper Functions
# =====================================================

def clean_number_series(series: pd.Series) -> pd.Series:
    """
    Convert messy numeric columns to numeric.
    Handles commas, percent signs, spaces, and Arabic percent signs.
    """
    return (
        series.astype(str)
        .str.replace(",", "", regex=False)
        .str.replace("%", "", regex=False)
        .str.replace("٪", "", regex=False)
        .str.replace(" ", "", regex=False)
        .replace(["nan", "None", ""], pd.NA)
        .pipe(pd.to_numeric, errors="coerce")
    )


def load_and_clean_excel(file_source) -> pd.DataFrame:
    """
    Load and clean the pharmacy purchases Excel file.
    """

    df = pd.read_excel(file_source)
    df.columns = df.columns.astype(str).str.strip()

    rename_map = {
        "Day IN JAN": "day",
        "Day": "day",
        "اليوم": "day",

        "اسم الشركة": "company",
        "الشركة": "company",
        "Company": "company",

        "رقم الفاتورة": "invoice_id",
        "رقم الفاتوره": "invoice_id",
        "Invoice": "invoice_id",
        "Invoice ID": "invoice_id",

        "سعر الصيدلي": "pharmacy_price",
        "سعر الصيدلية": "pharmacy_price",
        "Pharmacy Price": "pharmacy_price",

        "سعر الجمهور": "public_price",
        "Public Price": "public_price",

        "الهامش": "margin_value",
        "هامش": "margin_value",
        "Margin": "margin_value",

        "% نسبة الربح": "profit_percent",
        "نسبة الربح": "profit_percent",
        "Profit %": "profit_percent",
    }

    df = df.rename(columns=rename_map)

    useful_columns = [
        "day",
        "company",
        "invoice_id",
        "pharmacy_price",
        "public_price",
        "margin_value",
        "profit_percent",
    ]

    existing_columns = [col for col in useful_columns if col in df.columns]
    df = df[existing_columns].copy()

    df = df.dropna(how="all")

    if "company" in df.columns:
        df["company"] = df["company"].astype(str).str.strip()
        df["company"] = df["company"].replace(["nan", "None", ""], pd.NA)

    if "company" in df.columns and "invoice_id" in df.columns:
        df = df.dropna(subset=["company", "invoice_id"], how="all")

    numeric_columns = [
        "day",
        "invoice_id",
        "pharmacy_price",
        "public_price",
        "margin_value",
        "profit_percent",
    ]

    for col in numeric_columns:
        if col in df.columns:
            df[col] = clean_number_series(df[col])

    # لو الهامش مش موجود، احسبه من سعر الجمهور - سعر الصيدلي
    if "margin_value" not in df.columns and {"public_price", "pharmacy_price"}.issubset(df.columns):
        df["margin_value"] = df["public_price"] - df["pharmacy_price"]

    # لو نسبة الربح مش موجودة، احسبها
    if "profit_percent" not in df.columns and {"margin_value", "pharmacy_price"}.issubset(df.columns):
        df["profit_percent"] = (df["margin_value"] / df["pharmacy_price"]) * 100

    # تأمين الأعمدة الأساسية لو مش موجودة
    for needed_col in ["pharmacy_price", "public_price", "margin_value"]:
        if needed_col not in df.columns:
            df[needed_col] = 0

    return df


def create_company_analysis(df: pd.DataFrame) -> pd.DataFrame:
    company_analysis = (
        df.groupby("company", as_index=False)
        .agg(
            total_pharmacy_price=("pharmacy_price", "sum"),
            total_public_price=("public_price", "sum"),
            total_margin=("margin_value", "sum"),
            invoices_count=("invoice_id", "nunique"),
        )
        .sort_values("total_pharmacy_price", ascending=False)
    )

    total_purchase = company_analysis["total_pharmacy_price"].sum()

    company_analysis["purchase_contribution_%"] = (
        company_analysis["total_pharmacy_price"] / total_purchase * 100
        if total_purchase else 0
    )

    company_analysis["cumulative_contribution_%"] = company_analysis["purchase_contribution_%"].cumsum()

    company_analysis["margin_%"] = (
        company_analysis["total_margin"] / company_analysis["total_pharmacy_price"] * 100
    ).replace([float("inf"), -float("inf")], 0).fillna(0)

    def abc_class(cumulative_percent):
        if cumulative_percent <= 80:
            return "A"
        elif cumulative_percent <= 95:
            return "B"
        else:
            return "C"

    company_analysis["ABC_Class"] = company_analysis["cumulative_contribution_%"].apply(abc_class)

    return company_analysis


def create_daily_analysis(df: pd.DataFrame) -> pd.DataFrame:
    daily_analysis = (
        df.dropna(subset=["day"])
        .groupby("day", as_index=False)
        .agg(
            total_pharmacy_price=("pharmacy_price", "sum"),
            total_public_price=("public_price", "sum"),
            total_margin=("margin_value", "sum"),
            invoices_count=("invoice_id", "nunique"),
        )
        .sort_values("day")
    )

    daily_analysis["margin_%"] = (
        daily_analysis["total_margin"] / daily_analysis["total_pharmacy_price"] * 100
    ).replace([float("inf"), -float("inf")], 0).fillna(0)

    return daily_analysis


def format_money(value):
    return f"{value:,.0f}"


def format_percent(value):
    return f"{value:.2f}%"


# =====================================================
# Header
# =====================================================

st.title("📊 Pharmacy Purchases Dashboard")
st.caption("تحليل مشتريات الشركات - يناير 2025 | Python + Streamlit + Plotly")

st.markdown("""
<div class="section-card">
    <span class="small-note">
    Dashboard V2: KPIs • Vendor Risk • ABC Analysis • Interactive Charts • Excel Export
    </span>
</div>
""", unsafe_allow_html=True)


# =====================================================
# Sidebar - Data Source
# =====================================================

st.sidebar.header("📁 Data Source")

data_source = st.sidebar.radio(
    "اختار طريقة تحميل البيانات",
    ["Upload Excel", "Use Default Path"]
)

default_path = st.sidebar.text_input(
    "Default Excel Path",
    value="/Users/abdelhadi/Depi Data engineer/ph salas/sales.xlsx"
)

uploaded_file = None
file_source = None

if data_source == "Upload Excel":
    uploaded_file = st.file_uploader("ارفع ملف Excel", type=["xlsx"])
    file_source = uploaded_file
else:
    if os.path.exists(default_path):
        file_source = default_path
        st.sidebar.success("Default file found ✅")
    else:
        st.sidebar.error("Default file not found ❌")


# =====================================================
# Main App
# =====================================================

if file_source is None:
    st.info("ارفع ملف Excel أو استخدم Default Path صحيح عشان يبدأ التحليل.")
    st.stop()

try:
    df = load_and_clean_excel(file_source)
except Exception as e:
    st.error("حصل خطأ أثناء قراءة الملف.")
    st.exception(e)
    st.stop()


# =====================================================
# Validation
# =====================================================

required_cols = ["company", "invoice_id", "pharmacy_price", "public_price", "margin_value"]
missing_cols = [col for col in required_cols if col not in df.columns]

if missing_cols:
    st.error(f"الأعمدة دي ناقصة ومهمة للتحليل: {missing_cols}")
    st.write("الأعمدة الموجودة بعد التنظيف:")
    st.write(df.columns.tolist())
    st.stop()


# =====================================================
# Sidebar Filters
# =====================================================

st.sidebar.header("🔎 Filters")

company_options = sorted(df["company"].dropna().unique())

selected_companies = st.sidebar.multiselect(
    "اختار الشركات",
    options=company_options,
    default=company_options
)

filtered_df = df[df["company"].isin(selected_companies)].copy()

if "day" in filtered_df.columns and filtered_df["day"].notna().any():
    min_day = int(filtered_df["day"].dropna().min())
    max_day = int(filtered_df["day"].dropna().max())

    selected_day_range = st.sidebar.slider(
        "اختار نطاق الأيام",
        min_value=min_day,
        max_value=max_day,
        value=(min_day, max_day)
    )

    filtered_df = filtered_df[
        (filtered_df["day"].fillna(min_day) >= selected_day_range[0]) &
        (filtered_df["day"].fillna(max_day) <= selected_day_range[1])
    ]

# فلتر ABC بعد التحليل
company_analysis_all = create_company_analysis(filtered_df)

abc_options = ["A", "B", "C"]
selected_abc = st.sidebar.multiselect(
    "اختار ABC Class",
    options=abc_options,
    default=abc_options
)

selected_company_after_abc = company_analysis_all[
    company_analysis_all["ABC_Class"].isin(selected_abc)
]["company"].tolist()

filtered_df = filtered_df[filtered_df["company"].isin(selected_company_after_abc)].copy()


# =====================================================
# Analyses
# =====================================================

company_analysis = create_company_analysis(filtered_df)
daily_analysis = create_daily_analysis(filtered_df) if "day" in filtered_df.columns else pd.DataFrame()


# =====================================================
# KPIs
# =====================================================

total_pharmacy_price = filtered_df["pharmacy_price"].sum()
total_public_price = filtered_df["public_price"].sum()
total_margin = filtered_df["margin_value"].sum()
total_invoices = filtered_df["invoice_id"].nunique()
total_companies = filtered_df["company"].nunique()

avg_invoice = total_pharmacy_price / total_invoices if total_invoices else 0
overall_margin_percent = total_margin / total_pharmacy_price * 100 if total_pharmacy_price else 0

top_company_name = company_analysis.iloc[0]["company"] if not company_analysis.empty else "-"
top_company_value = company_analysis.iloc[0]["total_pharmacy_price"] if not company_analysis.empty else 0
top_company_share = company_analysis.iloc[0]["purchase_contribution_%"] if not company_analysis.empty else 0

top_margin_company = (
    company_analysis.sort_values("total_margin", ascending=False).iloc[0]["company"]
    if not company_analysis.empty else "-"
)

top_margin_value = (
    company_analysis.sort_values("total_margin", ascending=False).iloc[0]["total_margin"]
    if not company_analysis.empty else 0
)

best_day = (
    daily_analysis.sort_values("total_pharmacy_price", ascending=False).iloc[0]["day"]
    if not daily_analysis.empty else "-"
)

best_day_value = (
    daily_analysis.sort_values("total_pharmacy_price", ascending=False).iloc[0]["total_pharmacy_price"]
    if not daily_analysis.empty else 0
)

highest_invoice = filtered_df["pharmacy_price"].max() if not filtered_df.empty else 0
lowest_invoice = filtered_df["pharmacy_price"].min() if not filtered_df.empty else 0

# Vendor Dependency Risk
if top_company_share >= 40:
    vendor_risk = "High Risk"
elif top_company_share >= 25:
    vendor_risk = "Medium Risk"
else:
    vendor_risk = "Low Risk"


# =====================================================
# KPI Display
# =====================================================

st.subheader("📌 Executive KPIs")

k1, k2, k3, k4 = st.columns(4)
k1.metric("إجمالي المشتريات", format_money(total_pharmacy_price))
k2.metric("إجمالي سعر الجمهور", format_money(total_public_price))
k3.metric("إجمالي الهامش", format_money(total_margin))
k4.metric("هامش الربح %", format_percent(overall_margin_percent))

k5, k6, k7, k8 = st.columns(4)
k5.metric("عدد الفواتير", f"{total_invoices:,}")
k6.metric("عدد الشركات", f"{total_companies:,}")
k7.metric("متوسط الفاتورة", format_money(avg_invoice))
k8.metric("Vendor Risk", vendor_risk)

k9, k10, k11, k12 = st.columns(4)
k9.metric("أكبر شركة مشتريات", str(top_company_name), format_percent(top_company_share))
k10.metric("أعلى شركة هامش", str(top_margin_company), format_money(top_margin_value))
k11.metric("أفضل يوم شراء", str(best_day), format_money(best_day_value))
k12.metric("أعلى فاتورة", format_money(highest_invoice))


st.divider()


# =====================================================
# Tabs
# =====================================================

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Overview",
    "🏢 Vendor Analysis",
    "🔠 ABC Analysis",
    "📅 Daily Trend",
    "📋 Data Tables"
])


# =====================================================
# Tab 1 - Overview
# =====================================================

with tab1:
    st.subheader("Overview Dashboard")

    c1, c2 = st.columns(2)

    with c1:
        top10_purchase = company_analysis.head(10)

        fig = px.bar(
            top10_purchase,
            x="total_pharmacy_price",
            y="company",
            orientation="h",
            title="Top 10 Companies by Purchases",
            labels={
                "total_pharmacy_price": "Total Purchases",
                "company": "Company"
            }
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

    with c2:
        top10_margin = company_analysis.sort_values("total_margin", ascending=False).head(10)

        fig = px.bar(
            top10_margin,
            x="total_margin",
            y="company",
            orientation="h",
            title="Top 10 Companies by Margin",
            labels={
                "total_margin": "Total Margin",
                "company": "Company"
            }
        )
        fig.update_layout(yaxis={"categoryorder": "total ascending"})
        st.plotly_chart(fig, use_container_width=True)

    c3, c4 = st.columns(2)

    with c3:
        fig = px.pie(
            company_analysis.head(10),
            values="purchase_contribution_%",
            names="company",
            hole=0.45,
            title="Top 10 Companies Contribution %"
        )
        st.plotly_chart(fig, use_container_width=True)

    with c4:
        fig = px.scatter(
            company_analysis,
            x="total_pharmacy_price",
            y="total_margin",
            size="purchase_contribution_%",
            hover_name="company",
            title="Purchases vs Margin",
            labels={
                "total_pharmacy_price": "Total Purchases",
                "total_margin": "Total Margin"
            }
        )
        st.plotly_chart(fig, use_container_width=True)


# =====================================================
# Tab 2 - Vendor Analysis
# =====================================================

with tab2:
    st.subheader("🏢 Vendor / Company Performance")

    fig = px.bar(
        company_analysis,
        x="company",
        y=["total_pharmacy_price", "total_public_price", "total_margin"],
        title="Company Comparison: Pharmacy Price vs Public Price vs Margin",
        barmode="group"
    )
    fig.update_layout(xaxis_tickangle=-45)
    st.plotly_chart(fig, use_container_width=True)

    vendor_risk_table = company_analysis[[
        "company",
        "total_pharmacy_price",
        "purchase_contribution_%",
        "cumulative_contribution_%",
        "total_margin",
        "margin_%",
        "ABC_Class",
        "invoices_count"
    ]].copy()

    st.dataframe(vendor_risk_table, use_container_width=True)


# =====================================================
# Tab 3 - ABC Analysis
# =====================================================

with tab3:
    st.subheader("🔠 ABC Analysis")

    abc_summary = (
        company_analysis.groupby("ABC_Class", as_index=False)
        .agg(
            companies_count=("company", "nunique"),
            total_purchases=("total_pharmacy_price", "sum"),
            total_margin=("total_margin", "sum"),
        )
        .sort_values("ABC_Class")
    )

    abc_summary["purchase_share_%"] = (
        abc_summary["total_purchases"] / total_pharmacy_price * 100
        if total_pharmacy_price else 0
    )

    a1, a2 = st.columns(2)

    with a1:
        fig = px.bar(
            abc_summary,
            x="ABC_Class",
            y="total_purchases",
            title="Purchases by ABC Class",
            text_auto=True
        )
        st.plotly_chart(fig, use_container_width=True)

    with a2:
        fig = px.pie(
            abc_summary,
            values="purchase_share_%",
            names="ABC_Class",
            hole=0.45,
            title="ABC Purchase Share %"
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### ABC Summary")
    st.dataframe(abc_summary, use_container_width=True)

    st.markdown("### Full ABC Table")
    st.dataframe(company_analysis, use_container_width=True)


# =====================================================
# Tab 4 - Daily Trend
# =====================================================

with tab4:
    st.subheader("📅 Daily Purchases & Margin Trend")

    if daily_analysis.empty:
        st.warning("لا يوجد عمود يوم صالح للتحليل.")
    else:
        fig = px.line(
            daily_analysis,
            x="day",
            y="total_pharmacy_price",
            markers=True,
            title="Daily Purchases Trend",
            labels={
                "day": "Day",
                "total_pharmacy_price": "Total Purchases"
            }
        )
        st.plotly_chart(fig, use_container_width=True)

        fig = px.line(
            daily_analysis,
            x="day",
            y="total_margin",
            markers=True,
            title="Daily Margin Trend",
            labels={
                "day": "Day",
                "total_margin": "Total Margin"
            }
        )
        st.plotly_chart(fig, use_container_width=True)

        fig = px.bar(
            daily_analysis,
            x="day",
            y="invoices_count",
            title="Invoices Count by Day",
            text_auto=True
        )
        st.plotly_chart(fig, use_container_width=True)

        st.dataframe(daily_analysis, use_container_width=True)


# =====================================================
# Tab 5 - Data Tables + Export
# =====================================================

with tab5:
    st.subheader("📋 Data Tables")

    st.markdown("### Clean / Filtered Data")
    st.dataframe(filtered_df, use_container_width=True)

    st.markdown("### Company Analysis")
    st.dataframe(company_analysis, use_container_width=True)

    if not daily_analysis.empty:
        st.markdown("### Daily Analysis")
        st.dataframe(daily_analysis, use_container_width=True)

    # Export Excel
    output_file = "pharmacy_dashboard_v2_output.xlsx"

    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        filtered_df.to_excel(writer, sheet_name="Filtered Data", index=False)
        company_analysis.to_excel(writer, sheet_name="Company Analysis", index=False)

        if not daily_analysis.empty:
            daily_analysis.to_excel(writer, sheet_name="Daily Analysis", index=False)

        kpis_export = pd.DataFrame({
            "KPI": [
                "Total Purchases",
                "Total Public Price",
                "Total Margin",
                "Overall Margin %",
                "Total Invoices",
                "Total Companies",
                "Average Invoice",
                "Top Company",
                "Top Company Share %",
                "Top Margin Company",
                "Best Day",
                "Highest Invoice",
                "Lowest Invoice",
                "Vendor Risk",
            ],
            "Value": [
                total_pharmacy_price,
                total_public_price,
                total_margin,
                overall_margin_percent,
                total_invoices,
                total_companies,
                avg_invoice,
                top_company_name,
                top_company_share,
                top_margin_company,
                best_day,
                highest_invoice,
                lowest_invoice,
                vendor_risk,
            ]
        })

        kpis_export.to_excel(writer, sheet_name="KPIs", index=False)

    with open(output_file, "rb") as file:
        st.download_button(
            label="⬇️ Download Full Analysis Excel",
            data=file,
            file_name="pharmacy_dashboard_v2_output.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )