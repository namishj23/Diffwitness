# MEMORY.md: DiffWitness session log

Each entry has four parts: what it did, issues hit, what changed, what is done (spec p.7).
Newest entry first.

## 2027-01-02: Milestone 2: scorer, spending cap and builds (not finished)

Branch `milestone-2/scorer-and-baseline`, from `main` at `925b1ea`. Run by Claude Code on Opus 5.6 with
seven subagents: six wrote build recipes, one reviewed the scorer and the spending cap.

**What it did**
- Recorded the Gate 1 pass (D35), then wrote the rules for spending, scoring, the baseline and builds
  before the code (D36 to D39).
- Built the other 134 PRs: 132 build. With milestone 1's 20, that is 150 of 154.
- Wrote the spending cap, the baseline and the scorer. No paid call has been made.

**Issues hit**
- The first spending cap could be passed unnoticed, because the SDK's own retries hid lost answers.
- Two images recorded as built held a released copy of the project beside the PR's code. Both were fixed,
  and every image is now checked for this.
- Two processes building the same PR could lose an attempt. No record was lost.
- The published single-prompt baseline saw the PRs' comments. Ours may not, so the two are not comparable.
- The price of Claude Haiku 5.5 is five times higher for prompts over 100,000 tokens. v2 does not say so.

**What changed**
- New: `reviewer/`, `bench/score.py`, `bench/baseline.py`, `bench/builds.py`, `bench/build_recipes/`,
  `bench/results/milestone2/`, `pyproject.toml`, `uv.lock` and four test files.

**What is done**
- 205 tests pass. One of three Gate 2 conditions is met: 113 of 114 final-test PRs build.
- Next: the user's API key and paper example, then the baseline, its scores and the re-plan.

## 2027-01-01: Milestone 1, session 6: verdict tests, coding ownership and gate evidence

Same branch, `milestone-1/session-6-verdict`. Run by Claude Code on Opus 5.6, with three read-only
subagents. They reviewed the verdict function and tests, the saved evidence, and these documents.

**What it did**
- Recorded the user's decision that Claude Code writes all code and tests (DECISIONS.md D33).
- Committed the user's two verdict files unchanged, then converted the tests to unittest and extended
  them.
- Counted the Gate 1 numbers again from the saved attempts. Nothing was rebuilt.
- Confirmed on GitHub that the SymPy test is the project's own. The commit blamed for the regression
  belongs to the PR: it is in the history of the after commit and not of the before commit.

**Issues hit**
- The verdict tests could not be loaded at the start: 1 import error, 0 cases run.
- The first converted version, with the 3 cases the user asked for, still missed 4 wrong versions of the
  rules. One of them reported PPP / FFP as Changed. Four more cases now catch them.
- Roadmap v2 added the HAND rule on purpose (p.2). D33 records what is given up by ending it.
- `decide` silently called plain words Invalid. This was first only reported as a risk, then fixed when
  the user asked Claude Code to carry out its recommendations.
- CLAUDE.md also said that Claude Code must not write HAND parts. It was not among the files the brief
  asked to update, but it was changed too, so that the rules agree.

**What changed**
- `verdict.py` now refuses anything but `Status` values. No verdict for real input changed.
- Code that decides results gets an independent check, and the user works out the scorer's example on
  paper (D34).
- `tests/test_verdict.py`, a docstring in `sandbox/results.py`, and the five planning documents.
  `sandbox/runner.py` still mentions the HAND rules: it was left alone because D30 relies on that file
  not having changed since the results were measured.

**What is done**
- 151 tests pass, with none skipped. All eight sessions of milestone 1 are done.
- Every Gate 1 condition is met. Next: the user reviews and merges the PR, and Codex decides the gate.
  Milestone 2 has not started.

## 2026-12-31: Milestone 1, session 6: review of the user's verdict files

Same branch, `milestone-1/session-6-verdict`. Run by Claude Code on Opus 5.6. The user had now supplied
`verdict.py` and `tests/test_verdict.py`.

**What it did**
- Reviewed both files without changing them. The function follows every rule in DECISIONS.md D31 on all
  116,281 pairs of 0 to 4 outcomes.
- Gave it the stored results through `VersionRecord.statuses`: 16 of the 18 finished PRs are Same and 2
  (both SymPy) are Changed. The reproduced regression is Changed.
