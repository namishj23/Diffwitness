# RegBench-Py split and milestone 1 sample

## HAND: sampling rules (written by the user)

The user wrote and approved these rules for milestone 1, session 1 (session brief,
2026-12-30). They are copied here unchanged. Claude Code reviewed them for ambiguity and did
not rewrite them.

> 1. Identify repositories by their canonical GitHub identity.
>    Resolve renamed repositories consistently. Treat distinct
>    repositories separately, including forks and related projects.
>
> 2. Use seed 42. Choose and document the random generator,
>    stable input ordering and selection procedure.
>
> 3. Keep every repository entirely within one split.
>    The tuning set must contain 20 regression and 20 clean PRs.
>    The remaining 114 PRs form the final test set.
>
>    Use the seeded repository ordering and a deterministic search
>    for a feasible split. Record how ties are resolved.
>
>    If no exact split is feasible, report the evidence and stop
>    for my decision.
>
> 4. Give mixed-label repositories no special preference.
>
> 5. Draw 10 regression and 10 clean PRs from tuning without
>    replacement. Use a separate random stream with seed 42.
>
>    Sort the candidates by canonical repository identity and
>    PR number before drawing. Record the draw order.
>
> 6. Keep failed builds in the original sample and record their
>    causes. Do not silently replace them.
>
> 7. All 154 records are eligible, including empty descriptions.
>
> 8. Include labels in the evaluation split file.
>    The reviewer must never receive labels, folder names,
>    PR identifiers, URLs or later comments as review input.
>
>    Verify the label mapping against the paper or author
>    documentation before using it.

## Implementation choices (Claude Code, as rules 2, 3 and 5 ask)

Code: `bench/regbench.py`, `bench/identity.py`, `bench/split.py`, `bench/cli.py`.

- **Data source.** ORION at commit `2460ebaa5caf5c9373d34f989b998700d6a145aa`, downloaded to
  `external/ORION/` (git-ignored). Every run first checks that this folder is its own clean
  git checkout at exactly that commit. From each record, only `url` and `pr_number` are read.
- **Labels (rule 8).** `dataset/positive_pr` = regression, `dataset/negative_pr` = clean.
  Verified on 2026-12-30:
  - the ORION paper (arXiv 2610.35223v1) defines "positive samples (regression-introducing
    PRs)" and "negative samples (clean PRs)", 77 of each;
  - the ORION README stores the records in those two folders;
  - ORION's `config.py` maps the types "positive" and "negative" to them.
- **Canonical identity (rule 1).** A repository is GitHub's numeric repository ID. That ID
  survives renames and transfers, and forks have their own. Each `owner/repo` from the PR
  URLs was looked up once with `gh api repos/{owner}/{repo}`, which follows renames. The
  answers are frozen in `bench/data/repositories.json` (looked up on 2026-12-29 UTC). The split
  reads only that file and never calls GitHub.
- **Generator (rule 2).** Python's `random.Random(42)`. Only its `random()` method is used,
  because Python guarantees that method's sequence for a given seed across versions, and gives
  no such guarantee for `shuffle()` or `sample()`. An index below n is `floor(random() * n)`.
- **Stable input order (rule 2).** Repositories are sorted by lower-cased GitHub full name,
  then GitHub ID. The order the files are read in does not matter.
- **Seeded repository order (rule 3).** A Fisher-Yates shuffle of that sorted list, using
  `random.Random(42)`.
- **Search and ties (rule 3).** Walk the seeded order. Take each repository unless taking it
  would make exactly 20 regression and 20 clean unreachable with the repositories after it.
  Reachability is computed exactly, so the search always finds an exact split when one exists.
  When none exists, it proves that and stops with exit code 4 and the closest reachable counts.
  **Tie rule:** when several exact splits exist, the chosen one takes a repository at the first
  position in the seeded order where the candidates differ. That is, the earlier repository in
  the seeded order wins.
- **Mixed-label repositories (rule 4).** They are handled exactly like the others: only their
  counts and their seeded position matter.
- **Sample draw (rule 5).** A new `random.Random(42)`, separate from the split's stream. The
  tuning PRs are sorted by canonical repository (as above), then PR number. The 10 regression
  PRs are drawn first, then the 10 clean PRs, each by a partial Fisher-Yates draw without
  replacement. Draw order 1–10 is regression and 11–20 is clean.
- **Failed builds (rule 6).** Nothing is dropped or replaced here. Sessions 3–7 record build
  results and causes against this sample.
- **Eligibility (rule 7).** All 154 records are used. One sampled PR,
  `pytest-dev/pytest-xdist#824`, has an empty description.
- **Evaluation file (rule 8).** `bench/data/split.json` holds the PR links, labels and our
  split. It holds no ORION content: no titles, descriptions, diffs, comments or the PRs' commit
  IDs (only ORION's own pinned revision, to name the source). It
  is for evaluation only. The reviewer must never read it, and the reviewer does not exist yet.

## Reproduce

```sh
git -C external/ORION rev-parse HEAD   # must print 2460ebaa5caf5c9373d34f989b998700d6a145aa
python3 -m bench split --check         # exit 0: bench/data/split.json matches a fresh run
python3 -m unittest discover -s tests -t .
```

`python3 -m bench resolve-repositories` repeats the GitHub lookups. Only run it to refresh
`bench/data/repositories.json` deliberately: if GitHub renames change, the split could change.

## Result (seed 42)

Produced on 2026-12-30 with Python 3.9.6. Input fingerprint (SHA-256):
`d4551f5649ac082edf7d9039d5c4456ee3a3396df01cdc3472e9a0ecd2fd7e79`.

| Split | Regression | Clean | Total | Repositories |
|-------|-----------:|------:|------:|-------------:|
| Tuning | 20 | 20 | 40 | 21 |
| Final test | 57 | 57 | 114 | 41 |
| All | 77 | 77 | 154 | 62 |
| Milestone 1 sample (from tuning) | 10 | 10 | 20 | 16 |

No repository is on both sides. The full lists, the seeded order and the draw order are in
`bench/data/split.json`.
