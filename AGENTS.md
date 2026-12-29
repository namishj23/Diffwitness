# AGENTS.md: DiffWitness project rules

These rules apply to every coding agent working in this repository, including Claude Code
and Codex.

## Sources and priority

- **Roadmap v2:** *DiffWitness roadmap*, version 2, 28 December 2026, 10 pages. It is stored
  in the project directory as `DiffWitness-Roadmap-v2.pdf` and replaces the 27 December
  roadmap (v2 p.1).
- **The spec:** *Undeclared: a reviewer that proves what a pull request changed*, the revised
  project specification dated 26 December 2026, 10 pages. It is kept outside this
  repository.
- **Priority:** where Roadmap v2 and the spec disagree, follow Roadmap v2. The spec still
  covers anything v2 does not mention (v2 p.1; DECISIONS.md D10).
- Page references below read "v2 p.N" or "spec p.N".

## Who does what (v2 p.9)

- **The user:**
  - Writes the four HAND parts.
  - Approves scope changes and merges.
  - Explains each decision in their own words.
- **Codex:**
  - Plans the current milestone only and writes the session prompts.
  - Reviews the actual diff, not just the report.
  - Passes or fails each gate on measured numbers.
  - Asks three interview questions after each session.
  - Never writes code.
- **Claude Code:**
  - Writes the application code, one session at a time, and tests it.
  - Opens the pull request.
  - Updates PLAN.md and MEMORY.md.
  - Reports failures honestly.

## HAND parts

- The user writes the first working version of four parts. That means the code, not only
  the idea (v2 p.2–3). Each is marked **HAND**:
  1. Sampling plan (the sampling rules): **HAND**. Milestone 1, session 1.
  2. Verdict rules (the function and its tests): **HAND**. Milestone 1, session 6.
  3. Scorer: **HAND**. Milestone 2.
  4. Agent stop conditions: **HAND**. Milestone 3.
- Claude Code never writes the first version of a HAND part. It reviews a HAND part after
  the user provides it, and does not rewrite it (v2 p.3).
- In milestone 1, session 1, Claude Code writes the seeded split script only after the user's
  sampling rules exist. The script follows those rules (v2 p.4).

## Scope, milestones and gates

- Follow Roadmap v2's milestones, gates and stop rules. Where v2 is silent, follow the
  spec, including its scope (spec p.5–6).
- Do not start a milestone until the previous one has passed its gate (v2 p.1).
- Hours are estimates of the user's own time. Re-plan after milestone 2 (v2 p.1).
- Propose any scope change in writing and wait for the user's approval before acting on it.
  Record approved changes in DECISIONS.md.

## Evaluation rules (v2 p.2–4, p.7)

- **Split first:** freeze the 40/114 split before any PR is picked. Tuning holds 20
  regression and 20 clean PRs. The final test holds the other 114.
- **Whole projects:** each project sits wholly in tuning or wholly in the final test.
- **Five fields only:** the reviewer receives the title, description, diff, before commit
  and after commit. Never pass it comments, labels, folder names, PR numbers or URLs. A test
  must prove this.
- **Final-test results:** do not look at any tool result on a final-test PR before
  milestone 5. Checking whether a final-test PR builds is allowed.
- **Three runs:** every test runs three times on each version.
- **Fix commits** for the strict score are looked up by hand. The benchmark does not record
  them.
- **Published scores and targets:**
  - Published scores cover all 154 PRs, so they are context, not a head-to-head.
  - The targets (precision 0.70, recall 0.45) are goals, not promises.

## Safety (v2 p.3)

- PR code runs only in a container. The container has:
  - no network, no secrets and a non-root user;
  - a read-only file system plus one temporary folder;
  - limits on CPU, memory, processes, output and time.
- Installing packages also runs strangers' code. Build images in a separate step that has
  network access but no secrets.
- Never mount the Docker socket, the user's home folder or their GitHub login into a
  container.

## Data and licences (v2 p.3)

- Roadmap v2 reports that the ORION repository had no licence file on 28 December 2026
  (DECISIONS.md D17).
- Keep ORION as a separate download outside the repository. Commit only PR links and the
  project's own split file.
- The user emails the ORION authors to ask what reuse they allow (v2 p.10).

## Budget (v2 p.3, p.8–9)

- **Hard cap:** ₹2,000 across the project, enforced in the code that calls the model. At
  the cap, the run stops and saves its state.
- **Cache and logs:**
  - Cache every model reply by run number. A crashed run then resumes without paying twice,
    and the three repeat runs stay independent.
  - Log tokens and cost for each call.
- **Estimated model spend:** ₹1,220 (v2 p.8). This assumes $0.10 per million input tokens and
  $0.50 per million output tokens, prices checked on 26 December. Check them again before
  milestone 2.
- **Stop rule:** if spending reaches ₹1,500 before milestone 6, run the study on 50 and 50
  PRs (v2 p.9).

## Sessions (v2 p.3)

- **Session prompts** start with the model and effort, then the goal, files to read,
  numbered steps, what not to touch, tests to run and how we know it is done.
- **Working style:** work step by step, read code before changing it, and write
  production-quality, secure code.
- **Branches:** use one branch and one pull request per session. Never push directly to
  `main`.
- **Tests:** in every session, run the tests for what changed. At each gate, run the full
  test suite.
- **End of session:**
  - Update PLAN.md (session status) and MEMORY.md. Each MEMORY.md entry has four short parts:
    what the session did, issues hit, what changed, what is done (spec p.7).
  - Then report what the session did, issues, what changed, what is done and what is not
    (v2 p.3).
  - Write the report for the session's actual work and done conditions, not from a generic
    template.

## Evidence

- Never invent APIs, results, measurements or numbers.
- Record only what was actually run, read or measured, with the command or source.
- Mark anything unverified as unverified, and say when you are uncertain.
- Say who checked each claim:
  - the planner's earlier inspection;
  - Roadmap v2 ("roadmap-reported", with its date);
  - Claude Code, with the date and command.

## Boundaries

- Keep all project work inside this repository's directory. That includes files, scripts,
  reports and temporary assets.

## Open question: where the ORION download should live

Roadmap v2 says to keep ORION as a separate download outside the repository (v2 p.3). The
boundary rule above keeps all project work inside the project directory, and that directory
is the repository. The user has not yet decided where the download goes. Options include:
- a folder inside the project directory that git ignores;
- a location outside the project directory, approved by the user.

This must be settled before milestone 1, session 1 downloads ORION (DECISIONS.md D17).
