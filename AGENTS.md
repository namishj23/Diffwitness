# AGENTS.md: DiffWitness project rules

These rules apply to every coding agent working in this repository, including Claude Code.
"The spec" means *Undeclared: a reviewer that proves what a pull request changed*
(revised project specification, dated 26 Dec 2026, 10 pages). The spec PDF is kept outside
this repository and is not committed. Page numbers below refer to that PDF.

## Roles

- Claude Code writes application code.
- The user writes the first version of these four components. Each is marked **HAND**:
  1. Verdict rules: **HAND**
  2. Agent stop conditions: **HAND**
  3. Scorer: **HAND**
  4. Sampling plan: **HAND**
- Claude Code never writes the first version of a HAND component. It reviews a HAND
  component only after the user has provided it. (Spec p.7: "Write these by hand first,
  then let Claude Code review them.")

## Scope, milestones and gates

- Follow the spec's scope (p.5–6), milestones (p.6–7) and gates (p.7).
- Do not start a milestone until the previous milestone has passed its gate (spec p.6).
- Propose any scope change in writing and wait for the user's approval before acting on it.
  Record approved changes in DECISIONS.md.

## Sessions

- Use one branch and one pull request per session. Never push directly to `main`.
- In every session, run the tests relevant to that session's changes.
- At each milestone gate, run the full test suite.
- After each session, update PLAN.md (session status) and MEMORY.md. Each MEMORY.md entry
  has four short parts: what the session did, issues hit, what changed, what is done
  (spec p.7).

## Evidence

- Never invent APIs, results, measurements or numbers.
- Record only what was actually run, read or measured, with the command or source.
- Mark anything unverified as unverified, and say when you are uncertain.

## Boundaries

- Keep all project work inside this repository's directory. That includes files, scripts,
  reports and temporary assets.
