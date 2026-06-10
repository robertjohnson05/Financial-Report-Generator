import argparse
import os
from datetime import datetime

import pandas as pd
import matplotlib.pyplot as plt
from fpdf import FPDF
from dateutil.parser import parse as parse_date


def load_transactions(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    # Basic validation
    required_cols = {"Date", "Type", "Category", "Amount"}
    if not required_cols.issubset(df.columns):
        raise ValueError(f"CSV must contain columns: {', '.join(required_cols)}")

    # Normalize
    df["Date"] = df["Date"].apply(lambda x: parse_date(str(x)))
    df["Type"] = df["Type"].str.strip().str.title()
    df["Category"] = df["Category"].str.strip()
    df["Amount"] = df["Amount"].astype(float)

    return df


def compute_summary(df: pd.DataFrame) -> dict:
    revenue = df[df["Type"] == "Revenue"]["Amount"].sum()
    expenses = df[df["Type"] == "Expense"]["Amount"].sum()
    net_profit = revenue - expenses

    expense_by_category = (
        df[df["Type"] == "Expense"]
        .groupby("Category")["Amount"]
        .sum()
        .sort_values(ascending=False)
    )

    monthly_summary = (
        df.assign(Month=df["Date"].dt.to_period("M"))
        .groupby(["Month", "Type"])["Amount"]
        .sum()
        .unstack(fill_value=0)
        .sort_index()
    )

    return {
        "total_revenue": revenue,
        "total_expenses": expenses,
        "net_profit": net_profit,
        "expense_by_category": expense_by_category,
        "monthly_summary": monthly_summary,
    }


def plot_expense_by_category(expense_by_category: pd.Series, output_path: str):
    plt.figure(figsize=(8, 4))
    expense_by_category.plot(kind="bar", color="#ff7f0e")
    plt.title("Expenses by Category")
    plt.ylabel("Amount")
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


def plot_revenue_vs_expenses(monthly_summary: pd.DataFrame, output_path: str):
    plt.figure(figsize=(8, 4))
    if "Revenue" in monthly_summary.columns:
        plt.plot(
            monthly_summary.index.astype(str),
            monthly_summary["Revenue"],
            label="Revenue",
            marker="o",
        )
    if "Expense" in monthly_summary.columns:
        plt.plot(
            monthly_summary.index.astype(str),
            monthly_summary["Expense"],
            label="Expenses",
            marker="o",
        )
    plt.title("Monthly Revenue vs Expenses")
    plt.xlabel("Month")
    plt.ylabel("Amount")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


class ReportPDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 14)
        self.cell(0, 10, self.title, ln=True, align="C")
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def generate_pdf_report(
    summary: dict,
    charts: dict,
    output_path: str,
    title: str,
    period_label: str,
):
    pdf = ReportPDF()
    pdf.title = title
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Executive summary
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 10, "Executive Summary", ln=True)
    pdf.set_font("Helvetica", "", 11)

    pdf.cell(0, 8, f"Reporting period: {period_label}", ln=True)
    pdf.cell(0, 8, f"Total Revenue: ${summary['total_revenue']:,.2f}", ln=True)
    pdf.cell(0, 8, f"Total Expenses: ${summary['total_expenses']:,.2f}", ln=True)
    pdf.cell(0, 8, f"Net Profit: ${summary['net_profit']:,.2f}", ln=True)
    pdf.ln(5)

    # Expense breakdown
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 10, "Expense Breakdown by Category", ln=True)
    pdf.set_font("Helvetica", "", 11)

    for category, amount in summary["expense_by_category"].items():
        pdf.cell(0, 8, f"- {category}: ${amount:,.2f}", ln=True)

    pdf.ln(5)

    # Insert charts
    for label, chart_path in charts.items():
        if os.path.exists(chart_path):
            pdf.add_page()
            pdf.set_font("Helvetica", "B", 12)
            pdf.cell(0, 10, label, ln=True)
            pdf.image(chart_path, x=10, y=30, w=180)
            pdf.ln(85)

    pdf.output(output_path)


def detect_period_label(df: pd.DataFrame) -> str:
    start = df["Date"].min()
    end = df["Date"].max()
    return f"{start.date()} to {end.date()}"


def main():
    parser = argparse.ArgumentParser(
        description="Generate a financial PDF report from a CSV of transactions."
    )
    parser.add_argument(
        "--input",
        "-i",
        required=True,
        help="Path to transactions CSV file.",
    )
    parser.add_argument(
        "--output",
        "-o",
        default=f"Financial_Report_{datetime.now().strftime('%Y%m%d')}.pdf",
        help="Output PDF file path.",
    )
    parser.add_argument(
        "--title",
        "-t",
        default="Financial Report",
        help="Title for the report.",
    )

    args = parser.parse_args()

    df = load_transactions(args.input)
    summary = compute_summary(df)

    # Chart paths
    charts_dir = "charts"
    os.makedirs(charts_dir, exist_ok=True)
    expense_chart_path = os.path.join(charts_dir, "expenses_by_category.png")
    rev_exp_chart_path = os.path.join(charts_dir, "revenue_vs_expenses.png")

    plot_expense_by_category(summary["expense_by_category"], expense_chart_path)
    plot_revenue_vs_expenses(summary["monthly_summary"], rev_exp_chart_path)

    charts = {
        "Expenses by Category": expense_chart_path,
        "Monthly Revenue vs Expenses": rev_exp_chart_path,
    }

    period_label = detect_period_label(df)
    generate_pdf_report(
        summary=summary,
        charts=charts,
        output_path=args.output,
        title=args.title,
        period_label=period_label,
    )

    print(f"✅ Report generated: {args.output}")


if __name__ == "__main__":
    main()
