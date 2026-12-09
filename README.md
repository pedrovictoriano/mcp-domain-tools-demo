# mcp-domain-tools-demo

An MCP server that gives an AI agent **domain tools** over a personal finance ledger (record a transaction, summarize a month, list categories) instead of a database connection. All data is fictional.

## Why domain tools and not raw SQL

The quickest way to let an agent "use the database" is a single `run_sql(query)` tool. It works in a demo and fails in ways that are expensive later:

| With a raw SQL tool, the agent can... | Here, instead... |
|---|---|
| `DELETE` or `DROP` by mistake, or because a prompt injection told it to | there is no delete, update or query tool; the ledger is append-only through the server |
| store `-42.9` as an expense one day and `42.90` the next | amounts must be positive; the category decides income vs expense |
| write `Groceries`, `groceries` and `supermarket`, splitting the report three ways | the category must come from a fixed list, and the error message lists the valid ones |
| accumulate floats (adding `0.1` ten times with `+=` gives `0.9999999999999999`) | amounts are validated to two decimals and stored as integer cents |
| record the same expense twice after a timeout retry | an identical transaction is refused unless the caller sets `confirm_duplicate=true` |
| put a typo like `4290` for `42.90` straight into the totals | amounts above a sanity cap are refused with a "check for a typo" message |

Every rule lives in one place (`finance_mcp/ledger.py`). The MCP layer (`finance_mcp/server.py`) only describes the tools for the model and forwards the call, so a rule cannot be skipped by calling the server differently. When a rule refuses an input, the agent gets a tool error with a message it can act on (`amount must be positive...`), not a stack trace.

## Tools

| Tool | What it does | Annotations |
|---|---|---|
| `record_transaction(date, amount, category, description, confirm_duplicate=false)` | Validates and stores one income or expense; returns it with its id | not read-only, not destructive |
| `month_summary(month)` | Income, expenses, net and totals per category for `YYYY-MM`, as exact decimal strings | read-only |
| `list_categories()` | The allowed categories and whether each is income or expense | read-only |

## Run it

Python 3.10 or newer.

```bash
pip install -r requirements.txt
python -m unittest                  # 15 tests, offline
python -m finance_mcp.seed          # optional: one invented month into finance.db (run once)
python -m finance_mcp               # MCP server over stdio
```

`FINANCE_DB` chooses the SQLite file (default `finance.db` in the current folder). To use it from an MCP client such as Claude Desktop, add a server entry like:

```json
{
  "mcpServers": {
    "finance-demo": {
      "command": "python",
      "args": ["-m", "finance_mcp"],
      "cwd": "/path/to/mcp-domain-tools-demo",
      "env": { "FINANCE_DB": "/path/to/finance.db" }
    }
  }
}
```

## What the tests prove

- **Through the MCP protocol** (an in-memory client session from the official SDK, no network): the server exposes exactly three tools, with the required fields and read-only annotations as declared; a recorded transaction shows up in the month summary; an invalid call comes back as a tool error with a readable message, and nothing is stored.
- **The domain rules**: zero, negative, non-numeric, NaN, infinite, three-decimal and above-cap amounts are refused; impossible, badly formatted and future dates are refused; unknown categories are refused with the valid list; duplicates need explicit confirmation; descriptions are trimmed and limited.
- **The math**: the invented month sums to exactly 6000.00 income, 2333.82 expenses and 3666.18 net, and ten 0.10 expenses add up to exactly 1.00 (accumulating 0.1 ten times as a float gives 0.9999999999999999).

The server was also checked by hand over stdio with the SDK's stdio client: it lists the three tools and returns the seeded month's summary.

## Limits

- **stdio only, no authentication.** It is meant to run locally next to the client. Exposing it over HTTP would need a transport with authentication (for example a bearer token checked on every request) and TLS.
- **No edit or delete on purpose.** A real ledger needs corrections; the design choice is to add them as their own narrow tools (for example "reverse transaction N" that records an opposite entry and keeps history), never as a free-form update.
- Single currency, single user, SQLite. The categories are a fixed list in code.
