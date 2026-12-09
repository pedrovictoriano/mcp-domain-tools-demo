"""Fill a ledger with one invented month, to try the server by hand:
python -m finance_mcp.seed  (writes to FINANCE_DB, default finance.db)

All values are fictional.
"""
import os

from .ledger import Ledger

DEMO_MONTH = [
    ("2026-11-01", 5200.00, "salary", "Monthly salary"),
    ("2026-11-03", 1450.00, "rent", "Apartment rent"),
    ("2026-11-05", 312.47, "groceries", "Weekly groceries"),
    ("2026-11-08", 89.90, "utilities", "Internet plan"),
    ("2026-11-12", 64.30, "transport", "Ride app, airport"),
    ("2026-11-14", 800.00, "freelance", "Landing page for a friend"),
    ("2026-11-19", 120.00, "leisure", "Dinner out"),
    ("2026-11-26", 297.15, "groceries", "Weekly groceries"),
]

if __name__ == "__main__":
    ledger = Ledger(os.environ.get("FINANCE_DB", "finance.db"))
    for row in DEMO_MONTH:
        ledger.record(*row)
    print(ledger.month_summary("2026-11"))
