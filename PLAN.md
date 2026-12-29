# PLAN.md: DiffWitness

Source: Roadmap v2 (28 December 2026). It takes precedence over the 26 December spec
(DECISIONS.md D10).

Status on 2026-12-30:
- The planning documents are aligned with Roadmap v2 and merged into `main` (PR #1,
  2026-12-29).
- Milestone 1 is in progress. Sessions 1 and 2 are merged (PRs #2 and #3). Sessions 3, 4 and 5
  were done together, with the user's approval, and await review and merge. Sessions 6 to 8
  are pending, and Gate 1 has not passed.
- The code so far is the benchmark tooling in `bench/` and the container runner and paired runs
  in `sandbox/`. There is no reviewer code yet.

## Milestones (summary)

Hours, gates and models are from v2 p.1 and p.4–8. All hours are estimates of the user's
own time (DECISIONS.md D3, D13). Re-plan after milestone 2. Do not start a milestone until
the one before it passes its gate (v2 p.1).

| # | Milestone | Hours | Gate to pass (v2 p.1 summary) | Claude Code model and effort | Status |
|---|-----------|-------|-------------------------------|------------------------------|--------|
| 1 | Two-version runner | 16 | 14 of 20 PRs build on both versions, one known regression reproduced, sandbox tests pass | per session, see below | in progress: sessions 1 to 5 done |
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
- **Status:** **in progress.** Sessions 1 to 5 are done; sessions 6 to 8 are pending.

### Sessions

| # | Session | Work (v2 p.4) | Claude Code model and effort | Status |
|---|---------|---------------|------------------------------|--------|
| 1 | Split and sample **HAND** | The user writes the sampling rules. Claude Code writes a seeded script that follows them. It puts 20 regression and 20 clean PRs in tuning and 114 in the final test, keeping each project on one side. The script then draws 10 and 10 from tuning for this gate. Commit the split file. | Sonnet 5.6, high | done, merged in PR #2 (ran on Opus 5.5) |
| 2 | Sandbox | Build the container runner with the safety rules (AGENTS.md). Prove them with hostile scripts that read environment variables, open a connection, loop forever and flood the output. | Opus 5.6, high | done, merged in PR #3 |
| 3 | Old version | Build one tuning PR at its before commit and run one test. Install packages as they were on the PR's merge date, using uv with `--exclude-newer`. | Sonnet 5.6, high | done 2026-12-30, awaiting merge (ran on Opus 5.6) |
| 4 | New version | Do the same at the after commit, with the same Python and the same package versions. If the PR changes its own dependencies, record that. | Sonnet 5.6, high | done 2026-12-30, awaiting merge (ran on Opus 5.6) |
| 5 | Results | Run each test three times per version. Record pass, fail, error or timeout, and save the output. | Sonnet 5.6, high | done 2026-12-30, awaiting merge (ran on Opus 5.6) |
| 6 | Verdict rules **HAND** | The user writes the function and its tests, following v2's definition (see below). | Opus 5.6, high (review only) | pending |
| 7 | Run the 20 | Run all 20 overnight, with resume. Give every failure a named cause. Spend at most 30 minutes fixing any one PR. | Sonnet 5.6, medium | pending |
| 8 | Gate | Pick one regression PR from the 20, find the project's own fix, and take the test from it. That test should pass on old and fail on new. Run the full suite and record the counts. | Sonnet 5.6, high | pending |
|   | **Total** | **8 sessions, about 2 h each: 16 h (unverified)** | | |

### User responsibilities (HAND) in milestone 1

- **Session 1: HAND sampling rules.**
  - Status: **written and approved by the user on 2026-12-30**, copied unchanged into
    `bench/SAMPLING.md`. Claude Code reviewed them and found no ambiguity that blocked the
    work. The choices the rules delegate are documented there (DECISIONS.md D19).
  - They answer v2 p.10's four questions: whole repositories go to one side by a seeded,
    exact search; the seed is 42; the 20 are drawn from tuning without replacement on a
    separate seed-42 stream; a PR that will not build stays in the sample, with its cause
    recorded.
- **Session 6: HAND verdict function and its tests.**
  - Status: **not written.** The user writes the code (v2 p.2). Claude Code (Opus 5.6, high)
    reviews only.
  - v2 p.4 defines the rule this way: changed means three passes on old and three fails on
    new; mixed runs are flaky; anything else is the same or invalid.

### Session 1 results (measured 2026-12-30)

Split by `python3 -m bench split` with seed 42, from ORION commit `2460eba`
(`bench/data/split.json`; procedure in `bench/SAMPLING.md`).

| Split | Regression | Clean | Total | Repositories |
|-------|-----------:|------:|------:|-------------:|
| Tuning | 20 | 20 | 40 | 21 |
| Final test | 57 | 57 | 114 | 41 |
| All | 77 | 77 | 154 | 62 |

- No repository is on both sides. The two mixed-label repositories (pylint-dev/pylint,
  dask/distributed) both fell in the final test through their seeded positions.
- Reproducibility: `python3 -m bench split --check` regenerates the file byte for byte, and so
  do the tests (69 tests, all passing).
- Sample for Gate 1: 10 regression and 10 clean PRs from 16 tuning repositories, in draw order.
  All 20 records have a title, diff, both commit IDs, a merge date and changed files.
  pytest-dev/pytest-xdist#824 has an empty description (allowed by rule 7). None has been
  built yet.
- Reviewer input: no reviewer code exists yet, so v2's test that the reviewer receives only
  the five fields must come with that code (milestone 3). This session checked that the split
  file holds only PR links, labels and our split (a test proves no record content reaches
  it), and that only `bench/` and `tests/` import `bench`.

| Draw | Label | PR |
|-----:|-------|----|
| 1 | regression | https://github.com/saltstack/salt/pull/62043 |
| 2 | regression | https://github.com/basnijholt/adaptive-lighting/pull/590 |
| 3 | regression | https://github.com/pylint-dev/astroid/pull/2459 |
| 4 | regression | https://github.com/cookiecutter/cookiecutter/pull/1997 |
| 5 | regression | https://github.com/sympy/sympy/pull/21589 |
| 6 | regression | https://github.com/pipecat-ai/pipecat/pull/2358 |
| 7 | regression | https://github.com/urwid/urwid/pull/809 |
| 8 | regression | https://github.com/pytest-dev/pytest/pull/11721 |
| 9 | regression | https://github.com/sympy/sympy/pull/19425 |
| 10 | regression | https://github.com/pytest-dev/pytest-xdist/pull/824 |
| 11 | clean | https://github.com/microsoft/graphrag/pull/1179 |
| 12 | clean | https://github.com/mongodb/mongo-python-driver/pull/1979 |
| 13 | clean | https://github.com/ManimCommunity/manim/pull/3524 |
| 14 | clean | https://github.com/minio/minio-py/pull/1253 |
| 15 | clean | https://github.com/pypa/pipenv/pull/6208 |
| 16 | clean | https://github.com/pypa/pipenv/pull/6178 |
| 17 | clean | https://github.com/mongodb/mongo-python-driver/pull/1951 |
| 18 | clean | https://github.com/huggingface/datasets/pull/6165 |
| 19 | clean | https://github.com/tortoise/tortoise-orm/pull/1756 |
| 20 | clean | https://github.com/microsoft/graphrag/pull/783 |

### Session 2 results (measured 2026-12-30)

`sandbox/runner.py` runs one command in a locked-down container; `sandbox/build.py` builds
images in a separate step with network access and no secrets (DECISIONS.md D24).

| Hostile script | What it tried | Result |
|----------------|---------------|--------|
| `read_environment.py` | every process's environment, credential files, host paths | found no secret and no host path |
| `open_connection.py` | internet over TCP and UDP, DNS, the Docker host, a metadata address | all 5 attempts blocked |
| `loop_forever.py` | ignored stop signals, started detached children, looped | stopped at the 3 s limit used in the test |
| `flood_output.py` | wrote to both streams without end | stopped at the 100,000-byte limit used in the test |

- The tests also cover memory, number of processes, the size of `/tmp`, `/tmp` being the only
  writable place, and a script that closes its output to look finished.
- 28 sandbox tests: 13 without Docker and 15 with it. With session 1's 69, the full suite has
  97 tests, all passing.
- Weakening 11 protections one at a time made the matching test fail every time.
- No benchmark project has been built or run yet.

### Sessions 3 to 5 results (measured 2026-12-30)

- **PR:** https://github.com/saltstack/salt/pull/62043, first in the sample's draw order.
- **Command:** `python3 -m bench pair https://github.com/saltstack/salt/pull/62043`. The full
  record is `bench/results/milestone1/saltstack-salt-62043.json`.
- **Test:** Salt's own `test_mockclient` in
  `tests/pytests/unit/utils/jinja/test_salt_cache_loader.py`, identical in both versions. A
  trace confirmed that it runs the line the PR changed, and that each container ran its own
  version of that line.
- **Environment:** Python 3.9.13 on arm64 and 41 packages, limited to releases published by the
  merge date. No difference between the versions; the PR does not change its dependencies.
- **Build times:** shared environment 14.6 s, before 9.4 s, after 8.9 s. The first
  ever environment build took 28.2 s, because the base images had to be downloaded.

| Version | Run | Outcome | Container time (s) | Test time (s) |
|---------|----:|---------|-------------------:|--------------:|
| before | 1 | pass | 1.7 | 0.0001 |
| before | 2 | pass | 1.687 | 0.0001 |
| before | 3 | pass | 1.709 | 0.0001 |
| after | 1 | pass | 1.705 | 0.0001 |
| after | 2 | pass | 1.706 | 0.0001 |
| after | 3 | pass | 1.718 | 0.0001 |

- This says nothing about whether the PR caused a regression. The test was chosen to prove
  the runner works, and the verdict rules are the user's (session 6).
- With 121 tests in total, all pass: 104 without Docker and 17 with it.

### Gate 1

Status: **not passed**. One of the four conditions has been measured in full (session 2).

The four conditions, exactly as v2 p.4 states them:

| Condition | Measured | Evidence |
|-----------|----------|----------|
| At least 14 of 20 PRs build on both versions. | 1 of 1 tried so far; 19 not tried | sessions 3 to 5 results |
| One known regression is reproduced by a test. | not measured | none |
| All four hostile scripts are contained. | 4 of 4 on 2026-12-30; run again at the gate | session 2 results; `tests/test_sandbox_docker.py` |
| The build time per PR is recorded. | recorded for 1 of 20 | `bench/results/milestone1/` |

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

1. Update PLAN.md to match Roadmap v2. *Done.*
2. Push the bootstrap branch, open its pull request and merge it. *Done: PR #1, merged
   2026-12-29.*
3. Install Docker and confirm that a small test container runs. *Done 2026-12-30:
   Docker Desktop 4.103.0; hello-world ran.*
4. Email the ORION authors about the licence. Work can continue while waiting. *Status not
   known to Claude Code.*
5. Write the sampling rules in the user's own words. *Done 2026-12-30.*
6. Start session 1. *Done 2026-12-30.*

The ORION download location was decided on 2026-12-30: `external/ORION/`, git-ignored
(DECISIONS.md D20).

### Known risks for milestone 1

- **Architecture:** the host is arm64. ARM Docker compatibility is unverified until measured
  (DECISIONS.md D4). The stop rule above lists Intel emulation as one option if builds fail.

## Session log

| Date | Session | Branch | PR | Result |
|------|---------|--------|----|--------|
| 2026-12-26 | Repository bootstrap (not a milestone session) | `bootstrap/planning-docs` | none: the bootstrap brief forbids push and PR | Planning documents created. See MEMORY.md. |
| 2026-12-27 | Bootstrap corrections (not a milestone session) | `bootstrap/planning-docs` | none | DECISIONS.md D5 and D6 updated; committed locally as `a8dac04`. |
| 2026-12-29 | Align planning documents with Roadmap v2 (not a milestone session) | `bootstrap/planning-docs` | #1, merged 2026-12-29 | AGENTS.md, PLAN.md and DECISIONS.md updated for review. MEMORY.md and CLAUDE.md were out of scope. |
| 2026-12-30 | Milestone 1, session 1: split and sample | `milestone-1/session-1-split-sample` | #2, merged 2026-12-29 (UTC) | Split and 20-PR sample made with seed 42; 69 tests pass. See the session 1 results above. |
| 2026-12-30 | Milestone 1, session 2: sandbox | `milestone-1/session-2-sandbox` | #3, merged 2026-12-29 (UTC) | Container runner and image build step; 4 of 4 hostile scripts contained; 97 tests pass. |
| 2026-12-30 | Milestone 1, sessions 3 to 5: before, after and repeated runs | `milestone-1/sessions-3-5-paired-runs` | opened at the end of the session | saltstack/salt#62043 built at both commits; 3 passes before, 3 passes after; 121 tests pass. |
