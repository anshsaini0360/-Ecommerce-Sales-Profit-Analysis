"""Run every query in queries.sql, save the results and draw the charts.

Needs: pandas, matplotlib.   Run after generate_data.py:  python analysis.py

Outputs
    output/<query name>.csv    one file per query
    output/*.png               four charts
    output/findings.txt        the headline findings in plain words
"""
import re
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).parent
OUT = ROOT / "output"
DB = ROOT / "data" / "ecommerce.db"
BLUE, ORANGE, RED = "#257de0", "#f47230", "#dc3c3d"


def load_queries(path):
    """Split queries.sql into {name: sql} using the '-- name:' markers."""
    parts = re.split(r"^-- name:\s*(\w+)\s*$", path.read_text(encoding="utf-8"), flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def rupees(v):
    sign = "-" if v < 0 else ""
    v = abs(v)
    return sign + (f"₹{v / 1e7:.2f} Cr" if v >= 1e7 else f"₹{v / 1e5:.1f} L" if v >= 1e5 else f"₹{v:,.0f}")


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e7e7e7", linewidth=0.8)
    ax.set_axisbelow(True)


def chart_monthly(df):
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.plot(df["month"], df["sales"] / 1e5, color=BLUE, linewidth=2, label="Sales")
    ax.plot(df["month"], df["profit"] / 1e5, color=ORANGE, linewidth=2, label="Profit")
    for col, c in (("sales", BLUE), ("profit", ORANGE)):
        ax.scatter(df["month"].iloc[-1], df[col].iloc[-1] / 1e5, color=c, zorder=3)
    ax.set_xticks(range(0, len(df), 2), df["month"].iloc[::2], rotation=45, ha="right", fontsize=8)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("₹ lakh")
    ax.set_title("Sales and profit by month", loc="left", fontweight="bold")
    ax.legend(frameon=False, loc="upper left")
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "monthly_sales_profit.png", dpi=160)
    plt.close(fig)


def chart_subcategory(df):
    d = df.sort_values("profit")
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.barh(d["sub_category"], d["profit"] / 1e5, color=[RED if v < 0 else BLUE for v in d["profit"]], height=0.6)
    for y, (p, m) in enumerate(zip(d["profit"], d["margin_pct"])):
        ax.text(p / 1e5 + (0.4 if p >= 0 else -0.4), y, f"{rupees(p)} ({m:.0f}% margin)",
                va="center", ha="left" if p >= 0 else "right", fontsize=8.5)
    ax.axvline(0, color="#c2c2c2", linewidth=1)
    lo, hi = d["profit"].min() / 1e5, d["profit"].max() / 1e5
    ax.set_xlim(min(lo * 1.9, -1), hi * 1.45)
    ax.set_xlabel("Profit (₹ lakh)")
    ax.set_title("Profit by sub-category (red = loss)", loc="left", fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "subcategory_profit.png", dpi=160)
    plt.close(fig)


def chart_discount(df):
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.bar(df["discount_band"], df["margin_pct"], color=[RED if v < 0 else BLUE for v in df["margin_pct"]], width=0.55)
    for x, v in zip(df["discount_band"], df["margin_pct"]):
        ax.text(x, v + (0.8 if v >= 0 else -0.8), f"{v:.1f}%", ha="center", va="bottom" if v >= 0 else "top", fontsize=9)
    ax.axhline(0, color="#c2c2c2", linewidth=1)
    ax.set_ylim(min(df["margin_pct"].min() * 1.4, -3), df["margin_pct"].max() * 1.2)
    ax.set_xlabel("Discount given")
    ax.set_ylabel("Profit margin (%)")
    ax.set_title("Deeper discounts, thinner margins", loc="left", fontweight="bold")
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "discount_margin.png", dpi=160)
    plt.close(fig)


