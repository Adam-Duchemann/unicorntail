---
name: unicorntail
description: Apply Unicorntail when implementing, fixing or reviewing code with a minimal diff, or choosing a model for a coding task based on cost, risk and verifiability.
license: MIT
---

# Unicorntail

For code changes and reviews, read [Coding rules](rules.md). Trace the affected
callers and preserve the user's requested behavior, tests and output format.

For model selection or authorized delegation, read [Model routing](routing.md).
Use the tiers available in the current host. This skill grants no permission
to delegate, switch providers or spend credits. Work inline when needed.

Before trying a cheaper worker, identify a check that can reject a plausible
wrong answer. For example, verify a query against expected rows including ties
and missing values. A query that runs successfully can still be wrong.

Check the result independently. If a permitted fallback also fails, report
what remains unresolved. Distinguish actual calls from suggested routes and
measured usage from estimated cost. Run paid benchmarks only on request.
