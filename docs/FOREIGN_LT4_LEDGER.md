# FOREIGN_LT4_LEDGER — foreign-net <4 mil findings clustering ledger

Date: 2026-12-20 (headline sync 2026-12-26 after Round MY dedup)
Generator: `tools/foreign_lt4_ledger.py`; machine-readable output: `reports/foreign-lt4-20261220.json` (pre-dedup snapshot).

## Scope and method

- Corpus: 15 real boards from `corpus-files/*.epru`; thresholds kept at defaults `min_spacing=6.0 mil`, `pour_clearance=6.0 mil` (no tuning).
- Finding set: HARD findings with `disposition == foreign_net_hard` and `clearance < 4.0 mil`; band boundaries are reporting-only cut points in `check3.summarize_spacing_bands`.
- **Post-dedup headline (Round MY, 2026-12-26)**: check3 emission-time dedup (`ea9c803`) reduces the current `<4 mil` foreign finding set to **224 distinct geometric pairs**; **26 duplicate emissions removed** (pre-dedup 250). The cluster summary and full 250-finding ledger below are retained as **pre-dedup** evidence.
- Element identity (clustering): `(board, kind, primitive_id, net, center)`. Repeated ("hub") element = element appearing in >= 2 of the selected findings; a repeat threshold of 2 is a descriptive clustering rule, not a spacing/verdict threshold.
- Clusters: connected components of findings under shared element identity. Cluster IDs are ordered by size descending, then board. Isolated pairs are single-finding components.
- Geometric-pair identity ignores `primitive_id` (keeps board, kinds, nets, centers, layers, clearance) to expose duplicate emissions from repeated source records or coincident pad ids.

## 1. Recomputed 15-board check3 census

| Metric | Value |
|---|---:|
| Boards | 15 |
| Elements | 51776 (Round MY census, pre-OA element dedup; live count is lower, corpus not in-repo, not re-measured) |
| Findings | 40225 |
| raw HARD / dispositioned HARD | 23349 / 23349 |
| `foreign_net_hard` | 2333 |
| `multi_label_island_review` | 19149 |
| `multi_label_island__pour_outline_review` | 1867 |
| WARN (`pour_clearance_assumed_warn`) | 16876 |
| all-class `FOREIGN_NET_SHORT` (HARD / all) | 8170 / 25046 |
| foreign bands: `<4` / `4–6` / `>6` | 224 / 2109 / 0 |
| foreign `FOREIGN_NET_SHORT` | 0 |
| Selected `<4 mil` foreign findings | 224 distinct / 26 duplicates removed |

All selected findings are `SPACING_VIOLATION` with positive clearance (min 0.001 mil); none is a zero-clearance contact and no threshold was changed. Round MY dedup removed 26 duplicate emissions (250 -> 224 distinct).

### Per-board selected `<4 mil` counts (pre-dedup, 250 emissions)

| Board | foreign_net_hard | <4 mil |
|---|---:|---:|
| `bk7258-4L.epru` | 431 | 27 |
| `candis-esp32s31-6L.epru` | 244 | 42 |
| `cooleasy-pico2.epru` | 164 | 31 |
| `esp32-s3.epru` | 27 | 16 |
| `gd32e230.epru` | 32 | 20 |
| `hengshanpai-d133-4L.epru` | 224 | 15 |
| `huangshanpai-sf32-4L.epru` | 101 | 27 |
| `liangshanpai-skystar.epru` | 303 | 6 |
| `liangshanpai.epru` | 19 | 12 |
| `logicpi-fpga-g1.epru` | 97 | 14 |
| `logicpi-z1-2L.epru` | 370 | 10 |
| `lushanpai-k230-6L.epru` | 322 | 24 |
| `pix-esp32p4-6L.epru` | 0 | 0 |
| `stm32f103c8t6.epru` | 36 | 6 |
| `tiankongxing-screen-2L.epru` | 7 | 0 |

## 2. Cluster summary (pre-dedup, 250 emissions)

- Total clusters: **125** (56 multi-finding + 69 isolated pairs).
- Findings covered by multi-finding clusters: **181**; isolated findings: **69**.
- Distinct elements appearing in the 250 findings: **355**; repeated elements (>=2 findings): **80**; highest frequency: **18**.
- Distinct geometric pairs (ignoring primitive_id): **224**; **26** excess emissions in 16 duplicated geometries; duplicate-affected clusters: **11**.

### Verdict vocabulary (evidence-only; no confirmed-short claim)

- `DUPLICATE_GEOMETRY`: findings collapse to fewer distinct geometric pairs (repeated source records and/or coincident pad ids); multiplicity inflates counts, not independent candidates.
- `SINGLE_HUB_FANOUT`: one repeated element is paired with multiple distinct partners on the same board; geometry remains positive-clearance SPACING_VIOLATION under default thresholds.
- `MULTI_HUB_CLUSTER`: several repeated elements connected through distinct geometric pairs; no cross-board sharing.
- `ISOLATED_PAIR`: one geometric pair whose elements each occur once.

### Multi-finding clusters (all, ordered by size)

