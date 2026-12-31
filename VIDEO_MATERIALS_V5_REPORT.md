# GeoTruth 视频素材备制与粗剪报告（v5，2026-12-31）

#嘉立创EDA AI生态热身赛

基线 `01b58cb`（脚本 v5），数字口径照 `docs/VIDEO_SCRIPT.md` v5 与 `docs/VIDEO_SHOTLIST.md`，迭代保持暂停，未动判定代码。素材与粗剪存仓外 `~/workspace/jlceda-ai-competition/video-materials-v5/`，大文件不进公开仓，本报告进仓。

## 粗剪产物（仓外）

- 30 秒剪辑版：`geotruth-v5-30s-roughcut.mp4`，30.02 秒，1920×1080，527,856 B。
- 3 分钟主片：`geotruth-v5-main-roughcut.mp4`，180.02 秒，1920×1080，3,268,095 B。
- 字幕：`geotruth-v5-30s.srt`、`geotruth-v5-main.srt`（屏上字幕已烧入画面，SRT 供发布平台挂载）。
- 配音：edge-tts zh-CN-XiaoxiaoNeural 占位，片尾屏标注「配音为 TTS 占位，待定声」；用户定声后重合成替换。

## 素材清单（仓外 video-materials-v5/）

| 素材 | 文件 | 来源/口径 |
|---|---|---|
| SHT40 事故版板图 | slides/01-sht40-accident-board.png | 夹具 .kicad_pcb 几何绘图（走线/焊盘按网着色，J1-1 3V3 焊盘红圈），非 3D 渲染，屏上已标注 |
| 终端画面（事故版） | slides/02-terminal-accident.png + terminal-sht40-accident.json | 本仓实跑 check3，raw_hard=2，SPACING_VIOLATION 3.937 mil + FOREIGN_NET_SHORT -15.7 mil，诚实边界小字必落 |
| SHT40 修复版板图+终端 | slides/03-sht40-fixed.png + terminal-sht40-fixed.json | 同命令实跑 raw_hard=0 |
| 片名/定位/话题 | slides/04-title.png | 一句话定位 + #嘉立创EDA AI生态热身赛 |
| 42 板分类账上屏图 | slides/05-ledger-42.png | raw HARD 105,062 = foreign 6,644 + island 93,126 + island_pour 5,293，分带 2,174/846/3,624，confirmed 口径句 |
| 分源限定 + zynq 板图 | slides/06-source-split-zynq.png | EasyEDA 40 板逐板 0 限定口径，KiCad zynq 2,174 成因未裁决，板图几何绘图 |
| 泳道/check1–4 四格 | slides/07-swimlane-checks.png | 两条正交口径示意 |
| 一条命令验板 | slides/08-one-command.png | README 入口形态 |
| T4/测试/复跑门 | slides/09-t4-tests.png | 25/25、1,331 函数、20 脚本全绿，只报原始计数 |
| 未覆盖清单 | slides/10-uncovered.png | 丝印/弧/pin_refs 4 条/KiCad 10 静默洞/zynq 未裁决/B1 |
| 收尾 | slides/11-closing.png | 仓库地址、话题、数据截止 2026-12-31 基线 1d41fe4、TTS 占位标注 |
| 分段配音 | audio/seg00–seg10.mp3 | TTS 占位，待用户定声 |
| 构建脚本 | build_materials.py、build_roughcut.py | 可复跑重生成全部素材与粗剪 |

## 核验

- check3 两命令本仓实跑断言通过：事故版 raw_hard=2、修复版 raw_hard=0。
- 粗剪抽帧核验（12 秒终端屏、65 秒分源屏）画面与字幕正常；ffprobe 1920×1080 + AAC。
- 禁用表述检查：字幕与构建脚本无「零误报」「召回率 100%」「杜绝」「全等价」；SHORT 只以分源限定口径出现。

## 缺口（粗剪到定版）

1. 配音定声：现 TTS 占位，用户定声音后重合成。
2. 板图为几何绘图非 3D 渲染；定版如需 EDA 3D 渲染图，另行导出替换 slides/01、03、06。
3. 终端为静态画面非动态录屏；定版可换真实录屏，命令与输出已备。
4. 节奏：旁白短于分段时长处留白较多（账面段 25 秒/旁白约 13 秒），定版可压缩分段或补镜头。
5. 标题/描述发布时照脚本 v5 首节原样使用，话题必带。锁版 2027-02-05，终交 2027-02-12 18:00。
