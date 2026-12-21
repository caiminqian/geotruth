# Round AT Report

## Baseline
- Baseline commit: ee1487a.
- `python3 tests/test_pour_semantics.py` -> `6 pour-semantics tests passed`, rc=0.
- Scope: tightened the 10 `detail.get` assertions in
  `tests/test_pour_semantics.py` (L42,45,55,56,65,66,74,77,78,79) with no
  src/fixture changes and no full-suite run.

## Probe evidence (/tmp/at_probe.py, full detail dicts)
- enclosed width4 (LINE, width=4): kind=FOREIGN_NET_SHORT, level=WARN.
  `tag` PRESENT='pour-clearance-assumed'; `containment_margin` PRESENT=8.0.
- line width12: kind=FOREIGN_NET_SHORT, level=HARD.
  `tag` ABSENT (not present-with-None); `containment_margin` PRESENT=4.0.
- crossing line: kind=FOREIGN_NET_SHORT, level=HARD.
  `tag` ABSENT; `containment_margin` PRESENT=None (`null` in JSON).
- via inside pour: kind=FOREIGN_NET_SHORT, level=WARN.
  `tag` PRESENT='pour-clearance-assumed'; `containment_margin` PRESENT=47.0;
  `layer_b` PRESENT=None; `layers_b` PRESENT=[1]; `layer_a` PRESENT=1.

## Key sets and tightened assertions
- Added module constants: `HARD_DETAIL_KEYS` (33 keys) and
  `WARN_DETAIL_KEYS = HARD_DETAIL_KEYS | {assumed_keepout_mil,
  pour_clearance_assumed, tag}` (36 keys).
- Every finding now asserts exact key-set equality via `set(detail) == ...`;
  removed all 10 `detail.get` calls (grep returns rc=1 / zero hits).
- Absent `tag` on HARD findings asserted with `"tag" not in detail`.
- Present-None asserted via bracket: crossing `detail["containment_margin"]`
  `is None` (plus `"containment_margin" in detail`); via `detail["layer_b"]`
  `is None` (plus `"layer_b" in detail`).
- Exact bracket values kept/added: width4 margin 8.0, tag; width12 margin
  4.0, clearance -6.0, disposition; crossing disposition and
  `pour_outline_unresolved is True`; via margin 47.0, layers_b [1], layer_a 1.
- Test count unchanged (6); `python3 tests/test_pour_semantics.py` rc=0.

## Remaining `detail.get` queue across tests
From `grep -rn 'detail.get' tests/` (10 remaining, none in
tests/test_pour_semantics.py):
- tests/test_check1.py: L79 designator, L149 target, L235 wire_ids (3).
- tests/test_sixlayer_v2.py: L116 tag, L117 pour_clearance_assumed, L146 tag,
  L171 tag, L172 pour_clearance_assumed, L190 tag (6).
- tests/test_disposition.py: L109 `detail.get("tag") is None` (1) — likely
  same absent-vs-None distinction; probe before tightening.

## Proposed next
- Round AU: probe test_disposition.py L109 and test_check1.py / sixlayer_v2
  findings to classify present-None vs absent keys, then tighten those 10
  detail.get assertions similarly with exact key sets/bracket access.
