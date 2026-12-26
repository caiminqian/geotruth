# Round MX Report — check3 duplicate-emission audit

Date: 2026-12-26
Baseline HEAD: `4f6046c` (`docs: add Round MW report`)
Code commit: `4b471d0a94fd8c02d138736dc9db2877411c047c` (`test(check3): characterize duplicate finding emission`)
Scope: audit + reproduction only; `src/` was not changed and nothing was pushed.
GitHub sync status: remote is current up to `4f6046c`; the Round MX commits are local only.
Pin rounds: ended by user decision 2026-12-26. Substantive queue: (1) check3 dedup fix, (2) check4 arc/pour coverage, (3) video materials.

## 1. Root cause (file:line)

`scan_elements` pairs **element-list indices**, not distinct geometric elements:

- `src/geotruth/check3.py:1596` builds candidate sets with `_candidate_indices` (`:1501-1516` returns `list[set[int]]`, so each neighbour index appears once).
- `src/geotruth/check3.py:1598-1601` iterates `i` and `j in sorted(candidates[i])` and skips `j <= i`. Therefore an unordered index pair is visited exactly once — there is **no** `(a,b)/(b,a)` symmetric double visit and no spatial-index duplicate visit inside the pair loop.
- `src/geotruth/check3.py:1676-1678` appends one `PourFinding` per surviving `(i, j)` pair with no deduplication key.

Duplicates enter because `_load_elements` appends one element object per source record / per `PAD_NET` link without collapsing repeated or coincident records:

- `src/geotruth/check3.py:1337-1355` (`LINE`, append at `:1353-1355`): every LINE record becomes a new `Segment`.
- `src/geotruth/check3.py:1356-1369` (`VIA`, append at `:1368-1369`).
- `src/geotruth/check3.py:1370-1387` (`POLY`/`POUR`/`FILL`, append at `:1385-1387`).
- `src/geotruth/check3.py:1324-1336` accumulates every `PAD_NET` record into `pad_links` (`:1329-1335`), and `:1390-1400` appends one PAD element per link. Repeated `PAD_NET` records or coincident pad ids resolving to the same geometry produce two element indices for the same physical pad.

Consequently, if element index `i1` and `i2` denote the same geometry/net (repeated source record, same `primitive_id`) or the same geometry under different coincident pad ids, the partner element `j` pairs with each copy separately. For `k` copies of one side, the loop emits the same unordered pair `k` times (more generally `count(A) * count(B)`). This matches both duplicate classes in `docs/FOREIGN_LT4_LEDGER.md` §3: "repeated source records (same primitive_id pair)" (gd32e230, 4x) and "2 distinct primitive_id pairs at identical geometry" (bk7258, 2x).

## 2. Minimal reproduction and result

New test file: `tests/test_check3_dedup.py` (plain assert runner; `python3 tests/test_check3_dedup.py`).

Minimal element set through the public `scan_elements` API: three `Segment` records — two identical net-A lines (same `primitive_id="a"`, same endpoints, width 2) plus one net-B line 5 mil away (copper gap `5 - 1 - 1 = 3.0 mil`, below 6 mil). Only two distinct geometric elements exist, yet the duplicated net-A index pairs with net-B twice.

Exact outputs:

```text
$ python3 tests/test_check3_dedup.py
2 check3 dedup characterization tests passed
RC=0

$ python3 tests/test_check3.py
... (17 test functions run, including the CLI JSON dump)
17 check3 tests passed
RC=0
```

The first test is explicitly a **characterization test pinning the bug**: it asserts `len(findings) == 2` and that both findings carry identical `detail` (`SPACING_VIOLATION`, clearance `3.0`, `primitive_id_a="a"`, `primitive_id_b="b"`). The second test is a contrast guard: with two distinct elements the unordered pair emits exactly 1 finding, demonstrating that the cause is duplicate element indices, not a symmetric pair visit.

## 3. Quantified impact

From `docs/FOREIGN_LT4_LEDGER.md` (15-board census; thresholds unchanged):

- Selected `<4 mil` `foreign_net_hard` findings: **250**, collapsing to **224 distinct geometric pairs** → **26 excess (duplicate) emissions** (10.4% of the selected subset), spread over **16 duplicated geometries** and **11 duplicate-affected clusters** (C003, C004, C005, C008, C009, C010, C023, C025, C026, C027, C028).
- Breakdown by board: `gd32e230.epru` = **15 excess** (5 geometries at 4x, each 3 excess; repeated source records with same primitive_id pair); `bk7258-4L.epru` = **11 excess** (11 geometries at 2x; coincident pad ids with distinct primitive_id pairs at identical geometry).
- All 250 selected findings are positive-clearance `SPACING_VIOLATION` `foreign_net_hard` `HARD` findings, so these 26 excess emissions inflate `raw HARD` / `dispositioned HARD` and `foreign_net_hard` each by at least 26 on the lt4 subset.
- Full `raw HARD` population (24,100): **exact count unknown** — this round is audit + minimal reproduction only, and the 15 corpus `.epru` files are not present in this repository. The same emission loop covers all findings (41,292 total; `foreign_net_hard` 2,377; other dispositions 19,798 + 1,925 + 17,192 WARN), so duplicates may also exist in the 4–6 mil band and other dispositions, but they were not quantified. A naive proportional extrapolation (26/250 × 24,100 ≈ 2,506) is not evidence-based and is not proposed as an estimate. Known lower bound on the full population reduction: 26 (from the lt4 subset alone).

