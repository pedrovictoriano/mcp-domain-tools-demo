"""Run the server over stdio: python -m finance_mcp

The ledger file comes from FINANCE_DB (default: finance.db in the current folder).
"""
import os

from .ledger import Ledger
from .server import build_server

if __name__ == "__main__":
    build_server(Ledger(os.environ.get("FINANCE_DB", "finance.db"))).run()
