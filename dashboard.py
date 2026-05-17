import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

# =========================
# Page Config
# =========================

st.set_page_config(
    page_title="Purchases Dashboard",
    page_icon="📊",
    layout="wide"
)

st.title("📊 Pharmacy Purchases Dashboard")
st.caption("تحليل مشتريات الشركات - يناير 2025")


# =========================
# Upload File
# =========================

uploaded_file = st.file_uploader("ارفع ملف Excel", type=["xlsx"])

if uploaded_file is not None:

    # =========================
    # Load Data
    # =========================

    df = pd.read_excel(uploaded_file)
    df.columns = df.columns.astype(str).str.strip()

    rename_map = {
        "Day IN JAN": "day",
        "اسم الشركة": "company",
        "رقم الفاتورة": "invoice_id",
        "سعر الصيدلي": "pharmacy_price",
        "سعر الجمهور": "public_price",
        "الهامش": "margin_value",
        "% نسبة الربح": "profit_percent",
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
    df = df[existing_columns]

    df = df.dropna(how="all")

    if "company" in df.columns and "invoice_id" in df.columns:
        df = df.dropna(subset=["company", "invoice_id"], how="all")

    if "company" in df.columns:
        df["company"] = df["company"].astype(str).str.strip()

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
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # =========================
    # Sidebar Filters
    # =========================

    st.sidebar.header("🔎 Filters")

    company_list = sorted(df["company"].dropna().unique()) if "company" in df.columns else []

    selected_companies = st.sidebar.multiselect(
        "اختار الشركات",
        options=company_list,
        default=company_list
    )

    if "day" in df.columns:
        min_day = int(df["day"].min())
        max_day = int(df["day"].max())

        selected_days = st.sidebar.slider(
            "اختار نطاق الأيام",
            min_value=min_day,
            max_value=max_day,
            value=(min_day, max_day)
        )

        filtered_df = df[
            (df["company"].isin(selected_companies)) &
            (df["day"] >= selected_days[0]) &
            (df["day"] <= selected_days[1])
        ]
    else:
        filtered_df = df[df["company"].isin(selected_companies)]

    # =========================
    # KPIs
    # =========================

    total_pharmacy_price = filtered_df["pharmacy_price"].sum()
    total_public_price = filtered_df["public_price"].sum()
    total_margin = filtered_df["margin_value"].sum()
    total_invoices = filtered_df["invoice_id"].nunique()
    total_companies = filtered_df["company"].nunique()

    avg_invoice = total_pharmacy_price / total_invoices if total_invoices else 0
    margin_percent = (total_margin / total_pharmacy_price * 100) if total_pharmacy_price else 0

    st.subheader("📌 Main KPIs")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("إجمالي المشتريات", f"{total_pharmacy_price:,.0f}")
    col2.metric("إجمالي سعر الجمهور", f"{total_public_price:,.0f}")
    col3.metric("إجمالي الهامش", f"{total_margin:,.0f}")
    col4.metric("هامش الربح %", f"{margin_percent:.2f}%")

    col5, col6, col7 = st.columns(3)

    col5.metric("عدد الفواتير", f"{total_invoices:,}")
    col6.metric("عدد الشركات", f"{total_companies:,}")
    col7.metric("متوسط الفاتورة", f"{avg_invoice:,.0f}")

    st.divider()

    # =========================
    # Company Analysis
    # =========================

    company_analysis = (
        filtered_df.groupby("company", as_index=False)
        .agg(
            total_pharmacy_price=("pharmacy_price", "sum"),
            total_public_price=("public_price", "sum"),
            total_margin=("margin_value", "sum"),
            invoices_count=("invoice_id", "nunique"),
        )
        .sort_values("total_pharmacy_price", ascending=False)
    )

    company_analysis["purchase_contribution_%"] = (
        company_analysis["total_pharmacy_price"] / total_pharmacy_price * 100
        if total_pharmacy_price else 0
    )

    company_analysis["margin_%"] = (
        company_analysis["total_margin"] / company_analysis["total_pharmacy_price"] * 100
    )

    # =========================
    # Charts
    # =========================

    st.subheader("📊 Visual Analysis")

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("### Top Companies by Purchases")

        top_purchase = company_analysis.head(10)

        fig, ax = plt.subplots()
        ax.barh(top_purchase["company"], top_purchase["total_pharmacy_price"])
        ax.set_xlabel("Total Purchases")
        ax.set_ylabel("Company")
        ax.invert_yaxis()
        st.pyplot(fig)

    with chart_col2:
        st.markdown("### Top Companies by Margin")

        top_margin = company_analysis.sort_values("total_margin", ascending=False).head(10)

        fig, ax = plt.subplots()
        ax.barh(top_margin["company"], top_margin["total_margin"])
        ax.set_xlabel("Total Margin")
        ax.set_ylabel("Company")
        ax.invert_yaxis()
        st.pyplot(fig)

    # =========================
    # Daily Analysis
    # =========================

    if "day" in filtered_df.columns:
        daily_analysis = (
            filtered_df.groupby("day", as_index=False)
            .agg(
                total_pharmacy_price=("pharmacy_price", "sum"),
                total_margin=("margin_value", "sum"),
                invoices_count=("invoice_id", "nunique"),
            )
            .sort_values("day")
        )

        st.markdown("### Daily Purchases Trend")

        fig, ax = plt.subplots()
        ax.plot(daily_analysis["day"], daily_analysis["total_pharmacy_price"], marker="o")
        ax.set_xlabel("Day")
        ax.set_ylabel("Total Purchases")
        st.pyplot(fig)

    # =========================
    # Tables
    # =========================

    st.divider()

    st.subheader("📋 Company Analysis Table")

    st.dataframe(
        company_analysis,
        use_container_width=True
    )

    st.subheader("🧾 Clean Data")

    st.dataframe(
        filtered_df,
        use_container_width=True
    )

    # =========================
    # Download Button
    # =========================

    output_file = "dashboard_filtered_output.xlsx"

    with pd.ExcelWriter(output_file, engine="openpyxl") as writer:
        filtered_df.to_excel(writer, sheet_name="Filtered Data", index=False)
        company_analysis.to_excel(writer, sheet_name="Company Analysis", index=False)

        if "day" in filtered_df.columns:
            daily_analysis.to_excel(writer, sheet_name="Daily Analysis", index=False)

    with open(output_file, "rb") as file:
        st.download_button(
            label="⬇️ Download Analysis Excel",
            data=file,
            file_name="dashboard_filtered_output.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

else:
    st.info("ارفع ملف Excel عشان يبدأ التحليل.")