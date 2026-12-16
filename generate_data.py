"""Generate sample e-commerce data and load it into SQLite.

Outputs (in data/)
    customers.csv, products.csv, orders.csv, order_items.csv, returns.csv
    ecommerce.db   SQLite database built from schema.sql

The data is synthetic. It is built so the analysis has real things to find:
sales growth with a festive-season peak, discounts that cut margins, some
furniture and phone lines that lose money at deep discounts, regional
differences and a return rate that is higher for electronics.

Run:  python generate_data.py
"""
import csv
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data"
SEED = 2026
START, END = date(2025, 1, 1), date(2026, 11, 30)
DAYS = (END - START).days + 1
N_CUSTOMERS = 9000

REGIONS = {  # share of customers, cities
    "North": (0.22, ["Delhi", "Chandigarh", "Jaipur", "Lucknow"]),
    "South": (0.30, ["Bengaluru", "Chennai", "Hyderabad", "Kochi"]),
    "West":  (0.30, ["Mumbai", "Pune", "Ahmedabad", "Surat"]),
    "East":  (0.18, ["Kolkata", "Bhubaneswar", "Patna", "Guwahati"]),
}
SEGMENTS, SEGMENT_W = ["Consumer", "Corporate", "Home Office"], [0.55, 0.30, 0.15]
SHIP = {  # mode: (share, min days, max days)
    "Standard Class": (0.60, 4, 6), "Second Class": (0.20, 2, 4),
    "First Class": (0.15, 1, 3), "Same Day": (0.05, 0, 0),
}
FIRST = ["Aarav", "Diya", "Rohan", "Ananya", "Kabir", "Meera", "Vikram", "Isha", "Arjun", "Priya",
         "Karan", "Neha", "Rahul", "Sneha", "Aditya", "Pooja", "Nikhil", "Riya", "Siddharth", "Tara"]
LAST = ["Sharma", "Iyer", "Reddy", "Patel", "Nair", "Gupta", "Mehta", "Das", "Singh", "Kulkarni",
        "Menon", "Joshi", "Bose", "Rao", "Shah", "Verma", "Pillai", "Chopra", "Banerjee", "Desai"]

# sub-category: (category, margin at list price, [(product name, list price)])
CATALOG = {
    "Phones":      ("Technology", 0.22, [("Smartphone 64GB", 14999), ("Smartphone 128GB", 22999), ("Smartphone Pro 256GB", 54999)]),
    "Accessories": ("Technology", 0.38, [("Wireless Earbuds", 2499), ("Phone Case", 399), ("Power Bank", 1499), ("USB-C Cable", 299)]),
    "Laptops":     ("Technology", 0.12, [("Laptop 14-inch Basic", 42999), ("Laptop 15-inch Performance", 68999), ("Tablet 10-inch", 21999)]),
    "Chairs":      ("Furniture", 0.28, [("Ergonomic Office Chair", 8999), ("Task Chair", 4499), ("Gaming Chair", 11999)]),
    "Tables":      ("Furniture", 0.18, [("Standing Desk", 15999), ("Conference Table", 24999), ("Coffee Table", 6999)]),
    "Bookcases":   ("Furniture", 0.20, [("Bookcase 5-Shelf", 6499), ("Bookcase Compact", 3499)]),
    "Paper":       ("Office Supplies", 0.42, [("A4 Paper Ream", 349), ("Notebook Pack", 599), ("Sticky Notes Bulk", 249)]),
    "Binders":     ("Office Supplies", 0.40, [("Ring Binder Set", 449), ("File Folder Pack", 299), ("Binding Machine", 3999)]),
    "Storage":     ("Office Supplies", 0.30, [("Filing Cabinet", 7999), ("Storage Box Set", 899), ("Desk Organizer", 699)]),
}
DISCOUNTS = [0, 5, 10, 15, 20, 30, 40]
DISC_W = [0.40, 0.15, 0.15, 0.10, 0.10, 0.07, 0.03]
DISC_W_FURNITURE = [0.25, 0.10, 0.15, 0.12, 0.15, 0.13, 0.10]   # furniture is discounted harder
RETURN_REASONS = ["Damaged item", "Not as described", "Changed mind", "Wrong item delivered"]
DOW_FACTOR = [1.0, 1.0, 1.0, 1.0, 1.05, 1.15, 1.15]              # Mon..Sun


def season(month):
    return {10: 1.10, 11: 1.20, 12: 1.30, 1: 0.95, 2: 0.95}.get(month, 1.0)