## 4. Proposed fix (MY proposal; not implemented this round)

### Dedup key design

Add emission-time deduplication in `scan_elements` (`src/geotruth/check3.py:1598-1678`), after computing the geometry finding and before `findings.append`:

- Define `_element_identity_key(element)` ignoring `primitive_id` (to match the ledger's geometric-pair identity and collapse coincident-id pads): `(kind, net, tuple(sorted(layers_or_fallback)), geometry_signature)` where geometry signature is rounded to 3 decimals and is canonical per shape:
  - `Segment`: sorted endpoint pair + `width` (or half-width contribution);
  - `Circle`: center + `radius` + `hole_radius`;
  - `Polygon`: sorted/rotated canonical polygon points (or rounded point tuple; polygons here are fixed order, and order-invariant canonicalization such as cyclic rotation from the lexicographically smallest vertex avoids same-polygon-different-start misses).
- Build the **unordered** pair key as `tuple(sorted((key_a, key_b)))` (or canonical min/max), so `(a,b)` and `(b,a)` map to the same key.
- Keep `seen_pairs: set` for the scan and skip duplicate emissions, preserving the first emission in deterministic `(i, j)` order. Optionally include `clearance`/`kind` in the key only as a sanity assertion, since identical geometry yields identical distance; geometry-key collision with different clearance should not be silently collapsed.
- Keep the `elements` list unchanged for `CopperIslandIndex` / disposition annotation in the first fix to avoid altering evidence semantics; note that `island_size` may still count duplicate element records and should be audited separately. (A source-side cleanup in `_load_elements` to collapse exact repeated records and duplicate `PAD_NET` links could be a follow-up, but the emission-time key is required anyway to catch coincident pads with distinct `primitive_id`s.)

### Counts that would change

- Ledger lt4 subset: 250 findings → **224** (`lt_4_mil` / `foreign_total` within the selected subset drop by 26); excess emissions 26 → 0; duplicate-affected clusters 11 collapse or disappear as multi-finding duplicate clusters; `distinct geometric pairs` remains 224.
- `foreign_net_hard`: 2,377 → **≤ 2,351** (exactly −26 if no other duplicates in this disposition; full-board count unknown until corpus rerun).
- `raw HARD` / `dispositioned HARD`: 24,100 → **≤ 24,074** (at least −26 from lt4; full reduction unknown).
- `findings` total 41,292 → lower by all duplicate emissions across dispositions: exact count unknown; `multi_label_island_review` / `pour_outline_unresolved_review` / WARN counts could also drop wherever duplicated elements emitted repeated findings.
- `summarize_spacing_bands`: `lt_4_mil` −26 on the lt4 subset as above; `foreign_short`, `4_to_6_mil`, `over_6_mil` reductions unknown pending full corpus scan; no threshold/verdict semantics change.
- Fixture tests (`tests/test_check3.py`, 17 tests) should remain unchanged because the fixture has no duplicate element records; detail/disposition outputs for genuinely distinct pairs must stay byte-identical.
- `tests/test_check3_dedup.py`: first characterization test expectation changes from 2 to 1 (intentional).

### Mutation guard plan

1. Update `tests/test_check3_dedup.py` after the fix to assert the duplicate-record case emits exactly 1 finding (the pinned 2→1 change), keeping the distinct-pair test at 1.
2. Add mutation cases:
   - repeated LINE/VIA/PAD record with same `primitive_id` and same geometry → 1 finding;
   - two coincident pads with **different** `primitive_id` at identical geometry → 1 finding;
   - two elements with same kind/net/center/layers but **different** geometry or clearance → 2 findings (guards against over-collapsing by anchor-only key);
   - reversed element order (`[b, a, a_dup]`) → 1 finding, same retained pair and key;
   - triple copies / both sides duplicated (`count(A) * count(B)`) → 1 finding;
   - same-net duplicates → still 0 findings;
   - POUR warning pair with duplicated record → 1 finding and level/disposition preserved.
3. Invariance checks: `len(scan_elements(E)) == len(scan_elements(E + copies(E)))`, and `len(findings) == len({canonical_pair_key(f) for f in findings})` on the fixture and on a full-corpus rerun.
4. Regression gate: `python3 tests/test_check3.py` (17 tests) and `python3 tests/test_check3_dedup.py` both rc=0; run disposition tests and ledger generator over the 15-board corpus, asserting lt4 250→224, distinct geometry pairs 224, excess 0, and `foreign_net_hard` / `raw HARD` reductions at least 26 with exact full-population deltas recorded.
