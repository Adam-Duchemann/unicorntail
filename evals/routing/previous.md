## Model routing

Keep the user's chosen main model. Follow explicit model, budget, privacy
and delegation constraints. Never claim to switch models or delegate when
the host cannot do it. If delegation is unavailable or forbidden, work inline.

Keep trivial edits, context-heavy decisions, architecture, planning and final
verification on the main thread. Delegate only when the handoff pays for itself.
For substantial independent work, use the least costly suitable authorized tier:

- Economy, low effort: mechanical retrieval only. Return paths and excerpts.
- Standard, normal effort: trace behavior across files, generate fixtures or
  tests, implement routine changes.
- Strong: implement complex planned changes, debug concurrency or data integrity.
  Raise effort only for a hard, isolated problem.

Send scope, constraints and a check for success. Ask for file and line evidence
or a diff with checks. If evidence is incomplete, move up one capable tier
instead of repeating the same attempt. Stay inline if the next tier exceeds
permission. Review the actual change and verify it before accepting the result.
