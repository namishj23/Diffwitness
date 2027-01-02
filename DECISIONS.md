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
- the ORION paper's HTML page in D21 (https://arxiv.org/html/2610.35223), on 2026-12-30;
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
- Later update (2026-12-30): Docker Desktop is installed (D25). The pinned Python 3.12 image
  runs on arm64. No benchmark project has been built yet, so this stays unverified.
- Later update (2026-12-30): one of the 20 sampled PRs, saltstack/salt#62043, builds and runs
  on arm64 at both commits. The other 19 have not been tried.
- Later update (2026-12-30, sessions 7 and 8): 18 of the 20 build and run on arm64. Neither
  failure is caused by ARM: both need a package version that was removed from PyPI.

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
- Later update (2026-12-30): checked by Claude Code. At commit `2460eba`, the ORION download
  holds 154 JSON records: 77 in `dataset/positive_pr` and 77 in `dataset/negative_pr`
  (`find external/ORION/dataset -name '*.json'`, and `bench.regbench.load_prs`).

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
- Later update (2026-12-30): Claude Code checked all 20 sampled PRs. Every commit pair exists.
  For 17, the pair's diff matches the whole PR; for 3 it does not (D27).
  Corrected the same day: a direct comparison gives 14 that match and 6 that do not (D27).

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
- Later update (2026-12-30): the user's rules are written and the split is made (D19). Claude
  Code counted 62 repositories, 2 of them with both labels, which matches v2's figure.

## D12. The 20-PR sample for milestone 1 comes from the tuning split

- Date: 2026-12-29
- Source: Roadmap v2 p.4 (session 1) and p.2.
- **Draw:** after the split, the script draws 10 regression and 10 clean PRs from tuning for
  Gate 1.
- **What it replaces:** in the bootstrap plan, session 1 prepared a 20-PR sample with no
  split. v2 p.2 explains why that was changed: the 20 could have included final-test PRs,
  which would spoil the final score.
- **Status:** no PRs have been selected.
- Later update (2026-12-30): the 20 PRs are selected from tuning (D19).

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
  - Later update (2026-12-30): Claude Code re-counted the records (D5). It has still not
    fetched any PR commits.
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
- Later update (2026-12-30): the user decided the location (D20). Claude Code checked the
  licence claim on 2026-12-29: the tree at `2460eba` has no file named like a licence,
  copying or notice file, and GitHub's API reports no licence for the repository.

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
- Later update (2027-01-01): replaced by D33. Claude Code writes all code and tests.

## D19. The HAND sampling rules and the seed-42 split

- Date: 2026-12-30
- Source: the user's approved sampling rules in the milestone 1, session 1 brief. They are
  copied unchanged into `bench/SAMPLING.md`, with the implementation choices the rules
  delegate (generator, input order, search, tie rule, draw).
- **Generator:** Python `random.Random(42)`, using only `random()`. Python guarantees that
  method's sequence across versions; it does not guarantee `shuffle()` or `sample()`.
- **Split:** repositories sorted by lower-cased GitHub full name, then ID, then shuffled with
  seed 42. In that order, each repository is taken unless taking it would make exactly 20
  regression and 20 clean unreachable. Ties go to the repository earlier in the seeded order.
- **Sample:** a separate `random.Random(42)`. The tuning PRs are sorted by repository and PR
  number. 10 regression PRs are drawn first, then 10 clean, without replacement.
- **Result, measured 2026-12-30:**
  - tuning: 20 regression + 20 clean = 40 PRs in 21 repositories;
  - final test: 57 regression + 57 clean = 114 PRs in 41 repositories;
  - no repository on both sides;
  - sample: 10 regression + 10 clean from 16 repositories.
- **Files:** `bench/data/split.json` (evaluation only; holds labels) and
  `bench/data/repositories.json`.
- **Reproducibility:** `python3 -m bench split --check` regenerates the split and compares it
  byte for byte. The tests do the same.

## D20. The ORION download lives in external/ORION/, git-ignored, pinned to 2460eba

