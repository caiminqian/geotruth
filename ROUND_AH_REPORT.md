# Round AH Report

- Baseline: `9e12e58` (`docs(round-ag): add round AG report`)
- Scope: thin-kind mutation round for
  `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`
  (emitter `src/geotruth/check3.py:566`) only.
- No src changes, no fixture mutations, no push.
- Author: caiminqian <caiminqian@gmail.com>

## Step 1: existing coverage

- `tests/test_disposition.py`
  `test_combined_tags_preserve_the_level_when_both_predicates_fire`
  (line 192) already triggers the combined rule, but did not assert
  exact kind, level/severity, full detail dict, or exact message.
- Baseline run: `python3 tests/test_disposition.py` ->
  `13 disposition tests passed`, rc=0.

## Step 2: mutation evidence (temp script in /tmp only)

Script `/tmp/mut_check_ah.py` imported real `src` and perturbed inputs
in memory; no src or fixture file was edited.

Fixture: `_pour()` = POUR `GND` square (0,0)-(100,100) labels (1,);
crossing LINE `NET` (-10,10)-(90,10), width 4.0; spacing/keepout 6.0.

- COMBINED: n=1, kind POUR/LINE, level HARD, rule
  `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`,
  `multi_label_island=True`, `pour_outline_unresolved=True`.
- NO_MULTI_LABEL (LINE net changed `NET` -> `GND`): n=0; rule
  disappears (no multi-label island).
- NO_POUR_UNRESOLVED (LINE moved fully inside pour, margin present):
  n=1, `multi_label_island=True`, `pour_outline_unresolved=False`,
  level WARN, rule changes to
  `POUR_FULL_ENCLOSURE_AND_KEEPOUT`.
- Printed `MUTATION_EVIDENCE_OK`, rc=0. No src defect found.

## Step 3: dedicated regression test

Added
`test_multi_label_island_with_unresolved_pour_outline_exact_kind_severity_detail_and_message`
to `tests/test_disposition.py`, asserting:
- kind `FOREIGN_NET_SHORT`; level and severity both `HARD`.
- Exact full `finding.detail` dict including `disposition_rule ==
  "MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE"`,
  `disposition == disposition_tag ==
  "multi_label_island__pour_outline_review"`,
  `evidence_tags == ["multi_label_copper_island",
  "pour_outline_unresolved"]`, full `disposition_predicate`,
  `disposition_changed False`, `level_before/level_after HARD`.
- Exact message
  `异网元素 POUR 'GND' 与 LINE 'NET' 接触/重叠（间距 -2 mil）`.

Runner updated in `__main__`; count updated
`13 -> 14` (`14 disposition tests passed`).
`python3 tests/test_disposition.py` rc=0.

## Commits

- `0563ef2` test(disposition): add exact
  MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE regression
  (code+test, author caiminqian/caiminqian@gmail.com)
- This report update commit (separate, author caiminqian).

## Next queue

1. `POUR_FULL_ENCLOSURE_AND_KEEPOUT` — `src/geotruth/check3.py:561`
2. `POUR_OUTLINE_NOT_FULLY_ENCLOSED` — `src/geotruth/check3.py:572`
