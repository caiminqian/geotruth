# Round OD report — saved-corpus lt4 rank divergence pin (disclosure/test)

Baseline `0bf3043`, test commit `4aa9186`. Hand-finished after opencode
died silently with no edits/commits. No push. Pre-existing modified
reports and untracked logs untouched; `tools/foreign_lt4_ledger.py`
not rerun. No production code changed; no finding or verdict changed.

## What changed

One new test, `test_foreign_lt4_saved_corpus_rank_divergence_pin`, in
`tests/test_check3.py` (runner count 26 to 27). It reuses the existing
corpus-reproduction path: the saved 250 findings in
`reports/foreign-lt4-20261220.json` are grouped per board (13 boards)
and each board's findings go through `foreign_lt4_cluster_ledger`, so
the OC `findings_rank` / `distinct_geometry_rank` fields are read in
their per-board contract. Numbers below were computed from that saved
evidence first, then pinned; nothing was guessed.

## Evidence / exact numbers

- 125 clusters total. Rank-divergent clusters
  (`findings_rank != distinct_geometry_rank`): **2**, both on
  `bk7258-4L.epru`, an adjacent swap:
  - duplicate-inflated cluster: 2 findings / 1 distinct_geometry,
    `DUPLICATE_GEOMETRY`, nets GND/P52, clearance_min 0.615,
    duplicate_excess 1 (`coincident_id` 1);
    `findings_rank` 4, `distinct_geometry_rank` 5.
  - genuine cluster: 2 findings / 2 distinct_geometry,
    `SINGLE_HUB_FANOUT`, nets $2N1272/GND, clearance_min 0.974
    (max 1.064); `findings_rank` 5, `distinct_geometry_rank` 4.
- The other 12 boards have zero divergent clusters: on saved
  evidence, duplicate inflation changes cluster order in exactly
  this one adjacent pair and nowhere else. In particular the two
  largest duplicate-inflated clusters (bk7258-4L.epru 6/3 and 6/3,
  gd32e230.epru 8/2) keep rank 1/1 and 2/2 on their boards because
  no genuine cluster sits between them in distinct geometry.
- Multi-hub clusters: 7, none rank-divergent. Top multi-hub cluster
  by distinct geometry (unique maximum; saved cluster C006):
  `candis-esp32s31-6L.epru`, 5 findings / 5 distinct_geometry,
  6 distinct_elements, kind_pairs LINE-PAD 2 + PAD-PAD 3, nets
  $14N62 / ESP32S31_VDD_SPI / FLASH_CLK / GND / GPIO36,
  clearance 1.132–3.145 mil, `findings_rank` 2,
  `distinct_geometry_rank` 2 (behind that board's 13/13 single-hub
  fanout). The full row is pinned exactly.
- Zero case byte-identical: cli `check3` on
  `tests/fixtures/pcb_wired/PCB2.epcb2`, `json.dumps(sort_keys=True)`,
  369 B, sha256
  `18d10b72499431f68af99e110e6e4e8441abf073de4e872077c0c9acbca0de8f`
  (verified this round; lt_4_mil = 0, ledger key absent).

## Tests (exact)

- `python3 tests/test_check3.py`: 27 passed (26 baseline + 1 OD pin).
- `python3 tests/test_check3_dedup.py`: 12 passed.
- `python3 tests/test_check4.py`: 23 passed.

## Caveats

Ranks are per-board; there is still no global cross-board ranking,
so "top multi-hub" is defined by distinct_geometry value (5, unique
maximum), with its per-board rank (2/2) pinned alongside — a reader
must not read rank 2 as a corpus-wide position. The saved 250 are
the lt4 subset only; boards' full findings and live corpus element
counts remain unmeasured (OB/OC caveats stand). Divergence being
rare (2/125) is a property of this saved subset and the
findings-desc tiebreaks, not proof duplicate inflation is harmless
in general — the OC synthetic pin still covers the inflated case.

## Next round OE proposal

Queue B is now closed end to end (duplicate axis, sources, ranks,
saved-corpus readback). Of the remaining queue — F video material,
G review-fix merge, H free mining — G is the most valuable next
small step: inventory the open review findings, take the
highest-severity one, and land its fix with a pin (zero case
byte-identical). Fixing review findings before F avoids baking
claims into video material that a pending fix would retract, and H
(free mining) stays last because it is unbounded while G has a
finite, already-paid-for findings list.
