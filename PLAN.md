# PLAN.md: DiffWitness

Source: Roadmap v2 (28 December 2026). It takes precedence over the 26 December spec
(DECISIONS.md D10).

Status on 2026-12-29:
- The planning documents are aligned with Roadmap v2. The bootstrap branch was pushed and
  its pull request opened on 2026-12-29. Merging it is the user's decision.
- Milestone 1 has not started. All eight of its sessions are pending, and Gate 1 has not
  passed.
- There is no application code.

## Milestones (summary)

Hours, gates and models are from v2 p.1 and p.4–8. All hours are estimates of the user's
own time (DECISIONS.md D3, D13). Re-plan after milestone 2. Do not start a milestone until
the one before it passes its gate (v2 p.1).

| # | Milestone | Hours | Gate to pass (v2 p.1 summary) | Claude Code model and effort | Status |
|---|-----------|-------|-------------------------------|------------------------------|--------|
| 1 | Two-version runner | 16 | 14 of 20 PRs build on both versions, one known regression reproduced, sandbox tests pass | per session, see below | pending |
| 2 | Scorer and baseline | 18 | Baseline scored on the tuning PRs with cost logged; buildable final-test PRs counted | Opus 5.6, high | not started |
| 3 | Test-writing agent | 26 | 60% of tuning PRs get a test that runs and reaches a changed line | Opus 5.6, high | not started |
| 4 | Filters and declared check | 18 | Precision 0.65 and recall 0.40 on the tuning PRs | Opus 5.6, high | not started |
| 5 | Frozen benchmark | 14 | Raw results committed with the config hash that produced them | Sonnet 5.6, medium | not started |
| 6 | Real-world study | 18 | Every flagged case checked by hand | Sonnet 5.6, medium | not started |
| 7 | Release and demo | 12 | A stranger can install and run it from the README | Sonnet 5.6, medium; Opus 5.6, high for the GitHub Action | not started |
|   | **Total** | **122** | About 24 weeks at 5 hours a week, 12 at 10, 8 at 15, 6 at 20 | | |

Milestones 2 to 7 stay at this summary level until they are planned.

## Milestone 1: Two-version runner

- **Goal:** run one test against two versions of a project, safely, and show that enough of
  the benchmark builds on the user's Mac (v2 p.4).
- **Estimate:** 16 hours, as 8 sessions of about 2 hours. This estimate is unverified.
- **Status:** **pending**, not started.

### Sessions

| # | Session | Work (v2 p.4) | Claude Code model and effort | Status |
|---|---------|---------------|------------------------------|--------|
| 1 | Split and sample **HAND** | The user writes the sampling rules. Claude Code writes a seeded script that follows them. It puts 20 regression and 20 clean PRs in tuning and 114 in the final test, keeping each project on one side. The script then draws 10 and 10 from tuning for this gate. Commit the split file. | Sonnet 5.6, high | pending |
| 2 | Sandbox | Build the container runner with the safety rules (AGENTS.md). Prove them with hostile scripts that read environment variables, open a connection, loop forever and flood the output. | Opus 5.6, high | pending |
| 3 | Old version | Build one tuning PR at its before commit and run one test. Install packages as they were on the PR's merge date, using uv with `--exclude-newer`. | Sonnet 5.6, high | pending |
| 4 | New version | Do the same at the after commit, with the same Python and the same package versions. If the PR changes its own dependencies, record that. | Sonnet 5.6, high | pending |
| 5 | Results | Run each test three times per version. Record pass, fail, error or timeout, and save the output. | Sonnet 5.6, high | pending |
| 6 | Verdict rules **HAND** | The user writes the function and its tests, following v2's definition (see below). | Opus 5.6, high (review only) | pending |
| 7 | Run the 20 | Run all 20 overnight, with resume. Give every failure a named cause. Spend at most 30 minutes fixing any one PR. | Sonnet 5.6, medium | pending |
| 8 | Gate | Pick one regression PR from the 20, find the project's own fix, and take the test from it. That test should pass on old and fail on new. Run the full suite and record the counts. | Sonnet 5.6, high | pending |
|   | **Total** | **8 sessions, about 2 h each: 16 h (unverified)** | | |

