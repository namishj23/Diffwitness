# PLAN.md: DiffWitness

Source: Roadmap v2 (28 December 2026). It takes precedence over the 26 December spec
(DECISIONS.md D10).

Status on 2027-01-01:
- The planning documents are aligned with Roadmap v2, except that Claude Code now writes all code and
  tests, including the parts v2 marks HAND (DECISIONS.md D33).
- **Milestone 1 is done.** All eight sessions are merged (PRs #2 to #7), and Gate 1 passed (D35).
- **Milestone 2 is in progress** on branch `milestone-2/scorer-and-baseline`. Everything that needs no
  paid call is done. It waits for two things from the user: an API key, and the scorer's paper example.

## Milestones (summary)

Hours, gates and models are from v2 p.1 and p.4–8. All hours are estimates of the user's
own time (DECISIONS.md D3, D13). Re-plan after milestone 2. Do not start a milestone until
the one before it passes its gate (v2 p.1).

| # | Milestone | Hours | Gate to pass (v2 p.1 summary) | Claude Code model and effort | Status |
|---|-----------|-------|-------------------------------|------------------------------|--------|
| 1 | Two-version runner | 16 | 14 of 20 PRs build on both versions, one known regression reproduced, sandbox tests pass | per session, see below | done; Gate 1 passed on 2027-01-01 |
| 2 | Scorer and baseline | 18 | Baseline scored on the tuning PRs with cost logged; buildable final-test PRs counted | Opus 5.6, high | in progress |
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
- **Status:** done. Gate 1 passed on 2027-01-01 (DECISIONS.md D35).

### Sessions

| # | Session | Work (v2 p.4) | Claude Code model and effort | Status |
|---|---------|---------------|------------------------------|--------|
| 1 | Split and sample **HAND** | The user writes the sampling rules. Claude Code writes a seeded script that follows them. It puts 20 regression and 20 clean PRs in tuning and 114 in the final test, keeping each project on one side. The script then draws 10 and 10 from tuning for this gate. Commit the split file. | Sonnet 5.6, high | done, merged in PR #2 (ran on Opus 5.5) |
| 2 | Sandbox | Build the container runner with the safety rules (AGENTS.md). Prove them with hostile scripts that read environment variables, open a connection, loop forever and flood the output. | Opus 5.6, high | done, merged in PR #3 |
| 3 | Old version | Build one tuning PR at its before commit and run one test. Install packages as they were on the PR's merge date, using uv with `--exclude-newer`. | Sonnet 5.6, high | done, merged in PR #4 (ran on Opus 5.6) |
| 4 | New version | Do the same at the after commit, with the same Python and the same package versions. If the PR changes its own dependencies, record that. | Sonnet 5.6, high | done, merged in PR #4 (ran on Opus 5.6) |
| 5 | Results | Run each test three times per version. Record pass, fail, error or timeout, and save the output. | Sonnet 5.6, high | done, merged in PR #4 (ran on Opus 5.6) |
| 6 | Verdict rules (**HAND** in v2) | The function and its tests, following v2's definition (see below). The user wrote the first version; Claude Code completed the tests (D33). | Opus 5.6, high | done, merged in PR #7 |
| 7 | Run the 20 | Run all 20 overnight, with resume. Give every failure a named cause. Spend at most 30 minutes fixing any one PR. | Sonnet 5.6, medium | done, merged in PR #5 (ran on Opus 5.6) |
| 8 | Gate | Pick one regression PR from the 20, find the project's own fix, and take the test from it. That test should pass on old and fail on new. Run the full suite and record the counts. | Sonnet 5.6, high | done, merged in PR #5 (ran on Opus 5.6) |
|   | **Total** | **8 sessions, about 2 h each: 16 h (unverified)** | | |

### The HAND parts of milestone 1

Since 2027-01-01 no part is reserved for the user to code (DECISIONS.md D33).

- **Session 1: HAND sampling rules.**
  - Status: **written and approved by the user on 2026-12-30**, copied unchanged into
    `bench/SAMPLING.md`. Claude Code reviewed them and found no ambiguity that blocked the
    work. The choices the rules delegate are documented there (DECISIONS.md D19).
  - They answer v2 p.10's four questions: whole repositories go to one side by a seeded,
    exact search; the seed is 42; the 20 are drawn from tuning without replacement on a
    separate seed-42 stream; a PR that will not build stays in the sample, with its cause
    recorded.
- **Session 6: verdict function and its tests.** Done on 2027-01-01.
  - v2 p.4 defines the rule this way: changed means three passes on old and three fails on
    new; mixed runs are flaky; anything else is the same or invalid. The user's full rules are in
    DECISIONS.md D31.
  - **Function:** the user wrote `verdict.py`. Two separate checks compared it with D31 on all 116,281
    pairs of 0 to 4 outcomes and found no difference. Claude Code then added one check of the input (see
    below). All 116,281 verdicts are the same as before.
  - **Tests:** 8 test methods run 29 subtests: the user's 14 cases, 3 the user asked for, 4 that an
    independent review showed were missing, 4 for saved records and 4 for wrong input. 24 deliberately wrong versions of
    the rules were tried in memory, and the tests catch all of them. The script for that was temporary and
    is not in the repository.
  - **On the saved records:** of the 18 finished PRs, 16 are Same and 2 are Changed (both SymPy). The
    reproduced regression is Changed.
  - **Input check:** pass `VersionRecord.statuses`. Anything else raises a TypeError. The plain words
    saved in `evaluation.json` used to be silently Invalid: 52 of its 54 saved lists got the wrong
    verdict. No code passed them, so no result was affected.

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
  record is `bench/results/milestone1/saltstack-salt-62043.json` as committed in `7a40afa`. Session 7
  overwrote that file with its own run of the same PR (DECISIONS.md D32).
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

### Session 7 results: the 20 PRs (measured 2026-12-30)

`python3 -m bench evaluate --jobs 4` ran the frozen sample in its recorded order. Every attempt,
with inputs, times and causes, is in `bench/results/milestone1/evaluation.json`; each finished PR
has its own record beside it.

- **Attempted:** 20 of 20. **Built on both versions:** 18. **Failed:** 2.
- In 18 of the 18, all six runs of the chosen test ended in a pass or a fail, so the
  project really ran on both sides.
- Times are in seconds, with up to four PRs building at once. P = pass, F = fail; three runs
  before / three runs after.
- These are the times of each PR's last attempt. Most first attempts took longer to build the
  environment (astroid: 28.8 s, then 4.6 s). The likely reason is that the base images had to be
  downloaded first. The index keeps both times.

| Draw | PR | Environment | Before | After | Runs |
|-----:|----|------------:|-------:|------:|------|
| 1 | saltstack/salt#62043 | 17.1 | 14.8 | 20.8 | PPP / PPP |
| 2 | basnijholt/adaptive-lighting#590 | 33.6 | 4.5 | 4.5 | PPP / PPP |
| 3 | pylint-dev/astroid#2459 | 4.6 | 4.3 | 4.5 | PPP / PPP |
| 4 | cookiecutter/cookiecutter#1997 | 5.6 | 4.9 | 4.5 | PPP / PPP |
| 5 | sympy/sympy#21589 | 12.0 | 9.3 | 14.9 | PPP / FFF |
| 6 | pipecat-ai/pipecat#2358 | 14.3 | 160.1 | 158.7 | PPP / PPP |
| 7 | urwid/urwid#809 | 4.4 | 5.6 | 4.6 | PPP / PPP |
| 8 | pytest-dev/pytest#11721 | 4.9 | 5.6 | 5.7 | PPP / PPP |
| 9 | sympy/sympy#19425 | 11.9 | 15.9 | 14.2 | PPP / FFF |
| 10 | pytest-dev/pytest-xdist#824 | 4.0 | 5.2 | 4.3 | PPP / PPP |
| 11 | microsoft/graphrag#1179 | 5.5 | not reached | not reached | not run: a required package version no longer exists: lancedb 0.13 was removed from PyPI |
| 12 | mongodb/mongo-python-driver#1979 | 5.2 | 6.0 | 4.4 | PPP / PPP |
| 13 | ManimCommunity/manim#3524 | 33.6 | 6.5 | 6.2 | PPP / PPP |
| 14 | minio/minio-py#1253 | 4.0 | 3.7 | 3.3 | PPP / PPP |
| 15 | pypa/pipenv#6208 | 5.6 | 7.8 | 8.0 | PPP / PPP |
| 16 | pypa/pipenv#6178 | 4.3 | 8.2 | 8.0 | PPP / PPP |
| 17 | mongodb/mongo-python-driver#1951 | 4.0 | 4.3 | 4.1 | PPP / PPP |
| 18 | huggingface/datasets#6165 | 10.2 | 5.2 | 5.1 | PPP / PPP |
| 19 | tortoise/tortoise-orm#1756 | 4.3 | 4.9 | 4.3 | PPP / PPP |
| 20 | microsoft/graphrag#783 | 3.2 | not reached | not reached | not run: a required package version no longer exists: lancedb 0.11 was removed from PyPI |

- **The two failures have the same cause.** GraphRAG needs `lancedb` 0.11 or 0.13, and PyPI no
  longer has any version below 0.14. No newer version was substituted.
- **First pass:** manim and tortoise-orm built, but their tests ended in errors. Manim's test
  setup needed a display, and Tortoise tried to delete a file from the read-only source folder.
  Both were fixed in their recipes. No PR came near the 30-minute limit.
- **The two "PPP / FFF" results are not proof of regressions.** In sympy#21589 the PR changed that
  expected result on purpose. In sympy#19425 the failure comes from unrelated upstream code in the
  recorded pair (DECISIONS.md D27).
- The tests show that projects build and run. They were not chosen to catch the PR's change.
- **Reclassified after the merge of PR #5:** the 18 finished results did not record which
  classification rules had produced them. They were classified again from their saved output,
  without any new build or run. All outcomes stayed the same (DECISIONS.md D30). The two GraphRAG
  entries have no test output, so there was nothing to classify.
- **Traceability, checked 2026-12-31:** the results above come from each PR's last attempt, and all 18
  records match the hashes in the index. The first attempts of those 18 PRs keep their times and
  outcomes in the index, but their record files were overwritten before they were committed and
  cannot be recovered. New attempts no longer overwrite old records (DECISIONS.md D32). So the reasons
  given above for the first-pass errors in manim and tortoise-orm now rest on the comments in
  `bench/recipes.py`; the index shows only that all six runs of each were errors.

### Session 8 results: a known regression (measured 2026-12-30)

- **PR:** https://github.com/sympy/sympy/pull/19425, regression-labelled, draw 9.
- **Evidence:** a SymPy maintainer traced https://github.com/sympy/sympy/issues/20567 to a commit in
  this PR by bisecting. The project fixed it in https://github.com/sympy/sympy/pull/20591.
- **Test:** `sympy/core/tests/test_basic.py::test_immutable`, taken unchanged from the fix commit
  `a195147b`. It checks that `Basic` objects have no `__dict__`. The PR's new `Printable` class
  gave them one.

| Version | Commit | Three runs |
|---------|--------|------------|
| Before | `2d5c901e44fe` | pass (0.8 s), pass (0.754 s), pass (0.743 s) |
| After | `3d8216faa4d8` | fail (0.808 s), fail (0.799 s), fail (0.789 s) |
| Fixed | `a195147bd74f` | pass (1.103 s), pass (1.747 s), pass (1.099 s) |

- The failure is the assertion itself. The test line is `assert not hasattr(b1, '__dict__')`, and the
  recorded message is `assert not True, where True = hasattr(Basic(), '__dict__')`.
- **The PR caused it, not the unrelated upstream changes in this pair (D27).** Checked on GitHub on
  2027-01-01: the commit the maintainer blamed, `5644df199fda`, is the first commit of this PR. It is in
  the history of the after commit and not of the before commit. (Session 7 ran a different test on this
  PR. That one failed because of the upstream changes.)
- **The test is the project's own:** the recorded hash of the test file equals the hash of that file at
  the fix commit on GitHub (checked 2027-01-01).
- **Also considered, by reading only:** astroid#2459, whose crash raises an exception, not a failed
  assertion, and salt#62043, whose follow-up fix was never merged. Neither was run for this.

### Gate 1

**Passed on 2027-01-01**, by Codex's decision (v2 p.9), as reported by the user (DECISIONS.md D35).

**Full suite, 2027-01-01, at commit `7a671b4`:** 151 test methods run, 151 passed, 0 failed, 0 errors, 0
skipped. Command: `python3 -m unittest discover -v`, in one run with Docker. That includes 16 sandbox
container tests and 1 project-build test. Subtests are not in the count.

The four conditions, exactly as v2 p.4 states them:

| Condition | Measured | Evidence |
|-----------|----------|----------|
| At least 14 of 20 PRs build on both versions. | 18 of 20, counted again from the attempts on 2027-01-01: met | session 7 results; `evaluation.json` |
| One known regression is reproduced by a test. | 3 passes before, 3 fails after, 3 passes with the project's fix: met | session 8 results; `regression-sympy-sympy-19425.json` and its `-fixed` file |
| All four hostile scripts are contained. | 4 of 4, run again on 2027-01-01: met | `tests/test_sandbox_docker.py` |
| The build time per PR is recorded. | 20 of 20: met. 18 have all three times; the 2 GraphRAG PRs have only the time until the environment build failed | session 7 results; `evaluation.json` |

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

- **Architecture:** the host is arm64. In the sample, 18 of 20 PRs build and run on it, and neither
  failure is caused by ARM (DECISIONS.md D4). The other 134 PRs have not been tried.

## Milestone 2: Scorer and baseline

- **Goal:** measure what one prompt achieves on the tuning PRs, with a scorer that is known to be right,
  and count how many PRs can be built (v2 p.5).
- **Estimate:** 18 hours of the user's time (unverified). Claude Code: Opus 5.6, high.

| # | Work (v2 p.5) | Status |
|---|---------------|--------|
| 1 | Spending cap, reply cache and call log, before the first paid call (D36) | done |
| 2 | Build all 154 PRs on both versions, without using labels. Publish the failures with causes (D39) | done: 150 of 154 build |
| 3 | Scorer, checked against a small example the user works out on paper (D37) | written and reviewed; waits for the user's example |
| 4 | Baseline on the 40 tuning PRs: one prompt, no test running, three runs (D38) | ready to run; waits for an API key |
| 5 | Re-plan the remaining hours | waits for the baseline's cost and scores |

### Build results (measured 2027-01-01 and 2027-01-02)

`bench/results/milestone2/builds.json` lists all 154 PRs with their state, build times and causes. Each of
the 134 new PRs also has a record of every attempt in `bench/results/milestone2/builds/`. The 20 PRs of
milestone 1 keep their results and were not built again.

| Split | Regression | Clean | Build | Fail | Total |
|-------|-----------:|------:|------:|-----:|------:|
| Tuning | 20 of 20 | 17 of 20 | **37** | 3 | 40 |
| Final test | 56 of 57 | 57 of 57 | **113** | 1 | 114 |

The regression and clean columns count the PRs that build. Labels were read only after every recipe was
final.

- **Failures:** microsoft/graphrag#783, #1179 and #1209 need a lancedb version that is gone from PyPI.
  bbolli/tumblr-utils#209 is a set of Python 2 scripts, for which uv installs no packages.
- **What this allows later:** with 56 regressions, the 95% range at 50% recall is 37% to 63%, the best case
  in v2 p.5's table. The stop rule for fewer than 30 regressions (v2 p.9) does not apply.
- **Own source:** in all 150 PRs, both versions load the project from the PR's own source
  (`python3 -m bench builds --check-source`; `source-check.json`).
- **Not known:** whether the projects' own tests run. No project test was run, by rule (D39).

**Risks for milestone 3, from the recipe writers:**
- youtube-dl#9288, a tuning PR, gets pytest 2.9.2. The test runner uses options which that version probably
  does not have.
- The environment holds the before version's packages. A PR that adds a dependency may fail on the after
  version for that reason alone (seen in celery#9430 and hangoutsbot#776).

### Scorer and spending cap (reviewed 2027-01-01)

- **Scorer** (`bench/score.py`): a separate reviewer wrote a second scorer from D37 alone. The two agree on
  all 81,287 cases compared. The reviewer's deliberate mistakes showed six gaps in the tests, now closed.
- **Spending cap** (`reviewer/model.py`): the same review found that the first version could pass the cap
  unnoticed. It was rewritten before any paid call (D36). In 400 simulated trials with random failures and
  restarts, it never counted less than was billed and never passed the cap.
- **Baseline** (`reviewer/single_prompt.py`): three runs of 40 prompts can cost at most ₹180 if no attempt
  has to be repeated (`uv run python -m bench baseline --dry-run`). Nothing has been spent.

### Gate 2 (v2 p.5)

| Condition | Measured |
|-----------|----------|
| The baseline is scored on the tuning PRs with cost logged. | not yet |
| The scorer matches the hand-worked example. | not yet |
| The number of buildable final-test PRs is written down. | **113 of 114: met** (`builds.json`) |

Also at the gate: run the full test suite and record the counts (v2 p.3). Re-plan the remaining hours.

**Full suite, 2027-01-02, at commit `4cd64ab`:** 205 test methods run, 205 passed, 0 failed, 0 errors, 0
skipped, on Python 3.12 with Docker, one process per test file. It must run again after the last code
change of the milestone. The tests now need `uv run python -m unittest discover`, because the reviewer
uses the Anthropic SDK.

Be ready to explain: one false positive and one false negative from the results (v2 p.5).

## Session log

| Date | Session | Branch | PR | Result |
|------|---------|--------|----|--------|
| 2026-12-26 | Repository bootstrap (not a milestone session) | `bootstrap/planning-docs` | none: the bootstrap brief forbids push and PR | Planning documents created. See MEMORY.md. |
| 2026-12-27 | Bootstrap corrections (not a milestone session) | `bootstrap/planning-docs` | none | DECISIONS.md D5 and D6 updated; committed locally as `a8dac04`. |
| 2026-12-29 | Align planning documents with Roadmap v2 (not a milestone session) | `bootstrap/planning-docs` | #1, merged 2026-12-29 | AGENTS.md, PLAN.md and DECISIONS.md updated for review. MEMORY.md and CLAUDE.md were out of scope. |
| 2026-12-30 | Milestone 1, session 1: split and sample | `milestone-1/session-1-split-sample` | #2, merged 2026-12-29 (UTC) | Split and 20-PR sample made with seed 42; 69 tests pass. See the session 1 results above. |
| 2026-12-30 | Milestone 1, session 2: sandbox | `milestone-1/session-2-sandbox` | #3, merged 2026-12-29 (UTC) | Container runner and image build step; 4 of 4 hostile scripts contained; 97 tests pass. |
| 2026-12-30 | Milestone 1, sessions 3 to 5: before, after and repeated runs | `milestone-1/sessions-3-5-paired-runs` | #4, merged 2026-12-29 (UTC) | saltstack/salt#62043 built at both commits; 3 passes before, 3 passes after; 121 tests pass. |
| 2026-12-30 | Milestone 1, sessions 6 to 8: evaluation, regression and gate evidence | `milestone-1/sessions-6-8-gate` | #5, merged 2026-12-30 | 18 of 20 PRs build on both versions; one regression reproduced; 134 tests pass. Session 6 waits for the user. |
| 2026-12-30 | Corrections to PR #5: result reuse and test folders (not a milestone session) | `milestone-1/result-reuse-corrections` | #6, merged 2026-12-30 | 18 results reclassified, none changed; 139 tests pass. Session 6 still waits for the user. |
| 2026-12-31 | Milestone 1, session 6: verdict review and gate check | `milestone-1/session-6-verdict` | none yet: the brief asks for one PR once the review passes | Verdict function reviewed and correct. Its tests are not collected by unittest; the user corrects them. Evidence checked; saved records are no longer overwritten; 143 tests pass and 1 file cannot be loaded. Gate 1 not passed. |
| 2027-01-01 | Milestone 1, session 6: verdict tests, coding ownership and gate evidence | `milestone-1/session-6-verdict` | #7, merged 2027-01-01 | Claude Code now writes all code (D33). Code that decides results gets an independent check (D34). Verdict tests run under unittest; 151 tests pass. Every Gate 1 condition is met; Codex decides. |
