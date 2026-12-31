# 语料补容报告二（36 → 40 板，2026-12-31）

用户令：补（优先 8L，其次 6L 高速与射频/电源缺口，目标 +4 板左右；h618-devboard 含 NC 不收）。本批新增 4 板，语料总量 40 板。迭代保持暂停，未派 ADS。

## 路线说明（如实点名）

1. 同前两批路线：GitHub 托管原始 EasyEDA Pro 工程（`.epro2`/`.epcb2`）+ 明确开源许可，经 GitHub 连接器 API 取原文件字节；OSHWHub 克隆需浏览器，不在本批范围。
2. 原件只存沙箱 scratch（`corpus-supplement2/boards/`），不进公开仓；仓内只进 manifest 行与本报告。
3. SHA-256 为所取原始文件字节哈希；check3 输入为内含 PCB 成员抽取件（`.epcb2` 原件即输入）。
4. 层数以 LAYER 表启用铜层（TOP/BOTTOM/SIGNAL/PLANE，use=true）去重实测，4 块新板全部实测确认（6/6/6/4），不凭 README。
5. openemg-dualboard 工程内单一 PCB 成员含双板（6L 主控 + 4L 采集），按 loop0/xt60/atrium 合并口径计一统计单位，层数记成员实测 6，账面单列，不与单板直比量级。

## 8L 缺口：未闭合（如实报空）

三路搜索（8L / 6L 高速 / 射频电源）中 8L 路覆盖 GitHub 仓库搜索、代码搜索（README/md，含叠层码 JLC08161H/JLC08101H）与公开搜索，逐仓核验约 35 个疑似仓，合格真 8L EasyEDA Pro 工程为 **0**：

1. 最接近两块真 8L 均无任何许可，按规则排除：ryule5158/RK3576（核心板+底板均八层，`.epro2` 文件完整，无 LICENSE、README 无许可提及）、Nopiskl/T527_MicroPC（8-layer high-speed，无 LICENSE）。
2. 其余排除：S5NC/EBYTE_ESP32-S3（8L 声明但无工程文件、WIP）、Bogdan8266/Nebula.io（仅旧 `.epro`、内层疑似空层）、DrKingSchultz69/Watch（loop0 镜像重复）；许可合格的真 8L 均为 KiCad 格式（如 yangbrea/zynq7035-hardware CERN-OHL-W、PabloSoage/kv260-ias2rf Apache-2.0），格式不符排除。
3. 结论：8L 档仍仅 loop0-wristband 一块。补齐路径三选一待拍板：联系 RK3576/T527 作者补 LICENSE 后收、浏览器克隆 OSHWHub 官方 8L 板、或放宽 KiCad 格式转换管线。

## 新板清单（4）

| board_id | 层 | 板型 | 许可 | 元素 | raw HARD | foreign | island | island_pour |
|---|---|---|---|---|---|---|---|---|
| pocketsdr-a24 | 6 | 射频/高速（ESP32-P4 载板 + RTL2832U SDR，USB 90Ω/RF 50Ω，JLC06161H-3313） | CERN-OHL-S-2.0 | 2003 | 102 | 0 | 64 | 38 |
| openemg-dualboard | 6 | 生物电采集（16ch sEMG，6L 主控+4L 采集双板合并） | MIT（仓）/CERN-OHL-S-2.0（硬件声明） | 4572 | 5214 | 202 | 4925 | 87 |
| optochess-v2-r12 | 6 | 工控载板（STM32F407，100×100 mm，r12 有 Gerber/BOM/DRC 记录） | MIT | 505 | 23 | 0 | 21 | 2 |
| bldc-esc-single | 4 | 电源/电机驱动（STM32G431+DRV8300 单通道 BLDC ESC） | MIT | 1465 | 1235 | 20 | 1139 | 76 |

层分布：新 4 = 4L×1 / 6L×3；总量 40 = 2L×10 / 4L×16 / 6L×13 / 8L×1。6L 高速严格口径本轮仅 pocketsdr-a24 一块合格（作者明示未打样、仅仿真核查、不可直接投板，语料可用在此标注）；openemg/optochess 为 6L 非高速补层数档，bldc-esc-single 补电源/电机驱动缺口。h618-devboard 按令未收。

## 分类账与 36 板基线对账（同法，默认阈值 6 mil）

| 口径 | 36 板基线（补容报告一） | 新 4 | 合计 40 |
|---|---|---|---|
| 元素 | 122,084 | 8,545 | 130,629 |
| findings | 164,992 | 11,580 | 176,572 |
| raw HARD | 77,750 | 6,574 | 84,324 |
| WARN（pour clearance assumed） | 57,242 | 5,006 | 62,248 |
| foreign_net_hard | 3,484 | 222 | 3,706 |
| island（multi_label_island_review） | 69,176 | 6,149 | 75,325 |
| island_pour（pour outline review） | 5,090 | 203 | 5,293 |
| foreign <4 mil / 4–6 mil | 540 / 2,944 | 91 / 131 | 631 / 3,075 |
| foreign-class SHORT（限定口径） | **0** | **0** | **0** |

1. **foreign-class SHORT 恒带限定**：上表 0 指 foreign 类（异网）HARD 中间距 ≤0 的 SHORT，40 板逐板均为 0；不等于全类 SHORT 为 0（island 类含同岛多标签接触，量级另计）。
2. 新板 raw/island 量级被 openemg-dualboard 双板合并主导（raw HARD 5,214 / 新 6,574）；剔除该块，新 3 板 raw HARD 1,360、foreign 20。阈值未动。
3. pocketsdr-a24 与 optochess-v2-r12 foreign 为 0：异网间距全部 ≥6 mil 或仅 island 类接触，与 6L 叠层阻抗控制设计风格一致，如实记。

## 许可与 IP 对齐（点名）

1. 新板许可：CERN-OHL-S-2.0 ×1、MIT ×3（openemg 仓级 MIT、硬件 CERN-OHL-S-2.0 声明并列点名），全部公开原始文件 + 明确许可；原件不进公开仓，只进 manifest 元数据，不构成再分发。
2. 既有问题未解、继续点名：OSHWHub 官方板 GPL 3.0 与嘉立创平台 IP 条款对齐仍待核，语料内容复用进公开仓前须先闭合；本批 manifest-only 处置不扩大该敞口。

## 排除记录（节选）

1. 8L 无许可：ryule5158/RK3576、Nopiskl/T527_MicroPC（见上节）；8L KiCad 格式排除若干。
2. 6L 高速无许可：alexthecat123/LisaFPGA（Artix-7+HDMI）、Henryma22/custom_fpga（XC7Z015）；NC 排除：mithro 五口千兆交换机（CC BY-NC-SA）、h618-devboard（按令不收）。
3. 射频/电源未布线：gridinwork LoRa 空中模块等（routing not finished）；无许可/许可不明确若干；LFS 指针仓排除。

## 残余

1. 8L 缺口未闭合，补齐路径三选一待拍板（作者补许可 / OSHWHub 浏览器克隆 / KiCad 转换管线）。
2. 多板合并工程（openemg-dualboard，及既有 loop0/xt60/atrium）账面量级不可与单板直比；后续可做按 PCB 文档拆分的统计单位。
3. 本提交 no push，按任务令待协调方同步。
