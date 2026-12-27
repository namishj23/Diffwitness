# MEMORY.md: DiffWitness session log

Each entry has four parts: what it did, issues hit, what changed, what is done (spec p.7).
Newest entry first.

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
4. **RegBench-Py metadata:** the 77/77 record counts and the 154 commit pairs are
   unverified. Session 1 inspects them.
5. **Earlier spot check:** which two records were checked against GitHub earlier is not
   recorded.
6. **Licences:** ORION's licence is unverified. The Testora (MIT) and AIDev (CC BY 4.0)
   claims were not re-checked during bootstrap.
7. **Package name:** the spec's layout uses `undeclared/`. The package directory name under
   the DiffWitness name is undecided.
8. **Name availability:** whether "DiffWitness" is free on PyPI and GitHub has not been
   checked. The spec asks for this check before a name is used.
9. **Bootstrap branch:** the bootstrap files are committed locally on
   `bootstrap/planning-docs`, but the branch is not pushed and has no PR. How they reach
   `main`, and which branch session 1 starts from, is the user's decision.
