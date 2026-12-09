"""The domain: a small personal finance ledger with the rules an agent must not bypass.

The MCP server only exposes what this module allows. Every rule lives here, once:
- amounts are positive, have at most two decimals, are capped, and are stored as
  integer cents (no float rounding in totals);
- the category must be one of a fixed list, and it decides income vs expense;
- dates are real calendar dates, not in the future;
- the same transaction recorded twice is rejected unless the caller confirms it,
  because agents retry on timeouts.
There is no delete, no update and no free-form query.
"""
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation

MAX_AMOUNT = Decimal("100000.00")
MAX_DESCRIPTION = 120

CATEGORIES = {
    "groceries": ("expense", "Supermarket and food for home"),
    "rent": ("expense", "Rent and condo fees"),
    "utilities": ("expense", "Power, water, internet, phone"),
    "transport": ("expense", "Fuel, public transport, ride apps"),
    "health": ("expense", "Pharmacy, appointments, health plan"),
    "leisure": ("expense", "Restaurants, streaming, trips"),
    "education": ("expense", "Courses, books, certifications"),
    "salary": ("income", "Monthly salary"),
    "freelance": ("income", "Paid side projects"),
    "other-income": ("income", "Refunds, gifts, anything else that comes in"),
}


class ValidationError(ValueError):
    """Input the ledger refuses. The message tells the caller how to fix it."""


def parse_amount(value) -> int:
    try:
        amount = Decimal(str(value).strip())
    except InvalidOperation:
        raise ValidationError(f"amount must be a number like 42.90, got {value!r}")
    if not amount.is_finite() or amount <= 0:
        raise ValidationError(f"amount must be positive, got {value!r}; the category already says if it is income or expense")
    if amount.as_tuple().exponent < -2:
        raise ValidationError(f"amount has more than two decimals: {value!r}")
    if amount > MAX_AMOUNT:
        raise ValidationError(f"amount {value!r} is above the {MAX_AMOUNT} limit; check for a typo")
    return int(amount * 100)


def parse_date(value: str, today: date) -> str:
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError(f"date must be YYYY-MM-DD, got {value!r}")
    if day > today:
        raise ValidationError(f"date {value} is in the future (today is {today.isoformat()})")
    return day.isoformat()


def parse_month(value: str) -> str:
    try:
        date.fromisoformat(f"{value}-01")
    except (TypeError, ValueError):
        raise ValidationError(f"month must be YYYY-MM, got {value!r}")
    return value


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


class Ledger:
    def __init__(self, path: str = ":memory:", today=date.today):
        self.db = sqlite3.connect(path)
        self.today = today
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY,
                date TEXT NOT NULL,
                amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
                category TEXT NOT NULL,
                description TEXT NOT NULL
            )""")

    def record(self, date: str, amount, category: str, description: str, confirm_duplicate: bool = False) -> dict:
        day = parse_date(date, self.today())
        cents = parse_amount(amount)
        if category not in CATEGORIES:
            raise ValidationError(f"unknown category {category!r}; use one of: {', '.join(CATEGORIES)}")
        text = " ".join(str(description).split())
        if not text or len(text) > MAX_DESCRIPTION:
            raise ValidationError(f"description must have 1 to {MAX_DESCRIPTION} characters")
        duplicate = self.db.execute(
            "SELECT id FROM transactions WHERE date=? AND amount_cents=? AND category=? AND description=?",
            (day, cents, category, text)).fetchone()
        if duplicate and not confirm_duplicate:
            raise ValidationError(
                f"identical transaction already recorded (id {duplicate[0]}); "
                "if this is really a second one, call again with confirm_duplicate=true")
        with self.db:
            cur = self.db.execute(
                "INSERT INTO transactions (date, amount_cents, category, description) VALUES (?, ?, ?, ?)",
                (day, cents, category, text))
        return {"id": cur.lastrowid, "date": day, "amount": money(cents), "category": category,
                "kind": CATEGORIES[category][0], "description": text}

    def month_summary(self, month: str) -> dict:
        month = parse_month(month)
        rows = self.db.execute(
            "SELECT category, SUM(amount_cents), COUNT(*) FROM transactions "
            "WHERE substr(date, 1, 7) = ? GROUP BY category ORDER BY SUM(amount_cents) DESC",
            (month,)).fetchall()
        totals = {"income": 0, "expense": 0}
        by_category = []
        for category, cents, count in rows:
            kind = CATEGORIES[category][0]
            totals[kind] += cents
            by_category.append({"category": category, "kind": kind, "total": money(cents), "count": count})
        return {
            "month": month,
            "income": money(totals["income"]),
            "expenses": money(totals["expense"]),
            "net": money(totals["income"] - totals["expense"]),
            "transactions": sum(c["count"] for c in by_category),
            "by_category": by_category,
        }

    @staticmethod
    def categories() -> list[dict]:
        return [{"name": n, "kind": k, "description": d} for n, (k, d) in CATEGORIES.items()]
