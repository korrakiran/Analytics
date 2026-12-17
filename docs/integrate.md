# Integrating Analytics

Copy this prompt into an AI coding agent working in the host repository.

```text
Implement natural-language business analytics using the Analytics service
at https://github.com/korrakiran/Analytics.

Inspect the app's data model, database, authentication, permissions, tenant
boundaries, UI conventions, deployment configuration and tests. Reuse existing
identity and authorization. Keep the Analytics service on a private network and
call it only from a trusted server. Derive the tenant ID from authenticated,
authorized membership, never directly from client input. Do not expose the
service credential or database credentials to a browser.

Map the app's approved business metrics and dimensions into the service's
catalog and backing database view. Use a dedicated read-only database role,
restrict its access to the approved view, and independently enforce tenant
isolation in the database where possible. Confirm that metrics, date semantics,
currency, and business definitions are correct with the data owner. Never allow
model output to execute as arbitrary SQL.

Add the server-side request and response flow and a useful UI that displays
results, units, any grouping, and empty results. Handle unsupported questions,
invalid plans, provider outages, rate limits and timeouts. Escape displayed
values. Add tests for tenant isolation, unauthorized access, unsupported
questions, empty results and the host's relevant permissions. Update setup and
operations documentation and environment examples. Run the relevant tests and
report what was changed, verified, and still needs deployment configuration.
```

The user-facing application is responsible for authentication and authorization.
Tenant isolation also depends on correctly configuring the database and mapping
its tenant identifiers. Keep the catalog small and review its SQL expressions.
