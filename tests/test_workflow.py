import asyncio
import json

import httpx
import pytest
from pydantic import ValidationError

from analytics.database import compile_query
from analytics.schema import Plan
from analytics.workflow import run_analysis


def test_compile_binds_tenant_and_untrusted_filter():
    attack = "west' OR 1=1 --"
    sql, args = compile_query(
        Plan(metric="revenue", region=attack, dimensions=["product"]), "tenant-a"
    )
    assert "tenant_id = $1" in sql
    assert attack not in sql
    assert args == ["tenant-a", attack, 20]
    assert "region = $2" in sql


@pytest.mark.parametrize(
    "value",
    [
        {"metric": "revenue; DROP TABLE analytics_sales"},
        {"metric": "revenue", "dimensions": ["tenant_id"]},
        {"metric": "orders", "limit": 101},
        {"metric": "revenue", "sql": "SELECT *"},
        {"metric": "revenue", "dimensions": ["region", "region"]},
        {"metric": "revenue", "start_date": "2026-02-02", "end_date": "2026-01-01"},
    ],
)
def test_plan_rejects_unsupported_fields(value):
    with pytest.raises(ValidationError):
        Plan.model_validate(value)


class Transaction:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass


class Connection:
    def __init__(self):
        self.calls = []

    def transaction(self, readonly):
        assert readonly
        return Transaction()

    async def execute(self, sql, *args):
        if "set_config" in sql:
            assert args[0] in ("a", "b")
        else:
            assert "statement_timeout" in sql

    async def fetch(self, sql, *args):
        self.calls.append((sql, args))
        return [{"revenue": 12}] if args[0] == "a" else [{"revenue": 99}]


class Pool:
    def __init__(self):
        self.connection = Connection()

    def acquire(self):
        connection = self.connection

        class Acquired:
            async def __aenter__(self):
                return connection

            async def __aexit__(self, *args):
                pass

        return Acquired()


def model_for(payload, finish_reason="stop"):
    async def handler(request):
        body = json.loads(request.content)
        assert body["model"] == "gpt-4.1-mini"
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "finish_reason": finish_reason,
                        "message": {"content": json.dumps(payload)},
                    }
                ]
            },
        )

    return httpx.AsyncClient(
        transport=httpx.MockTransport(handler), base_url="http://model/v1/"
    )


def test_graph_uses_trusted_tenant_and_returns_data():
    async def run():
        pool = Pool()
        async with model_for({"metric": "revenue"}) as model:
            a = await run_analysis("revenue", "a", pool, model)
            b = await run_analysis("revenue", "b", pool, model)
        assert a["rows"] == [{"revenue": 12}]
        assert b["rows"] == [{"revenue": 99}]
        assert [call[1][0] for call in pool.connection.calls] == ["a", "b"]

    asyncio.run(run())


@pytest.mark.parametrize(
    "payload,finish",
    [
        ({"unsupported": True}, "stop"),
        ({"metric": "revenue", "sql": "DELETE"}, "stop"),
        ({"metric": "revenue"}, "length"),
    ],
)
def test_graph_abstains_without_database_query(payload, finish):
    async def run():
        pool = Pool()
        async with model_for(payload, finish) as model:
            result = await run_analysis("question", "a", pool, model)
        assert result["status"] == "unsupported"
        assert result["rows"] == []
        assert pool.connection.calls == []

    asyncio.run(run())
