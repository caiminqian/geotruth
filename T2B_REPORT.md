# T2B 语料扩容报告（7 → 15 板）

- 日期：2026-12-18
- 范围：把 8 块立创官网开源板的 `.epru` 工程文件追加到本仓库已有 7 块真实板语料中；
  逐块运行 `check3` 默认参数取得原始基线，并更新 `docs/CORPUS_PLAN.md` 的扩张状态。
- 参数：`min_spacing=6.0 mil`、`pour_clearance=6.0 mil`（均为 `check3` 默认值，
  本轮没有为了某块板调阈值）。
- 交付：本报告、`corpus/manifest.csv`（15 行）、`docs/CORPUS_PLAN.md` 状态更新、
  本地 commit。工程原件不进入仓库，未执行 `git push`。

## 1. 结论摘要

8 块新增板已经解包、核验哈希并登记。逐块 `check3` 运行全部退出码 0，共得到：

- **29,319 个几何元素**；**18,224 条 finding**；其中 **8,036 条 raw HARD**、
  **10,188 条 WARN**。
- 8 块的 HARD 中，`foreign_net_hard`（几何接触或少于阈值的异网短路）共 **312 条**；
  8,036 - 312 = 7,724 条属于多标签铜岛审查或 POUR 外框审查类。
- 新增 8 块与既有 7 块合并后，raw HARD 为 **10,811**（2,775 + 8,036），
  `foreign_net_hard` 为 **501**。这不是“干净板”声明：HARD 是几何断言，
  不等同于已由 EDA DRC 或实物验证的制造缺陷，也不能直接当作假阳性率。

本轮没有发现作者页面、哈希或层数之间的矛盾。WARN 的数量很大，其中绝大多数是
`pour-clearance-assumed`（POUR 包络完整覆盖 PAD/VIA/LINE，并保留假定的
anti-pad 余量）；不能把这些 finding 简化成“已通过”或“可忽略”。

## 2. 来源与登记

8 块文件的具体字节沿用同一份本地提取结果：

| `board_id` | 本地文件 |
|---|---|
| `tiankongxing-screen` | `tiankongxing-screen-2L.epru` |
| `logicpi-z1` | `logicpi-z1-2L.epru` |
| `huangshanpai-sf32` | `huangshanpai-sf32-4L.epru` |
| `hengshanpai-d133` | `hengshanpai-d133-4L.epru` |
| `bk7258` | `bk7258-4L.epru` |
| `lushanpai-k230` | `lushanpai-k230-6L.epru` |
| `pix-esp32p4` | `pix-esp32p4-6L.epru` |
| `candis-esp32s31` | `candis-esp32s31-6L.epru` |

### 2.1 来源 URL

2026-12-18 逐条打开 `corpus/manifest.csv` 中 8 个 `source_url`，页面标题与板卡一一对应：

- `tiankongxing-screen`：立创「天空星-2.0寸屏幕扩展板」；
- `logicpi-z1`：立创「逻辑派FPGA-Z1开发板」；
- `huangshanpai-sf32`：立创「黄山派SF32LB52开发板」；
- `hengshanpai-d133`：立创「衡山派D133EBS开发板」；
- `bk7258`：立创「BK7258模组」；
- `lushanpai-k230`：立创「庐山派K230-CanMV开发板」；
- `pix-esp32p4`：立创「pix-esp32-p4」；
- `candis-esp32s31`：立创「Candis-ESP32S31开发板」。

8/8 均命中具体工程页，没有用站内搜索定位，因此本报告不设置“URL 未核验”标记。
页面会随版本更新，行尾无需把当日页面快照当作永久存档；可复核的来源仍然是
工程页本身与 manifest 中记录的 SHA-256。

### 2.2 哈希与层数

manifest 的 `sha256` 是最终 `.epru` 单文件字节，不是包含它的 `.epro2` 压缩包，
也不是解压目录快照。上传前的 8 个哈希已重新计算，与 manifest 逐行一致；表中
`layer_count` 也按 PCB 块的 `LAYER` 表重新核了，不是只按文件名后缀截取：

- 2 层：`LAYER` 中启用的 `TOP` / `BOTTOM`：
  `tiankongxing-screen`、`logicpi-z1`；
- 4 层：`TOP`、`BOTTOM` 加两个启用的 `SIGNAL` 层：
  `huangshanpai-sf32`（`GND2`、`SIG3`）、`hengshanpai-d133`（`GND2`、`VCC3`）、
  `bk7258`（`Inner1`、`Inner2`）；
- 6 层：`TOP`、`BOTTOM` 加四个启用的内层/平面层：
  `lushanpai-k230`（`GND2`、`SIG3`、`POWER4`、`GND5`）、
  `pix-esp32p4`（`Inner1`…`Inner4`）、
  `candis-esp32s31`（`02gnd`、`03sig`、`04power`、`05gnd`）。

LAYER 表里未启用的 `Inner5`…`Inner32` 占位记录不计入铜层数；换算前没有把它们
自动加成 32 层。同理，`COMPONENT_MODEL`、`SUBSTRATE` 等非铜图层也不计入。

