# DECISIONS.md: DiffWitness

Each decision lists its source and how far it has been verified. "The spec" is the revised
project specification of 26 December. "Roadmap v2" is the roadmap of 28 December. AGENTS.md
describes both. Where they disagree, Roadmap v2 takes precedence (D10).

D1 to D9 are kept as historical records. Later changes are noted under each one and
recorded from D10 onwards.

Verification labels:
- **Planner's earlier inspection:** inspection done by the project planner before bootstrap.
  Only the results quoted below are recorded here. The inspection's working notes are not
  stored in this repository.
- **Roadmap-reported:** a check that Roadmap v2 says was done, on the date it gives. Claude
  Code has not repeated it unless stated.
- **Checked by Claude Code:** a check Claude Code ran itself, with its date and command.

Claude Code checked every source URL below, and each returned HTTP 200 (`curl -L`):
- the ORION commit link in D15, on 2026-12-29;
- the two pull request links in D6, on 2026-12-27;
- all others, on 2026-12-26.

A 200 response only shows that the page exists. It does not verify the claim.

## D1. Working project name is DiffWitness

- Date: 2026-12-26
- Source: user's bootstrap brief. Repository: https://github.com/namishj23/Diffwitness
- Notes:
  - The spec uses "Undeclared" as its working name (p.1), and its suggested layout uses an
    `undeclared/` package directory (p.8).
  - The spec says to check PyPI and GitHub before using a name. Availability of
    "DiffWitness" on PyPI and GitHub has not been checked.
  - The GitHub repository name is spelled "Diffwitness".
- Later update (2026-12-29): Roadmap v2 reports that the name was free on PyPI and npm on
  28 December (D16).

## D2. Follow the spec's milestone order

- Date: 2026-12-26
- Source: spec p.6–7 (Milestones). Milestones run 1 → 7, and a milestone does not start
  until the previous one passes its gate.

## D3. Time estimates remain unverified

- Date: 2026-12-26
- Source: spec p.6: "Hours are estimates; re-plan after milestone 2."
- Milestone 1 is estimated at 14 h (spec p.7). The split into seven 2-hour sessions comes
  from the user's bootstrap brief.
- Later update (2026-12-29): revised to 16 h and eight sessions for milestone 1, and 122 h
  in total (D13). The estimates remain unverified.

## D4. ARM Docker compatibility remains unverified until measured

- Date: 2026-12-26
- Context:
  - The host reports `arm64` (`uname -m`, 2026-12-26).
  - No Docker runtime was found during bootstrap (see PLAN.md).
  - Nothing has been built or run in Docker.
- Later update (2026-12-29): checked by Claude Code. `command -v docker` still finds no
  Docker, and Docker.app and OrbStack.app are absent.

## D5. RegBench-Py contains 77 positive and 77 negative JSON records

- Date: 2026-12-26. Verification result recorded 2026-12-27.
- Source: planner's earlier inspection of https://github.com/wenwen-666/ORION
- Verification: verified by the planner's count of the repository tree, which found
  77 positive and 77 negative RegBench-Py JSON records (154 in total). Claude Code has not
  re-counted them.
