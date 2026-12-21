# Round AG Report

- Baseline/commit: `d6d749b` (`test(disposition): add exact MULTI_LABEL_CO_ISLAND_NOT_SAME_NET regression`)
- Scope: tests only; no src changes, no push.

## What changed

Added `test_multi_label_co_island_not_same_net_exact_kind_severity_detail_and_message`
in `tests/test_disposition.py:297`.

## Exact assertions

Fixture: two circles `NET_A` at (0,0) r=3 and `NET_B` at (6,0) r=3,
both `PAD`, scanned at 6.0 spacing/keepout.

- `len(findings) == 1`
- `finding.kind == "FOREIGN_NET_SHORT"`
- `finding.level == "HARD"` and `finding.severity == "HARD"`
- `finding.detail` asserted as an exact dict, including:
  `disposition_rule == "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET"`,
  `disposition == disposition_tag == "multi_label_island_review"`,
  `co_island True`, `island_distinct_labels 2`, `island_size 2`,
  `multi_label_island True`, `pour_outline_unresolved False`,
  full `disposition_predicate`, `disposition_changed False`,
  `level_before/level_after == "HARD"`, `evidence_tags == ["multi_label_copper_island"]`.
- `finding.message` asserted exactly:
  `"异网元素 PAD 'NET_A' 与 PAD 'NET_B' 接触/重叠（间距 0 mil）"`

## Verification

- `python3 tests/test_disposition.py` -> `13 disposition tests passed`, rc=0.
- Test count: 13.

## Mutation evidence

From `opencode-round-ag.log` (perturbation script):
- baseline same-net (`NET_A`/`NET_A`): `baseline_same_net_findings 0`
- perturbed (`NET_B`): `perturbed_findings 1 rule MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`
- reverted: `reverted_same_net_findings 0`
- `MUTATION_EVIDENCE_OK`, rc=0.

## Next queue

Disposition rules still lacking an exact-kind regression assertion:

- `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE` — emitter `src/geotruth/check3.py:566`
- `POUR_FULL_ENCLOSURE_AND_KEEPOUT` — emitter `src/geotruth/check3.py:561`
- `POUR_OUTLINE_NOT_FULLY_ENCLOSED` — emitter `src/geotruth/check3.py:572`

Pick next: `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE`
(emitter `src/geotruth/check3.py:566`), the multi-label + unresolved pour-outline branch.
