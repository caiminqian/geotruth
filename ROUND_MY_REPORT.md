# Round MY Report — check3 duplicate-emission dedup fix

Date: 2026-12-26
Baseline HEAD: `5131f80` (`docs: add Round MX report`)
Code commit: `ea9c803` (`fix(check3): dedup duplicate geometric-pair finding emission`)
Scope: implement MX §4 design; coordinator hand-finish after three silent
opencode deaths (18:11/18:26/18:42 CST, zero output, no changes). Nothing pushed.

## 1. Root cause (from MX)

`scan_elements` pairs element-list indices once each, but `_load_elements`
appends one element per source record / PAD_NET link without collapsing
repeated or coincident records. The same geometric pair therefore emitted
once per duplicate index (`count(A) * count(B)`): lt4 subset 250 findings
= 224 distinct pairs + 26 duplicates.

## 2. Fix

Emission-time dedup in `scan_elements` exactly per MX §4:

- `_element_identity_key(element)`: `(kind, net, sorted layers-or-fallback,
  geometry signature)`, ignoring `primitive_id`. Segment signature = sorted
  endpoints + width; Circle = center + radius + hole_radius; Polygon =
  rotation/reversal-canonical point tuple. Coordinates rounded to 3 decimals
  (-0.0 normalized).
- Unordered pair key `tuple(sorted((key_a, key_b), key=repr))` in a
  `seen_pairs` set; first emission in deterministic (i, j) order is kept,
  later duplicates skipped. `elements` list unchanged (island/disposition
  evidence semantics untouched; `island_size` may still count duplicate
  records — separate audit).
- No threshold change, no exemptions, golden fixtures unchanged.

## 3. Before/after numbers (15-board corpus rerun, defaults 6.0/6.0 mil)

Full corpus re-scanned read-only after the fix; only two boards changed,
the other 13 are byte-identical in counts to the envelope census.

| metric | before | after | delta |
|---|---|---|---|
| findings total | 41,292 | 40,225 | -1,067 |
| raw/dispositioned HARD | 24,100 | 23,349 | -751 |
| WARN (pour-clearance-assumed) | 17,192 | 16,876 | -316 |
| foreign_net_hard | 2,377 | 2,333 | -44 |
| foreign lt4 mil | 250 | 224 | -26 |
| foreign 4-6 mil | 2,127 | 2,109 | -18 |
| foreign short | 0 | 0 | 0 |
| multi_label_island_review | 19,798 | 19,149 | -649 |
| multi_label_island__pour_outline_review | 1,925 | 1,867 | -58 |

Reconciliation: 44 + 649 + 58 = 751 HARD; 751 + 316 = 1,067 findings.
Per board: gd32e230 HARD 576 -> 144 (-432, exactly /4: every record was
quadrupled), foreign 32 -> 8; bk7258 HARD 1,595 -> 1,276 (-319),
foreign 431 -> 411. All other boards unchanged. The lt4 reduction is
exactly the ledger's 26 excess emissions (250 -> 224 distinct pairs);
the full-population duplicate count, unknown in MX, is 1,067.

Materials citing 24,100 / 2,377 / 250 / 2,127 must be updated to
23,349 / 2,333 / 224 / 2,109 (docs sync owed; not done this round).

## 4. Tests

- `tests/test_check3_dedup.py`: 5 passed (was 2 characterization tests
  pinning the bug). Now asserts: duplicate record emits once; distinct
  pair emits once; coincident records with distinct primitive_ids emit
  once; both sides duplicated emit once; mutation guard — two A lines at
  different positions with different clearances (3.0/4.0 mil) both emit,
  so dedup does not swallow distinct findings.
- `tests/test_check3.py`: 17 passed, unchanged expectations.
- Full suite: all 19 test scripts rc=0; 193 test functions total
  (188 pre-MX + 5 dedup). No fixture count changed anywhere else.

## 5. MZ proposal

check4 arc/pour coverage audit: characterize which Gerber constructs
(arcs G02/G03, region/pour fills, irregular apertures) check4 currently
ignores or misreads, with a minimal reproduction fixture per gap, then
propose the smallest coverage fix. Audit + reproduction first, no src
change, mirroring the MX pattern. Docs number sync (24,100 -> 23,349 etc.)
can ride along as a separate small commit.
