# GeoTruth Round C: check4 all copper layers

Baseline commit: `336b273` (Round B done + verified).
Code commit: `27c8fdd` (feat(check4): parse all copper Gerber layers with evidenced layer mapping).
Scope: check4 only; thresholds/corpus untouched; no push.

## 1. Gerber zip layer inventory

Fixture: `tests/fixtures/production/Gerber_cli-demo.zip`.

| Entry | Kind | Copper? | Pad | Via | Track |
|---|---|---|---|---|---|
| Gerber_TopLayer.GTL | copper (G04 Layer: TopLayer) | yes | 2 strokes / 4 endpoints | 1 | 9 segments |
| Gerber_BottomLayer.GBL | copper (G04 Layer: BottomLayer) | yes | 0 (no Pad section) | 1 | 0 |
| Gerber_TopSilkscreenLayer.GTO | silk | no | - | - | - |
| Gerber_BottomSilkscreenLayer.GBO | silk | no | - | - | - |
| Gerber_TopSolderMaskLayer.GTS | mask | no | - | - | - |
| Gerber_BottomSolderMaskLayer.GBS | mask | no | - | - | - |
| Gerber_TopPasteMaskLayer.GTP | paste | no | - | - | - |
| Gerber_BoardOutlineLayer.GKO | outline | no | - | - | - |
| Gerber_DocumentLayer.GDL | document | no | - | - | - |
| Gerber_DrillDrawingLayer.GDD | drill drawing | no | - | - | - |
| Drill_PTH_Through.DRL / _Via.DRL | drill | no | - | - | - |
| FlyingProbeTesting.json / PCB下单必读.txt | non-Gerber | no | - | - | - |

Copper layers present: top + bottom (2). Source `tests/fixtures/pcb_wired/PCB2.epcb2` LAYER records: id 1 = TOP "Top Layer", id 2 = BOTTOM "Bottom Layer". All 4 source PAD records have `layerId=1` (top); source bottom pads = 0.

## 2. What is now covered / not covered

Covered:
- All copper layer Gerbers in the package are parsed (Pad/Via/Track sections), not only top.
- Layer mapping is evidenced, not guessed: normalized Gerber `G04 Layer:` name must equal a source `LAYER.layerName` whose `layerType` is TOP/BOTTOM/INNER/SIGNAL(InnerN). Evidence is emitted per layer in `copper_layers[].mapping_evidence`; unmatched layers are `mapped=false`, reasoning recorded, and listed under `not_covered`.
- Pad centers are reconciled per mapped layer against source pads with matching `layerId`.
  - Top: 4 source pads vs 4 endpoints -> matched (zero findings).
  - Bottom: 0 source pads, no Gerber Pad section -> `no-source-pads` (zero findings).
- Report adds `copper_layers` (per-layer summary, mapping evidence, counts, pad comparison) and `package.gerber.copper_files` now lists all detected copper entries. Existing `top_layer` / `pad_comparison` keys retained for compatibility.

Not covered (still explicit in report `not_covered` and docstring):
- G02/G03 arcs, FILL/POUR/SOLID_REGION/multi-ring copper, custom pad outlines, silk/paste/mask openings, net-name/DRC checks, Ref/Pad fields in PnP, hole-to-specific-pad mapping.
- Unmapped copper layers are not geometrically reconciled.

## 3. Baseline + mutation evidence

- Baseline `tests/fixtures/production` vs `pcb_wired/PCB2.epcb2`: `summary.total_findings = 0`; all summary buckets 0; top layer endpoints 4 / via 1 / track 9; bottom layer via 1 / pad 0; both copper layers mapped with header-name evidence.
- Mutations in copied temp packages (original fixture untouched):
  - Shifted top pad endpoint in `Gerber_TopLayer.GTL` (`X449956` -> `X459956`): detected `GERBER_PAD_MISSING` for D1 (detail layer `TOP:Top Layer`) plus `GERBER_PAD_EXTRA`.
  - Injected bottom Pad stroke in `Gerber_BottomLayer.GBL`: detected `GERBER_PAD_EXTRA` with detail layer `BOTTOM:Bottom Layer`, proving bottom-layer pad reconciliation runs after evidenced mapping.
  - Existing BOM delete / PnP shift / fake PnP designator mutations still pass.
- Bottom pads do NOT exist in the source project (`layerId` all 1) or in the bottom Gerber (no Pad Start section), so the requested "shifted bottom pad endpoint" mutation is not applicable and was not fabricated; top pad shift + bottom-layer pad detection cover the parser path instead. Unit/corpus fixtures were not altered.

## 4. Tests

Executed per-script: `PYTHONPATH=src python3 tests/test_X.py` for all 17 scripts (`test_arc_polyline`, `test_attribute`, `test_check1`, `test_check2`, `test_check3`, `test_check4`, `test_demo_fixture`, `test_disposition`, `test_golden`, `test_inject`, `test_kicad`, `test_pad_geometry`, `test_pad_hole_geometry`, `test_pad_zero_copper`, `test_pour_semantics`, `test_report_html`, `test_sixlayer_v2`) -> all exit 0.
Directly invoked test functions in `test_check4.py` (7 tests, all PASS) and `test_golden.py` (4 tests, all PASS), because scripts have no pytest dependency.
