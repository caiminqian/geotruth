# GeoTruth 视频镜头证据表（Round F，2026-12-20）

基线：`4601b68`（Round E 完成并验证）。本表把 `docs/VIDEO_SCRIPT.md` 中每个屏上数字/口径映射到仓库内证据文件与可复现命令；不新增任何代码、阈值或语料改动。

## 1. 镜头与证据映射

| 镜头 / 屏上数字或说法 | 权威证据文件 | 复现命令（仓库根目录） |
|---|---|---|
| 15 板、51,776 元素、41,292 findings、raw/dispositioned HARD = 24,100 | `reports/corpus15-20261219-copper-envelope.json`、`docs/ACCEPTANCE.md`、`ROUND_A_REPORT.md` §2 | `PYTHONPATH=src python3 tools/foreign_lt4_ledger.py`（重算 15 板并打印 census）或 `python3 -c "import json;d=json.load(open('reports/corpus15-20261219-copper-envelope.json'));print(d['totals'])"` |
| HARD 三类账：`foreign_net_hard` 2,377 + `multi_label_island_review` 19,798 + `multi_label_island__pour_outline_review` 1,925 = 24,100 | `reports/corpus15-20261219-copper-envelope.json`、`docs/ACCEPTANCE.md`、`ROUND_A_REPORT.md` §2 | 同上，核对 `totals` 中三个键与 `raw_hard` |
| 另有 WARN 17,192（`pour-clearance-assumed`），不计入 HARD 分母 | `reports/corpus15-20261219-copper-envelope.json`、`docs/ACCEPTANCE.md` | 同上，核对 `totals['pour_clearance_assumed_warn']` |
| 异网 clearance 分带：`<4 mil` 250、`4–6 mil` 2,127、`>6 mil` 0；阈值仍 6.0 mil | `ROUND_A_REPORT.md` §2、`ROUND_B_REPORT.md` §1、`docs/FOREIGN_LT4_LEDGER.md` §1、`docs/ACCEPTANCE.md` | `PYTHONPATH=src python3 tools/foreign_lt4_ledger.py`（重算并输出分带与 250 条明细） |
| `<4 mil` 聚类：125 clusters = 56 多 finding（181 条）+ 69 孤立 pair；224 distinct 几何 pair；26 条重复发射 / 16 个重复几何 | `docs/FOREIGN_LT4_LEDGER.md` §2、`reports/foreign-lt4-20261220.json`、`ROUND_B_REPORT.md` §3 | `PYTHONPATH=src python3 tools/foreign_lt4_ledger.py` |
| `foreign_net_hard` 类内 `FOREIGN_NET_SHORT` = 0（最小 clearance 0.001 mil）；全 finding `FOREIGN_NET_SHORT` 25,911（HARD 8,719 + WARN 17,192），HARD 8,719 全属多标签岛/POUR 未解析 | `docs/ADJUDICATION.md` 2026-12-20 更新、`docs/ACCEPTANCE.md`、`ROUND_A_REPORT.md` §2、`docs/FOREIGN_LT4_LEDGER.md` §1 | 重跑 census（同上）核对 `foreign_net_hard` 下 SHORT=0 与 `short_findings`/`short_hard` |
| confirmed short = 0（观测状态，不是几何无问题，也不是把 24,100 判成误报） | `docs/ACCEPTANCE.md` §7 口径、`docs/ADJUDICATION.md`、`docs/metrics.md` §7 | 静态核对文档；无 finding 进入 confirmed 状态的逐条裁决记录 |
| T4 固定注入 25/25，五类各 5/5 | `reports/t4-20261213-v2.json`、`README.md`、`docs/metrics.md` §4 | `PYTHONPATH=src python3 tools/run_t4.py --help` 查看用法后重跑（输出写 `/tmp`，勿覆盖仓库证据） |
| 18 个测试脚本、152 个测试函数、逐脚本 exit 0 | `tests/test_*.py`、`ROUND_E_REPORT.md` §5 | `grep -c "def test_" tests/test_*.py`；`for t in tests/test_*.py; do PYTHONPATH=src python3 "$t" || exit 1; done` |
| 事故板 `sht40-bare-accident.kicad_pcb` 默认 6 mil 给出 2 HARD（1 `FOREIGN_NET_SHORT` + 1 `SPACING_VIOLATION`），修复版 0 finding | `docs/ACCEPTANCE.md` T1 行、`T1_REPORT.md`、`tests/test_kicad.py` | `PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/kicad/sht40-bare-accident.kicad_pcb --min-spacing 6`；修复版同命令换 `sht40-mod-fixed.kicad_pcb` |
| `check4` 已解析全部铜层 Gerber（Top/Bottom），基线 0 findings；仅覆盖 `not_covered` 所列之外的项目 | `ROUND_C_REPORT.md` §1–§3、`src/geotruth/check4.py` docstring、`CHECK4_REPORT.md` | `PYTHONPATH=src python3 -m geotruth.cli check4 tests/fixtures/production tests/fixtures/pcb_wired/PCB2.epcb2` |
| 变换矩阵 mirror 分支 / rotation 90/270/45 / 组合为 convention-only，不是 fixture 已验证事实 | `ROUND_E_REPORT.md` §4、`tests/test_transform_matrix.py` | `PYTHONPATH=src python3 tests/test_transform_matrix.py`；静态 grep 夹具 `isMirror` 全 false |
| `pin_refs` 共 4 条（仓内证据上限，未用无证据器件填充） | `ROUND_D_REPORT.md` §2–§3、`src/geotruth/pin_refs.json`、`tests/test_check2.py` | `python3 -c "import json;print(len(json.load(open('src/geotruth/pin_refs.json'))))"`（或看 JSON 条目数）；`PYTHONPATH=src python3 tests/test_check2.py` |
| 片尾日期 2026-12-20 / 基线 commit `4601b68` | 本文件、`ROUND_F_REPORT.md`、`git log` | `git log --oneline -1 4601b68` |

## 2. 录制口径提醒

- 终端只展示命令片段 + 关键数字 + 一句解释；数字以本表左列为准，不临场改口径。
- 旧中心线口径（10,811 / foreign 501 / 17 scripts / 136 test funcs）已过期，仅可在对照说明中出现；屏上主数字一律用上表新值。
- 不展示「零误报」「召回率 100%」等无分母或超出固定合成集的表述；T4 只报 `25/25`（五类各 `5/5`）。
