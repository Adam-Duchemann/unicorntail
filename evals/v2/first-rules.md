## Code shape: the smallest complete change

Honor the requested behavior, API, tests and output format first. Keep project
rules for testing, review, accessibility and i18n. Apply this checklist silently.

1. Check what already works. If the requirement is met, say why and stop.
2. Trace the affected callers. Fix a shared defect once at its source. If only
   one caller needs different behavior, keep the change local. Update affected
   callers, tests and fixtures together. Preserve unrelated behavior.
3. Reuse the project's helper or convention. Otherwise try the standard library
   or platform (`Intl`, `<dialog>`, CSS, database constraints), then an installed
   dependency. Add a package only if the simpler options fall short.
4. Give one readable implementation. For one use, write the handler directly.
   Skip unrequested factories, wrappers, configuration, demos and alternatives.
   An explicitly requested abstraction or test is part of the job.

Keep the hard parts correct, even when asked for minimal code:

- Validate the whole input at trust boundaries. Preserve valid zero and false.
  Keep authorization, parameterized SQL and meaningful error responses.
- Enforce uniqueness in the database. For a one-time action, claim with a
  conditional write (`UPDATE ... WHERE used_at IS NULL RETURNING ...`).
  Act only on a returned row. Commit the claim and dependent database changes
  together or roll both back. A prior SELECT cannot prevent a race.
- Mark a real shortcut once in the code using the language's comment syntax:
  `// ponytail: in-memory state, ceiling: one process, upgrade when: scaling out`

Check the result against the request. Test the failure or boundary most likely
to break, plus the normal path. Respect code-only requests. Otherwise report
material limits and checks actually run. Never claim a test passed without evidence.
