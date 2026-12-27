# MEMORY.md: DiffWitness session log

Each entry has four parts: what it did, issues hit, what changed, what is done (spec p.7).
Newest entry first.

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

1. **HAND sampling plan:** the user still needs to write it. Session 1 cannot select the
   20 PRs until the user writes it and Claude Code reviews it.
2. **Docker runtime:** none is installed, and which one to use is the user's choice. It is
   needed before Docker work starts.
3. **ARM compatibility:** whether benchmark projects build in Docker on arm64 is unmeasured.
4. **RegBench-Py commit validation:** the record counts are verified by the planner
   (77 positive, 77 negative; DECISIONS.md D5). Full-dataset commit validation is not done.
   Only 2 of 154 records had their before and after commit IDs checked against GitHub
   metadata (D6). The other 152 are unchecked. Session 1 inspects the records.
5. **Earlier spot check:** resolved 2026-12-27. The two checked records are
   pylint-dev/astroid#2459 and ManimCommunity/manim#3520 (D6). Their labels and commit IDs
   are not recorded in this repository.
6. **Licences:** ORION's licence is unverified. The Testora (MIT) and AIDev (CC BY 4.0)
   claims were not re-checked during bootstrap.
7. **Package name:** the spec's layout uses `undeclared/`. The package directory name under
   the DiffWitness name is undecided.
8. **Name availability:** whether "DiffWitness" is free on PyPI and GitHub has not been
   checked. The spec asks for this check before a name is used.
9. **Bootstrap branch:** the bootstrap files are committed locally on
   `bootstrap/planning-docs`, but the branch is not pushed and has no PR. How they reach
   `main`, and which branch session 1 starts from, is the user's decision.
