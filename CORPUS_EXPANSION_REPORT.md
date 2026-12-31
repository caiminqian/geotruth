# 语料扩容报告（15 → 30 板，2026-12-31）

用户令：暂停迭代优化，现在扩语料。本批新增 15 板，语料总量 30 板。

## 路线说明（如实点名）

1. 既有 15 板为 OSHWHub 官方 Pro 板克隆导出 `.epru`；本批执行者为通用子代理，无活浏览器，无法走克隆路线，改走 GitHub 托管的原始 EasyEDA Pro 工程（`.epro2`/`.epcb2`）+ 明确开源许可路线，经 GitHub 连接器 API 取原文件字节。此为路线适配，未经用户追认为长期语料政策。
2. 原件只存沙箱 scratch（`corpus-expansion/boards/`），不进公开仓；仓内只进 manifest 行（URL/协议/SHA-256/取数日期）与本报告，与既有口径一致。
3. SHA-256 为所取原始文件（`.epro2`/`.epcb2`）字节哈希；check3 输入为其内含 PCB 成员（`.epru`/`.epcb2`）抽取件。
4. 层数以 LAYER 表启用铜层（TOP/BOTTOM/SIGNAL/PLANE，use=true）去重实测，不凭文件名/README。
5. 多板一工程（loop0 四板、xt60 上下板）按 gd32e230 先例合并口径计一统计单位，账面单列注明，不与单板直接比量级。

## 新板清单（15）

| board_id | 层 | 板型 | 许可 | 元素 | raw HARD | foreign | island | island_pour |
|---|---|---|---|---|---|---|---|---|
| xt60-power-meter | 4 | 电源（XT60 功率计，上下板合并） | CERN-OHL-S-2.0 | 5122 | 8428 | 108 | 7618 | 702 |
| loop0-wristband | 8 | BLE 穿戴腕带（四板合并，含 rigid-flex 传感器板） | CERN-OHL-S-2.0 | 4190 | 10129 | 1 | 9484 | 644 |
| open-nvhs-bridge | 6 | 高速（NVLink 桥） | CERN-OHL-S-2.0 | 3136 | 32 | 20 | 10 | 2 |
| hydronode-lorawan | 4 | 射频 LoRaWAN | CERN-OHL-S-2.0 | 1699 | 198 | 16 | 156 | 26 |
| pm-nrf54l15 | 4 | 射频 BLE+LoRa（只取 Rev G） | CERN-OHL-S-2.0 | 1247 | 462 | 0 | 462 | 0 |
| esp32-h2-zigbee | 4 | 射频 Zigbee+电机驱动 | CERN-OHL-S-2.0 | 810 | 194 | 88 | 82 | 24 |
| esp32s3-usb-devboard | 2 | 通用 USB 开发板 | CERN-OHL-S-2.0 | 541 | 80 | 8 | 53 | 19 |
| thunder-linker | 4 | 高速 USB hub+MIPI DSI | CERN-OHL-P-2.0 | 2026 | 545 | 61 | 404 | 80 |
| mlrs-ground-station | 2 | 射频 433MHz LoRa 地面站 | CERN-OHL-P-2.0 | 1742 | 457 | 5 | 434 | 18 |
| daikin-zigbee-bridge | 2 | 射频 Zigbee 天线 keepout | MIT / hardware CERN-OHL-P-2.0 | 324 | 19 | 8 | 5 | 6 |
| zx66-keyboard-core | 2 | BLE 分体键盘核 | MIT | 2635 | 668 | 308 | 304 | 56 |
| drdro-power-hat | 4 | 电源 HAT（宽压入 5V+RS-485） | GPL-3.0 | 499 | 15 | 0 | 7 | 8 |
| openpowerlab-psu | 4 | 电源（模块化直流电源+V/I 监测） | GPL-3.0 | 694 | 116 | 26 | 69 | 21 |
| openemg-strap-fpc | 4* | 柔板 FPC（sEMG 表带电极软板） | MIT | 513 | 239 | 1 | 238 | 0 |
| bldc-driver-gen3 | 4 | 电机驱动（三相 BLDC） | MIT | 1262 | 423 | 39 | 359 | 25 |