- Ran the full suite and rechecked the Gate 1 numbers. Nothing was rebuilt.

**Issues hit**
- The project's unittest runner cannot load the verdict tests: they import pytest, which is not
  installed. The full suite now reports 143 passed and 1 error.
- With pytest installed, unittest would still collect none of them. Under pytest in a temporary
  environment, since deleted, all 14 cases passed.
- No case covers three fails before with a mix after. In a copy held in memory, swapping the mixed and
  baseline rules passed all 14 cases.
- Two smaller gaps: no case has too many runs before, or too few after.

**What changed**
- PLAN.md, DECISIONS.md (D31: the two open points are settled) and this file. No code changed.

**What is done**
- The function's review is done. Session 6 stays pending until the user corrects the tests.
- Gate 1 is not passed. Next: the user's correction, a full-suite run, one PR, then Codex's decision.

## 2026-12-31: Milestone 1, session 6: verdict files missing, and gate check

Branch `milestone-1/session-6-verdict`, from `main` at `dc80b8b` (PR #6 merged). Run by Claude Code on
Opus 5.6.

**What it did**
- Looked for the user's `verdict.py` and `tests/test_verdict.py` in the folder, on every branch and in
  the Git history. Neither exists there, so nothing was reviewed and no HAND code was written.
- Recorded the user's verdict rules (DECISIONS.md D31).
- Checked the stored results: the 20 sampled PRs in order, 18 built on both versions, 2 GraphRAG
  failures, the SymPy regression, and build times for all 20. All match PLAN.md.
- Checked every attempt's record against its hash. Nothing was rebuilt.

**Issues hit**
- The records of 18 first attempts are lost: later attempts overwrote them before they were committed.
  The previous session's report said that all earlier attempts were kept; only their index entries were.
- PLAN.md pointed to a Salt record that session 7 had overwritten. The original is in `7a40afa`.
- Two of the user's rules overlap (D31).
- pytest is not installed on this Mac. Under `python3 -m unittest` on Python 3.9, a file with only plain
  `test_` functions reports "Ran 0 tests" and still succeeds.

**What changed**
- Saved records are never overwritten (D32): `bench/pairs.py`, `bench/evaluate.py`, `bench/cli.py`,
  `tests/test_evaluate.py`, `tests/test_cli.py`. No result file changed.
- PLAN.md, DECISIONS.md and this file.

**What is done**
- 143 tests pass, including the four hostile scripts. Session 6 is pending and Gate 1 is not passed.
- Next: the user adds the two files, Claude Code reviews them, the full suite runs again, and Codex
  decides the gate.

## 2026-12-30: Corrections to PR #5 (not a milestone session)

Branch `milestone-1/result-reuse-corrections`, from `main` at `cabf512`. Run by Claude Code on Opus
5.6. PR #5 was already merged, so the corrections are in a new PR.

**What it did**
- Tied saved results to the classification rules that produced them (DECISIONS.md D30).
- Classified the 18 finished results again from their saved output. Nothing was built or run, and
  no outcome or time changed.
- Moved the folders that tests create into the project's `.sandbox/` folder.
- Looked for the user's HAND verdict function again. It does not exist yet.

**Issues hit**
- Before the fix, all 20 saved results were reused even with completely different rules.
- Four test files created folders in the system's temporary folder. `test_evaluate.py` and
  `test_pairs.py` were in PR #5; `test_cli.py` and `test_regbench.py` had the same fault from
  session 1.
- The container's isolation settings are still not fingerprinted (D30, known gap).

**What changed**
- `sandbox/results.py`, `bench/evaluate.py`, `tests/fixtures.py`, five test files,
  `evaluation.json` (18 added attempts) and the planning documents.

**What is done**
- 139 tests pass. Session 6 waits for the user's verdict function and tests. Gate 1 is not passed.

## 2026-12-30: Milestone 1, sessions 6 to 8: evaluation, regression and gate evidence

Branch `milestone-1/sessions-6-8-gate`, from `main` at `edebcf7`. Run by Claude Code on Opus 5.6.

**What it did**
- Session 6: looked for the user's HAND verdict function and tests. None exist, so there was
  nothing to review.
- Fixed a classification bug: an assertion failure followed by a teardown error was recorded as
  `fail` (DECISIONS.md D28).
- Session 7: ran all 20 sampled PRs in order. 18 build on both versions; 2 fail (PLAN.md).
- Session 8: reproduced a known regression, sympy/sympy#19425, with the test from SymPy's own fix:
  3 passes before, 3 fails after, 3 passes on the fixed version.
- Ran the full suite: 134 tests, all passing. All four hostile scripts are still contained.

**Issues hit**
- Both GraphRAG PRs need a `lancedb` version that was removed from PyPI. Recorded as failures.
- Manim and Tortoise needed a recipe change after the first pass.
- D27 was incomplete: 6 of the 20 commit pairs differ from their PR, not 3. Corrected.
- Claude Code first wrote a command that would have removed the check that keeps final-test PRs
  from being run. It was blocked before running. The check stays, the evaluation uses it too, and
  a test covers it.
- Claude Code briefly wrote temporary files to `/tmp`, outside the project folder. Deleted.

**What changed**
- Added `bench/evaluate.py`, `tests/test_evaluate.py` and results in `bench/results/milestone1/`.
- Extended `bench/recipes.py` (20 recipes), `bench/pairs.py`, `bench/cli.py` (`evaluate`,
  `regression`), `sandbox/project.py`, `sandbox/results.py`, the harness and their tests.

**What is done**
- Sessions 7 and 8 are done; their PR needs review and merge.
- All four Gate 1 conditions are met. The gate is not passed yet: Codex decides it, and session 6
  waits for the user's verdict function and tests.

## 2026-12-30: Milestone 1, sessions 3 to 5: before, after and repeated runs

Branch `milestone-1/sessions-3-5-paired-runs`, from `main` at `9d2ee42`. Run by Claude Code on
Opus 5.6; v2 names Sonnet 5.6, high. The user approved combining the three sessions.

**What it did**
- Built saltstack/salt#62043, first in the sample order, at both commits with the same Python
  and packages (DECISIONS.md D26).
- Ran one of Salt's own tests three times on each version: 6 passes (PLAN.md).
- Wrote the paired record format, the `bench pair` command and their tests.
- Compared all 20 sampled commit pairs with GitHub (D27).

**Issues hit**
- Salt looks up the current user's name, and the sandbox user had none. The environment image
  now names that user.
- Salt's test setup needs 4,096 open files. That is now a bounded limit; the default stays 1,024.
- Salt's test plugins leave threads running, so Python never exited. The harness now leaves as
  soon as its report is written.
- For 3 of the 20 PRs, the benchmark's commits cover only the PR's last commit (D27).

**What changed**
- Added `sandbox/project.py`, `sandbox/results.py`, `sandbox/inside/run_one_test.py`,
  `bench/pairs.py`, `bench/recipes.py`, `bench/results/milestone1/` and three test files.
- `sandbox/runner.py` (open-files limit), `sandbox/build.py` (uncached builds, for honest build
  times), `bench/cli.py` (`pair`), the sandbox tests, and the planning documents.

**What is done**
- Sessions 3 to 5 are done; their PR needs review and merge.
- Next is the user's HAND verdict function and its tests (session 6). Gate 1 is not passed: 19 of
  the 20 PRs have not been tried, and no known regression has been reproduced.

## 2026-12-30: Milestone 1, session 2: sandbox

Branch `milestone-1/session-2-sandbox`, from `main` at `2494c14`. Run by Claude Code on Opus
5.6. Docker Desktop 4.103.0 and uv 0.14.0 were installed just before it, at the user's request.

**What it did**
- Wrote the container runner and the separate image build step in `sandbox/` (DECISIONS.md
  D24).
- Wrote the four hostile scripts Gate 1 needs, and four more. All four required ones are
  contained (PLAN.md).
- Wrote 28 tests. Weakened 11 protections one at a time; the tests caught each one.
- Limited Docker to this folder: the user changed Docker's settings, and the code stages files
  only in `.sandbox/` (D25).

**Issues hit**
- Docker's read-only mode still leaves `/dev/shm` and `/dev/mqueue` writable. Both are closed.
- Stopping an output flood hung for 60 s, because Docker blocks when its output is not read.
  Fixed by disconnecting before killing the container.
- A combined brief for sessions 3 to 5 was stopped earlier: Docker, uv and this sandbox did not
  exist yet.
- macOS first denied Docker the Desktop folder. The user asked for the prompt again and access
  then worked.

**What changed**
- Added `sandbox/`, `tests/hostile/`, `tests/test_sandbox_unit.py` and
  `tests/test_sandbox_docker.py`. `.gitignore` excludes `/.sandbox/`.
- AGENTS.md (Docker access rule), DECISIONS.md (D24, D25), PLAN.md and this file.

**What is done**
- Session 2 is done; its PR needs review and merge. Gate 1 is not passed.
- No benchmark project has been built or run.

## 2026-12-30: Milestone 1, session 1: split and sample

Branch `milestone-1/session-1-split-sample`, from `main` at `b650d3b`. Run by Claude Code on
Opus 5.5; v2 names Sonnet 5.6, high for this session.

**What it did**
- Confirmed PR #1 was merged into `main` (2026-12-29), then branched from the updated `main`.
- Reviewed the user's approved HAND sampling rules. Found no ambiguity that blocked the work,
  and copied the rules unchanged into `bench/SAMPLING.md`.
- Verified the label mapping in the ORION paper, README and `config.py`: `positive_pr` =
  regression, `negative_pr` = clean (DECISIONS.md D21).
- Downloaded ORION to `external/ORION/` (git-ignored), pinned at `2460eba`. Counted 154
  records, 77 + 77 (D5, D20).
- Resolved the 62 repositories to GitHub IDs and froze them in `bench/data/repositories.json`
  (D22).
- Wrote the seeded split and sample code (`bench/`), ran it, and wrote
  `bench/data/split.json`.
- Measured: tuning 20 + 20 = 40 PRs in 21 repositories; final test 57 + 57 = 114 PRs in 41
  repositories; no repository on both sides; sample 10 + 10 from 16 repositories (PLAN.md).
- Wrote 69 tests. All pass. Checked in separate runs that breaking the search, the shuffle or
  the separate draw stream makes the relevant tests fail.

**Issues hit**
- One test's worked example was wrong (a plain greedy pass also solved it). Replaced it before
  the first run.
- `verify_checkout` would have accepted a folder nested inside another git repository. Fixed
  by requiring the folder to be the top level of its own checkout.
- The identity file first stored the date as plain `resolved_on`, which was the UTC date
  (2026-12-29) while it was already 2026-12-30 in India. Renamed the field `resolved_on_utc`.
- A first mutation check reused one Python process, so a broken function leaked into the
  "restored" run. Repeated it with one process per case.
- The paper says 65 repositories; the records give 62. Not explained (D22).

**What changed**
- Added: `bench/` (code, `SAMPLING.md`, `data/split.json`, `data/repositories.json`) and
  `tests/`.
- `.gitignore`: excludes `/external/ORION/`.
- AGENTS.md (ORION location, `bench/` boundary), DECISIONS.md (D19–D23, dated updates, open
  questions), PLAN.md (session 1 status and results) and this file.

**What is done**
- Session 1's done conditions are met (PLAN.md). The session PR still needs review and merge.
- Gate 1 is not passed: nothing has been built. Docker is not installed, so session 2 cannot
  start yet.

## 2026-12-29: Roadmap v2 alignment and bootstrap PR (not a milestone session)

Branch `bootstrap/planning-docs`. Run by Claude Code on Opus 5.5.

**What it did**
- Aligned AGENTS.md, PLAN.md and DECISIONS.md with Roadmap v2 (commit `a21a595`).
- Pushed the branch and opened PR #1. The user merged it on 2026-12-29 (merge commit
  `b650d3b`).