- Date: 2026-12-30
- Source: the user's decision in the session 1 brief. This resolves the open question in D17.
- `external/ORION/` is a git clone of https://github.com/wenwen-666/ORION, checked out at
  `2460ebaa5caf5c9373d34f989b998700d6a145aa`. On 2026-12-30 that commit was also the tip of
  ORION's `main`.
- `.gitignore` excludes `/external/ORION/`. No ORION file is committed. Only PR links, labels
  and our own split are committed (v2 p.3).
- The split code refuses to run unless the folder is its own clean checkout at that commit.

## D21. ORION's positive folder holds the regressions

- Date: 2026-12-30
- Checked by Claude Code against the authors' own documents:
  - The ORION paper (arXiv 2610.35223v1, HTML version) defines "Positive samples
    (regression-introducing PRs)" and "Negative samples (clean PRs)". It says RegBench-Py has
    77 regression and 77 clean PRs.
  - The ORION README stores the records in `dataset/positive_pr/` and `dataset/negative_pr/`.
  - ORION's `config.py` maps the types "positive" and "negative" to those folders.
- Records carry no label field, so the folder is the label: `positive_pr` = regression,
  `negative_pr` = clean.

## D22. A repository is identified by GitHub's numeric ID

- Date: 2026-12-30
- Source: sampling rule 1. Checked by Claude Code with `gh api repos/{owner}/{repo}`.
- The ID stays the same across renames and transfers. For example, `encode/uvicorn` and
  `Kludex/uvicorn` both returned 92946971. Forks have their own IDs.
- The 62 `owner/repo` names in the PR URLs resolve to 62 distinct IDs. None of the URLs uses an
  old name; 7 differ from GitHub's name only in letter case. ORION's folder names do use some
  old names (for example `encode-uvicorn`), so folders are not used to identify repositories.
- **Unexplained difference:** the ORION paper says the 154 PRs span "65 unique
  repositories". The records give 62, as does v2. Claude Code has not found the cause.

## D23. Benchmark code lives in bench/, written against the standard library

- Date: 2026-12-30
- Source: spec p.8 puts the RegBench-Py loader and scorer in `bench/`, outside the tool, "so
  the tool can never read an answer". This also avoids choosing the package name (D1).
- The code uses only Python's standard library and runs on the system Python 3.9.6. The tests
  use `unittest`. No packages were installed, and uv is not installed.
- Later update (2026-12-30): uv 0.14.0 is now installed through Homebrew, and Homebrew's
  Python 3.12.16 is available.

## D24. How untrusted code is contained

- Date: 2026-12-30
- Source: Roadmap v2 p.3 (safety rules) and p.4 (session 2). Built by Claude Code in
  `sandbox/`, a neutral name because the package name is undecided.
- **Isolation:** no network, user 65532, no Linux capabilities, no new privileges, a read-only
  file system and a private read-only `/work` with the caller's files. `/tmp` is the only
  writable place. Docker leaves `/dev/shm` and `/dev/mqueue` writable even with `--read-only`,
  so both are closed explicitly.
- **Default limits:** 60 s, 1 GiB memory, 1 CPU, 128 processes, 1,024 open files, 1 MiB of
  output, 256 MiB in `/tmp`. Callers can change them within fixed bounds but cannot switch one off.
- **Secrets:** docker commands run with an empty Docker configuration and four environment
  variables. Callers pass file contents, never host paths. Only a local Docker socket is used.
- **Images:** built in a separate step with network access and no secrets. The runner never
  pulls an image and refuses one that declares volumes.
- **Results:** a run ends as exited (with its code), timeout, output limit or out of memory. A
  failure of the sandbox itself is an error, never a result. Verdicts stay with the user's
  HAND rules (session 6).
- **Known limits:**
  - Containers share the kernel of Docker's Linux virtual machine. This does not claim to stop
    an attack on that kernel.
  - The build step has a time limit but no CPU or memory limit of its own.
  - If the runner is itself killed, its container is not removed. A busy loop still ends by a
    CPU-time limit; a sleeping container would remain until removed.
  - Closing `/dev/shm` stops Python's multiprocessing locks from working, so some projects'
    tests may fail for that reason. Sessions 3 to 7 will show whether it matters.