def build():
    R = random.Random(SEED)

    # ---- products ----
    products = []
    for sub, (cat, margin, items) in CATALOG.items():
        for name, price in items:
            cost = round(price * (1 - margin) * (0.97 + 0.06 * R.random()))
            products.append((f"P{len(products) + 1:03d}", name, cat, sub, price, cost))
    prod_ids = [p[0] for p in products]
    prod_w = [1 / (p[4] ** 0.5) for p in products]               # cheaper items sell more often
    prod = {p[0]: p for p in products}

    # ---- customers (earlier ones are the loyal, frequent buyers) ----
    reg_names = list(REGIONS)
    reg_w = [REGIONS[r][0] for r in reg_names]
    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        region = R.choices(reg_names, reg_w)[0]
        frac = i / N_CUSTOMERS
        if frac <= 0.15:
            signup = START - timedelta(days=R.randint(30, 700))
        else:
            signup = START + timedelta(days=int((frac - 0.15) / 0.85 * (DAYS - 1)))
        customers.append((f"C{i:05d}", f"{R.choice(FIRST)} {R.choice(LAST)}", R.choices(SEGMENTS, SEGMENT_W)[0],
                          region, R.choice(REGIONS[region][1]), signup.isoformat()))

    # ---- orders, order lines, returns ----
    ship_modes = list(SHIP)
    ship_w = [SHIP[m][0] for m in ship_modes]
    orders, items, returns = [], [], []
    for d in range(DAYS):
        day = START + timedelta(days=d)
        known = max(50, int(N_CUSTOMERS * (0.15 + 0.85 * d / (DAYS - 1))))
        n = round((20 + d * 0.035) * DOW_FACTOR[day.weekday()] * season(day.month) * (0.9 + 0.2 * R.random()))
        for _ in range(n):
            order_id = f"ORD-{len(orders) + 1:06d}"
            cust = customers[min(known - 1, int(known * R.random() ** 1.2))]
            mode = R.choices(ship_modes, ship_w)[0]
            ship = day + timedelta(days=R.randint(SHIP[mode][1], SHIP[mode][2]))
            orders.append((order_id, day.isoformat(), ship.isoformat(), mode, cust[0]))

            chosen = []
            for _ in range(R.choices([1, 2, 3, 4], [0.50, 0.28, 0.14, 0.08])[0]):
                pid = R.choices(prod_ids, prod_w)[0]
                if pid not in chosen:
                    chosen.append(pid)
            risky = False
            for pid in chosen:
                _, _, cat, sub, price, cost = prod[pid]
                if sub in ("Phones", "Laptops"):
                    risky = True
                qty = (R.choices([1, 2], [0.80, 0.20])[0] if cat == "Technology" else
                       R.choices([1, 2], [0.85, 0.15])[0] if cat == "Furniture" else
                       R.choices([1, 2, 3, 4, 5], [0.35, 0.28, 0.18, 0.12, 0.07])[0])
                disc = R.choices(DISCOUNTS, DISC_W_FURNITURE if cat == "Furniture" else DISC_W)[0]
                sales = round(qty * price * (1 - disc / 100))
                items.append((len(items) + 1, order_id, pid, qty, price, disc, sales, qty * cost, sales - qty * cost))

            if R.random() < (0.07 if risky else 0.04):
                back = ship + timedelta(days=R.randint(3, 14))
                if back <= END:
                    returns.append((order_id, back.isoformat(), R.choice(RETURN_REASONS)))
    return customers, products, orders, items, returns


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main():
    DATA.mkdir(exist_ok=True)
    customers, products, orders, items, returns = build()

    write_csv(DATA / "customers.csv", ["customer_id", "customer_name", "segment", "region", "city", "signup_date"], customers)
    write_csv(DATA / "products.csv", ["product_id", "product_name", "category", "sub_category", "list_price", "unit_cost"], products)
    write_csv(DATA / "orders.csv", ["order_id", "order_date", "ship_date", "ship_mode", "customer_id"], orders)
    write_csv(DATA / "order_items.csv",
              ["order_item_id", "order_id", "product_id", "quantity", "unit_price", "discount_pct", "sales", "cost", "profit"], items)
    write_csv(DATA / "returns.csv", ["order_id", "return_date", "reason"], returns)

    db_path = DATA / "ecommerce.db"
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    con.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?)", customers)
    con.executemany("INSERT INTO products VALUES (?,?,?,?,?,?)", products)
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", orders)
    con.executemany("INSERT INTO order_items VALUES (?,?,?,?,?,?,?,?,?)", items)
    con.executemany("INSERT INTO returns VALUES (?,?,?)", returns)
    con.commit()
    con.close()
    print(f"Wrote {len(orders):,} orders, {len(items):,} order lines, {len(customers):,} customers, "
          f"{len(products)} products, {len(returns):,} returns to {DATA}")


if __name__ == "__main__":
    main()
