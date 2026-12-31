# 语料补容报告（30 → 36 板，2026-12-31）

用户令：补语料（6L 高速优先，其次 8L/射频）。本批新增 6 板，语料总量 36 板。迭代保持暂停，未派 ADS。

## 路线说明（如实点名）

1. 同扩语料批路线：GitHub 托管原始 EasyEDA Pro 工程（`.epro2`/`.epcb2`）+ 明确开源许可，经 GitHub 连接器 API 取原文件字节；OSHWHub 克隆需浏览器，不在本批范围。
2. 原件只存沙箱 scratch（`corpus-supplement/boards/`），不进公开仓；仓内只进 manifest 行与本报告。
3. SHA-256 为所取原始文件字节哈希；check3 输入为内含 PCB 成员抽取件（`.epcb2` 原件即输入）。
4. 层数以 LAYER 表启用铜层（TOP/BOTTOM/SIGNAL/PLANE，use=true）去重实测，6 块新板全部实测确认，不凭 README。
5. atrium-pod 工程内单一 PCB 成员含多板（双 6L HDI 岛 + 柔板 + 充电盒），按 loop0/xt60 合并口径计一统计单位，账面单列，不与单板直比量级。yoyo-usbpd-can 工程内单一 PCB 成员（6L 主板，README 称另含 4L 负载子板，成员内未拆分，合并口径同上点名）。

## 新板清单（6）

| board_id | 层 | 板型 | 许可 | 元素 | raw HARD | foreign | island | island_pour |
|---|---|---|---|---|---|---|---|---|
| ucb102-iepe-daq | 6 | 高速/仪器（双通道 IEPE 采集卡，24-bit ADC + 千兆以太网） | MIT | 7693 | 1204 | 83 | 1063 | 58 |
| yoyo-usbpd-can | 6 | 仪器（USB-PD + CAN 双总线分析仪，GD32F407） | MIT | 4902 | 2172 | 45 | 2002 | 125 |
| baram-ecat-som | 6 | 工控（EtherCAT 从站 SoM，HPM6E8Y BGA196，CAN-FD×4） | MIT | 3173 | 1841 | 0 | 1824 | 17 |
| atrium-pod | 6 | 射频/可穿戴（光学 pod，nRF52832 BLE + 芯片天线，多板合并） | CERN-OHL-S-2.0 | 15304 | 25971 | 247 | 24501 | 1223 |
| auroraos-clock | 6 | 射频/通用（STM32H743 + ESP32-S3 + CC1101，AI Agent 驱动布线） | Apache-2.0 | 12532 | 996 | 157 | 716 | 123 |
| fm30-transmitter | 4 | 射频（30MHz FM 发射机，分立 VCO + PA + 五阶 Pi 低通） | MIT | 779 | 19 | 0 | 6 | 13 |

层分布：新 6 = 4L×1 / 6L×5；总量 36 = 2L×10 / 4L×15 / 6L×10 / 8L×1。6L 由 5 补到 10，稀缺缓解；8L 仍仅 loop0 一块，本轮三路搜索未找到合格真 8L EasyEDA Pro 工程（唯一真 8L 为 KiCad 格式 h616-board，格式不符排除），如实记缺口。

## 分类账与 30 板基线对账（同法，默认阈值 6 mil）

| 口径 | 30 板基线（扩容报告） | 新 6 | 合计 36 |
|---|---|---|---|
| 元素 | 77,701 | 44,383 | 122,084 |
| findings | 79,727 | 85,265 | 164,992 |
| raw HARD | 45,547 | 32,203 | 77,750 |
| WARN（pour clearance assumed） | 34,180 | 23,062 | 57,242 |
| foreign_net_hard | 2,952 | 532 | 3,484 |
| island（multi_label_island_review） | 39,064 | 30,112 | 69,176 |
| island_pour（pour outline review） | 3,531 | 1,559 | 5,090 |
| foreign <4 mil / 4–6 mil | 343 / 2,609 | 197 / 335 | 540 / 2,944 |
| foreign-class SHORT（限定口径） | **0** | **0** | **0** |

1. **foreign-class SHORT 恒带限定**：上表 0 指 foreign 类（异网）HARD 中间距 ≤0 的 SHORT，36 板逐板均为 0；不等于全类 SHORT 为 0（island 类含同岛多标签接触，量级另计）。
2. 新板 island/raw 量级被 atrium-pod 多板合并主导（raw HARD 25,971 / 新 32,203）；剔除该块，新 5 板 raw HARD 6,232、foreign 285。阈值未动。
3. auroraos-clock 布线为 AI Agent 驱动嘉立创 EDA CLI 生成，未经实物打样，几何完整但来源与手工板不同，在此点名；其余新板均有 DRC/Gerber/打样迹象（ucb102 制造包 CI 校验、yoyo 已下单打样、baram 生产文件齐全、atrium 手工布线 DRC 0 errors、fm30 Gerber 可下单）。

## 许可与 IP 对齐（点名）

1. 新板许可：MIT ×4、CERN-OHL-S-2.0 ×1、Apache-2.0 ×1，全部公开原始文件 + 明确许可；原件不进公开仓，只进 manifest 元数据，不构成再分发。
2. 既有问题未解、继续点名：OSHWHub 官方板 GPL 3.0 与嘉立创平台 IP 条款对齐仍待核，语料内容复用进公开仓前须先闭合；本批 manifest-only 处置不扩大该敞口。

## 排除记录（节选）

1. 许可边界未收：xiangfeng681-lang/h618-devboard（6L H618，DDR3L/HDMI/千兆，高速成色最高）LICENSE 为 CC BY-NC-SA 4.0，含 NC 非开源许可，是否可用待拍板，本批未收。
2. 无许可排除：CadeXinyu/K26-CLIF-Carrier（Kria K26 PCIe x4/QSFP28 6L）、tangjkd927-byte/G10W1S（RTL8367S 千兆交换机 6L）、mrlimuzi/CUBE-10-Pro-GL3590（USB 3.2 工业集线器 6L）、GYD-418/esp32-p4c5-core-module（保留所有权利）。
3. 格式不合：Bogdan8266/h616-board（真 8L 但 KiCad）、ttttt29/USB3.0_HUB_VL817（旧 `.epro`）、mmame/nfcwhisper（旧 `.eprj2` 加密）。
4. 未布线/WIP：gridinwork 两块飞控（README 明示 routing not finished）；LFS 指针仓若干（131–132 B）排除。

## 残余

1. 8L 缺口未闭合：GitHub 公开池无合格真 8L EasyEDA Pro 工程；补齐需浏览器克隆 OSHWHub 官方板、放宽 KiCad 格式转换管线、或等合格池出现，均待拍板。
2. 多板合并工程（atrium-pod，及既有 loop0/xt60）账面量级不可与单板直比；后续可做按 PCB 文档拆分的统计单位。
3. 本提交 no push，按任务令待协调方同步。