## D25. Docker Desktop, limited to the project folder

- Date: 2026-12-30
- Source: the user's instructions. They authorised Docker Desktop, then ruled that Docker may
  access the DiffWitness folder and nothing else.
- Docker Desktop 4.103.0 (engine 29.10.2) was installed from docker.com, with its checksum,
  signature and notarization checked.
- **In Docker's settings:** the user limited file sharing to this folder. Claude Code then
  checked that existing folders elsewhere are refused (`/Users/Shared`, `~/Public`,
  `~/Desktop`, `/Volumes`, `/private/var/folders`) and that this one works.
- **In the code:** `sandbox/client.py` stages files only in the git-ignored `.sandbox/` folder.
- **Remaining gap:** macOS grants the Docker app access to the whole Desktop folder. It has no
  per-folder choice. The limit above applies to what containers can be given.

## D26. How the two versions are built and run

- Date: 2026-12-30
- Source: Roadmap v2 p.4 (sessions 3 to 5). The user approved combining the three sessions.
- **Shared environment:** packages are resolved once, from the before version's own
  requirements, with `uv` limited to releases published by the PR's merge date. Both versions
  run on that one image, so Python and packages cannot differ. Each version's own requirements
  are resolved too, so a PR that changes its dependencies is recorded.
- **Recipes:** `bench/recipes.py` holds a hand-written recipe and one chosen test per PR. The
  Python image is pinned by digest.
- **Runs:** each of the three runs uses a new container. The recorded status is pass, fail (an
  assertion did not hold), error or timeout. A missing, malformed or duplicate report, a skipped
  test, or a run stopped for output or memory is an error, never a pass.
- **Pairing:** records with a different PR, test or test file, or without runs 1 to 3 in order,
  are refused. No verdict is given.
- **Tuning only:** `bench pair` refuses every PR outside the tuning split.
- **Known limit:** the report comes from the same process as the project's code. A hostile
  project could forge it. The random token only guards against accidents.

## D27. The benchmark's commit pairs are kept, although 6 of 20 do not match their PR

- Date: 2026-12-30. Checked by Claude Code for the 20 sampled PRs only.
- **Decision:** the user chose to keep the benchmark's recorded commit pairs (sessions 6 to 8
  brief) and to record where they differ from the PR.
- **Only the PR's last commit** (saltstack/salt#62043, pypa/pipenv#6208, pypa/pipenv#6178): the
  before commit already contains the PR's earlier commits. For Salt, the whole PR changes 5 files
  (+99 -24), while before to after changes 1 file (+2 -2).