**Issues hit**
- That task's brief kept MEMORY.md out of scope, so this entry was written on 2026-12-30.

**What changed**
- AGENTS.md, PLAN.md and DECISIONS.md.

**What is done**
- The planning documents on `main` follow Roadmap v2.

## 2026-12-27: Final bootstrap corrections (not a milestone session)

Branch `bootstrap/planning-docs`, on top of `9447e69`. Committed locally at the user's
request. Not pushed, and no PR opened. Run by Claude Code on Opus 5.5.

**What it did**
- Recorded the planner's verified repository-tree count of RegBench-Py JSON records
  (77 positive, 77 negative) in DECISIONS.md D5. It is attributed to the planner's earlier
  inspection of https://github.com/wenwen-666/ORION.
- Recorded the planner's two checked examples in D6: pylint-dev/astroid#2459 and
  ManimCommunity/manim#3520. Their before and after commit IDs were checked against GitHub
  metadata. The other 152 records have not been independently checked by the planner.
- Checked that both example PR links return HTTP 200. That shows the pages exist. It does
  not check commit IDs.
- Updated unresolved questions 4 and 5 below.

**Issues hit**
- The brief gives no labels or commit IDs for the two examples, so D6 does not record them.

**What changed**
- DECISIONS.md: the header notes (what the planner's inspection covers, link-check dates),
  D5 and D6.
- MEMORY.md: this entry, and unresolved questions 4 and 5.
- AGENTS.md, CLAUDE.md, PLAN.md, README.md, LICENSE and .gitignore are unchanged.

**What is done**
- Record counts are verified by the planner (D5).
- Full-dataset commit validation is not done. The planner checked 2 of 154 records; 152 are
  unchecked (D6).
- The Python package name stays undecided, pending the user's approval.
- No application code was written. No milestone 1 session has started. Gate 1 has not
  passed.

## 2026-12-26: Repository bootstrap (not a milestone session)

Branch `bootstrap/planning-docs`, created locally from `main` at `a92bc16`. Not pushed, and
no PR opened: the bootstrap brief forbids both. On 2026-12-27, at the user's request, the
five files were committed locally on this branch with the message
`docs: initialize DiffWitness project planning`. Run by Claude Code on Opus 5.5. The spec
names Sonnet 5.6, high for milestone 1 work.

**What it did**
- Cloned https://github.com/namishj23/Diffwitness.git into the existing empty project
  folder, with no nested folder. Remote `origin` points to that URL.
- `main` held one commit, `a92bc16` "Initial commit", with README.md, LICENSE (MIT) and
  .gitignore.
- Read the project spec PDF (10 pages).
- Took source links from the spec PDF and from the Testora and ORION arXiv PDFs.
- Checked that 6 source URLs return HTTP 200.
- Created AGENTS.md, CLAUDE.md, PLAN.md, DECISIONS.md and this file.

**Issues hit**
- An earlier attempt at milestone 1 session 1 on the same day was blocked. The folder was
  empty, was not a git repository, and had no planning files. This bootstrap resolves that.
- No Docker runtime was found on this Mac (arm64): `docker` is not on PATH, and Docker.app,
  OrbStack.app, colima and podman are absent.
- The spec's working name "Undeclared" and its `undeclared/` package layout differ from the
  project name DiffWitness (DECISIONS.md D1).

**What changed**
- Added the five planning documents.
- README.md, LICENSE and .gitignore are unchanged.

**What is done**
- Bootstrap planning documents exist.
- No milestone 1 session has started: all seven are pending. Gate 1 has not passed.
- No application code was written. No PRs were selected.

## Unresolved questions

1. **Docker's macOS permission:** it covers the whole Desktop folder, because macOS has no
   per-folder choice. Containers are limited to this folder (DECISIONS.md D25).
2. **GraphRAG:** 2 of the 20 PRs cannot be built, because `lancedb` below 0.14 is gone from PyPI.
   Whether to allow a workaround is the user's decision.
3. **Commit pairs:** the benchmark's pairs are kept. 6 of the 20 differ from their PR, and the other
   134 PRs have not been compared (DECISIONS.md D27).
4. **Licences:** ORION has no licence file (checked 2026-12-29); the authors' reply on reuse
   is not known to Claude Code. The Testora (MIT) and AIDev (CC BY 4.0) claims were not
   re-checked.
5. **Package name:** undecided. Benchmark code went into `bench/` so no name was needed yet.
6. **Name availability:** Roadmap v2 reports "DiffWitness" free on PyPI and npm on 28
   December. GitHub was not checked.
7. **Python version:** none is pinned for the project. Python 3.9.6 and 3.12.16 and uv 0.14.0
   are available.
8. **Repository count:** the ORION paper says 65 repositories; the records give 62.
9. **Roadmap PDFs:** untracked in the project folder. Whether to commit them is the user's
   decision.

Resolved: who works out the scorer's example (2027-01-01, D34), the verdict tests (2027-01-01), the Docker runtime and uv (installed 2026-12-30), the HAND sampling rules (2026-12-30, `bench/SAMPLING.md`), the ORION download
location (2026-12-30, `external/ORION/`), how the bootstrap files reach `main` (PR #1, merged
2026-12-29), and the earlier spot check (2026-12-27, DECISIONS.md D6).