## 3. 逐板基线

`elements` 是当前 `load_elements` 实际进入几何扫描的元素总数；`findings` 是
全部 finding；`HARD` 取 finding 的 `level`；`WARN` 取 `level="WARN"`。
`foreign_net_hard` 是 HARD 中 `disposition="foreign_net_hard"` 的条数，
即几何接触或低于 6 mil 的异网短路。`wall` 是单轮 CLI 端到端墙钟时间
（读取、解析、扫描、JSON 序列化，不含后续统计），只作一次性基线，不能当稳态
性能数字。

| `#` | `board_id` | 层 | 元素数 | 发现数 | raw HARD | WARN | foreign_net_hard | wall |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | `tiankongxing-screen` | 2 | 1,501 | 375 | 165 | 210 | 14 | 7.25 s |
| 2 | `logicpi-z1` | 2 | 1,875 | 595 | 213 | 382 | 13 | 16.84 s |
| 3 | `huangshanpai-sf32` | 4 | 3,069 | 3,074 | 2,007 | 1,067 | 71 | 25.13 s |
| 4 | `hengshanpai-d133` | 4 | 3,548 | 1,385 | 470 | 915 | 46 | 32.76 s |
| 5 | `bk7258` | 4 | 3,172 | 1,515 | 689 | 826 | 60 | 13.42 s |
| 6 | `lushanpai-k230` | 6 | 8,448 | 4,276 | 1,745 | 2,531 | 34 | 59.57 s |
| 7 | `pix-esp32p4` | 6 | 2,422 | 2,858 | 1,257 | 1,601 | 0 | 9.20 s |
| 8 | `candis-esp32s31` | 6 | 5,284 | 4,146 | 1,490 | 2,656 | 74 | 12.92 s |
| — | **合计** | — | **29,319** | **18,224** | **8,036** | **10,188** | **312** | — |

逐块耗时受本机负载影响，尤其 6 层的 `lushanpai-k230`；不同行之间不要拿 wall
直接做横向性能排序。它也不是重复运行后的中位数。

### 3.1 HARD 组成

八块的 `hard_downgrades` 均为 0：没有任何 HARD finding 被自动降级。
`dispositioned_hard` 与 raw HARD 逐块相等。WARN 的生成路径仍是既有的
POUR 完整包络 + anti-pad 余量假设；本轮没有为了压低 HARD 条数改写任何判定
规则。因此“WARN 10,188”只说明其中有 10,188 条落入该显式假设路径，不是
“已修复”或“已确认无问题”。

## 4. 与既有 7 块的合并口径

8 块的 raw HARD 合计 8,036；既有 7 块在 `HARD8_REPORT.md` 中的 raw HARD 为
2,775。合并后为 10,811，与本报告第 1 节一致。`foreign_net_hard` 的新增 312
与既有 189（501 - 312）相加得到 501；这是 finding 级计数，不是“短路板数”。
同一物理接触的相邻 PAD/线段可能产生多条 finding，合并数不能当成独立事故数。

同一份 15 块合并总计也记录在 `reports/corpus15-20261219.json`：既有 7 块
22,457 个元素、9,779 条 finding、7,004 条 WARN，与新增 8 块的 29,319 个元素、
18,224 条 finding、10,188 条 WARN 相加，得到 51,776 个元素、28,003 条 finding、
17,192 条 WARN；HARD 仍为 10,811。逐块 HARD 列数与那份全量汇总一致。

## 5. 来源许可

2026-12-18 的项目页注明（仍以各页面为准，本仓只登记 URL 与摘要，不复制原件）：

- GPL 3.0：`logicpi-z1`、`huangshanpai-sf32`、`lushanpai-k230`；
- CC BY-NC-SA 4.0：`tiankongxing-screen`、`bk7258`、`candis-esp32s31`；
- OpenAtom OHL 1.0：`hengshanpai-d133`；
- MIT License：`pix-esp32p4`。

因此这里不能把 8 块统一写成 GPL 3.0。`can download` 也不等于本仓库有再分发义务；
按 `corpus/README.md` 的约定，本仓库只保存来源、哈希与抓取日期，不提交工程原件。
许可证文本与页面版本可能变化，若后续做再分发或长期镜像，需要另行核对而不是沿用
本次的网页描述。

## 6. 限制

- 8 块的数值均取单次 `check3` 运行；JSON findings 的总条数与 HARD/WARN 的
  逐条分布会随几何/规则版本变化。后续若修改 `check3`，需要重新跑并区分
  “同语料新规则”与“旧基线”，不能只改报告数字。
- 数据来自公开工程包，没有对应 ULP/DRC 报告作为逐条 ground truth；HARD 是
  几何层面的“应复核”信号，不是最终缺陷判定。
- 六层样本放大了遍历成本；`lushanpai-k230` 的 59.57 s 单轮耗时不用于稳定性
  结论，后续补充重复性时应单独记录并说明规则版本。