### User responsibilities (HAND) in milestone 1

- **Session 1: HAND sampling rules.**
  - Status: **not written.** The user writes them, and Claude Code reviews them without
    rewriting them.
  - Claude Code writes the seeded split script only after the rules exist. The split must be
    frozen before any PR is picked (DECISIONS.md D11, D12).
  - v2 p.10 says the rules must answer four questions:
    1. How projects are assigned to a side.
    2. What seed is used.
    3. How the 20 are drawn.
    4. What happens when a PR will not build.
- **Session 6: HAND verdict function and its tests.**
  - Status: **not written.** The user writes the code (v2 p.2). Claude Code (Opus 5.6, high)
    reviews only.
  - v2 p.4 defines the rule this way: changed means three passes on old and three fails on
    new; mixed runs are flaky; anything else is the same or invalid.

### Gate 1

Status: **not passed**. Nothing has been measured yet.

The four conditions, exactly as v2 p.4 states them:

| Condition | Measured | Evidence |
|-----------|----------|----------|
| At least 14 of 20 PRs build on both versions. | not measured | none |
| One known regression is reproduced by a test. | not measured | none |
| All four hostile scripts are contained. | not measured | none |
| The build time per PR is recorded. | not recorded | none |

Also at the gate: run the full test suite and record the counts (v2 p.3 session rules; p.4
session 8).

v2's summary table (p.1) words the gate as "14 of 20 PRs build on both versions, one known
regression reproduced, sandbox tests pass". The four conditions above are v2 p.4's full
wording.

Be ready to explain: why the split comes first, how the container is locked down, and why
one test run is not enough (v2 p.4).

### Stop rules for milestone 1

- **Fewer than 14 of 20 build:** stop and list the causes. The user then chooses between
  Intel emulation in Docker, a rented Linux machine, or a smaller published list (v2 p.9).
- **Session 7 time limit:** spend at most 30 minutes fixing any one PR (v2 p.4).
- **Milestone 2:** do not start it until Gate 1 passes (v2 p.1).

### Before session 1 (v2 p.10, "Do these next")

1. Update PLAN.md to match Roadmap v2. *This update.*
2. Push the bootstrap branch, open its pull request and merge it. *Pushed and pull request
   opened on 2026-12-29. The merge is pending with the user.*
3. Install Docker and confirm that a small test container runs. *Not done: no Docker runtime
   was found on 2026-12-29.*
4. Email the ORION authors about the licence. Work can continue while waiting. *Status not
   known to Claude Code.*
5. Write the sampling rules in the user's own words. *Not written.*
6. Start session 1.

Also open before session 1: where the ORION download should live (AGENTS.md; DECISIONS.md
D17).

### Known risks for milestone 1

- **Architecture:** the host is arm64. ARM Docker compatibility is unverified until measured
  (DECISIONS.md D4). The stop rule above lists Intel emulation as one option if builds fail.

## Session log

| Date | Session | Branch | PR | Result |
|------|---------|--------|----|--------|
| 2026-12-26 | Repository bootstrap (not a milestone session) | `bootstrap/planning-docs` | none: the bootstrap brief forbids push and PR | Planning documents created. See MEMORY.md. |
| 2026-12-27 | Bootstrap corrections (not a milestone session) | `bootstrap/planning-docs` | none | DECISIONS.md D5 and D6 updated; committed locally as `a8dac04`. |
| 2026-12-29 | Align planning documents with Roadmap v2 (not a milestone session) | `bootstrap/planning-docs` | bootstrap PR, opened 2026-12-29 | AGENTS.md, PLAN.md and DECISIONS.md updated for review. MEMORY.md and CLAUDE.md were out of scope. |
