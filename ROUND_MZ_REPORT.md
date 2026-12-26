# Round MZ Report — sync cited corpus numbers after Round MY dedup fix

Date: 2026-12-26
Baseline HEAD: `3bacf2a` (`docs: add Round MY report`)
Commit: `bfb42bd164fc76e9276a6860c94f6587d5f61c36` (`docs: sync corpus numbers after dedup fix`)
Author: caiminqian <caiminqian@gmail.com>
Scope: docs-only sync of current-state corpus/test numbers after Round MY (`ea9c803`) dedup. No `src/` or `tests/` changes; no push.

## 1. Number sync

Current caliber applied everywhere cited as current state:

- raw/dispositioned HARD: 24,100 -> **23,349**
- `foreign_net_hard`: 2,377 -> **2,333**
- foreign `<4 mil`: 250 -> **224** (distinct pairs; 26 duplicates removed)
- foreign `4–6 mil` band: 2,127 -> **2,109** (4.0–<6.0: 2,031 -> 2,013; exactly 6.0 stored: 96 unchanged)
- WARN (`pour-clearance-assumed`): 17,192 -> **16,876**
- findings total: 41,292 -> **40,225**
- HARD classification: multi-label island 19,798 -> **19,149**; multi-label+POUR 1,925 -> **1,867**
- all-class `FOREIGN_NET_SHORT`: HARD 8,719 -> **8,170**; all 25,911 -> **25,046**
- foreign short: **0** (unchanged)
- tests: 188 -> **193** test functions; 18 -> **19** scripts (stale current-state 17/144, 17/136, 18/152 also synced to 19/193)

Round MY dedup removed 751 duplicate HARD (gd32e230 records quadrupled, bk7258 records doubled) and 316 duplicate WARN. The 2026-12-20 envelope snapshot (`reports/corpus15-20261219-copper-envelope.json`) is now labeled historical/pre-dedup.

## 2. Files changed (old -> new)

- `README.md`: current acceptance summary updated (findings 41,292 -> 40,225; HARD 24,100 -> 23,349; foreign 2,377 -> 2,333; `<4` 250 -> 224; `4–6` 2,127 -> 2,109 with sub-split 2,031/96 -> 2,013/96; WARN 17,192 -> 16,876; short HARD/all 8,719/25,911 -> 8,170/25,046; multi-label 19,798/1,925 -> 19,149/1,867; tests 17/144 -> 19/193). Added Round MY dedup note and pre-dedup snapshot label.
- `docs/ACCEPTANCE.md`: synced same current numbers in C3/T2/T3/§3/§5; tests 17/144 -> 19/193 and recent result 17/17 144/144 -> 19/19 193/193 (Round MY); added dedup note at data basis and labeled old JSON pre-dedup.
- `docs/ADJUDICATION.md`: 2026-12-20 current-caliber block replaced by 2026-12-26 post-dedup update with new totals/bands/short counts; 2026-12-20 numbers kept only as explicit historical snapshot.
- `docs/AI_ATTRIBUTION.md`: current full suite 17 scripts/136 `def test_*` -> 19 scripts/193.
- `docs/FOREIGN_LT4_LEDGER.md`: headline census updated to post-dedup totals (findings 40,225; HARD 23,349; foreign 2,333; `<4` 224; `4–6` 2,109; WARN 16,876; short 8,170/25,046); headline now states **224 distinct / 26 duplicates removed**; cluster table, per-board table and full 250-finding ledger retained and explicitly marked **pre-dedup**; boundary line all-class SHORT 8,719 -> 8,170.
- `docs/VIDEO_SCRIPT.md`: synced HARD 24,100 -> 23,349, classification/band/WARN/short numbers, `<4` 250 -> 224 / `4–6` 2,127 -> 2,109, tests 18/152 -> 19/193; LT4 note distinguishes 250 pre-dedup clusters vs 224 distinct post-dedup.
- `docs/VIDEO_SHOTLIST.md`: synced evidence-table current numbers and tests 18/152 -> 19/193; points current values to `ROUND_MY_REPORT.md` / `docs/ACCEPTANCE.md` and marks old clustering as pre-dedup.

Historical `ROUND_*_REPORT.md` / `HARD*_REPORT.md` / `T2*_REPORT.md` files were not edited. (Pre-existing working-tree modifications to several historical `ROUND_*_REPORT.md` files were left untouched and not staged.)

## 3. Remaining old-number hits (historical or false positive only)

Step 3 greps re-run:

- Step 1 grep (`24,100|24100|2,377|2377|17,192|17192`):
  - `README.md:71` — explicit pre-dedup snapshot reference (41,292 / 24,100).
  - `docs/ADJUDICATION.md:3` — explicit 2026-12-20 pre-dedup snapshot parenthetical (24,100 / 2,377 / 17,192 / 250 / 2,127).
  - `docs/ACCEPTANCE.md:5` — explicit pre-dedup snapshot label (41,292 / 24,100).
  - `docs/ACCEPTANCE.md:57` — historical contrast "去重前为 24,100".
  - `docs/VIDEO_SCRIPT.md:39` — historical contrast "去重前 24,100 去掉 751 条重复 HARD".
  - `docs/VIDEO_SHOTLIST.md:9` — historical contrast "去重前 41,292 / 24,100".
  - `docs/FOREIGN_LT4_LEDGER.md:355` — false positive: row number/identifier `PAD:$20N32377` contains substring `2377`; not a corpus count.
- Step 2 grep (`\b250\b|2,127|2127` in README, ledger, ACCEPTANCE, metrics):
  - `docs/FOREIGN_LT4_LEDGER.md:10,32,34,54,58,184,439,444` — explicit pre-dedup headline/table labels and 250-row ledger markers.
  - `docs/FOREIGN_LT4_LEDGER.md:345` — false positive: coordinate `LINE:PA_10_I2C2_SCL@250.0,495.0`.

No current-state citation of the old numbers remains.

## 4. Verification

- `python3 tests/test_check3_dedup.py` -> `5 check3 dedup tests passed`.
- Test suite inventory recomputed from `tests/test_*.py`: **19 scripts, 193 `def test_*`**.
- Read-only 15-board check3 recompute matched Round MY numbers exactly: elements 51,776; findings 40,225; HARD 23,349; WARN 16,876; foreign 2,333; `<4 mil` 224; `4–6 mil` 2,109 (2,013 + 96); foreign short 0; multi-label 19,149 / 1,867; all-class short HARD/all 8,170 / 25,046.
- Commit contains only the 7 docs files above; no `src/` or `tests/` changes.

## 5. GitHub sync status

Current up to baseline `3bacf2a` per task statement; this round did not push (local commit `bfb42bd` only).

## 6. NA proposal

**check4 arc / pour / irregular-pad coverage audit (characterize + reproduce first, MX pattern; no `src/` change in audit round).**

- Characterize which Gerber constructs check4 currently ignores or misreads: G02/G03 arcs (in pad/flash vs draw strokes), region/pour fills (G36/G37 or polygon pours), and irregular apertures (e.g. polygon/obround/custom apertures), plus the exact parser branch / `not_covered` reason for each.
- Build one minimal reproduction fixture per gap and run current check4 on it to verify whether each construct is ignored, approximated, or misparsed; record observed output without fixing code.
- Map each gap to real 15-board corpus usage and quantify affected primitives if cheaply countable.
- Propose the smallest coverage fix per gap with acceptance gates and rollback; implementation deferred to a follow-up commit after audit review, mirroring Round MX/MY audit-first discipline.
