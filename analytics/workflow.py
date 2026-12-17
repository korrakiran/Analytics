"""LangGraph workflow with separate planning, execution and result nodes."""

from dataclasses import dataclass
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from .database import execute_plan
from .planner import PlanningError, make_plan
from .schema import Plan


@dataclass(frozen=True)
class Context:
    tenant: str
    pool: object
    model: object


class State(TypedDict, total=False):
    question: str
    plan: Plan
    error: str
    rows: list[dict]
    result: dict


async def plan_question(state: State, runtime: Runtime[Context]):
    try:
        return {"plan": await make_plan(state["question"], runtime.context.model)}
    except PlanningError as exc:
        return {"error": str(exc)}


async def query_database(state: State, runtime: Runtime[Context]):
    return {
        "rows": await execute_plan(
            state["plan"], runtime.context.tenant, runtime.context.pool
        )
    }


async def format_result(state: State):
    plan = state["plan"]
    rows = state["rows"]
    return {
        "result": {
            "status": "ok",
            "answer": f"Returned {len(rows)} row(s) for {plan.metric}, with a maximum of {plan.limit}.",
            "methodology": "Tenant-filtered aggregates ordered by metric descending. Dates are inclusive.",
            "row_limit": plan.limit,
            "may_be_truncated": len(rows) == plan.limit,
            "columns": [*plan.dimensions, plan.metric],
            "rows": rows,
            "plan": plan.model_dump(mode="json"),
        }
    }


async def abstain(state: State):
    return {
        "result": {
            "status": "unsupported",
            "answer": state["error"],
            "columns": [],
            "rows": [],
            "plan": None,
        }
    }


def build_graph():
    graph = StateGraph(State, context_schema=Context)
    for node in (plan_question, query_database, format_result, abstain):
        graph.add_node(node)
    graph.add_edge(START, "plan_question")
    graph.add_conditional_edges(
        "plan_question",
        lambda state: "error" not in state,
        {True: "query_database", False: "abstain"},
    )
    graph.add_edge("query_database", "format_result")
    graph.add_edge("format_result", END)
    graph.add_edge("abstain", END)
    return graph.compile()


graph = build_graph()


async def run_analysis(question: str, tenant: str, pool, model):
    state = await graph.ainvoke(
        {"question": question}, context=Context(tenant, pool, model)
    )
    return state["result"]
