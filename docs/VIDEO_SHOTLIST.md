# GeoTruth 视频镜头证据表（v5，2026-12-31）

#嘉立创EDA AI生态热身赛

基线：`1d41fe4`（42 板语料）。本表把 `docs/VIDEO_SCRIPT.md` v5 每个屏上数字映射到证据文件与复现命令，并列素材清单（缺什么、谁备、何时）。不新增代码、阈值或语料改动。

## 1. 镜头与证据映射

| 镜头 / 屏上数字 | 权威证据 | 复现命令（仓库根目录） |
|---|---|---|
| SHT40 事故版 2 HARD（1 FOREIGN_NET_SHORT + 1 SPACING_VIOLATION），修复版 0 | `tests/fixtures/kicad/sht40-bare-accident.kicad_pcb`、`sht40-mod-fixed.kicad_pcb`、`docs/ACCEPTANCE.md` T1 行 | `PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/kicad/sht40-bare-accident.kicad_pcb --min-spacing 6`；修复版同命令换文件名 |
| 42 板 raw HARD 105,062 = foreign 6,644 + island 93,126 + island_pour 5,293 | `CORPUS_KICAD8L_REPORT.md` | 静态核对报告表；语料原件在沙箱 scratch，不在仓内 |
| foreign 分带 SHORT 2,174 / <4 mil 846 / 4–6 mil 3,624 | `CORPUS_KICAD8L_REPORT.md` | 同上 |
| foreign SHORT 分源：EasyEDA 40 板逐板 0（限定口径），KiCad zynq 2,174，成因未裁决 | `CORPUS_KICAD8L_REPORT.md`、`CORPUS_SUPPLEMENT2_REPORT.md` | 同上；屏上必须分源，禁用合并 SHORT=0 |
| T4 注入 25/25，五类各 5/5 | `reports/t4-20261213-v2.json`、`README.md` | `PYTHONPATH=src python3 tools/run_t4.py --help` 后重跑，输出写 /tmp |
| 测试 1,331 函数、20 脚本全绿 | `tests/test_*.py`（基线 1d41fe4 实测 grep 计数） | `grep -c "def test_" tests/test_*.py`；plain runner 逐脚本跑 |
| check4 生产包对账 | `CHECK4_REPORT.md`、`tests/fixtures/production` | `PYTHONPATH=src python3 -m geotruth.cli check4 tests/fixtures/production tests/fixtures/pcb_wired/PCB2.epcb2` |
| 未覆盖清单（丝印/弧/pin_refs 4 条/KiCad 10 静默洞/B1） | `CORPUS_KICAD8L_REPORT.md`、各 ROUND 报告 | 静态核对；pin_refs 条目数看 `src/geotruth/pin_refs.json` |
| 片尾日期 2026-12-31 / 基线 1d41fe4 | 本文件、`git log` | `git log --oneline -1` |

## 2. 素材清单（缺什么、谁备、何时）

| 素材 | 状态 | 谁备 | 何时 |
|---|---|---|---|
| SHT40 事故版/修复版板图渲染（开场 0:00–0:08） | 缺：夹具在仓，未渲染 | 子代理沙箱渲染（KiCad 文件转图或几何绘图） | 录制前一周内 |
| 终端录屏：SHT40 两命令、一条命令验板、T4 summary | 缺：命令已定，未录 | 子代理录屏或用户本地录 | 录制日 |
| 42 板分类账上屏图（大字逐行点亮） | 缺：数字已定，未做图 | 子代理制图 | 录制前 |
| zynq 板图（备选诚实账镜头） | 缺：原件在沙箱 scratch | 子代理渲染 | 录制前 |
| 两条泳道/check1–4 四格示意图 | 缺 | 子代理制图 | 录制前 |
| 旁白配音（或 TTS） | 缺：脚本 v5 已定稿待审 | 用户定声音，子代理合成/剪辑 | 脚本审定后 |
| 字幕文件（≥28 px，含分源限定小字） | 缺：文案在脚本内 | 子代理随剪辑生成 | 剪辑时 |
| 30 秒剪辑版导出 | 缺：= 第 0 节 | 子代理剪辑 | 主片同批 |
| 标题/描述/话题 | 已备：脚本 v5 首节原样使用 | — | 发布时 |

时间锚：锁版 2027-02-05，终交 2027-02-12 18:00；建议 2027-01-15 里程碑前出粗剪。

## 3. 录制口径提醒

- 屏上主数字一律 42 板账；15 板 23,349 等旧数只作标注口径的历史对照。
- foreign SHORT 必须分源；禁用「零误报」「召回率 100%」「杜绝/唯一/全等价」。
- zynq 2,174 必须标注「成因未裁决」，不作开场、不凑结论。
