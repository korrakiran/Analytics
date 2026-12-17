"""Compile a validated plan to parameterized SQL and execute with a deadline."""

import datetime
import decimal

DIMENSIONS = {
    "region": "region",
    "product": "product",
    "month": "date_trunc('month', order_date)::date",
}
METRICS = {
    "revenue": "SUM(revenue)",
    "orders": "SUM(orders)",
    "average_order_value": "SUM(revenue)::numeric / NULLIF(SUM(orders), 0)",
}


def compile_query(plan, tenant):
    select = [f'{DIMENSIONS[d]} AS "{d}"' for d in plan.dimensions]
    select.append(f'{METRICS[plan.metric]} AS "{plan.metric}"')
    args = [tenant]
    predicates = ["tenant_id = $1"]
    for column, value, operator in (
        ("order_date", plan.start_date, ">="),
        ("order_date", plan.end_date, "<="),
        ("region", plan.region, "="),
        ("product", plan.product, "="),
    ):
        if value is not None:
            args.append(value)
            predicates.append(f"{column} {operator} ${len(args)}")
    sql = (
        "SELECT "
        + ", ".join(select)
        + " FROM analytics_sales WHERE "
        + " AND ".join(predicates)
    )
    if plan.dimensions:
        sql += " GROUP BY " + ", ".join(DIMENSIONS[d] for d in plan.dimensions)
    sql += f' ORDER BY "{plan.metric}" DESC NULLS LAST'
    if plan.dimensions:
        sql += ", " + ", ".join(f'"{d}" ASC NULLS LAST' for d in plan.dimensions)
    args.append(plan.limit)
    sql += f" LIMIT ${len(args)}"
    return sql, args


def json_value(value):
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (datetime.date, datetime.datetime)):
        return value.isoformat()
    return value


async def execute_plan(plan, tenant, pool):
    sql, args = compile_query(plan, tenant)
    async with pool.acquire() as connection, connection.transaction(readonly=True):
        await connection.execute("SET LOCAL statement_timeout = '5s'")
        await connection.execute("SELECT set_config('app.tenant_id', $1, true)", tenant)
        rows = await connection.fetch(sql, *args)
    return [{k: json_value(v) for k, v in dict(row).items()} for row in rows]
