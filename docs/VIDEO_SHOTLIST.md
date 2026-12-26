# GeoTruth 视频镜头证据表（Round F，2026-12-20；Round OG 刷新，2026-12-27）

基线：`bd8a76d`（Round OF 完成并验证；语料 census 数字仍为 Round MY 去重口径，语料不在仓内、本轮未重测）。本表把 `docs/VIDEO_SCRIPT.md` 中每个屏上数字/口径映射到仓库内证据文件与可复现命令；不新增任何代码、阈值或语料改动。

## 1. 镜头与证据映射

| 镜头 / 屏上数字或说法 | 权威证据文件 | 复现命令（仓库根目录） |
|---|---|---|
| 15 板、51,776 元素（Round MY 复跑口径；Round OA 元素级精确去重后 live 元素数低于此数，语料不在仓内、未重测，不作 live 元素数引用）、40,225 findings、raw/dispositioned HARD = 23,349（Round MY 去重后，去重前 41,292 / 24,100；去掉 751 条重复 HARD，gd32e230 记录四倍重复、bk7258 记录双倍重复） | `ROUND_MY_REPORT.md`、`docs/ACCEPTANCE.md`、`ROUND_A_REPORT.md` §2（去重前历史） | 查看 `ROUND_MY_REPORT.md` §3；勿重跑 `tools/foreign_lt4_ledger.py` 核对——它是 pre-dedup 历史生成器，重跑会覆盖 saved 250 台账/JSON 且 live 选中已是 224、元素数已因 OA 降低 |
| HARD 三类账：`foreign_net_hard` 2,333 + `multi_label_island_review` 19,149 + `multi_label_island__pour_outline_review` 1,867 = 23,349 | `ROUND_MY_REPORT.md`、`docs/ACCEPTANCE.md`、`docs/ADJUDICATION.md` | 重跑 census 核对三个键与 `raw_hard` |
| 另有 WARN 16,876（`pour-clearance-assumed`），不计入 HARD 分母 | `ROUND_MY_REPORT.md`、`docs/ACCEPTANCE.md` | 重跑 census 核对 WARN 计数 |
| 异网 clearance 分带（限定词必带：铜包络口径、正 clearance、非零接触、非 confirmed short）：`<4 mil` 224、`4–6 mil` 2,109、`>6 mil` 0；阈值仍 6.0 mil | `ROUND_MY_REPORT.md`、`docs/FOREIGN_LT4_LEDGER.md` §1、`docs/ACCEPTANCE.md` | 重跑 census 核对分带 |
| `<4 mil` 去重后 224 distinct 几何 pair；26 条重复发射 / 16 个重复几何；去重前 250 条聚类表（125 clusters = 56 多 finding 181 条 + 69 孤立 pair）标为 pre-dedup；簇排名/verdict 仅 pre-dedup 证据分类（最大 C001 cooleasy-pico2 18 条 `SINGLE_HUB_FANOUT`、C002 candis-esp32s31 13 条 `SINGLE_HUB_FANOUT`、C003 gd32e230 8 条塌缩 2 几何 `DUPLICATE_GEOMETRY`），不是 confirmed-short 升级 | `docs/FOREIGN_LT4_LEDGER.md` §1–§5（聚类表 pre-dedup）、`ROUND_MY_REPORT.md` | 重跑 census；聚类表仅作去重前证据 |
| `foreign_net_hard` 类内 `FOREIGN_NET_SHORT` = 0（最小 clearance 0.001 mil）；全 finding `FOREIGN_NET_SHORT` 25,046（HARD 8,170 + WARN 16,876），HARD 8,170 全属多标签岛/POUR 未解析 | `docs/ADJUDICATION.md`、`docs/ACCEPTANCE.md`、`docs/FOREIGN_LT4_LEDGER.md` §1 | 重跑 census 核对 `foreign_net_hard` 下 SHORT=0 与 `short_findings`/`short_hard` |
| confirmed short = 0（观测状态，不是几何无问题，也不是把 23,349 判成误报） | `docs/ACCEPTANCE.md` §7 口径、`docs/ADJUDICATION.md`、`docs/metrics.md` §7 | 静态核对文档；无 finding 进入 confirmed 状态的逐条裁决记录 |
| T4 固定注入 25/25，五类各 5/5 | `reports/t4-20261213-v2.json`、`README.md`、`docs/metrics.md` §4 | `PYTHONPATH=src python3 tools/run_t4.py --help` 查看用法后重跑（输出写 `/tmp`，勿覆盖仓库证据） |
| 20 个测试脚本、295 个测试函数、逐脚本 exit 0（Round OG 实测） | `tests/test_*.py`、`ROUND_OG_REPORT.md` | `grep -c "def test_" tests/test_*.py`；`for t in tests/test_*.py; do PYTHONPATH=src python3 "$t" || exit 1; done` |
| 事故板 `sht40-bare-accident.kicad_pcb` 默认 6 mil 给出 2 HARD（1 `FOREIGN_NET_SHORT` + 1 `SPACING_VIOLATION`），修复版 0 finding | `docs/ACCEPTANCE.md` T1 行、`T1_REPORT.md`、`tests/test_kicad.py` | `PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/kicad/sht40-bare-accident.kicad_pcb --min-spacing 6`；修复版同命令换 `sht40-mod-fixed.kicad_pcb` |
| `check4` 已解析全部铜层 Gerber（Top/Bottom），基线 0 findings；仅覆盖 `not_covered` 所列之外的项目 | `ROUND_C_REPORT.md` §1–§3、`src/geotruth/check4.py` docstring、`CHECK4_REPORT.md` | `PYTHONPATH=src python3 -m geotruth.cli check4 tests/fixtures/production tests/fixtures/pcb_wired/PCB2.epcb2` |
| 变换矩阵 mirror 分支 / rotation 90/270/45 / 组合为 convention-only，不是 fixture 已验证事实 | `ROUND_E_REPORT.md` §4、`tests/test_transform_matrix.py` | `PYTHONPATH=src python3 tests/test_transform_matrix.py`；静态 grep 夹具 `isMirror` 全 false |
| `pin_refs` 共 4 条（仓内证据上限，未用无证据器件填充） | `ROUND_D_REPORT.md` §2–§3、`src/geotruth/pin_refs.json`、`tests/test_check2.py` | `python3 -c "import json;print(len(json.load(open('src/geotruth/pin_refs.json'))))"`（或看 JSON 条目数）；`PYTHONPATH=src python3 tests/test_check2.py` |
| 畸形输入计数披露（已落地）：rotation/mirror/padAngle/COMPONENT x·y 畸形值不静默猜测，按既有默认值回退并逐项计数，cli 仅在非零时输出 `malformed_rotation_inputs` / `malformed_mirror_inputs` / `malformed_pad_angle_inputs` / `malformed_position_inputs`，干净输入无新键、findings/verdict 不变 | `src/geotruth/check3.py`、`src/geotruth/cli.py`、`tests/test_check3.py`、`ROUND_OF_REPORT.md` | `PYTHONPATH=src python3 tests/test_check3.py`（29 passed） |
| 片尾日期 2026-12-27 / 基线 commit `bd8a76d`（census 数字为 Round MY 去重口径） | 本文件、`ROUND_OG_REPORT.md`、`git log` | `git log --oneline -1 bd8a76d` |

## 2. 录制口径提醒

- 终端只展示命令片段 + 关键数字 + 一句解释；数字以本表左列为准，不临场改口径。
- 旧中心线口径（10,811 / foreign 501 / 17 scripts / 136 test funcs）已过期，仅可在对照说明中出现；屏上主数字一律用上表新值。
- 不展示「零误报」「召回率 100%」等无分母或超出固定合成集的表述；T4 只报 `25/25`（五类各 `5/5`）。
