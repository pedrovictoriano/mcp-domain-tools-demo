"""MCP server: three domain tools over the ledger, and nothing else.

The tool descriptions are written for the model that calls them: they say what the
tool is for, what each field means and what the server will refuse.
"""
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .ledger import Ledger

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
APPEND_ONLY = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)


def build_server(ledger: Ledger) -> FastMCP:
    mcp = FastMCP("personal-finance-demo")

    @mcp.tool(annotations=APPEND_ONLY)
    def record_transaction(date: str, amount: float, category: str, description: str,
                           confirm_duplicate: bool = False) -> dict:
        """Record one income or expense.

        date: day it happened, YYYY-MM-DD, not in the future.
        amount: positive value with at most two decimals (e.g. 42.90). Never negative:
            the category decides whether it is income or expense.
        category: one of the names returned by list_categories.
        description: short text, 1 to 120 characters.
        confirm_duplicate: set to true only when the user confirms that an identical
            transaction (same date, amount, category and description) really happened twice.
        Returns the stored transaction with its id.
        """
        return ledger.record(date, amount, category, description, confirm_duplicate)

    @mcp.tool(annotations=READ_ONLY)
    def month_summary(month: str) -> dict:
        """Income, expenses, net result and totals per category for one month (YYYY-MM).
        Amounts are decimal strings, exact to the cent."""
        return ledger.month_summary(month)

    @mcp.tool(annotations=READ_ONLY)
    def list_categories() -> list[dict]:
        """The categories a transaction can use, each with its kind (income or expense)."""
        return ledger.categories()

    return mcp
