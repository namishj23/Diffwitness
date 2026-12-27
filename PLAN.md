# PLAN.md: DiffWitness

Status on 2026-12-26: repository bootstrap done (planning documents created). Milestone 1
has not started. All milestone 1 sessions are pending. Gate 1 has not passed.

Only milestone 1 is planned in detail. Later milestones are listed by name only.

## Milestone 1: Two-version runner in Docker

- Estimated effort: 14 hours. This estimate is unverified (spec p.7; DECISIONS.md D3).
- Claude Code model and effort named in the spec for this milestone: Sonnet 5.6, high (spec p.7).
- Status: **pending**, not started.

### Sessions

| # | Session | Estimate | Status |
|---|---------|----------|--------|
| 1 | Inspect RegBench-Py and prepare a 20-PR sample using the user's approved HAND sampling plan. | 2 h | pending |
| 2 | Prepare the first Python project environment. | 2 h | pending |
| 3 | Run the corresponding second version. | 2 h | pending |
| 4 | Collect results from both versions. | 2 h | pending |
| 5 | User writes the HAND verdict rules. Claude Code reviews them afterward. | 2 h | pending |
| 6 | Run the selected 20-PR sample and record build outcomes. | 2 h | pending |
| 7 | Investigate failures and run the full test suite. | 2 h | pending |
|   | **Total** | **14 h (unverified)** | |

HAND prerequisites inside milestone 1:
- Session 1 needs the user's HAND sampling plan. Claude Code reviews it before any PR is selected.
- Session 5 needs the user's HAND verdict rules. Claude Code reviews them afterward.

### Gate 1

Status: **not passed**. Nothing has been measured yet.

| Condition | Required | Measured | Evidence |
|-----------|----------|----------|----------|
| Benchmark PRs that build | at least 14 of 20 | not measured | none |
| Known regression reproduced with a test | at least 1 | not measured | none |
| Full test suite passes | yes | not run | none |
| Actual counts and evidence recorded | yes | no | none |

The spec's gate wording (p.7) is: "14 of 20 benchmark PRs build, and one known regression
shows up with its own test". The full-suite and evidence conditions come from the user's
bootstrap brief.

### Known prerequisites and risks for milestone 1

- **Docker runtime:** none was found on this Mac during bootstrap (2026-12-26). `docker` is
  not on PATH, and Docker.app, OrbStack.app, colima and podman were not found. One must be
  installed before any Docker work. The choice of runtime is the user's.
- **Architecture:** the host is arm64. ARM Docker compatibility is unverified until
  measured (DECISIONS.md D4).
- **Spec risk responses (p.10):**
  - If fewer than 14 of 20 build in milestone 1: keep only the repositories that do, and
    publish the reduced list.
  - If the benchmark download is missing labels or commits: email the authors, and
    meanwhile mine 30 PRs with their published method.

## Later milestones (not planned in detail)

Names and hours are from spec p.7. All are not started. Re-plan after milestone 2 (spec p.6).

2. Scorer and single-prompt baseline: 14 h
3. Test-writer agent: 26 h
4. Rule filter and declared check: 18 h
5. Freeze and final benchmark: 10 h
6. Live study and bug reports: 18 h
7. GitHub Action, README, demo, write-up: 12 h

## Session log

| Date | Session | Branch | PR | Result |
|------|---------|--------|----|--------|
| 2026-12-26 | Repository bootstrap (not a milestone session) | `bootstrap/planning-docs` | none: the bootstrap brief forbids push and PR | Planning documents created. See MEMORY.md. |