| Cluster | Board | Findings | Unique geom | Kind pairs | Clearance mil (min–max) | Hub element(s) [repeats] | Verdict |
|---|---|---:|---:|---|---|---|---|
| C001 | `cooleasy-pico2.epru` | 18 | 18 | POUR-PAD | 3.279–3.289 | POUR:3V3@1315.005,417.724[18/18] | **SINGLE_HUB_FANOUT** — single repeated POUR element 3V3@(1315.005,417.724) against 18 distinct partners |
| C002 | `candis-esp32s31-6L.epru` | 13 | 13 | POUR-VIA, VIA-POUR | 0.606–2.980 | POUR:VCC_3V3_MAIN@723.056,609.192[13/13] | **SINGLE_HUB_FANOUT** — single repeated POUR element VCC_3V3_MAIN@(723.056,609.192) against 13 distinct partners |
| C003 | `gd32e230.epru` | 8 | 2 | LINE-PAD | 1.134–1.444 | PAD:3V3@1219.716,539.4[8/8]; LINE:OSC32_IN@1255.236,532.797[4/4] (+1 more) | **DUPLICATE_GEOMETRY** — 8 findings collapse to 2 distinct geometries (6 excess; 2 duplicate-source geometry pair(s)) |
| C004 | `bk7258-4L.epru` | 6 | 3 | VIA-PAD | 0.615–0.729 | PAD:P33@579.583,687.81[3/3]; PAD:P33@579.583,687.81[3/3] (+3 more) | **DUPLICATE_GEOMETRY** — 6 findings collapse to 3 distinct geometries (3 excess; 3 coincident-id geometry pair(s)) |
| C005 | `bk7258-4L.epru` | 6 | 3 | LINE-PAD, PAD-PAD | 0.673–3.314 | LINE:P26@219.171,538.769[4/4]; PAD:P25@225.253,563.705[2/2] (+2 more) | **DUPLICATE_GEOMETRY** — 6 findings collapse to 3 distinct geometries (3 excess; 3 coincident-id geometry pair(s)) |
| C006 | `candis-esp32s31-6L.epru` | 5 | 5 | LINE-PAD, PAD-PAD | 1.132–3.145 | PAD:$14N62@630.0,679.51[3/3]; PAD:FLASH_CLK@645.49,670.0[3/3] | **MULTI_HUB_CLUSTER** — 2 repeated elements connected through 5 distinct geometric pairs |
| C007 | `liangshanpai-skystar.epru` | 5 | 5 | LINE-POUR | 0.706–3.226 | POUR:GND@-884.749,1375.266[5/5] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(-884.749,1375.266) against 5 distinct partners |
| C008 | `gd32e230.epru` | 4 | 1 | LINE-PAD | 0.728–0.728 | LINE:OSC_IN@1243.978,577.216[4/4]; PAD:GND@1219.716,594.52[4/4] | **DUPLICATE_GEOMETRY** — 4 findings collapse to 1 distinct geometries (3 excess; 1 duplicate-source geometry pair(s)) |
| C009 | `gd32e230.epru` | 4 | 1 | LINE-PAD | 1.765–1.765 | LINE:PA0@1155.861,628.3[4/4]; PAD:GND@1145.851,594.52[4/4] | **DUPLICATE_GEOMETRY** — 4 findings collapse to 1 distinct geometries (3 excess; 1 duplicate-source geometry pair(s)) |
| C010 | `gd32e230.epru` | 4 | 1 | POUR-PAD | 3.134–3.134 | PAD:3V3@1070.851,539.4[4/4]; POUR:GND@13.18,886.82[4/4] | **DUPLICATE_GEOMETRY** — 4 findings collapse to 1 distinct geometries (3 excess; 1 duplicate-source geometry pair(s)) |
| C011 | `hengshanpai-d133-4L.epru` | 4 | 4 | LINE-PAD, PAD-PAD | 1.954–2.882 | LINE:VCOM@1244.576,168.335[2/2]; PAD:GND@1222.937,174.138[2/2] (+2 more) | **MULTI_HUB_CLUSTER** — 4 repeated elements connected through 4 distinct geometric pairs |
| C012 | `logicpi-fpga-g1.epru` | 4 | 4 | LINE-PAD | 2.017–2.515 | LINE:PA8@2220.621,1105.881[2/2]; PAD:+5V_IN@2199.596,1061.951[2/2] (+1 more) | **MULTI_HUB_CLUSTER** — 3 repeated elements connected through 4 distinct geometric pairs |
| C013 | `lushanpai-k230-6L.epru` | 4 | 4 | LINE-PAD | 0.418–2.376 | LINE:ADC1@799.758,856.384[2/2]; LINE:ADC1@805.854,830.664[2/2] (+2 more) | **MULTI_HUB_CLUSTER** — 4 repeated elements connected through 4 distinct geometric pairs |
| C014 | `lushanpai-k230-6L.epru` | 4 | 4 | VIA-PAD, VIA-POUR | 0.905–3.875 | VIA:GND@1611.495,2222.495[3/3]; POUR:PIN5V_OUT_IN+@1684.683,2282.475[2/2] | **MULTI_HUB_CLUSTER** — 2 repeated elements connected through 4 distinct geometric pairs |
| C015 | `bk7258-4L.epru` | 3 | 3 | VIA-PAD | 0.685–2.813 | PAD:GND@684.824,-665.473[3/3] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(684.824,-665.473) against 3 distinct partners |
| C016 | `cooleasy-pico2.epru` | 3 | 3 | LINE-POUR | 1.393–1.781 | POUR:GND@-57.5,925.0[3/3] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(-57.5,925.0) against 3 distinct partners |
| C017 | `esp32-s3.epru` | 3 | 3 | PAD-PAD | 1.378–1.775 | PAD:GND@1588.581,480.512[3/3] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(1588.581,480.512) against 3 distinct partners |
| C018 | `hengshanpai-d133-4L.epru` | 3 | 3 | LINE-POUR | 1.408–1.408 | POUR:GND@25.166,2730.363[3/3] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(25.166,2730.363) against 3 distinct partners |
| C019 | `huangshanpai-sf32-4L.epru` | 3 | 3 | LINE-PAD | 0.543–2.337 | LINE:CHG_INT@264.391,403.781[2/2]; PAD:VSYS@292.87,412.105[2/2] | **MULTI_HUB_CLUSTER** — 2 repeated elements connected through 3 distinct geometric pairs |
| C020 | `liangshanpai.epru` | 3 | 3 | POUR-POUR, VIA-POUR | 2.119–3.535 | POUR:3V3@3865.992,495.469[3/3] | **SINGLE_HUB_FANOUT** — single repeated POUR element 3V3@(3865.992,495.469) against 3 distinct partners |
| C021 | `logicpi-z1-2L.epru` | 3 | 3 | LINE-LINE | 3.990–3.990 | LINE:GPIO_93@-921.673,-2239.575[2/2]; LINE:GPIO_94@-901.232,-2229.585[2/2] | **MULTI_HUB_CLUSTER** — 2 repeated elements connected through 3 distinct geometric pairs |
| C022 | `stm32f103c8t6.epru` | 3 | 3 | LINE-PAD | 1.825–1.825 | LINE:PB12@586.67,285.0[3/3] | **SINGLE_HUB_FANOUT** — single repeated LINE element PB12@(586.67,285.0) against 3 distinct partners |
| C023 | `bk7258-4L.epru` | 2 | 1 | VIA-PAD | 0.615–0.615 | VIA:GND@516.3,715.0[2/2] | **DUPLICATE_GEOMETRY** — 2 findings collapse to 1 distinct geometries (1 excess; 1 coincident-id geometry pair(s)) |
| C024 | `bk7258-4L.epru` | 2 | 2 | LINE-POUR, POUR-PAD | 0.974–1.064 | POUR:GND@-19.998,-335.079[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(-19.998,-335.079) against 2 distinct partners |
| C025 | `bk7258-4L.epru` | 2 | 1 | VIA-PAD | 1.015–1.015 | VIA:GND@664.0,715.4[2/2] | **DUPLICATE_GEOMETRY** — 2 findings collapse to 1 distinct geometries (1 excess; 1 coincident-id geometry pair(s)) |
| C026 | `bk7258-4L.epru` | 2 | 1 | VIA-PAD | 1.895–1.895 | VIA:GND@195.0,715.0[2/2] | **DUPLICATE_GEOMETRY** — 2 findings collapse to 1 distinct geometries (1 excess; 1 coincident-id geometry pair(s)) |
| C027 | `bk7258-4L.epru` | 2 | 1 | LINE-PAD | 1.920–1.920 | LINE:P54@612.617,549.917[2/2] | **DUPLICATE_GEOMETRY** — 2 findings collapse to 1 distinct geometries (1 excess; 1 coincident-id geometry pair(s)) |
| C028 | `bk7258-4L.epru` | 2 | 1 | VIA-PAD | 3.938–3.938 | VIA:$2N1315@478.2,746.0[2/2] | **DUPLICATE_GEOMETRY** — 2 findings collapse to 1 distinct geometries (1 excess; 1 coincident-id geometry pair(s)) |
| C029 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD, VIA-PAD | 0.085–1.085 | PAD:GND@1425.356,326.104[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(1425.356,326.104) against 2 distinct partners |
| C030 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD | 1.251–1.251 | PAD:GND@955.78,1410.504[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(955.78,1410.504) against 2 distinct partners |
| C031 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD | 1.646–2.006 | PAD:ESP32S31_VDD_SPI@550.0,659.2[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element ESP32S31_VDD_SPI@(550.0,659.2) against 2 distinct partners |
| C032 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD | 1.812–2.273 | PAD:GND@943.006,681.897[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(943.006,681.897) against 2 distinct partners |
| C033 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD | 1.852–1.852 | PAD:GPIO23@749.72,171.34[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GPIO23@(749.72,171.34) against 2 distinct partners |
| C034 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD | 2.243–2.566 | PAD:GPIO46@835.698,1430.814[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GPIO46@(835.698,1430.814) against 2 distinct partners |
| C035 | `candis-esp32s31-6L.epru` | 2 | 2 | FILL-PAD | 2.269–3.637 | FILL:$3N259@1000.432,1047.631[2/2] | **SINGLE_HUB_FANOUT** — single repeated FILL element $3N259@(1000.432,1047.631) against 2 distinct partners |
| C036 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-PAD | 2.494–2.494 | PAD:GND@866.806,681.897[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(866.806,681.897) against 2 distinct partners |
| C037 | `candis-esp32s31-6L.epru` | 2 | 2 | LINE-POUR | 3.390–3.390 | POUR:GND@-40.0,1588.0[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(-40.0,1588.0) against 2 distinct partners |
| C038 | `cooleasy-pico2.epru` | 2 | 2 | LINE-POUR, POUR-PAD | 0.023–1.500 | POUR:GND@504.032,260.034[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(504.032,260.034) against 2 distinct partners |
| C039 | `cooleasy-pico2.epru` | 2 | 2 | LINE-POUR, POUR-PAD | 1.753–3.543 | POUR:3V3@1487.556,561.517[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element 3V3@(1487.556,561.517) against 2 distinct partners |
| C040 | `cooleasy-pico2.epru` | 2 | 2 | LINE-PAD | 1.900–1.900 | PAD:SWCLK@1929.0,309.4[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element SWCLK@(1929.0,309.4) against 2 distinct partners |
| C041 | `cooleasy-pico2.epru` | 2 | 2 | LINE-POUR, POUR-PAD | 3.510–3.543 | POUR:3V3@1186.712,266.863[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element 3V3@(1186.712,266.863) against 2 distinct partners |
| C042 | `esp32-s3.epru` | 2 | 2 | LINE-PAD | 0.331–0.331 | PAD:$3N44790@1335.371,763.78[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element $3N44790@(1335.371,763.78) against 2 distinct partners |
| C043 | `esp32-s3.epru` | 2 | 2 | LINE-POUR | 1.168–1.169 | POUR:AU_GND@1468.201,698.827[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element AU_GND@(1468.201,698.827) against 2 distinct partners |
| C044 | `huangshanpai-sf32-4L.epru` | 2 | 2 | LINE-PAD | 0.150–3.049 | PAD:PA_38@263.6,480.0[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element PA_38@(263.6,480.0) against 2 distinct partners |
| C045 | `huangshanpai-sf32-4L.epru` | 2 | 2 | LINE-VIA | 1.730–1.730 | VIA:GND@1155.0,370.0[2/2] | **SINGLE_HUB_FANOUT** — single repeated VIA element GND@(1155.0,370.0) against 2 distinct partners |
| C046 | `huangshanpai-sf32-4L.epru` | 2 | 2 | PAD-PAD | 2.184–2.626 | PAD:PA_33_TP_I2C1_SDA@1192.005,1060.488[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element PA_33_TP_I2C1_SDA@(1192.005,1060.488) against 2 distinct partners |
| C047 | `huangshanpai-sf32-4L.epru` | 2 | 2 | LINE-PAD | 3.093–3.093 | LINE:VBUS_5V@83.72,410.0[2/2] | **SINGLE_HUB_FANOUT** — single repeated LINE element VBUS_5V@(83.72,410.0) against 2 distinct partners |
| C048 | `huangshanpai-sf32-4L.epru` | 2 | 2 | LINE-PAD | 3.449–3.670 | PAD:GND@208.7,355.0[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(208.7,355.0) against 2 distinct partners |
| C049 | `huangshanpai-sf32-4L.epru` | 2 | 2 | PAD-PAD | 3.557–3.659 | PAD:PA_00_LCD_QSPI_RSTB@1192.005,922.698[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element PA_00_LCD_QSPI_RSTB@(1192.005,922.698) against 2 distinct partners |
| C050 | `liangshanpai.epru` | 2 | 2 | LINE-PAD | 1.082–2.509 | PAD:3V3@4342.52,2016.083[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element 3V3@(4342.52,2016.083) against 2 distinct partners |
| C051 | `liangshanpai.epru` | 2 | 2 | LINE-POUR | 2.326–2.326 | POUR:GND@3023.6,3060.756[2/2] | **SINGLE_HUB_FANOUT** — single repeated POUR element GND@(3023.6,3060.756) against 2 distinct partners |
| C052 | `liangshanpai.epru` | 2 | 2 | LINE-PAD | 2.450–3.693 | PAD:GND@4110.027,628.118[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(4110.027,628.118) against 2 distinct partners |
| C053 | `logicpi-fpga-g1.epru` | 2 | 2 | FILL-PAD | 1.233–1.233 | FILL:$8N1049@1488.46,1267.001[2/2] | **SINGLE_HUB_FANOUT** — single repeated FILL element $8N1049@(1488.46,1267.001) against 2 distinct partners |
| C054 | `logicpi-z1-2L.epru` | 2 | 2 | LINE-PAD | 0.679–0.759 | PAD:GND@-854.933,-1314.279[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element GND@(-854.933,-1314.279) against 2 distinct partners |
| C055 | `logicpi-z1-2L.epru` | 2 | 2 | PAD-PAD | 3.856–3.856 | PAD:$1N7410@-1014.766,-2827.218[2/2] | **SINGLE_HUB_FANOUT** — single repeated PAD element $1N7410@(-1014.766,-2827.218) against 2 distinct partners |
| C056 | `lushanpai-k230-6L.epru` | 2 | 2 | LINE-PAD | 3.415–3.415 | LINE:CAM0_SDA@771.884,952.143[2/2] | **SINGLE_HUB_FANOUT** — single repeated LINE element CAM0_SDA@(771.884,952.143) against 2 distinct partners |

## 3. Duplicate-geometry evidence (excess emissions, pre-dedup)

| Board | Multiplicity | Geometry pair (kind:net@center) | Clearance mil | primitive_id evidence |
|---|---:|---|---:|---|
| `gd32e230.epru` | 4x | LINE:OSC32_IN@1255.236,532.797 vs PAD:3V3@1219.716,539.4 | 1.134 | repeated source records (same primitive_id pair) |
| `gd32e230.epru` | 4x | LINE:OSC_IN@1243.978,577.216 vs PAD:GND@1219.716,594.52 | 0.728 | repeated source records (same primitive_id pair) |
| `gd32e230.epru` | 4x | LINE:OSC_OUT@1231.377,592.461 vs PAD:3V3@1219.716,539.4 | 1.444 | repeated source records (same primitive_id pair) |
| `gd32e230.epru` | 4x | LINE:PA0@1155.861,628.3 vs PAD:GND@1145.851,594.52 | 1.765 | repeated source records (same primitive_id pair) |
| `gd32e230.epru` | 4x | PAD:3V3@1070.851,539.4 vs POUR:GND@13.18,886.82 | 3.134 | repeated source records (same primitive_id pair) |
| `bk7258-4L.epru` | 2x | LINE:P26@219.171,538.769 vs PAD:P25@225.253,563.705 | 3.186 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | LINE:P26@219.171,538.769 vs PAD:P28@225.253,513.705 | 3.314 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | LINE:P54@612.617,549.917 vs PAD:GND@650.443,546.06 | 1.920 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P22@225.253,713.705 vs VIA:GND@195.0,715.0 | 1.895 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P25@225.253,563.705 vs PAD:P26@195.401,540.578 | 0.673 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P26@508.713,758.66 vs VIA:$2N1315@478.2,746.0 | 3.938 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P33@579.583,687.81 vs VIA:GND@566.2,715.0 | 0.615 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P33@579.583,687.81 vs VIA:GND@590.098,715.0 | 0.615 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P33@579.583,687.81 vs VIA:GND@552.279,697.33 | 0.729 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P52@508.713,687.81 vs VIA:GND@516.3,715.0 | 0.615 | 2 distinct primitive_id pairs at identical geometry |
| `bk7258-4L.epru` | 2x | PAD:P54@650.443,687.81 vs VIA:GND@664.0,715.4 | 1.015 | 2 distinct primitive_id pairs at identical geometry |

## 4. Isolated-pair aggregate (69 single-finding pairs, pre-dedup)

| Board | Kind pair | Count | Clearance mil (min–max) |
|---|---|---:|---|
| `candis-esp32s31-6L.epru` | FILL-PAD | 1 | 0.015–0.015 |
| `candis-esp32s31-6L.epru` | LINE-PAD | 4 | 1.160–2.079 |
| `candis-esp32s31-6L.epru` | PAD-PAD | 1 | 3.400–3.400 |
| `cooleasy-pico2.epru` | LINE-POUR | 1 | 1.376–1.376 |
| `cooleasy-pico2.epru` | POUR-PAD | 1 | 2.880–2.880 |
| `esp32-s3.epru` | LINE-PAD | 5 | 0.566–3.425 |
| `esp32-s3.epru` | PAD-PAD | 4 | 0.001–3.321 |
| `hengshanpai-d133-4L.epru` | LINE-PAD | 2 | 1.043–3.745 |
| `hengshanpai-d133-4L.epru` | PAD-PAD | 3 | 1.564–2.813 |
| `hengshanpai-d133-4L.epru` | VIA-PAD | 1 | 3.993–3.993 |
| `hengshanpai-d133-4L.epru` | VIA-POUR | 2 | 1.693–2.155 |
| `huangshanpai-sf32-4L.epru` | LINE-PAD | 2 | 1.872–2.152 |
| `huangshanpai-sf32-4L.epru` | LINE-VIA | 4 | 0.505–2.300 |
| `huangshanpai-sf32-4L.epru` | PAD-PAD | 3 | 0.858–3.159 |
| `huangshanpai-sf32-4L.epru` | VIA-PAD | 3 | 0.935–3.325 |
| `liangshanpai-skystar.epru` | LINE-PAD | 1 | 2.716–2.716 |
| `liangshanpai.epru` | LINE-PAD | 2 | 0.699–3.693 |
| `liangshanpai.epru` | VIA-POUR | 1 | 2.487–2.487 |
| `logicpi-fpga-g1.epru` | LINE-PAD | 2 | 1.779–2.873 |
| `logicpi-fpga-g1.epru` | PAD-PAD | 5 | 0.829–3.439 |
| `logicpi-fpga-g1.epru` | VIA-LINE | 1 | 3.993–3.993 |
| `logicpi-z1-2L.epru` | LINE-PAD | 3 | 2.206–2.765 |
| `lushanpai-k230-6L.epru` | LINE-PAD | 4 | 1.055–3.705 |
| `lushanpai-k230-6L.epru` | LINE-POUR | 2 | 0.368–2.755 |
| `lushanpai-k230-6L.epru` | PAD-PAD | 6 | 0.638–3.842 |
| `lushanpai-k230-6L.epru` | POUR-PAD | 1 | 2.047–2.047 |
| `lushanpai-k230-6L.epru` | VIA-PAD | 1 | 3.473–3.473 |
| `stm32f103c8t6.epru` | LINE-PAD | 2 | 2.149–3.032 |
| `stm32f103c8t6.epru` | LINE-POUR | 1 | 0.132–0.132 |

## 5. Full 250-finding ledger (pre-dedup)

Sorted by cluster ID then clearance. `clearance` is the copper-envelope distance stored by check3 (3 decimals); all rows are HARD `foreign_net_hard` `SPACING_VIOLATION`.

| # | Cluster | Board | A (kind:net@center [primitive]) | B (kind:net@center [primitive]) | Clearance | Verdict |
|---:|---|---|---|---|---:|---|
| 1 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO18@1455.745,507.876 [e107] | 3.279 | SINGLE_HUB_FANOUT |
| 2 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO17@1455.745,492.126 [e108] | 3.279 | SINGLE_HUB_FANOUT |
| 3 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO16@1455.745,476.376 [e109] | 3.279 | SINGLE_HUB_FANOUT |
| 4 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:RUN@1455.745,460.636 [e110] | 3.279 | SINGLE_HUB_FANOUT |
| 5 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:SWD@1455.745,444.886 [e111] | 3.279 | SINGLE_HUB_FANOUT |
| 6 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:SWCLK@1455.745,429.136 [e112] | 3.279 | SINGLE_HUB_FANOUT |
| 7 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:XOUT@1455.745,397.636 [e114] | 3.279 | SINGLE_HUB_FANOUT |
| 8 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:XIN@1455.745,381.896 [e115] | 3.279 | SINGLE_HUB_FANOUT |
| 9 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO15@1455.745,350.396 [e117] | 3.279 | SINGLE_HUB_FANOUT |
| 10 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO14@1455.745,334.646 [e118] | 3.279 | SINGLE_HUB_FANOUT |
| 11 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO13@1455.745,318.896 [e119] | 3.279 | SINGLE_HUB_FANOUT |
| 12 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:GPIO12@1455.745,303.156 [e120] | 3.279 | SINGLE_HUB_FANOUT |
| 13 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:QSPI_SD2@1174.255,334.646 [e78] | 3.289 | SINGLE_HUB_FANOUT |
| 14 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:QSPI_SD0@1174.255,350.396 [e79] | 3.289 | SINGLE_HUB_FANOUT |
| 15 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:QSPI_SCLK@1174.255,366.146 [e80] | 3.289 | SINGLE_HUB_FANOUT |
| 16 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:QSPI_SD3@1174.255,381.896 [e81] | 3.289 | SINGLE_HUB_FANOUT |
| 17 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:USB_D+@1174.255,429.136 [e84] | 3.289 | SINGLE_HUB_FANOUT |
| 18 | C001 | `cooleasy-pico2.epru` | POUR:3V3@1315.005,417.724 [ie1417] | PAD:USB_D-@1174.255,444.886 [e85] | 3.289 | SINGLE_HUB_FANOUT |
| 19 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@24.394,389.514 [8870140c80e016aa] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 0.606 | SINGLE_HUB_FANOUT |
| 20 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@24.394,466.279 [b3a7858e61aa4c62] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 0.606 | SINGLE_HUB_FANOUT |
| 21 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@22.8,193.143 [3c68054f2a2e760a] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.200 | SINGLE_HUB_FANOUT |
| 22 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@22.8,268.039 [c6364e15d4292095] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.200 | SINGLE_HUB_FANOUT |
| 23 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@22.593,325.596 [bd6fe71b15b3673d] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.407 | SINGLE_HUB_FANOUT |
| 24 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@146.846,22.053 [ef3e7e80971e7089] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.463 | SINGLE_HUB_FANOUT |
| 25 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@1183.461,22.053 [09f8f2d743feb680] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.927 | SINGLE_HUB_FANOUT |
| 26 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@1286.614,22.053 [5028d7f93cd07500] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.927 | SINGLE_HUB_FANOUT |
| 27 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@1080.307,22.053 [a2d254d916e430f2] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.927 | SINGLE_HUB_FANOUT |
| 28 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@1389.768,22.053 [ab008bfc2b668839] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.927 | SINGLE_HUB_FANOUT |
| 29 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@977.154,22.0 [8b82bf5af2cef8b1] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.980 | SINGLE_HUB_FANOUT |
| 30 | C002 | `candis-esp32s31-6L.epru` | VIA:GND@874.0,22.0 [c3e6454ec5ed1cf5] | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | 2.980 | SINGLE_HUB_FANOUT |
| 31 | C002 | `candis-esp32s31-6L.epru` | POUR:VCC_3V3_MAIN@723.056,609.192 [f94dd4e2296a41f7] | VIA:GND@925.577,22.0 [d7fada6d1a720fc6] | 2.980 | SINGLE_HUB_FANOUT |
| 32 | C003 | `gd32e230.epru` | LINE:OSC32_IN@1255.236,532.797 [e1869] | PAD:3V3@1219.716,539.4 [e14] | 1.134 | DUPLICATE_GEOMETRY |
| 33 | C003 | `gd32e230.epru` | LINE:OSC32_IN@1255.236,532.797 [e1869] | PAD:3V3@1219.716,539.4 [e14] | 1.134 | DUPLICATE_GEOMETRY |
| 34 | C003 | `gd32e230.epru` | LINE:OSC32_IN@1255.236,532.797 [e1869] | PAD:3V3@1219.716,539.4 [e14] | 1.134 | DUPLICATE_GEOMETRY |
| 35 | C003 | `gd32e230.epru` | LINE:OSC32_IN@1255.236,532.797 [e1869] | PAD:3V3@1219.716,539.4 [e14] | 1.134 | DUPLICATE_GEOMETRY |
| 36 | C003 | `gd32e230.epru` | LINE:OSC_OUT@1231.377,592.461 [e760] | PAD:3V3@1219.716,539.4 [e14] | 1.444 | DUPLICATE_GEOMETRY |
| 37 | C003 | `gd32e230.epru` | LINE:OSC_OUT@1231.377,592.461 [e760] | PAD:3V3@1219.716,539.4 [e14] | 1.444 | DUPLICATE_GEOMETRY |
| 38 | C003 | `gd32e230.epru` | LINE:OSC_OUT@1231.377,592.461 [e760] | PAD:3V3@1219.716,539.4 [e14] | 1.444 | DUPLICATE_GEOMETRY |
| 39 | C003 | `gd32e230.epru` | LINE:OSC_OUT@1231.377,592.461 [e760] | PAD:3V3@1219.716,539.4 [e14] | 1.444 | DUPLICATE_GEOMETRY |
| 40 | C004 | `bk7258-4L.epru` | VIA:GND@566.2,715.0 [04c0a294946b4913] | PAD:P33@579.583,687.81 [0b7d0692ba9d6f9e71e2] | 0.615 | DUPLICATE_GEOMETRY |
| 41 | C004 | `bk7258-4L.epru` | VIA:GND@566.2,715.0 [04c0a294946b4913] | PAD:P33@579.583,687.81 [0b7d8f0585c3ca2e7f6b] | 0.615 | DUPLICATE_GEOMETRY |
| 42 | C004 | `bk7258-4L.epru` | VIA:GND@590.098,715.0 [b5aca9157dddb081] | PAD:P33@579.583,687.81 [0b7d0692ba9d6f9e71e2] | 0.615 | DUPLICATE_GEOMETRY |
| 43 | C004 | `bk7258-4L.epru` | VIA:GND@590.098,715.0 [b5aca9157dddb081] | PAD:P33@579.583,687.81 [0b7d8f0585c3ca2e7f6b] | 0.615 | DUPLICATE_GEOMETRY |
| 44 | C004 | `bk7258-4L.epru` | VIA:GND@552.279,697.33 [6b01e68c947e6a17] | PAD:P33@579.583,687.81 [0b7d0692ba9d6f9e71e2] | 0.729 | DUPLICATE_GEOMETRY |
| 45 | C004 | `bk7258-4L.epru` | VIA:GND@552.279,697.33 [6b01e68c947e6a17] | PAD:P33@579.583,687.81 [0b7d8f0585c3ca2e7f6b] | 0.729 | DUPLICATE_GEOMETRY |
| 46 | C005 | `bk7258-4L.epru` | PAD:P26@195.401,540.578 [e282] | PAD:P25@225.253,563.705 [0b761bc489f5ba273cd] | 0.673 | DUPLICATE_GEOMETRY |
| 47 | C005 | `bk7258-4L.epru` | PAD:P26@195.401,540.578 [e282] | PAD:P25@225.253,563.705 [0b7ad0fc27c1d5fa36d] | 0.673 | DUPLICATE_GEOMETRY |
| 48 | C005 | `bk7258-4L.epru` | LINE:P26@219.171,538.769 [a3431b6cc0db60a9] | PAD:P25@225.253,563.705 [0b761bc489f5ba273cd] | 3.186 | DUPLICATE_GEOMETRY |
| 49 | C005 | `bk7258-4L.epru` | LINE:P26@219.171,538.769 [a3431b6cc0db60a9] | PAD:P25@225.253,563.705 [0b7ad0fc27c1d5fa36d] | 3.186 | DUPLICATE_GEOMETRY |
| 50 | C005 | `bk7258-4L.epru` | LINE:P26@219.171,538.769 [a3431b6cc0db60a9] | PAD:P28@225.253,513.705 [0b7737b8a07c3f2b594] | 3.314 | DUPLICATE_GEOMETRY |
| 51 | C005 | `bk7258-4L.epru` | LINE:P26@219.171,538.769 [a3431b6cc0db60a9] | PAD:P28@225.253,513.705 [0b7e4cf40f9d8bfc19f] | 3.314 | DUPLICATE_GEOMETRY |
| 52 | C006 | `candis-esp32s31-6L.epru` | LINE:ESP32S31_VDD_SPI@616.49,697.085 [45e8999b6af19ace] | PAD:$14N62@630.0,679.51 [e12] | 1.132 | MULTI_HUB_CLUSTER |
| 53 | C006 | `candis-esp32s31-6L.epru` | LINE:ESP32S31_VDD_SPI@592.948,661.168 [4f8df8453adb5e31] | PAD:$14N62@630.0,679.51 [e12] | 1.132 | MULTI_HUB_CLUSTER |
| 54 | C006 | `candis-esp32s31-6L.epru` | PAD:FLASH_CLK@645.49,670.0 [e12] | PAD:GND@666.41,681.897 [e4] | 3.143 | MULTI_HUB_CLUSTER |
| 55 | C006 | `candis-esp32s31-6L.epru` | PAD:FLASH_CLK@645.49,670.0 [e12] | PAD:$14N62@630.0,679.51 [e12] | 3.145 | MULTI_HUB_CLUSTER |
| 56 | C006 | `candis-esp32s31-6L.epru` | PAD:FLASH_CLK@645.49,670.0 [e12] | PAD:GPIO36@630.0,660.49 [e13] | 3.145 | MULTI_HUB_CLUSTER |
| 57 | C007 | `liangshanpai-skystar.epru` | LINE:PE14@-564.371,-38.485 [e47009] | POUR:GND@-884.749,1375.266 [e2060] | 0.706 | SINGLE_HUB_FANOUT |
| 58 | C007 | `liangshanpai-skystar.epru` | LINE:PE9@-514.032,-8.224 [e46266] | POUR:GND@-884.749,1375.266 [e2060] | 1.353 | SINGLE_HUB_FANOUT |
| 59 | C007 | `liangshanpai-skystar.epru` | LINE:$1N4748@-423.894,-50.803 [e3740] | POUR:GND@-884.749,1375.266 [e2060] | 1.371 | SINGLE_HUB_FANOUT |
| 60 | C007 | `liangshanpai-skystar.epru` | LINE:$1N4898@-365.603,-5.0 [e46306] | POUR:GND@-884.749,1375.266 [e2060] | 2.246 | SINGLE_HUB_FANOUT |
| 61 | C007 | `liangshanpai-skystar.epru` | LINE:$1N4905@-336.26,-11.26 [e5050] | POUR:GND@-884.749,1375.266 [e2060] | 3.226 | SINGLE_HUB_FANOUT |
| 62 | C008 | `gd32e230.epru` | LINE:OSC_IN@1243.978,577.216 [e767] | PAD:GND@1219.716,594.52 [e15] | 0.728 | DUPLICATE_GEOMETRY |
| 63 | C008 | `gd32e230.epru` | LINE:OSC_IN@1243.978,577.216 [e767] | PAD:GND@1219.716,594.52 [e15] | 0.728 | DUPLICATE_GEOMETRY |
| 64 | C008 | `gd32e230.epru` | LINE:OSC_IN@1243.978,577.216 [e767] | PAD:GND@1219.716,594.52 [e15] | 0.728 | DUPLICATE_GEOMETRY |
| 65 | C008 | `gd32e230.epru` | LINE:OSC_IN@1243.978,577.216 [e767] | PAD:GND@1219.716,594.52 [e15] | 0.728 | DUPLICATE_GEOMETRY |
| 66 | C009 | `gd32e230.epru` | LINE:PA0@1155.861,628.3 [e729] | PAD:GND@1145.851,594.52 [e15] | 1.765 | DUPLICATE_GEOMETRY |
| 67 | C009 | `gd32e230.epru` | LINE:PA0@1155.861,628.3 [e729] | PAD:GND@1145.851,594.52 [e15] | 1.765 | DUPLICATE_GEOMETRY |
| 68 | C009 | `gd32e230.epru` | LINE:PA0@1155.861,628.3 [e729] | PAD:GND@1145.851,594.52 [e15] | 1.765 | DUPLICATE_GEOMETRY |
| 69 | C009 | `gd32e230.epru` | LINE:PA0@1155.861,628.3 [e729] | PAD:GND@1145.851,594.52 [e15] | 1.765 | DUPLICATE_GEOMETRY |
| 70 | C010 | `gd32e230.epru` | POUR:GND@13.18,886.82 [e1974] | PAD:3V3@1070.851,539.4 [e14] | 3.134 | DUPLICATE_GEOMETRY |
| 71 | C010 | `gd32e230.epru` | POUR:GND@13.18,886.82 [e1974] | PAD:3V3@1070.851,539.4 [e14] | 3.134 | DUPLICATE_GEOMETRY |
| 72 | C010 | `gd32e230.epru` | POUR:GND@13.18,886.82 [e1974] | PAD:3V3@1070.851,539.4 [e14] | 3.134 | DUPLICATE_GEOMETRY |
| 73 | C010 | `gd32e230.epru` | POUR:GND@13.18,886.82 [e1974] | PAD:3V3@1070.851,539.4 [e14] | 3.134 | DUPLICATE_GEOMETRY |
| 74 | C011 | `hengshanpai-d133-4L.epru` | PAD:VCOM@1244.576,206.613 [e56] | PAD:GND@1222.937,174.138 [e19] | 1.954 | MULTI_HUB_CLUSTER |
| 75 | C011 | `hengshanpai-d133-4L.epru` | PAD:VCOM@1244.576,206.613 [e56] | PAD:PC1@1266.237,174.138 [e18] | 1.976 | MULTI_HUB_CLUSTER |
| 76 | C011 | `hengshanpai-d133-4L.epru` | LINE:VCOM@1244.576,168.335 [e16631] | PAD:GND@1222.937,174.138 [e19] | 2.859 | MULTI_HUB_CLUSTER |
| 77 | C011 | `hengshanpai-d133-4L.epru` | LINE:VCOM@1244.576,168.335 [e16631] | PAD:PC1@1266.237,174.138 [e18] | 2.882 | MULTI_HUB_CLUSTER |
| 78 | C012 | `logicpi-fpga-g1.epru` | LINE:PA8@2220.621,1105.881 [e18039] | PAD:GND@2199.596,1121.272 [e8] | 2.017 | MULTI_HUB_CLUSTER |
| 79 | C012 | `logicpi-fpga-g1.epru` | LINE:PA8@2232.562,1143.813 [e18040] | PAD:GND@2199.596,1121.272 [e8] | 2.017 | MULTI_HUB_CLUSTER |
| 80 | C012 | `logicpi-fpga-g1.epru` | LINE:PA8@2232.345,1068.165 [e18038] | PAD:+5V_IN@2199.596,1061.951 [e7] | 2.515 | MULTI_HUB_CLUSTER |
| 81 | C012 | `logicpi-fpga-g1.epru` | LINE:PA8@2220.621,1105.881 [e18039] | PAD:+5V_IN@2199.596,1061.951 [e7] | 2.515 | MULTI_HUB_CLUSTER |
| 82 | C013 | `lushanpai-k230-6L.epru` | LINE:ADC1@805.854,830.664 [e46074] | PAD:VDD_3V3@815.0,840.49 [e12] | 0.418 | MULTI_HUB_CLUSTER |
| 83 | C013 | `lushanpai-k230-6L.epru` | LINE:ADC1@799.758,856.384 [e319] | PAD:$1N9890@815.0,859.51 [e13] | 1.909 | MULTI_HUB_CLUSTER |
| 84 | C013 | `lushanpai-k230-6L.epru` | LINE:ADC1@805.854,830.664 [e46074] | PAD:$1N9890@815.0,859.51 [e13] | 1.923 | MULTI_HUB_CLUSTER |
| 85 | C013 | `lushanpai-k230-6L.epru` | LINE:ADC1@799.758,856.384 [e319] | PAD:VDD_3V3@815.0,840.49 [e12] | 2.376 | MULTI_HUB_CLUSTER |
| 86 | C014 | `lushanpai-k230-6L.epru` | VIA:GND@1611.495,2222.495 [e12284] | PAD:DSI_CLK_P@1611.505,2210.685 [e42] | 0.905 | MULTI_HUB_CLUSTER |
| 87 | C014 | `lushanpai-k230-6L.epru` | VIA:GND@1611.495,2222.495 [e12284] | PAD:DSI_D1_N@1611.505,2234.315 [e40] | 0.915 | MULTI_HUB_CLUSTER |
| 88 | C014 | `lushanpai-k230-6L.epru` | VIA:GND@1611.495,2222.495 [e12284] | POUR:PIN5V_OUT_IN+@1684.683,2282.475 [e12975] | 1.005 | MULTI_HUB_CLUSTER |
| 89 | C014 | `lushanpai-k230-6L.epru` | VIA:DSI_CLK_P@1680.0,2190.0 [e4114] | POUR:PIN5V_OUT_IN+@1684.683,2282.475 [e12975] | 3.875 | MULTI_HUB_CLUSTER |
| 90 | C015 | `bk7258-4L.epru` | VIA:VCCIF@721.099,-660.152 [93b2955f2e97e53d] | PAD:GND@684.824,-665.473 [249585396dc13a63623cc] | 0.685 | SINGLE_HUB_FANOUT |
| 91 | C015 | `bk7258-4L.epru` | VIA:RGB_G3/8080_D6@669.002,-703.877 [e436] | PAD:GND@684.824,-665.473 [249585396dc13a63623cc] | 2.813 | SINGLE_HUB_FANOUT |
| 92 | C015 | `bk7258-4L.epru` | VIA:RGB_G4/8080_D7@696.28,-703.877 [e437] | PAD:GND@684.824,-665.473 [249585396dc13a63623cc] | 2.813 | SINGLE_HUB_FANOUT |
| 93 | C016 | `cooleasy-pico2.epru` | LINE:USB2_D+@253.7,381.75 [e382] | POUR:GND@-57.5,925.0 [e2976] | 1.393 | SINGLE_HUB_FANOUT |
| 94 | C016 | `cooleasy-pico2.epru` | LINE:USB2_D+@123.243,379.871 [e121] | POUR:GND@-57.5,925.0 [e2976] | 1.781 | SINGLE_HUB_FANOUT |
| 95 | C016 | `cooleasy-pico2.epru` | LINE:USB2_D+@65.084,386.21 [e2968] | POUR:GND@-57.5,925.0 [e2976] | 1.781 | SINGLE_HUB_FANOUT |
| 96 | C017 | `esp32-s3.epru` | PAD:GND@1588.581,480.512 [e11] | PAD:$3N2464@1583.921,427.166 [e16] | 1.378 | SINGLE_HUB_FANOUT |
| 97 | C017 | `esp32-s3.epru` | PAD:GND@1588.581,480.512 [e11] | PAD:AU_GND@1546.001,427.166 [e17] | 1.378 | SINGLE_HUB_FANOUT |
| 98 | C017 | `esp32-s3.epru` | PAD:IO1_I2C_SDA@1653.544,527.562 [e56] | PAD:GND@1588.581,480.512 [e11] | 1.775 | SINGLE_HUB_FANOUT |
| 99 | C018 | `hengshanpai-d133-4L.epru` | LINE:DVP_MCLK@897.067,2238.055 [e20217] | POUR:GND@25.166,2730.363 [e5305] | 1.408 | SINGLE_HUB_FANOUT |
| 100 | C018 | `hengshanpai-d133-4L.epru` | LINE:DVP_MCLK@912.256,2447.74 [e23466] | POUR:GND@25.166,2730.363 [e5305] | 1.408 | SINGLE_HUB_FANOUT |
| 101 | C018 | `hengshanpai-d133-4L.epru` | LINE:DVP_MCLK@1056.791,1883.836 [e7524] | POUR:GND@25.166,2730.363 [e5305] | 1.408 | SINGLE_HUB_FANOUT |
| 102 | C019 | `huangshanpai-sf32-4L.epru` | LINE:CHG_INT@306.891,416.891 [e5174] | PAD:VSYS@292.87,412.105 [e14] | 0.543 | MULTI_HUB_CLUSTER |
| 103 | C019 | `huangshanpai-sf32-4L.epru` | LINE:CHG_INT@264.391,403.781 [e5175] | PAD:VSYS@292.87,412.105 [e14] | 2.337 | MULTI_HUB_CLUSTER |
| 104 | C019 | `huangshanpai-sf32-4L.epru` | LINE:CHG_INT@264.391,403.781 [e5175] | PAD:PA_38@277.13,412.105 [e15] | 2.337 | MULTI_HUB_CLUSTER |
| 105 | C020 | `liangshanpai.epru` | VIA:AGND@3780.814,568.849 [e79385] | POUR:3V3@3865.992,495.469 [e3570] | 2.119 | SINGLE_HUB_FANOUT |
| 106 | C020 | `liangshanpai.epru` | POUR:3V3@3865.992,495.469 [e3570] | POUR:$1N98537@4087.124,455.548 [e7724] | 3.265 | SINGLE_HUB_FANOUT |
| 107 | C020 | `liangshanpai.epru` | POUR:3V3@3865.992,495.469 [e3570] | POUR:5V@4072.629,328.735 [e9502] | 3.535 | SINGLE_HUB_FANOUT |
| 108 | C021 | `logicpi-z1-2L.epru` | LINE:GPIO_94@-1112.099,-2204.215 [e834] | LINE:GPIO_93@-921.673,-2239.575 [e926] | 3.990 | MULTI_HUB_CLUSTER |
| 109 | C021 | `logicpi-z1-2L.epru` | LINE:GPIO_93@-921.673,-2239.575 [e926] | LINE:GPIO_94@-901.232,-2229.585 [e5184] | 3.990 | MULTI_HUB_CLUSTER |
| 110 | C021 | `logicpi-z1-2L.epru` | LINE:GPIO_93@-641.26,-2339.923 [e980] | LINE:GPIO_94@-901.232,-2229.585 [e5184] | 3.990 | MULTI_HUB_CLUSTER |
| 111 | C022 | `stm32f103c8t6.epru` | LINE:PB12@586.67,285.0 [e5829] | PAD:3V3@730.0,302.96 [e12] | 1.825 | SINGLE_HUB_FANOUT |
| 112 | C022 | `stm32f103c8t6.epru` | LINE:PB12@586.67,285.0 [e5829] | PAD:+5V@430.0,302.96 [e12] | 1.825 | SINGLE_HUB_FANOUT |
| 113 | C022 | `stm32f103c8t6.epru` | LINE:PB12@586.67,285.0 [e5829] | PAD:3V3@670.0,302.96 [e12] | 1.825 | SINGLE_HUB_FANOUT |
| 114 | C023 | `bk7258-4L.epru` | VIA:GND@516.3,715.0 [91e30016ea44474b] | PAD:P52@508.713,687.81 [0b7da020e5032740e1f4] | 0.615 | DUPLICATE_GEOMETRY |
| 115 | C023 | `bk7258-4L.epru` | VIA:GND@516.3,715.0 [91e30016ea44474b] | PAD:P52@508.713,687.81 [0b7def7f891bc06dae0a] | 0.615 | DUPLICATE_GEOMETRY |
| 116 | C024 | `bk7258-4L.epru` | LINE:$2N1272@553.242,361.395 [f4c7ece893fc1cf8] | POUR:GND@-19.998,-335.079 [e994] | 0.974 | SINGLE_HUB_FANOUT |
| 117 | C024 | `bk7258-4L.epru` | POUR:GND@-19.998,-335.079 [e994] | PAD:$2N1272@542.441,361.438 [e236] | 1.064 | SINGLE_HUB_FANOUT |
| 118 | C025 | `bk7258-4L.epru` | VIA:GND@664.0,715.4 [518ad3f5b49601a5] | PAD:P54@650.443,687.81 [0b7d08ed3b53982bae58] | 1.015 | DUPLICATE_GEOMETRY |
| 119 | C025 | `bk7258-4L.epru` | VIA:GND@664.0,715.4 [518ad3f5b49601a5] | PAD:P54@650.443,687.81 [0b7d13435af97702e681] | 1.015 | DUPLICATE_GEOMETRY |
| 120 | C026 | `bk7258-4L.epru` | VIA:GND@195.0,715.0 [47681044aaa44377] | PAD:P22@225.253,713.705 [0b71cfeb581c0906701] | 1.895 | DUPLICATE_GEOMETRY |
| 121 | C026 | `bk7258-4L.epru` | VIA:GND@195.0,715.0 [47681044aaa44377] | PAD:P22@225.253,713.705 [0b71d5e39e9c8165130] | 1.895 | DUPLICATE_GEOMETRY |
| 122 | C027 | `bk7258-4L.epru` | LINE:P54@612.617,549.917 [4ab007fb90092e4a] | PAD:GND@650.443,546.06 [0b7d7294a7cc1a36adb7] | 1.920 | DUPLICATE_GEOMETRY |
| 123 | C027 | `bk7258-4L.epru` | LINE:P54@612.617,549.917 [4ab007fb90092e4a] | PAD:GND@650.443,546.06 [0b7db21846b92a44d882] | 1.920 | DUPLICATE_GEOMETRY |
| 124 | C028 | `bk7258-4L.epru` | VIA:$2N1315@478.2,746.0 [89413b7047d207a8] | PAD:P26@508.713,758.66 [0b7d271423a47b60f23e] | 3.938 | DUPLICATE_GEOMETRY |
| 125 | C028 | `bk7258-4L.epru` | VIA:$2N1315@478.2,746.0 [89413b7047d207a8] | PAD:P26@508.713,758.66 [0b7da1e6c0b6f520ad0a] | 3.938 | DUPLICATE_GEOMETRY |
| 126 | C029 | `candis-esp32s31-6L.epru` | VIA:VCC_3V3_MAIN@1410.0,345.0 [fe803f94fc505e9f] | PAD:GND@1425.356,326.104 [e19] | 0.085 | SINGLE_HUB_FANOUT |
| 127 | C029 | `candis-esp32s31-6L.epru` | LINE:VCC_3V3_MAIN@1410.0,357.1 [8fa8e17cdf8ed862] | PAD:GND@1425.356,326.104 [e19] | 1.085 | SINGLE_HUB_FANOUT |
| 128 | C030 | `candis-esp32s31-6L.epru` | LINE:FUSB303_SCL@978.298,1400.0 [745a40e98e1538f5] | PAD:GND@955.78,1410.504 [e16] | 1.251 | SINGLE_HUB_FANOUT |
| 129 | C030 | `candis-esp32s31-6L.epru` | LINE:FUSB303_SCL@945.757,1383.757 [cbc6d58353d6adf6] | PAD:GND@955.78,1410.504 [e16] | 1.251 | SINGLE_HUB_FANOUT |
| 130 | C031 | `candis-esp32s31-6L.epru` | LINE:FLASH_WP@508.129,670.098 [01fad13c4982d69c] | PAD:ESP32S31_VDD_SPI@550.0,659.2 [e17] | 1.646 | SINGLE_HUB_FANOUT |
| 131 | C031 | `candis-esp32s31-6L.epru` | LINE:FLASH_WP@594.988,707.049 [0f91f7d264005b73] | PAD:ESP32S31_VDD_SPI@550.0,659.2 [e17] | 2.006 | SINGLE_HUB_FANOUT |
| 132 | C032 | `candis-esp32s31-6L.epru` | LINE:CAM_PWDN@927.316,672.866 [5378e2012dd072b7] | PAD:GND@943.006,681.897 [e4] | 1.812 | SINGLE_HUB_FANOUT |
| 133 | C032 | `candis-esp32s31-6L.epru` | LINE:CAM_PWDN@961.04,670.0 [d5266cb84c770f2a] | PAD:GND@943.006,681.897 [e4] | 2.273 | SINGLE_HUB_FANOUT |
| 134 | C033 | `candis-esp32s31-6L.epru` | LINE:TG28_SDA@768.352,205.86 [98fcdd46e8ce3d16] | PAD:GPIO23@749.72,171.34 [e33] | 1.852 | SINGLE_HUB_FANOUT |
| 135 | C033 | `candis-esp32s31-6L.epru` | LINE:TG28_SDA@784.176,155.824 [e2c3017565c09e4c] | PAD:GPIO23@749.72,171.34 [e33] | 1.852 | SINGLE_HUB_FANOUT |
| 136 | C034 | `candis-esp32s31-6L.epru` | LINE:LCD_CTP_3V3_SW@850.319,1437.338 [4ef6a1453a3c0bd2] | PAD:GPIO46@835.698,1430.814 [e13] | 2.243 | SINGLE_HUB_FANOUT |
| 137 | C034 | `candis-esp32s31-6L.epru` | LINE:LCD_CTP_3V3_SW@843.704,1414.361 [b9cb5ad751415193] | PAD:GPIO46@835.698,1430.814 [e13] | 2.566 | SINGLE_HUB_FANOUT |
| 138 | C035 | `candis-esp32s31-6L.epru` | FILL:$3N259@1000.432,1047.631 [af788e7f64146483] | PAD:CAM_I2C_SCL@980.59,1058.197 [e12] | 2.269 | SINGLE_HUB_FANOUT |
| 139 | C035 | `candis-esp32s31-6L.epru` | FILL:$3N259@1000.432,1047.631 [af788e7f64146483] | PAD:FUSB303_SCL@980.59,971.197 [e13] | 3.637 | SINGLE_HUB_FANOUT |
| 140 | C036 | `candis-esp32s31-6L.epru` | LINE:GPIO37@889.783,681.673 [a4117a2400776c10] | PAD:GND@866.806,681.897 [e4] | 2.494 | SINGLE_HUB_FANOUT |
| 141 | C036 | `candis-esp32s31-6L.epru` | LINE:GPIO37@883.11,694.753 [d2a3fddb56e45633] | PAD:GND@866.806,681.897 [e4] | 2.494 | SINGLE_HUB_FANOUT |
| 142 | C037 | `candis-esp32s31-6L.epru` | LINE:$7N87@356.473,747.977 [1abe059b53ecde8d] | POUR:GND@-40.0,1588.0 [72bcef95ebb608da] | 3.390 | SINGLE_HUB_FANOUT |
| 143 | C037 | `candis-esp32s31-6L.epru` | LINE:$7N87@339.175,751.61 [7beac272c041493c] | POUR:GND@-40.0,1588.0 [72bcef95ebb608da] | 3.390 | SINGLE_HUB_FANOUT |
| 144 | C038 | `cooleasy-pico2.epru` | POUR:GND@504.032,260.034 [e2294] | PAD:RUN@635.653,267.28 [e12] | 0.023 | SINGLE_HUB_FANOUT |
| 145 | C038 | `cooleasy-pico2.epru` | LINE:3V3_EN@575.799,175.0 [e1736] | POUR:GND@504.032,260.034 [e2294] | 1.500 | SINGLE_HUB_FANOUT |
| 146 | C039 | `cooleasy-pico2.epru` | LINE:GPIO18@1555.013,546.122 [e3951] | POUR:3V3@1487.556,561.517 [e112] | 1.753 | SINGLE_HUB_FANOUT |
| 147 | C039 | `cooleasy-pico2.epru` | POUR:3V3@1487.556,561.517 [e112] | PAD:GND@1534.51,560.0 [e13] | 3.543 | SINGLE_HUB_FANOUT |
| 148 | C040 | `cooleasy-pico2.epru` | LINE:3V3@1835.844,265.0 [e1066] | PAD:SWCLK@1929.0,309.4 [e35] | 1.900 | SINGLE_HUB_FANOUT |
| 149 | C040 | `cooleasy-pico2.epru` | LINE:3V3@1926.2,262.2 [e372] | PAD:SWCLK@1929.0,309.4 [e35] | 1.900 | SINGLE_HUB_FANOUT |
| 150 | C041 | `cooleasy-pico2.epru` | LINE:GND@1171.005,210.49 [e622] | POUR:3V3@1186.712,266.863 [e75] | 3.510 | SINGLE_HUB_FANOUT |
| 151 | C041 | `cooleasy-pico2.epru` | POUR:3V3@1186.712,266.863 [e75] | PAD:GND@1195.0,210.49 [e12] | 3.543 | SINGLE_HUB_FANOUT |
| 152 | C042 | `esp32-s3.epru` | LINE:IO41_LCD_SCK@1289.864,796.751 [e1121] | PAD:$3N44790@1335.371,763.78 [e16] | 0.331 | SINGLE_HUB_FANOUT |
| 153 | C042 | `esp32-s3.epru` | LINE:IO41_LCD_SCK@1318.898,750.0 [e1124] | PAD:$3N44790@1335.371,763.78 [e16] | 0.331 | SINGLE_HUB_FANOUT |
| 154 | C043 | `esp32-s3.epru` | LINE:$3N2455@1685.04,319.906 [e1723] | POUR:AU_GND@1468.201,698.827 [e2669] | 1.168 | SINGLE_HUB_FANOUT |
| 155 | C043 | `esp32-s3.epru` | LINE:$3N2454@1645.67,319.906 [e1722] | POUR:AU_GND@1468.201,698.827 [e2669] | 1.169 | SINGLE_HUB_FANOUT |
| 156 | C044 | `huangshanpai-sf32-4L.epru` | LINE:PA_10_I2C2_SCL@250.0,495.0 [e7649] | PAD:PA_38@263.6,480.0 [e9] | 0.150 | SINGLE_HUB_FANOUT |
| 157 | C044 | `huangshanpai-sf32-4L.epru` | LINE:PA_10_I2C2_SCL@285.0,500.0 [e7650] | PAD:PA_38@263.6,480.0 [e9] | 3.049 | SINGLE_HUB_FANOUT |
| 158 | C045 | `huangshanpai-sf32-4L.epru` | LINE:SPK_OUTN@1176.264,378.97 [e3200] | VIA:GND@1155.0,370.0 [e2395] | 1.730 | SINGLE_HUB_FANOUT |
| 159 | C045 | `huangshanpai-sf32-4L.epru` | LINE:SPK_OUTN@1172.01,381.985 [e3207] | VIA:GND@1155.0,370.0 [e2395] | 1.730 | SINGLE_HUB_FANOUT |
| 160 | C046 | `huangshanpai-sf32-4L.epru` | PAD:PA_33_TP_I2C1_SDA@1192.005,1060.488 [e41] | PAD:GND@1196.4,1081.378 [e10] | 2.184 | SINGLE_HUB_FANOUT |
| 161 | C046 | `huangshanpai-sf32-4L.epru` | PAD:PA_33_TP_I2C1_SDA@1192.005,1060.488 [e41] | PAD:PA_34_PWRKEY@1163.0,1081.378 [e9] | 2.626 | SINGLE_HUB_FANOUT |
| 162 | C047 | `huangshanpai-sf32-4L.epru` | LINE:VBUS_5V@83.72,410.0 [e1842] | PAD:$32N61853@108.506,421.818 [e29] | 3.093 | SINGLE_HUB_FANOUT |
| 163 | C047 | `huangshanpai-sf32-4L.epru` | LINE:VBUS_5V@83.72,410.0 [e1842] | PAD:GND@88.816,421.818 [e30] | 3.093 | SINGLE_HUB_FANOUT |
| 164 | C048 | `huangshanpai-sf32-4L.epru` | LINE:VBAT_S@246.495,378.97 [e8324] | PAD:GND@208.7,355.0 [e10] | 3.449 | SINGLE_HUB_FANOUT |
| 165 | C048 | `huangshanpai-sf32-4L.epru` | LINE:VBAT_S@204.51,378.97 [e128] | PAD:GND@208.7,355.0 [e10] | 3.670 | SINGLE_HUB_FANOUT |
| 166 | C049 | `huangshanpai-sf32-4L.epru` | PAD:PA_00_LCD_QSPI_RSTB@1192.005,922.698 [e48] | PAD:$20N32377@1197.0,944.961 [e9] | 3.557 | SINGLE_HUB_FANOUT |
| 167 | C049 | `huangshanpai-sf32-4L.epru` | PAD:PA_00_LCD_QSPI_RSTB@1192.005,922.698 [e48] | PAD:PA_06_LCD_QSPI_D1@1163.6,944.961 [e10] | 3.659 | SINGLE_HUB_FANOUT |
| 168 | C050 | `liangshanpai.epru` | LINE:PB15@4337.149,2059.175 [e3819] | PAD:3V3@4342.52,2016.083 [e7] | 1.082 | SINGLE_HUB_FANOUT |
| 169 | C050 | `liangshanpai.epru` | LINE:PB14@4356.849,2056.455 [e3828] | PAD:3V3@4342.52,2016.083 [e7] | 2.509 | SINGLE_HUB_FANOUT |
| 170 | C051 | `liangshanpai.epru` | LINE:PE0@3828.929,1527.774 [e8618] | POUR:GND@3023.6,3060.756 [e17117] | 2.326 | SINGLE_HUB_FANOUT |
| 171 | C051 | `liangshanpai.epru` | LINE:PE0@4017.243,1543.031 [e8628] | POUR:GND@3023.6,3060.756 [e17117] | 2.326 | SINGLE_HUB_FANOUT |
| 172 | C052 | `liangshanpai.epru` | LINE:LED3@4134.364,623.097 [e786] | PAD:GND@4110.027,628.118 [e4] | 2.450 | SINGLE_HUB_FANOUT |
| 173 | C052 | `liangshanpai.epru` | LINE:LED3@4112.183,609.625 [e752] | PAD:GND@4110.027,628.118 [e4] | 3.693 | SINGLE_HUB_FANOUT |
| 174 | C053 | `logicpi-fpga-g1.epru` | FILL:$8N1049@1488.46,1267.001 [e5950] | PAD:$8N1062@1552.794,1284.451 [e16] | 1.233 | SINGLE_HUB_FANOUT |
| 175 | C053 | `logicpi-fpga-g1.epru` | FILL:$8N1049@1488.46,1267.001 [e5950] | PAD:GND@1552.794,1327.371 [e17] | 1.233 | SINGLE_HUB_FANOUT |
| 176 | C054 | `logicpi-z1-2L.epru` | LINE:3V3@-830.81,-1279.19 [e1107] | PAD:GND@-854.933,-1314.279 [e26] | 0.679 | SINGLE_HUB_FANOUT |
| 177 | C054 | `logicpi-z1-2L.epru` | LINE:3V3@-803.894,-1283.38 [e1106] | PAD:GND@-854.933,-1314.279 [e26] | 0.759 | SINGLE_HUB_FANOUT |
| 178 | C055 | `logicpi-z1-2L.epru` | PAD:$1N7410@-1014.766,-2827.218 [e9] | PAD:$1N4194@-1045.0,-2812.517 [e12] | 3.856 | SINGLE_HUB_FANOUT |
| 179 | C055 | `logicpi-z1-2L.epru` | PAD:$1N7410@-1014.766,-2827.218 [e9] | PAD:GND@-1045.0,-2846.597 [e13] | 3.856 | SINGLE_HUB_FANOUT |
| 180 | C056 | `lushanpai-k230-6L.epru` | LINE:CAM0_SDA@771.884,952.143 [e6340] | PAD:GND@839.51,940.0 [e12] | 3.415 | SINGLE_HUB_FANOUT |
| 181 | C056 | `lushanpai-k230-6L.epru` | LINE:CAM0_SDA@771.884,952.143 [e6340] | PAD:$1N6722@820.49,940.0 [e13] | 3.415 | SINGLE_HUB_FANOUT |
| 182 | C057 | `candis-esp32s31-6L.epru` | FILL:TG28_VSYS@933.631,147.451 [970a2a655d1cf6b3] | PAD:GPIO20@966.26,171.34 [e28] | 0.015 | ISOLATED_PAIR |
| 183 | C058 | `candis-esp32s31-6L.epru` | LINE:GPIO5@828.903,1158.892 [b3b8f602359f87e9] | PAD:CAM_D4@816.292,1154.689 [e12] | 1.160 | ISOLATED_PAIR |
| 184 | C059 | `candis-esp32s31-6L.epru` | LINE:LCD_CTP_3V3_SW@944.069,1446.921 [c18d5428a22b1c36] | PAD:CAM_AVDD_2V8_SW@955.78,1432.104 [e17] | 1.565 | ISOLATED_PAIR |
| 185 | C060 | `candis-esp32s31-6L.epru` | LINE:QSPI_CLK@703.255,670.0 [e901441c0c1f4865] | PAD:GND@705.818,681.897 [e4] | 2.023 | ISOLATED_PAIR |
| 186 | C061 | `candis-esp32s31-6L.epru` | LINE:GPIO37@915.104,668.5 [87aa119c6bd5d6f4] | PAD:TF_CLK@905.0,660.49 [e12] | 2.079 | ISOLATED_PAIR |
| 187 | C062 | `candis-esp32s31-6L.epru` | PAD:GND@53.395,305.487 [e16] | PAD:OTG_CC2@61.495,321.17 [e46] | 3.400 | ISOLATED_PAIR |
| 188 | C063 | `cooleasy-pico2.epru` | LINE:$1N16315@1092.446,563.014 [e1738] | POUR:GND@1122.403,521.517 [ie1210] | 1.376 | ISOLATED_PAIR |
| 189 | C064 | `cooleasy-pico2.epru` | POUR:GND@-62.5,910.0 [e3002] | PAD:USB2_D+@1000.46,386.49 [e13] | 2.880 | ISOLATED_PAIR |
| 190 | C065 | `esp32-s3.epru` | PAD:GND@2334.645,651.577 [e38] | PAD:AU_GND@2322.836,616.819 [e13] | 0.001 | ISOLATED_PAIR |
| 191 | C066 | `esp32-s3.epru` | PAD:GND@1588.581,243.899 [e10] | PAD:$3N2454@1645.67,296.568 [e13] | 0.195 | ISOLATED_PAIR |
| 192 | C067 | `esp32-s3.epru` | LINE:IO45_I2S_DO@1698.82,458.662 [e1684] | PAD:IO38_I2S_MCK@1696.854,484.252 [e73] | 0.566 | ISOLATED_PAIR |
| 193 | C068 | `esp32-s3.epru` | LINE:IO21_SD_DAT0@1708.662,145.669 [e954] | PAD:$3N36391@1712.599,118.835 [e17] | 0.596 | ISOLATED_PAIR |
| 194 | C069 | `esp32-s3.epru` | LINE:OUTP@1570.867,346.457 [e3076] | PAD:AU_GND@1606.3,343.245 [e17] | 1.483 | ISOLATED_PAIR |
| 195 | C070 | `esp32-s3.epru` | PAD:$2N12271@1866.142,1299.217 [e14] | PAD:$2N33808@1846.458,1272.833 [e5] | 1.778 | ISOLATED_PAIR |
| 196 | C071 | `esp32-s3.epru` | LINE:IO21_SD_DAT0@1444.6,149.324 [e430] | PAD:$3N2469@1445.608,114.173 [e16] | 2.980 | ISOLATED_PAIR |
| 197 | C072 | `esp32-s3.epru` | PAD:$2N12271@1900.284,1212.599 [e13] | PAD:AU_3V3@1846.458,1207.483 [e6] | 3.321 | ISOLATED_PAIR |
| 198 | C073 | `esp32-s3.epru` | LINE:IO20_USB_D+@1799.719,546.809 [e4841] | PAD:IO13_I2S_WS@1771.654,543.302 [e67] | 3.425 | ISOLATED_PAIR |
| 199 | C074 | `hengshanpai-d133-4L.epru` | LINE:LCD-G7@992.64,681.726 [e55139] | PAD:PC4@1005.915,666.869 [e26] | 1.043 | ISOLATED_PAIR |
| 200 | C075 | `hengshanpai-d133-4L.epru` | PAD:VCC_5V@1073.433,731.911 [e7] | PAD:GND@1109.754,712.733 [e2] | 1.564 | ISOLATED_PAIR |
| 201 | C076 | `hengshanpai-d133-4L.epru` | VIA:GND@412.213,1058.883 [e53107] | POUR:VCC_5V@646.104,1673.641 [e15689] | 1.693 | ISOLATED_PAIR |
| 202 | C077 | `hengshanpai-d133-4L.epru` | PAD:LCD-R5@1028.046,206.613 [e45] | PAD:PC5@1006.397,174.138 [e24] | 1.964 | ISOLATED_PAIR |
| 203 | C078 | `hengshanpai-d133-4L.epru` | VIA:GND@866.826,1076.227 [e53035] | POUR:VCC_1V1@865.157,1360.312 [e74433] | 2.155 | ISOLATED_PAIR |
| 204 | C079 | `hengshanpai-d133-4L.epru` | PAD:VCC_3V3@1326.477,762.822 [e13] | PAD:LED+@1302.057,780.746 [e11] | 2.813 | ISOLATED_PAIR |
| 205 | C080 | `hengshanpai-d133-4L.epru` | LINE:$5N31@1201.274,731.911 [e3137] | PAD:GND@1197.896,706.355 [e25] | 3.745 | ISOLATED_PAIR |
| 206 | C081 | `hengshanpai-d133-4L.epru` | VIA:GND@891.031,227.185 [e53156] | PAD:LCD-HS@909.926,206.613 [e39] | 3.993 | ISOLATED_PAIR |
| 207 | C082 | `huangshanpai-sf32-4L.epru` | LINE:MIC_GND@1253.365,487.505 [e1177] | VIA:GND@1255.0,470.0 [e2374] | 0.505 | ISOLATED_PAIR |
| 208 | C083 | `huangshanpai-sf32-4L.epru` | LINE:SPK_OUTN@1250.0,388.268 [e1551] | VIA:GND@1255.0,370.0 [e2396] | 0.768 | ISOLATED_PAIR |
| 209 | C084 | `huangshanpai-sf32-4L.epru` | PAD:PA_02_LCD_QSPI_TE@1192.005,903.008 [e49] | PAD:PA_07_LCD_QSPI_D2@1163.6,899.488 [e10] | 0.858 | ISOLATED_PAIR |
| 210 | C085 | `huangshanpai-sf32-4L.epru` | VIA:GND@142.68,424.017 [e1485] | PAD:VBAT@128.186,421.818 [e28] | 0.935 | ISOLATED_PAIR |
| 211 | C086 | `huangshanpai-sf32-4L.epru` | LINE:PA_43_KEY2@1246.191,756.812 [e2856] | VIA:GND@1255.0,770.0 [e2288] | 1.138 | ISOLATED_PAIR |
| 212 | C087 | `huangshanpai-sf32-4L.epru` | PAD:PA_08_LCD_QSPI_D3@1049.882,959.08 [e26] | PAD:PA_02_LCD_QSPI_TE@1071.649,942.724 [e3] | 1.198 | ISOLATED_PAIR |
| 213 | C088 | `huangshanpai-sf32-4L.epru` | LINE:PA_07_LCD_QSPI_D2@1131.597,912.065 [e16134] | PAD:GND@1137.199,926.774 [e5] | 1.872 | ISOLATED_PAIR |
| 214 | C089 | `huangshanpai-sf32-4L.epru` | LINE:VBUS_5V@147.5,382.5 [e946] | PAD:VBAT@125.0,371.7 [e9] | 2.152 | ISOLATED_PAIR |
| 215 | C090 | `huangshanpai-sf32-4L.epru` | LINE:PA_34_KEY1@827.353,62.647 [e20748] | VIA:GND@855.0,70.0 [e2492] | 2.300 | ISOLATED_PAIR |
| 216 | C091 | `huangshanpai-sf32-4L.epru` | VIA:GND@755.0,170.0 [e2463] | PAD:PA_28_SPI1_CLK_1@781.777,168.23 [e26] | 2.997 | ISOLATED_PAIR |
| 217 | C092 | `huangshanpai-sf32-4L.epru` | PAD:PA_07_LCD_QSPI_D2@1049.882,1002.38 [e27] | PAD:GND@1071.649,984.063 [e33] | 3.159 | ISOLATED_PAIR |
| 218 | C093 | `huangshanpai-sf32-4L.epru` | VIA:GND@55.0,270.0 [e2428] | PAD:CH_RTS#@72.13,267.87 [e15] | 3.325 | ISOLATED_PAIR |
| 219 | C094 | `liangshanpai-skystar.epru` | LINE:+3V3@40.0,157.358 [e15156] | PAD:$1I8749/$2N1173@71.653,147.087 [e1] | 2.716 | ISOLATED_PAIR |
| 220 | C095 | `liangshanpai.epru` | LINE:PA0@4356.849,1168.381 [e789] | PAD:3V3@4342.52,1188.449 [e7] | 0.699 | ISOLATED_PAIR |
| 221 | C096 | `liangshanpai.epru` | VIA:$1N150243@4363.9,529.392 [e56134] | POUR:5V_DAP@4408.0,543.862 [e52121] | 2.487 | ISOLATED_PAIR |
| 222 | C097 | `liangshanpai.epru` | LINE:LED2@3990.628,598.629 [e764] | PAD:GND@3998.627,628.118 [e4] | 3.693 | ISOLATED_PAIR |
| 223 | C098 | `logicpi-fpga-g1.epru` | PAD:GND@2159.796,954.796 [e25] | PAD:+5V_IN@2138.237,978.572 [e12] | 0.829 | ISOLATED_PAIR |
| 224 | C099 | `logicpi-fpga-g1.epru` | PAD:GND@1791.621,1110.637 [e17] | PAD:+1.5V@1777.981,1082.772 [e16] | 1.681 | ISOLATED_PAIR |
| 225 | C100 | `logicpi-fpga-g1.epru` | LINE:$5N124020@1865.156,1388.086 [e191] | PAD:VCCPLLR@1884.489,1389.293 [e16] | 1.779 | ISOLATED_PAIR |
| 226 | C101 | `logicpi-fpga-g1.epru` | PAD:+3.3V@2360.036,1475.611 [e14] | PAD:M16_MODE0@2362.461,1506.477 [e13] | 2.519 | ISOLATED_PAIR |
| 227 | C102 | `logicpi-fpga-g1.epru` | PAD:GND@2244.502,1117.756 [e17] | PAD:$6N79718@2256.351,1089.012 [e6] | 2.719 | ISOLATED_PAIR |
| 228 | C103 | `logicpi-fpga-g1.epru` | LINE:+3.3V@2113.815,2510.682 [ie9678] | PAD:GND@2115.786,2556.033 [e17] | 2.873 | ISOLATED_PAIR |
| 229 | C104 | `logicpi-fpga-g1.epru` | PAD:+3.3V@2299.156,1475.611 [e14] | PAD:GND@2328.381,1506.477 [e12] | 3.439 | ISOLATED_PAIR |
| 230 | C105 | `logicpi-fpga-g1.epru` | VIA:VREF_DRAM@1263.781,1604.757 [ie14313] | LINE:GND@1247.792,1605.558 [e35803] | 3.993 | ISOLATED_PAIR |
| 231 | C106 | `logicpi-z1-2L.epru` | LINE:CLK_50MHZ@-940.619,-1165.164 [e2788] | PAD:GND@-957.96,-1175.0 [e13] | 2.206 | ISOLATED_PAIR |
| 232 | C107 | `logicpi-z1-2L.epru` | LINE:$1N21186@-918.866,-803.866 [e1878] | PAD:INIT_FLAG@-900.621,-792.733 [e13] | 2.384 | ISOLATED_PAIR |
| 233 | C108 | `logicpi-z1-2L.epru` | LINE:CFG_DONE@-807.57,-804.6 [e1032] | PAD:INIT_FLAG@-825.621,-792.733 [e12] | 2.765 | ISOLATED_PAIR |
| 234 | C109 | `lushanpai-k230-6L.epru` | LINE:DDR_DQB2@745.0,1345.957 [e10955] | POUR:GND@-78.74,2834.646 [e11163] | 0.368 | ISOLATED_PAIR |
| 235 | C110 | `lushanpai-k230-6L.epru` | PAD:ADC_1V8_POWER@544.21,114.31 [e20] | PAD:$15N979@572.8,65.54 [e17] | 0.638 | ISOLATED_PAIR |
| 236 | C111 | `lushanpai-k230-6L.epru` | LINE:WIFI_CLK@1299.42,500.0 [e55805] | PAD:WIFI_D2@1280.0,514.54 [e12] | 1.055 | ISOLATED_PAIR |
| 237 | C112 | `lushanpai-k230-6L.epru` | POUR:PIN5V_OUT_IN+@1101.929,2390.245 [e11498] | PAD:GND@1591.7,2575.6 [e16] | 2.047 | ISOLATED_PAIR |
| 238 | C113 | `lushanpai-k230-6L.epru` | LINE:DDR_CLKA_N@1045.538,1395.207 [e11501] | PAD:GND@1050.0,1405.49 [e12] | 2.349 | ISOLATED_PAIR |
| 239 | C114 | `lushanpai-k230-6L.epru` | LINE:WIFI_CMD@1300.64,464.567 [e14691] | PAD:VDD_3V3@1280.0,480.46 [e13] | 2.408 | ISOLATED_PAIR |
| 240 | C115 | `lushanpai-k230-6L.epru` | LINE:GND@1731.062,2425.255 [e12262] | POUR:DSI_VCC_LED+@1587.164,2408.495 [e2267] | 2.755 | ISOLATED_PAIR |
| 241 | C116 | `lushanpai-k230-6L.epru` | PAD:VDD_1V1@1189.71,1662.24 [ie492] | PAD:GND@1200.0,1642.96 [e12] | 3.145 | ISOLATED_PAIR |
| 242 | C117 | `lushanpai-k230-6L.epru` | PAD:VDD_1V1@1036.17,1662.24 [ie498] | PAD:GND@1035.0,1642.96 [e12] | 3.145 | ISOLATED_PAIR |
| 243 | C118 | `lushanpai-k230-6L.epru` | PAD:DDR_DQA6@1164.12,1693.74 [ie473] | PAD:VDD_1V1@1165.0,1679.51 [e13] | 3.263 | ISOLATED_PAIR |
| 244 | C119 | `lushanpai-k230-6L.epru` | PAD:$13N1311@436.7,155.6 [e4] | PAD:GND@379.25,215.69 [e27] | 3.383 | ISOLATED_PAIR |
| 245 | C120 | `lushanpai-k230-6L.epru` | VIA:GND@476.2,81.8 [e14712] | PAD:ADC1@485.16,114.31 [e23] | 3.473 | ISOLATED_PAIR |
| 246 | C121 | `lushanpai-k230-6L.epru` | LINE:VDD_3V3@1148.754,620.0 [e7603] | PAD:$12N774@1122.875,598.165 [e13] | 3.705 | ISOLATED_PAIR |
| 247 | C122 | `lushanpai-k230-6L.epru` | PAD:GND@1537.341,918.23 [e29] | PAD:CAM0_SDA@1475.0,875.0 [e2] | 3.842 | ISOLATED_PAIR |
| 248 | C123 | `stm32f103c8t6.epru` | LINE:BOOT1@894.973,447.624 [e5364] | POUR:GND@-39.37,944.882 [e3517] | 0.132 | ISOLATED_PAIR |
| 249 | C124 | `stm32f103c8t6.epru` | LINE:PA10/USART1_RX@901.28,262.365 [e1221] | PAD:3V3@910.0,302.96 [e12] | 2.149 | ISOLATED_PAIR |
| 250 | C125 | `stm32f103c8t6.epru` | LINE:PB6@1243.009,268.075 [e5659] | PAD:GND@1175.0,302.96 [e13] | 3.032 | ISOLATED_PAIR |

## 6. Boundaries

- No threshold tuning: `min_spacing=6.0`, `pour_clearance=6.0`, and the `<4 mil` cut are unchanged reporting/selection rules only.
- In the pre-dedup 250-finding ledger all rows are positive-clearance `SPACING_VIOLATION`; post-dedup current emissions are 224 distinct geometric pairs. `confirmed short` remains 0 and this ledger does not upgrade any finding to confirmed.
- Clustering is board-local (no cross-board element sharing); duplicate geometry is reported as count-inflation evidence, not used to delete or downgrade findings.
- `FOREIGN_NET_SHORT` remains 0 inside `foreign_net_hard`; post-dedup all-class SHORT 8,170 HARD comes from other disposition classes (pre-dedup 8,719).

