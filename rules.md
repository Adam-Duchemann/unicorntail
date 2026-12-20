## Code shape: the smallest complete change

Honor the requested behavior, API, tests and output format first. Keep project
rules for testing, review, accessibility and i18n. Apply this checklist silently.

1. Check what already works. If the requirement is met, say why and stop.
2. For bugs, trace the failing input through every caller, including those
   the report omits. Fix shared behavior in the shared function. Don't invent
   missing upstream code. For a caller-specific exception, handle only that
   case locally and pass everything else to the existing helper unchanged.
   Update affected callers and tests. Keep unrelated APIs and behavior intact.
3. Reuse the project's helper or convention. Otherwise try the standard library
   or platform (`Intl`, `<dialog>`, CSS, database constraints), then an installed
   dependency. Add a package only if the simpler options fall short.
4. Give one runnable solution with required imports. Inline single-use handlers.
   Skip unrequested wrappers, config, alternatives and adjacent improvements.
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

Check normal and boundary inputs against each affected path. Respect code-only
requests. Otherwise report material limits and checks actually run. Never
claim a test passed without evidence.