def chart_region(df):
    d = df.sort_values("sales", ascending=False)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x = range(len(d))
    ax.bar([i - 0.2 for i in x], d["sales"] / 1e5, width=0.4, color=BLUE, label="Sales")
    ax.bar([i + 0.2 for i in x], d["profit"] / 1e5, width=0.4, color=ORANGE, label="Profit")
    ax.set_xticks(list(x), d["region"])
    for i, m in enumerate(d["margin_pct"]):
        ax.text(i + 0.2, d["profit"].iloc[i] / 1e5 + 0.5, f"{m:.0f}%", ha="center", fontsize=8.5)
    ax.set_ylabel("₹ lakh")
    ax.set_title("Sales and profit by region (label = margin)", loc="left", fontweight="bold")
    ax.legend(frameon=False)
    style(ax)
    fig.tight_layout()
    fig.savefig(OUT / "region_sales_profit.png", dpi=160)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    con = sqlite3.connect(DB)
    res = {}
    for name, sql in load_queries(ROOT / "queries.sql").items():
        df = pd.read_sql_query(sql, con)
        df.to_csv(OUT / f"{name}.csv", index=False)
        res[name] = df
        print(f"\n== {name} ({len(df)} rows)")
        print(df.head(6).to_string(index=False))
    con.close()

    chart_monthly(res["monthly"])
    chart_subcategory(res["subcategory_profit"])
    chart_discount(res["discount_impact"])
    chart_region(res["region_profit"])

    # ---- findings in words ----
    k = res["kpis"].iloc[0]
    m = res["monthly"]
    ytd26, ytd25 = m[m.month.str.startswith("2026")], m[m.month.str.startswith("2025")].head(11)
    sales_g = (ytd26.sales.sum() / ytd25.sales.sum() - 1) * 100
    prof_g = (ytd26.profit.sum() / ytd25.profit.sum() - 1) * 100
    sub = res["subcategory_profit"]
    best, worst = sub.iloc[0], sub.iloc[-1]
    losers = sub[sub.profit < 0]
    disc = res["discount_impact"].set_index("discount_band")
    reg = res["region_profit"]
    rbest, rworst = reg.loc[reg.margin_pct.idxmax()], reg.loc[reg.margin_pct.idxmin()]
    cq = res["customer_quartiles"].iloc[0]
    rep = res["repeat_customers"].iloc[0]
    ret = res["returns_by_category"].iloc[0]
    seg = res["segment_summary"].iloc[0]

    lines = [
        f"Total: {rupees(k.sales)} sales and {rupees(k.profit)} profit ({k.margin_pct:.1f}% margin) from {int(k.orders):,} orders and {int(k.customers):,} customers.",
        f"Jan to Nov 2026 against the same months of 2025: sales {sales_g:+.0f}%, profit {prof_g:+.0f}%.",
        f"{best.sub_category} earns the most profit ({rupees(best.profit)}). {worst.sub_category} earns the least ({rupees(worst.profit)}, {worst.margin_pct:.1f}% margin).",
        (f"{len(losers)} sub-categories lose money overall: " + ", ".join(f"{r.sub_category} ({rupees(r.profit)})" for r in losers.itertuples()) + ".") if len(losers) else "No sub-category loses money overall.",
        f"Margin falls from {disc.loc['0%','margin_pct']:.1f}% on undiscounted lines to {disc.loc['21%+','margin_pct']:.1f}% on lines discounted 21% or more; {disc.loc['21%+','loss_lines_pct']:.0f}% of those lines lose money.",
        f"{rbest.region} has the best margin ({rbest.margin_pct:.1f}%), {rworst.region} the weakest ({rworst.margin_pct:.1f}%).",
        f"The top quarter of customers bring in {cq.share_of_sales_pct:.0f}% of sales. {rep.repeat_pct:.0f}% of customers ordered more than once.",
        f"{seg.segment} is the largest segment by sales ({rupees(seg.sales)}). Overall return rate is {k.return_rate_pct:.1f}%, highest in {ret.category} ({ret.return_rate_pct:.1f}%).",
    ]
    (OUT / "findings.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\nFindings\n" + "\n".join("- " + s for s in lines))


if __name__ == "__main__":
    main()