层分布：新 15 = 2L×4 / 4L×9 / 6L×1 / 8L×1；总量 30 = 2L×10 / 4L×14 / 6L×5 / 8L×1。4L 偏重、6L 稀缺，如实记缺口。*openemg-strap-fpc README 称双层柔板，LAYER 表启用铜层实测 4（In1/In2 use=true），manifest 按实测口径记 4，差异在此点名。首版两块通用板（stm32f4-robot-main、infrabot-carrier-4l）已换出，换入柔板+电机驱动补板型。

## 分类账与 15 板基线对账（同法重算，默认阈值 6 mil）

| 口径 | 旧 15（2026-12-31 当前代码重算） | 新 15 | 合计 30 |
|---|---|---|---|
| 元素 | 51,261 | 26,440 | 77,701 |
| findings | 40,796 | 38,931 | 79,727 |
| raw HARD | 23,542 | 22,005 | 45,547 |
| WARN（pour clearance assumed） | 17,254 | 16,926 | 34,180 |
| foreign_net_hard | 2,263 | 689 | 2,952 |
| island（multi_label_island_review） | 19,379 | 19,685 | 39,064 |
| island_pour（pour outline review） | 1,900 | 1,631 | 3,531 |
| foreign <4 mil / 4–6 mil | 226 / 2,037 | 117 / 572 | 343 / 2,609 |
| foreign-class SHORT（限定口径） | **0** | **0** | **0** |

1. **foreign-class SHORT 恒带限定**：上表 0 指 foreign 类（异网）HARD 中间距 ≤0 的 SHORT，30 板逐板均为 0；不等于全类 SHORT 为 0（island 类含同岛多标签接触，量级另计）。
2. 口径漂移点名：旧账头条 raw HARD 23,349 / foreign 2,333 / island 19,149 / island_pour 1,867 为历史代码口径；本表旧 15 为当前代码同法重算（23,542 / 2,263 / 19,379 / 1,900），扩容对账只用同法数，不混口径。
3. 新板 foreign 密度显著低于官方板（689 vs 2,263，元素约为半），island 量级被两块多板合并工程主导（loop0+xt60 island 17,102 / 新 island 19,685）；剔除该两块，新 13 板 raw HARD 3,448、foreign 580。单板新板 HARD 多在 2–668，远低于官方 6L 板的数千——设计风格/pour 用法差异的真实多样性，非阈值调整（阈值未动）。

## 许可与 IP 对齐（点名）

1. 新板许可逐板见上表：CERN-OHL-S-2.0 ×7、CERN-OHL-P-2.0 ×2、MIT ×4（其一 hardware 另 CERN-OHL-P）、GPL-3.0 ×2。全部为公开原始文件+明确许可，满足 CORPUS_PLAN 纳入标准 1/2/5；原件不进公开仓，只进 manifest 元数据，不构成再分发。
2. 既有问题未解、继续点名：OSHWHub 官方板项目页 GPL 3.0 与嘉立创平台 IP 条款的对齐仍待核（LogicPI 页标 GPL 3.0），语料内容复用进公开仓前须先闭合此项；本批 manifest-only 处置不扩大该敞口。

## 排除记录（节选）

1. 无许可排除：HuiBaGe FOC、foggystar 键盘/FPC、mrlimuzi USB3.2 hub 6L、NRG24 柔性戒指、QueenCityCon LoRa 徽章等（几何对口但无许可）。
2. LFS 指针（约 131 B，非原件）排除：Hongshiits 电源/MiniFOC、gotthardp LoRaWAN、MC-XiaoHei、lovely-him 等。
3. 格式不合：ManThink/marsfactory 旧版 `.eprj2` 加密工程、espflight 旧版标准版 JSON、Mehdi-Ldj KiCad。
4. 未布线：ZhaoXingPeng/TinyBot32（MIT，PCB 元素 0，README 自述布线待做）不纳入。
5. 变体/备份不重复计：PM-nRF54L15 只取 Rev G 一份；esp32-h2-zigbee 只取正式件不取 backups。

## 残余

1. 6L 高速板仍稀缺（合格池仅 NVHS 一块；备选 PrashantHalai-212 6L 飞控 untested/WIP 未收）；下一步若要补，须浏览器克隆 OSHWHub 官方板或等合格 GitHub 池出现。
2. 多板合并工程（loop0/xt60）账面量级不可与单板直比；后续可做按 PCB 文档拆分的统计单位。
3. 本提交 no push，按任务令待协调方同步。
