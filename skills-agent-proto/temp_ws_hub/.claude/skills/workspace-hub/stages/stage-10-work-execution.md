Stage 10 · Work Execution | task_agent | heavy | parallel-optional
Entry: WRK-NNN-lifecycle.html#s7-s9, routing.yaml
IMPORTANT: Write evidence files via Write tool only — never Bash echo/sed/cat.
TDD MANDATORY: write failing tests before any implementation code.
Checklist:
0. scripts-over-LLM check (MANDATORY first step): before coding any non-trivial operation
   inline, ask "Does a script already exist for this? Will this logic recur?" If yes to
   either → write or call the script; do not inline via LLM prose. Applies to: data
   transforms, file mutations, gate checks, report generation, index rebuilds.
   Rule: .claude/rules/patterns.md §Scripts Over LLM Judgment.
1. EnterPlanMode — plan test and file strategy before any implementation writes
2. Invoke superpowers/test-driven-development skill
3. Write ALL failing tests first (Red); confirm test collection
4. Implement minimum code to pass (Green); no untested code
5. Refactor while tests stay green
6. Parallel-optional: dispatch independent file sets to parallel agents
7. Write evidence/execute.yaml (integrated_repo_tests ≥3, execution_summary)
8. Update lifecycle HTML Stage 10 section
Exit: evidence/execute.yaml (≥3 test entries all passing)
