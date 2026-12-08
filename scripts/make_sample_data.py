"""Generate a synthetic sales dataset (not real data) for demos and tests."""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(42)
products = {
    "Electronics": [("Laptop", 55000), ("Headphones", 3500), ("Smartphone", 28000), ("Smartwatch", 9000)],
    "Furniture": [("Office Chair", 7500), ("Desk", 12000), ("Bookshelf", 6000)],
    "Stationery": [("Notebook", 150), ("Pen Set", 400), ("Planner", 650)],
    "Clothing": [("Jacket", 3200), ("T-Shirt", 800), ("Jeans", 2200)],
}
regions = ["North", "South", "East", "West"]
segments = ["Consumer", "Corporate", "Small Business"]
start = date(2025, 1, 1)

rows = []
for i in range(1, 1201):
    category = random.choice(list(products))
    product, price = random.choice(products[category])
    qty = random.randint(1, 8)
    discount = random.choice([0, 0, 0.05, 0.10, 0.15])
    d = start + timedelta(days=random.randint(0, 364))
    rows.append({
        "order_id": 10000 + i,
        "order_date": d.isoformat(),
        "region": random.choice(regions),
        "category": category,
        "product": product,
        "quantity": qty,
        "unit_price": price,
        "discount": discount,
        "revenue": round(qty * price * (1 - discount), 2),
        "customer_segment": random.choice(segments),
    })

out = Path(__file__).resolve().parent.parent / "data" / "sample_sales.csv"
pd.DataFrame(rows).to_csv(out, index=False)
print(f"Wrote {len(rows)} rows to {out}")
