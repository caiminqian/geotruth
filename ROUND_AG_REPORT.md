# Round AG Report — MULTI_LABEL_CO_ISLAND_NOT_SAME_NET

Baseline: 9a5aef3. Scope: thin-kind mutation round for the disposition rule emitted at `src/geotruth/check3.py:569` only.

## Step 1 — Existing test hit and emitter

- Emitter: `src/geotruth/check3.py:569`, `rule = "MULTI_LABEL_CO_ISLAND_NOT_SAME_NET"` (multi-label copper island, not a same-net exoneration).
- Existing test hit: `tests/test_disposition.py::test_multi_label_island_is_evidence_not_exoneration` (checked `disposition`, but no exact kind/severity/detail/message assertion).
- Ran `python3 tests/test_disposition.py`: `12 disposition tests passed`, rc=0.

## Step 2 — Mutation check (temp only; no fixture/src mutation)

Temp script `/tmp/opencode/round_ag_mutation_check.py` used two touching PAD circles:
- Baseline same net (`NET_A`/`NET_A`): 0 findings.
- Perturbed second label to `NET_B`: 1 finding, `disposition_rule=MULTI_LABEL_CO_ISLAND_NOT_SAME_NET`.
- Reverted to `NET_A`: 0 findings.
- `MUTATION_EVIDENCE_OK`, rc=0. Rule requires the perturbed multi-label co-island and disappears when perturbation is removed. No src defect found; no src change.

## Step 3 — Regression test and commit

Added `test_multi_label_co_island_not_same_net_exact_kind_severity_detail_and_message` to `tests/test_disposition.py`, asserting exact `kind=FOREIGN_NET_SHORT`, `level/severity=HARD`, all exact detail fields (including `disposition_rule`, predicate, evidence tags), and exact Chinese message. Added to `__main__`; runner count updated 12 -> 13. Ran `python3 tests/test_disposition.py`: `13 disposition tests passed`, rc=0. Committed code+test as d6d749b (author caiminqian/caiminqian@gmail.com); no push.

## Next queue

Next thin kind lacking exact-kind regression: `MULTI_LABEL_ISLAND_WITH_UNRESOLVED_POUR_OUTLINE` (`src/geotruth/check3.py:566`; only generic combined test currently, no exact detail/message regression).
