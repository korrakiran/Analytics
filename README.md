# Analytics Agent

A standalone FastAPI service that answers natural-language questions over a
fixed business analytics catalog using LangGraph, OpenAI and PostgreSQL.
The model produces a constrained plan. The service validates that plan and
compiles parameterized SQL with a mandatory tenant filter.

![Analytics workflow](docs/workflow.svg)

[Full-size workflow](docs/workflow.svg) · [Mermaid source](docs/workflow.mmd) ·
[Integration guide](docs/integrate.md) · [Verification](docs/verification.md)

Blue denotes a model call, green deterministic operations, yellow a decision,
and purple external services. Solid lines show execution flow and dotted lines
show external calls. The host authorizes the tenant before making a request.

## Run locally

Requires Docker Compose v2. The demo uses PostgreSQL and a simulated model.
It contains fictional data and development credentials. Use on a trusted machine.

```sh
git clone https://github.com/korrakiran/Analytics.git
cd Analytics
docker compose up --build -d --wait
curl -fsS localhost:8005/ready
curl -fsS localhost:8005/query \
  -H 'Authorization: Bearer local-analytics-key' \
  -H 'Content-Type: application/json' \
  -d '{"tenant":"acme","question":"Show revenue by region"}'
docker compose down
```

Open http://localhost:8005/docs for interactive API documentation. The local
simulator is a deterministic test fixture. Its interpretation is limited and
does not demonstrate language understanding.

## Supported analytics

The reporting view `analytics_sales` supplies `tenant_id`, `order_date`,
`region`, `product`, `revenue` and `orders`. The catalog supports revenue,
orders and average order value, grouped by region, product or month. It accepts
up to two dimensions, optional region and product filters, inclusive start and
end dates, and at most 100 result rows. Unsupported or invalid plans abstain.
Only fixed catalog expressions become SQL. Dates and filter values are bound
parameters. Each query includes the tenant and runs in a read-only transaction
with a statement timeout. The result includes the plan, columns and rows so the
host can display how the answer was calculated.

## Security and deployment

The service key grants access across tenants. Keep the API private, authenticate
users in the host, authorize membership and derive tenant IDs server-side. Use
TLS and network controls, rotate secrets, and use a dedicated least-privilege
read-only PostgreSQL role with access only to approved reporting views. The demo uses PostgreSQL row-level security with a transaction-local tenant
context. Configure and verify equivalent database isolation in production. Review each view and
metric with the data owner. Protect sensitive fields and query logs.

Configure `DATABASE_URL`, `ANALYTICS_API_KEY` and `OPENAI_API_KEY`. The service
uses OpenAI by default. `OPENAI_BASE_URL` points to an OpenAI-compatible
provider. The Compose defaults use a simulator and must be changed for live
requests. Live model requests send the question to the provider and incur cost.
`MAX_INFLIGHT` defaults to 16 per process and `DEADLINE_SECONDS` to 15.
The database statement timeout is five seconds. Health endpoints are `/live`
and `/ready`. HTTP 401 indicates invalid credentials, 429 overload, 503 a
dependency problem and 504 a timeout.

Requests are stateless and replicas can be scaled horizontally behind a private
load balancer. Each replica consumes database connections and model quota.
Size database pools and provider limits before increasing replica count. Local
smoke tests do not establish production capacity.

## Code layout

- `analytics/workflow.py` assembles the LangGraph and formats results.
- `analytics/planner.py` defines the model prompt and validates its plan.
- `analytics/schema.py` defines the fixed catalog and plan constraints.
- `analytics/database.py` compiles and executes parameterized SQL.
- `analytics/app.py` handles HTTP, admission and dependency lifecycle.
- `analytics/simulator.py` provides a local model fixture.
- `db/init.sql` creates the demonstration data and restricted reader.

## Tests

Install dependencies and pytest, then run `python -m pytest -q`. The unit tests
use a simulated database. Run `python demo.py` against the Compose stack for
a real PostgreSQL and simulated model check. Never point
tests or load generators at production data without a separate review.

## Database isolation

The service sets `app.tenant_id` locally inside each read-only transaction.
The demo enables row-level security on the base table and uses a PostgreSQL 15+
security-invoker view. See [db/init.sql](db/init.sql). The reader must not own
the table, be a superuser, or have BYPASSRLS. Database owners should verify the
actual host schema, grants and policies. A custom setting is writable by the
database role, so it does not protect against a compromised service or arbitrary
SQL execution by that role. The service's validated SQL compiler and the host's
authorization remain essential. Review each returned plan for business accuracy.
