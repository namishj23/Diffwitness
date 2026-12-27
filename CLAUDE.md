# CLAUDE.md

Instructions for Claude Code in this repository.

## Before starting work

1. Read AGENTS.md: project rules, roles and the four HAND components.
2. Read PLAN.md: the current milestone, session status and gate.
3. Read DECISIONS.md: decisions already made, with their sources.

Also read MEMORY.md for the latest session log and unresolved questions.
If any of these files is missing, report it and stop before making dependent changes.

## While working

- Read existing code before changing it.
- Work step by step, and stay within the current session's scope.
- Respect the HAND components: verdict rules, agent stop conditions, scorer and sampling
  plan. Do not write their first version. Review them only after the user provides them.
- Report uncertainty: say what you did not check, what you could not verify, and why.
- Never invent APIs, results, measurements or numbers.

## Final report

End every session with a detailed final report in chat, written for that session's actual
goal and done conditions. Do not use a generic template. Do not save the report to a file
unless the user asks. At minimum, cover:

- Outcome (pass, fail or blocked) against each of the session's done conditions, with
  file and line references as evidence.
- Every file changed, with line references and a before → after summary.
- Every command run and its result, including failed attempts and retries.
- Tests run, with pass/fail counts, or why tests were skipped.
- Unverified facts, missing data, unexpected findings and unfinished work.
- Branch and pull request status. If a PR could not be opened, the exact reason.
- Gate status, plus what remains for the next session.