- **Unrelated upstream changes too** (sympy/sympy#21589, sympy/sympy#19425): the before commit is
  not where the PR branched off. For #19425, before to after changes 324 files; the PR changes 9.
- **One extra line** (pipecat-ai/pipecat#2358).
- **Correction:** this entry first listed only the first three. That check used GitHub's compare
  view, which hides upstream changes. The six come from comparing the two commits directly.
- **Why it matters later:** in these PRs a test can fail because of code the PR never touched, and
  the description covers a different change from the diff.

## D28. An assertion failure counts only if the rest of the run was clean

- Date: 2026-12-30
- Source: a review of PR #4, confirmed by a test before the fix.
- A run whose assertion failed and whose teardown also broke was recorded as `fail`. It is now
  `error`, because `fail` is evidence for a verdict and a broken teardown means the environment
  cannot be trusted. The detail keeps both messages.
- An incomplete report, or one that disagrees with pytest's exit code, is also an `error`.
- No recorded result changed. The user's HAND verdict rules are separate and untouched.

## D29. How the 20-PR evaluation is run and counted

- Date: 2026-12-30
- **Built** means the shared environment and both versions built. The stricter count, where all six
  runs also ended in a pass or a fail, is reported beside it.
- **Test file:** both versions always run the same file, taken from the before commit, or from the
  fix commit for the known regression.
- **Resume:** a PR is skipped only if its last attempt used exactly the same recipe, commits,
  build files, harness and limits, and its saved record is unchanged. Earlier attempts are kept.
  Later update (2026-12-30): the classification rules now count too (D30).
- **Failures** stay in the results with a named cause. No PR is replaced, and no package is
  swapped for a version published after the merge date.

## D30. Saved results are tied to the classification rules that produced them

- Date: 2026-12-30. Source: the user's review of PR #5.
- **Problem:** a saved result was reused even if the rules that turn output into pass, fail, error or
  timeout had changed since. Replacing the rules completely still reused all 20.
- **Now:** each finished attempt records a fingerprint of those rules. If only the rules changed, the
  saved output is classified again and added as a new attempt; the old one stays. The PR is built and
  run again only if its saved output is not enough.
- Build failures do not depend on the rules, because they have no test output.
- **Known gap:** the container's isolation settings in `sandbox/runner.py` are not part of any
  fingerprint. That file last changed in PR #4, before every saved result, so no current result is
  affected. After a change there, the saved results should be run again.
  Later update (2027-01-01): the same gap covers the code in `sandbox/project.py` that runs the tests.
  Only its build files are fingerprinted. It last changed in `75b50b2`, the commit that added the results.

## D31. The user's verdict rules

- Date: 2026-12-31. Source: the user's session 6 brief. These are the user's choices, within v2 p.4.
- Exactly three outcomes are required on each side.
- Any error or timeout makes the verdict Invalid.
- Mixed valid pass/fail outcomes on either side make it Flaky.
- Three passes before and three fails after is Changed. Three passes on both sides is Same.
- A stable failing baseline is Invalid: three fails before, whether the three runs after fail or pass.
- **Differs from the learning guide:** `Hand-Verdict-Guide.pdf` (p.2 and p.4) suggests Same for three
  fails on both sides. The user's rule replaces that suggestion. v2 allows either ("anything else is
  the same or invalid").
- **Settled by the user later the same day:**
  - The rules apply in order: wrong number of runs, error or timeout, mixed runs, then the stable
    comparisons.
  - Three fails before with a pass/fail mix after is Flaky, because the mixed rule comes first.
  - A wrong number of outcomes on either side is Invalid.
- The user wrote the function (`verdict.py`) and its tests. Their review is in PLAN.md, session 6.
  Later update (2027-01-01): Claude Code converted the tests to unittest and extended them (D33). These
  rules are unchanged. `decide` now raises a TypeError for anything that is not a `Status`. Before, the
  plain words saved in `evaluation.json` were silently Invalid, which would hide real regressions.

## D32. A saved record is never overwritten

- Date: 2026-12-31. Source: the traceability check in the session 6 brief.
- **Problem:** each PR had one record file, so every new attempt replaced the previous one. The first
  attempts of the 18 finished PRs were lost this way before PR #5 was committed. The index still has
  their outcomes, times and hashes, but the matching files exist nowhere.
- **Now:** `bench evaluate`, `bench pair` and `bench regression` write a new numbered file
  (`name.2.json`) when the name is taken. An attempt with an identical record names the same file.
- The 18 lost references stay in `evaluation.json` unchanged. A test lists them and fails if any other
  record stops matching its hash.
- No reported measurement is affected: they all come from later attempts, whose records are intact.
  Later update (2027-01-01): one explanation is affected. The reasons for the first-pass errors in manim
  and tortoise-orm are now backed only by comments in `bench/recipes.py`.

## D33. Claude Code writes all code and tests

- Date: 2027-01-01. Source: the user's brief: "Claude writes ALL code and tests. I will only perform
  manual checks or make decisions when required."
- **Replaces:** D18, and every place where Roadmap v2 has the user write a HAND part (p.2 to p.6
  and p.9). From now on no part is reserved for the user to code, including the scorer and the agent
  stop conditions.
- **Unchanged:** what each part must do, the evaluation rules, the gate thresholds, the user's approval
  of scope changes and merges, and Codex's review and gate decisions (v2 p.9).
- **What the user had already written:** the sampling rules (D19), and the first version of
  `verdict.py` with 14 test cases, kept unchanged in commit `67d8a92`.
- **What is given up:** v2 p.2 added this rule because the verdict rules are "the part interviewers
  will test you on". It also meant that two people had looked at the code that decides results. Codex's
  review of the diff and the user's manual checks are now the only checks by someone other than the
  author. D34 adds another.

## D34. An independent check for code that decides results

- Date: 2027-01-01. Source: the user asked Claude Code to carry out its own recommendations on the points
  it had challenged. The details are Claude Code's choices, for the user to review in PR #7.
- **Applies to** the verdict rules, the scorer and the agent stop conditions.
- **The check, before such code is called done:**
  1. Its rules are written in this file before the code.
  2. A separate reviewer, which did not write the code, builds its own version from those rules before
     reading the code. The two are compared on every small input, or on many if that is not possible.
  3. The reviewer breaks the code on purpose and confirms that the tests notice.
- **Why:** this is what worked for the verdict rules. It found 4 mistakes that the tests missed.
- **Its limit:** the reviewer is also a Claude model, so it can share the author's blind spots. It does
  not replace Codex's review, the gate decision or the user's approval.
- **The scorer's example:** the user works out v2 p.5's small example on paper, before seeing the
  scorer's output. This is a manual check, not code.

## D35. Gate 1 passed

- Date: 2027-01-01. Source: the user, in chat: "Yes, Codex passed it". PR #7 is merged as `925b1ea`.
- Codex's review itself is not stored in the repository.

## D36. The paid model is Claude Haiku 5.5, and how spending is capped

- Date: 2027-01-01. Source: the user chose the model. v2 p.5 says the baseline and the finished tool use
  the same one. The rest are Claude Code's choices within v2 p.3.
- **Prices, read on 2027-01-01** from https://platform.claude.com/docs/en/about-claude/pricing, per
  million tokens: $0.10 in and $0.50 out for prompts up to 100,000 tokens. **Above that, $0.50 and $2.50
  for the whole request.** v2 p.8 does not mention the higher price. Cache writes cost 1.25 or 2 times the
  input price and cache reads 0.1 times.
- **Rupees:** the cap counts ₹100 to the dollar. No reliable rate for the day was found (sources gave
  about 86 to 96), so this rounds up and the cap stops early, not late. Taxes are not included.
- **The cap:** before each call, the code sets aside the most that call could cost. If that would pass
  ₹2,000 for the whole project, the call is not made and the run stops with its state saved. The cap can
  be lowered by a caller, but not raised.
- **The log:** every call is written down before it is sent and again when it ends. A call that never
  reported its end counts at its full possible cost.
- **Lost answers:** every attempt is a call of its own in the log. An attempt whose answer was lost, or that
  ended in a server error, counts at its full possible cost, because it may have been billed. A request
  that was turned away (any 4xx, or 529 for overload) counts as free. Whether Anthropic bills lost answers
  is not verified.
- **Found in review, before any money was spent:** the first version let the SDK retry by itself, which
  hid lost attempts from the cap. In a simulation it counted ₹0 while ₹65 was billed. A deleted or older
  log also lowered the total unnoticed. Now the log must account for every saved reply, or nothing is sent.
- **The cache:** replies are stored by request and run number, so a crashed run does not pay twice and
  repeat runs stay independent.
- **SDK:** the official `anthropic` package, which needs Python 3.10 or later. The project now runs on
  Python 3.12 through `uv`, with locked versions. `bench/` and `sandbox/` still use only the standard
  library.

## D37. Scoring rules

- Date: 2027-01-01. Source: v2 p.5 and p.7, spec p.4, and the benchmark paper (arXiv 2610.35223v1,
  section V-A2), which defines the four counts the same way. Written before the code, as D34 asks.
- The positive class is "this PR caused a regression". A reviewer either flags a PR or does not.
  - True positive: a regression PR that was flagged. False negative: one that was not.
  - False positive: a clean PR that was flagged. True negative: one that was not.
- Precision = TP / (TP + FP). Recall = TP / (TP + FN). F1 = 2TP / (2TP + FP + FN).
- A value whose bottom line is zero is **undefined**, not 0 and not 1. With no flags, precision is
  undefined.
- **No usable answer** (a refusal, a cut-off or malformed reply, or a PR too large to send) counts as not
  flagged, because a silent tool flags nothing. The number of such PRs is always reported beside the
  score. The paper counted another tool's failures as wrong predictions, which is stricter.
- **Missing PRs:** a run that lacks a result for any PR in the set, or has an unknown or repeated one, is
  refused. It is never scored as if complete.
- **Repeated runs** are scored one by one. The report gives each score and the lowest and highest. Runs
  are never merged by majority vote.
- **Ranges** are 95% Wilson ranges. They reproduce v2's own figures (p.5 and p.7).
- Labels are joined to the answers only in the scorer, after every answer is saved.

## D38. The baseline, and why it is not the published one

- Date: 2027-01-01. Source: v2 p.3 and p.5.
- One prompt per PR, no test running. It is given the title, description and diff. The two commit IDs are
  among the five permitted fields, but a model cannot open them, so they are not put in the prompt.
- The prompt is fixed before the first paid call and is not tuned on the results.
- **Three runs** on the tuning PRs, to see how much the answers move.
- **Not a like-for-like comparison:** the paper's single-prompt baseline also received the PR's comments
  (section V-A1). v2 p.2 says at least five of those state the answer. Ours never sees them.
- The five fields are passed as they are. A description can contain links, and a diff can contain a PR
  number in a file name (for example `news/6178.vendor.rst`).

## D39. Which PRs count as buildable

- Date: 2027-01-01. Source: v2 p.3 and p.5.
- A PR builds if the shared environment and both versions build (as in D29), and the before version can
  import the project and pytest inside the sandbox.
- **Nothing is checked on the after version beyond its build.** A PR that broke an import would otherwise
  be dropped for the very fault the tool should find.
- No project test is run on any final-test PR, and recipes are written without seeing labels.
- The 20 PRs from milestone 1 keep their results. They are not built again.
- At most 30 minutes goes into fixing any one PR. Failures are published with a named cause.
- **Added on 2027-01-02: the project must be loaded from the PR's own source**, on both versions. Some
  packages depend on the project under test and silently bring in a released copy of it. Two images had
  been recorded as built with such a copy beside the source (pandas and polars; both were fixed). The path
  is looked up without running the project's code, so it says nothing about what a PR changed.
- **Departures from the recipe rules**, each explained in `bench/build_recipes/`:
  - Three old projects run on a newer Python than they declared or than was current, because no older one
    works on arm64 with uv: youtube-dl#9288 (3.6.15), setuptools-scm#148 and hangoutsbot#776 (3.6.2).
  - dvc#5403 uses moto 1.3.16, because the development version it pins is gone from PyPI.
  - Some older projects are built with a setuptools released after their merge date, because uv needs it.
- **Blindness:** six subagents wrote the recipes. Their tool calls were searched afterwards: none opened the
  split file, a label folder or a PR page. One noted that PLAN.md shows the labels of milestone 1's 20 PRs,
  which were not among the 134.

## Open questions (as of 2027-01-01)

1. **Python package name:** undecided, pending the user's approval (D1, D16, D23).
2. **Docker's macOS permission:** covers the whole Desktop folder (D25).
3. **GraphRAG:** 2 of the 20 PRs cannot be built because `lancedb` below 0.14 is gone from PyPI
   (D29). Whether to allow a workaround is the user's decision.
4. **ORION reuse terms:** the authors' reply is pending. Its status is not known to Claude
   Code (D17).
5. **Commit pairs:** the other 134 PRs have not been compared with their pairs (D27).
6. **Roadmap PDFs:** both are untracked in the project directory. Whether to commit them is
   the user's decision.
7. **Repository count:** the paper says 65 repositories; the records give 62 (D22).
8. **Python version:** the project has no pinned Python version.

Resolved on 2027-01-01: who works out the scorer's example (D34).

Resolved on 2026-12-30: which commit pairs to use (D27), ARM compatibility for the sample (D4), the Docker runtime (D25), uv (D23), the ORION download location (D20), the HAND sampling rules (D19), and
whether an exact 20/20 split exists (it does; D19).
