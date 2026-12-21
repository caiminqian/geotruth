# Round BR Report

Baseline HEAD: `9c99d8c` (Add Round BQ report). Working tree had unrelated
untracked files only; none were touched.

## Target and fixture

`tests/test_disposition.py`, `test_pour_outline_gap_keeps_hard_and_is_tagged_unresolved`
originally asserted:

- `"pour_outline_unresolved" in detail["evidence_tags"]` (membership only)
- `detail["disposition"] in (DISPOSITION_POUR_OUTLINE_REVIEW, DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW)`

Fixture uses `_pour()` (Polygon net GND, square 0..100, id 1, kind pour, "POUR")
and a foreign `Segment` net "NET" from (-10, 10) to (90, 10) with width 4.0,
scanned at spacing/keepout 6.0, then annotated with `annotate_dispositions`.

## Determinism probe

Reproduced the fixture in two separate Python processes (`/tmp/probe_br.py`),
printing the full ordered `evidence_tags` and `disposition`. Both runs produced
byte-identical JSON:

- `evidence_tags` = `["multi_label_copper_island", "pour_outline_unresolved"]`
- `disposition` = `"multi_label_island__pour_outline_review"` (str)
- equals `check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW`
  (`"pour_outline_unresolved_review"` is the single-label constant, not observed)

`diff` of the two probe outputs was empty. Deterministic, so tightening proceed.

## Baseline test count

Command: `TMPDIR=/dev/shm/geotruth-tmp /home/hatch/workspace/.venvs/srs-server/bin/python -m pytest tests/test_disposition.py -q`
(temporary dir `/dev/shm/geotruth-tmp` created first).

Baseline result: **16 passed** in 0.21s.

## Changes

Only `tests/test_disposition.py` was edited:

1. Membership assert replaced with exact ordered list equality:
   `assert detail["evidence_tags"] == ["multi_label_copper_island", "pour_outline_unresolved"], detail["evidence_tags"]`
2. In-tuple disposition check replaced with exact equality:
   `assert detail["disposition"] == check3.DISPOSITION_MULTI_LABEL_POUR_OUTLINE_REVIEW, detail["disposition"]`

Failure messages include the actual value in both cases.

## Verification

Same pytest command after edit: **16 passed** in 0.39s (count unchanged, all pass).

## Commits

- `7eee0e4` — `test(disposition): pin pour-outline evidence_tags and disposition exactly`
  (author caiminqian <caiminqian@gmail.com>; only `tests/test_disposition.py`; no push)
- Report committed separately: `Add Round BR report`.

## Remaining loose assertions / next site

Grep of `tests/` for `issubset`, `<= set`, membership-only, membership in
tuples/lists, and `len(...) >=` found the strongest next concrete site:

- `tests/test_sixlayer_v2.py:183` and `:206` — `assert "e1" in (finding.detail["primitive_id_a"], finding.detail["primitive_id_b"])`
  checks only that one primitive is `e1` without pinning which side (`a` vs `b`)
  or checking the other primitive id. Candidate for Round BS: probe both fields
  twice, then pin exact values if deterministic.

Other hits are `len(...) >=` guards on parser field lists
(`tests/test_check4.py:50`, `tests/test_check2.py:64`, `tests/test_sixlayer_v2.py:123`)
which are input-format checks rather than assertion looseness, and `<=` set subset
in `tests/test_kicad.py:164` inside a filter used to select a finding, not the final
assertion. The membership-assert pattern on disposition is now exhausted in
`test_disposition.py`; after `test_sixlayer_v2.py` the audit should move to an axis
such as exact side/ordering pins on tuple-membership checks across tests, then
reviewing filter-selected assertions for accidental vacuous passes.