- Scope: this verifies the record counts only. Commit IDs are covered by D6.
- Supporting source:
  - The spec (p.4) cites the RegBench-Py paper (https://arxiv.org/abs/2610.35223, Table I).
  - It states that the benchmark has 77 PRs that caused a regression and 77 clean ones.
  - The paper itself was not read during bootstrap.
- Later update (2026-12-29): Roadmap v2 reports a 28 December check with the same counts
  (D15).

## D6. Only two example records were checked against GitHub

- Date: 2026-12-26. Examples recorded 2026-12-27.
- Source: planner's earlier inspection.
- Checked examples. For each, the planner checked the before and after commit IDs against
  GitHub metadata:
  - https://github.com/pylint-dev/astroid/pull/2459
  - https://github.com/ManimCommunity/manim/pull/3520
- The remaining 152 records have not been independently checked by the planner.
- This file does not record the two examples' labels or their commit IDs.
- Later update (2026-12-29): Roadmap v2 reports that both versions of every PR could be
  fetched from GitHub on 28 December (D15).

## D7. ORION licence was not verified

- Date: 2026-12-26
- Source: https://github.com/wenwen-666/ORION, the code repository linked from the ORION
  paper PDF (https://arxiv.org/abs/2610.35223).
- Spec p.8: "Testora and ORION have public code. Read it, credit it and check its licence.
  Write your own."
- Later update (2026-12-29): Roadmap v2 reports that the repository had no licence file on
  28 December (D17).

## D8. Testora is MIT licensed

- Date: 2026-12-26
- Source: planner's earlier inspection of https://github.com/michaelpradel/Testora. That is
  the code repository linked from the Testora paper PDF (https://arxiv.org/abs/2503.18597v2),
  which spec p.1 and p.5 cite.
- Verification: not re-checked during bootstrap.

## D9. AIDev's dataset card lists CC BY 4.0

- Date: 2026-12-26
- Source: planner's earlier inspection of https://huggingface.co/datasets/hao-li/AIDev
  (linked from spec p.5).
- Verification: not re-checked during bootstrap.

## D10. Roadmap v2 takes precedence over the 26 December spec

- Date: 2026-12-29
- Source: Roadmap v2 p.1 ("If this roadmap and the 26 December spec disagree, follow this
  roadmap. The spec still covers anything not mentioned here."). Also the user's brief of
  2026-12-29.
- Roadmap v2 is dated 28 December 2026 and replaces the 27 December roadmap (v2 p.1). The
  27 December roadmap (`DiffWitness-Roadmap.pdf`) was not used for this update.
- D11 to D18 record where v2 changes earlier plans.

## D11. The 40/114 split is frozen first, with whole projects on one side

- Date: 2026-12-29
- Source: Roadmap v2 p.2 and p.4.
- **Split:**
  - Tuning holds 20 regression and 20 clean PRs. The final test holds the other 114.
  - v2 p.5 gives 57 regressions left in the final test if all of them build.
- **Grouping:** each project sits wholly in tuning or wholly in the final test.
  - v2 p.2 gives the reason: 60 of the 62 projects appear with only one label, so guessing
    from the project name alone would be right 95% of the time.
  - This is roadmap-reported. Claude Code has not counted projects or labels.
- **Order:** the split is frozen before any PR is picked.
  - A seeded script makes it. Claude Code writes the script to follow the user's HAND
    sampling rules, and the split file is committed (v2 p.4).
  - The sampling rules are not yet written.

## D12. The 20-PR sample for milestone 1 comes from the tuning split

- Date: 2026-12-29
- Source: Roadmap v2 p.4 (session 1) and p.2.
- **Draw:** after the split, the script draws 10 regression and 10 clean PRs from tuning for
  Gate 1.
- **What it replaces:** in the bootstrap plan, session 1 prepared a 20-PR sample with no
  split. v2 p.2 explains why that was changed: the 20 could have included final-test PRs,
  which would spoil the final score.
- **Status:** no PRs have been selected.

## D13. Revised time estimates: 122 hours

- Date: 2026-12-29
- Source: Roadmap v2 p.1 and p.2.

| Milestone | Spec, 26 Dec (h) | Roadmap v2, 28 Dec (h) |
|-----------|------------------|------------------------|
| 1. Two-version runner | 14 | 16 |
| 2. Scorer and baseline | 14 | 18 |
| 3. Test-writing agent | 26 | 26 |
| 4. Filters and declared check | 18 | 18 |
| 5. Frozen benchmark | 10 | 14 |
| 6. Real-world study | 18 | 18 |
| 7. Release and demo | 12 | 12 |
| **Total** | **112** | **122** |

- v2 p.2: the extra work adds 10 hours, 2 in milestone 1, 4 in milestone 2 and 4 in
  milestone 5.
- Milestone 1 is now 8 sessions of about 2 hours (v2 p.4). That replaces the seven 2-hour
  sessions from the bootstrap brief (D3).
- These remain estimates of the user's own time. Re-plan after milestone 2 (v2 p.1). D3
  still applies: none of the hours has been measured.

## D14. Project budget: a hard cap of ₹2,000

- Date: 2026-12-29
- Source: Roadmap v2 p.3, p.8 and p.9.
- **Cap:** ₹2,000 across the project, enforced in the code that calls the model. At the cap,
  the run stops and saves its state.
- **Estimated model spend:** ₹1,220 (v2 p.8).
  - This assumes $0.10 per million input tokens and $0.50 per million output tokens.
  - v2 reports those prices were checked on 26 December. Check them again before
    milestone 2.
- **Stop rule:** if spending reaches ₹1,500 before milestone 6, run the study on 50 and 50
  PRs (v2 p.9).
- **What it replaces:** spec p.6, which set a ₹1,000 budget and kept ₹2,000 available for
  mistakes.

## D15. Benchmark availability on 28 December (roadmap-reported)

- Date of check: 2026-12-28, by the roadmap author. Recorded here on 2026-12-29.
- Source: Roadmap v2 p.1 and p.10.
- Data source: https://github.com/wenwen-666/ORION at commit `2460eba`
  (https://github.com/wenwen-666/ORION/commit/2460eba).
- **Claim:** "All 154 PRs are there: 77 that caused a regression and 77 clean. Both versions
  of every PR can still be fetched from GitHub."
- **Verification:** roadmap-reported.
  - Claude Code has not re-counted the records or fetched any PR commits.
  - Claude Code checked only that the commit page above resolves (HTTP 200, 2026-12-29).
- **Relation to earlier records:**
  - The counts match D5.
  - v2 reports that both versions of every PR can be fetched. It does not say whether each
    commit ID was matched to the PR's GitHub metadata. D6 records that metadata check for
    two PRs only.

## D16. Name availability on 28 December (roadmap-reported)

- Date of check: 2026-12-28, by the roadmap author. Recorded here on 2026-12-29.
- Source: Roadmap v2 p.1: "The name DiffWitness was free on PyPI and npm on 28 December."
- **Verification:** roadmap-reported. Claude Code has not checked PyPI or npm.
- **Notes:**
  - v2 does not mention GitHub, which the spec also asked to check (D1).
  - A name being free on one date does not reserve it.
  - The Python package directory name is still undecided, pending the user's approval.

## D17. ORION licence, and where its download lives

- Date: 2026-12-29
- Source: Roadmap v2 p.3 and p.10.
- **Claim:** the ORION repository had no licence file on 28 December. This is
  roadmap-reported. Claude Code has not checked the repository's licence.
- **Rule from v2:**
  - Keep ORION as a separate download outside the repository.
  - Commit only PR links and the project's own split file.
  - The user emails the authors to ask what reuse they allow. Work can continue while
    waiting.
- **Unresolved:** where the download should live.
  - "Outside the repository" conflicts with the AGENTS.md rule that all project work stays
    inside the project directory, because that directory is the repository.
  - The user decides. It must be settled before milestone 1, session 1 downloads ORION.

## D18. HAND parts are working code written by the user

- Date: 2026-12-29
- Source: Roadmap v2 p.2 ("You write the code for HAND parts, not only the idea") and p.3.
- **Rule:** the user writes the first working version of four parts: the sampling plan, the
  verdict rules, the scorer and the agent stop conditions. Claude Code reviews them and does
  not rewrite them.
- **Where they fall (v2 p.4–6):**
  - sampling rules: milestone 1, session 1;
  - verdict function and its tests: milestone 1, session 6;
  - scorer: milestone 2;
  - stop conditions: milestone 3.

## Open questions (as of 2026-12-29)

1. **ORION download location:** not decided (D17).
2. **HAND sampling rules:** not written. They must answer v2's four questions (PLAN.md).
3. **Exact 20/20 tuning split:** whether keeping whole projects on one side still allows
   exactly 20 regression and 20 clean PRs in tuning depends on how the PRs are spread
   across projects. Claude Code has not checked this.
4. **Python package name:** undecided, pending the user's approval (D1, D16).
5. **Docker runtime:** not installed as of 2026-12-29 (D4).
6. **ARM compatibility:** unmeasured (D4).
7. **ORION reuse terms:** the authors' reply is pending. Its status is not known to Claude
   Code (D17).
8. **Metadata check:** matching commit IDs to GitHub metadata for 152 of 154 PRs is not
   recorded (D6, D15).
9. **Roadmap PDFs:** both are untracked in the project directory. Whether to commit them is
   the user's decision.
