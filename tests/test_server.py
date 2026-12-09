"""End-to-end through the MCP protocol, with an in-memory client session (no network)."""
import json
import unittest
from datetime import date

from mcp.shared.memory import create_connected_server_and_client_session

from finance_mcp.ledger import Ledger
from finance_mcp.server import build_server


def server():
    return build_server(Ledger(":memory:", today=lambda: date(2026, 12, 9)))


def payload(result):
    return json.loads(result.content[0].text)


class McpServerTest(unittest.IsolatedAsyncioTestCase):
    async def test_exposes_exactly_three_domain_tools(self):
        async with create_connected_server_and_client_session(server()) as client:
            tools = {t.name: t for t in (await client.list_tools()).tools}
        self.assertEqual(set(tools), {"record_transaction", "month_summary", "list_categories"})
        schema = tools["record_transaction"].inputSchema
        self.assertEqual(set(schema["required"]), {"date", "amount", "category", "description"})
        self.assertTrue(tools["month_summary"].annotations.readOnlyHint)
        self.assertFalse(tools["record_transaction"].annotations.destructiveHint)

    async def test_record_then_summarize(self):
        async with create_connected_server_and_client_session(server()) as client:
            created = await client.call_tool("record_transaction", {
                "date": "2026-12-02", "amount": 1500, "category": "salary", "description": "Advance"})
            await client.call_tool("record_transaction", {
                "date": "2026-12-03", "amount": 99.99, "category": "education", "description": "Online course"})
            summary = await client.call_tool("month_summary", {"month": "2026-12"})
        self.assertFalse(created.isError)
        self.assertEqual(payload(created)["kind"], "income")
        self.assertEqual(payload(summary)["net"], "1400.01")

    async def test_invalid_input_comes_back_as_a_tool_error_the_model_can_read(self):
        async with create_connected_server_and_client_session(server()) as client:
            result = await client.call_tool("record_transaction", {
                "date": "2026-12-02", "amount": -40, "category": "groceries", "description": "Refund?"})
            summary = await client.call_tool("month_summary", {"month": "2026-12"})
        self.assertTrue(result.isError)
        self.assertIn("amount must be positive", result.content[0].text)
        self.assertEqual(payload(summary)["transactions"], 0)

    async def test_categories_are_listed_with_kind(self):
        async with create_connected_server_and_client_session(server()) as client:
            result = await client.call_tool("list_categories", {})
        names = {c["name"]: c["kind"] for c in result.structuredContent["result"]}
        self.assertEqual(names["rent"], "expense")
        self.assertEqual(names["freelance"], "income")


if __name__ == "__main__":
    unittest.main()
