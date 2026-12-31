# 语料补容报告三（KiCad 8L 路，40 → 42 板，2026-12-31）

用户令：8L 补齐 1+2 并行，本批为路 2（KiCad 8L 补池子、分源标注）；路 1（官方 8L 克隆）不在本批。新增 KiCad 源 2 板，语料总量 42 板。迭代保持暂停，未派 ADS，未改判定代码。

## 路线说明（如实点名）

1. GitHub 托管原始 `.kicad_pcb` + 明确开源许可，经 GitHub 连接器 API 取原文件字节；原件只存沙箱 scratch（`corpus-kicad8l/boards/`），不进公开仓；仓内只进 manifest 行与本报告。
2. 层数以文件 `(layers …)` 表铜层实测（F.Cu/In1.Cu–In6.Cu/B.Cu 共 8），不凭 README。
3. 判定走 check3 KiCad 直解析器（`parse_kicad_pcb` + 同一 check3 判定，默认阈值 6 mil / pour clearance 6 mil，阈值未动）。两板均无 netclass/pad/setup clearance 声明，`check_board` 与 `scan_elements(elements, 6, 6)` 等价，census 按此复用元素（yote 双路复跑逐字一致验证）。
4. **分源记账**：KiCad 源与 EasyEDA 源（既有 40 板）分开列账，下表合计仅为算术和，不混口径；两源元素构造不同（KiCad 轨迹/zone fill 多边形 vs EasyEDA 记录），量级不可直接横比。

## 新板清单（2，KiCad 源）

| board_id | 层（实测） | 板型 | 许可 | 格式 | 元素 | raw HARD | foreign | island | island_pour |
|---|---|---|---|---|---|---|---|---|---|
| yote | 8 | 听觉实验板（ninjasource/yote） | GPL-3.0 | KiCad 8（version 20240108） | 1,591 | 2,374 | 146 | 2,228 | 0 |
| zynq-som-7020 | 8 | Zynq-7020 FPGA SoM（pinguz97/Zynq-SoM，叠层 JLC08121H-1080A） | CERN-OHL-S-2.0 | KiCad 9（version 20241229） | 29,280 | 18,364 | 2,792 | 15,573 | 0 |

层分布：EasyEDA 源 40 = 2L×10 / 4L×16 / 6L×13 / 8L×1；KiCad 源 2 = 8L×2；总量 42 = 2L×10 / 4L×16 / 6L×13 / **8L×3**。8L 档由 1 补到 3（路 1 官方克隆未计）。

## 分类账（分源，默认阈值 6 mil）

| 口径 | EasyEDA 源 40 板基线 | KiCad 源新 2 | 合计 42（算术和） |
|---|---|---|---|
| 元素 | 130,629 | 30,871 | 161,500 |
| findings | 176,572 | 20,739 | 197,311 |
| raw HARD | 84,324 | 20,738 | 105,062 |
| WARN（pour clearance assumed） | 62,248 | 1 | 62,249 |
| foreign_net_hard | 3,706 | 2,938 | 6,644 |
| island（multi_label_island_review） | 75,325 | 17,801 | 93,126 |
| island_pour（pour outline review） | 5,293 | 0 | 5,293 |
| foreign SHORT / <4 mil / 4–6 mil | **0** / 631 / 3,075 | **2,174** / 215 / 549 | 2,174 / 846 / 3,624 |

1. **foreign-class SHORT 恒带限定，且 KiCad 源不为零**：EasyEDA 源 40 板 foreign 类（异网）HARD 中间距 ≤0 的 SHORT 逐板为 0（分带和 = foreign 总数佐证），该结论不变；KiCad 源 zynq-som-7020 实测 foreign SHORT **2,174**（yote 为 0）。合并口径下 foreign-class SHORT=0 **不再成立**，后续引用必须分源：EasyEDA 源 =0（限定口径），KiCad 源 =2,174。成因未裁决（密集 DDR/BGA 逃逸的轨迹包络口径、zone fill 接触、或设计本身 DRC 问题均有可能），迭代暂停期间不改判定、不调阈值，留待恢复迭代后专项核查。
2. census 脚本 `foreign_class_short` 字段恒 0 为脚本 bug（disposition 只写在 finding.detail、脚本读属性），本报告以 `summarize_spacing_bands` 的 `foreign_short` 为准；前两批报告的 0 经分带和复核成立，不受影响。
3. zynq-som-7020 census 墙钟 3,456 s（元素 29,280，scan + island 标注为主要成本），yote 34 s；KiCad 大板判定成本显著高于 EasyEDA 同量级板，记为性能残余。

## 格式兼容性发现（点名，未修）

1. **KiCad 10 网名格式静默零元素**：version 20260206 文件的 `(net "GND")` 为网名字符串、无数字 net id 与 net 表，现解析器 traces/vias 全丢弃。实测 BerkeleyLab/Zest（CERN-OHL-1.2，8L）：pads 1,846、traces 0、vias 0、elements **0**、findings 0——静默假绿形态，披露计数在场（trace_net_unknown 6,024 等）但判定面为零。同格式排除：PabloSoage/kv260-ias2rf（Apache-2.0）、Bogdan8266/h616-board（CERN-OHL-P-2.0）、y-suyama/FlexLogicMini_EVB（BSD-3-Clause）。迭代恢复后应优先修网名格式或对零元素大文件硬报错。
2. 旧格式排除：juliancoy/zynqPCB（MIT，version 20171130，module 格式 pads 0、铜层自定义名）、daveshah1/openMixR mainboard（MIT，version 4，pads 0）。
3. yangbrea/zynq7035-hardware carrier 板为 4 层（SoM 板 8 层未取），勿混入。
4. CK20000/h743-flight-controller（CERN-OHL-S-2.0，KiCad 9，8L 实测）census 未完成：795 个 zone 的 fill 多边形使元素构造超长（>7 min 未出元素），本批未收，留作备选。

## 许可与 IP 对齐（点名）

1. 新板许可：GPL-3.0 ×1（yote，copyleft，语料再分发须注意传染性）、CERN-OHL-S-2.0 ×1；原件不进公开仓，只进 manifest 元数据，不构成再分发。
2. 既有问题未解、继续点名：OSHWHub 官方板 GPL 3.0 与嘉立创平台 IP 条款对齐仍待核；本批 manifest-only 处置不扩大该敞口。

## 残余

1. KiCad 源 foreign SHORT 2,174 成因未裁决；KiCad 10 网名格式静默零元素未修——均待迭代恢复后处理，暂停期间只点名。
2. 路 1（官方 8L 克隆）不在本批，8L 总量以路 1 落地后为准。
3. 本提交 no push，按任务令待协调方同步。
