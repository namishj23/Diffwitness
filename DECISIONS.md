# DECISIONS.md: DiffWitness

Each decision lists its source and how far it has been verified. "The spec" is the revised
project specification described in AGENTS.md. "Planner's earlier inspection" means
inspection done by the project planner before bootstrap. Only the results quoted below are
recorded here. The inspection's working notes are not stored in this repository.

Every source URL below returned HTTP 200 (`curl -L`): the two pull request links in D6 on
2026-12-27, all others on 2026-12-26. A 200 response only shows that the page exists. It
does not verify the claim.

## D1. Working project name is DiffWitness

- Date: 2026-12-26
- Source: user's bootstrap brief. Repository: https://github.com/namishj23/Diffwitness
- Notes:
  - The spec uses "Undeclared" as its working name (p.1), and its suggested layout uses an
    `undeclared/` package directory (p.8).
  - The spec says to check PyPI and GitHub before using a name. Availability of
    "DiffWitness" on PyPI and GitHub has not been checked.
  - The GitHub repository name is spelled "Diffwitness".

## D2. Follow the spec's milestone order

- Date: 2026-12-26
- Source: spec p.6–7 (Milestones). Milestones run 1 → 7, and a milestone does not start
  until the previous one passes its gate.

## D3. Time estimates remain unverified

- Date: 2026-12-26
- Source: spec p.6: "Hours are estimates; re-plan after milestone 2."
- Milestone 1 is estimated at 14 h (spec p.7). The split into seven 2-hour sessions comes
  from the user's bootstrap brief.

## D4. ARM Docker compatibility remains unverified until measured

- Date: 2026-12-26
- Context:
  - The host reports `arm64` (`uname -m`, 2026-12-26).
  - No Docker runtime was found during bootstrap (see PLAN.md).
  - Nothing has been built or run in Docker.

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

## D6. Only two example records were checked against GitHub

- Date: 2026-12-26. Examples recorded 2026-12-27.
- Source: planner's earlier inspection.
- Checked examples. For each, the planner checked the before and after commit IDs against
  GitHub metadata:
  - https://github.com/pylint-dev/astroid/pull/2459
  - https://github.com/ManimCommunity/manim/pull/3520
- The remaining 152 records have not been independently checked by the planner.
- This file does not record the two examples' labels or their commit IDs.

## D7. ORION licence was not verified

- Date: 2026-12-26
- Source: https://github.com/wenwen-666/ORION, the code repository linked from the ORION
  paper PDF (https://arxiv.org/abs/2610.35223).
- Spec p.8: "Testora and ORION have public code. Read it, credit it and check its licence.
  Write your own."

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
