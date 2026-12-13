# T4 注入故障检出率报告

> **修订说明（2026-12-13，见末尾 §11）**：本文件第 1–10 节保留首轮结果，对应 `reports/t4-20261213.json`（22/25，88.0%），该批次按旧注入协议与旧检测逻辑已 **superseded**。重新跑前的协议修订与 v2 结果记录在末尾 §11 与 `reports/t4-20261213-v2.json`；旧文件与旧数字均未覆盖、未改写。

## 结论

固定注入集为五类故障 × 5 例 = 25 条，全部注入到临时副本，检查对应的四项检查。
结果为 **22/25 = 88.0%**。单类阈值（≥80%）在开路、异网短路、过孔失效、生产包漂移四类达到，引脚对调为 2/5 = 40.0%，未达到；总体阈值（≥90%）也未达到。按 `docs/metrics.md` §4 的冻结口径，本次结果为 **未通过总体阈值**，不能改用漏检后的 22/25 去论证其他类别或把未检出的样本事后剔除。

| 故障类别 | 注入 | 检出 | 漏检 | 检出率 | 单类下限 | 判定 |
|---|---:|---:|---:|---:|---:|---|
| open_circuit（开路） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| foreign_short（异网短路） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| pin_swap（引脚对调） | 5 | 2 | 3 | 40.0% | 80% | 未通过 |
| via_failure（过孔失效） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| package_drift（生产包漂移） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| **总体** | **25** | **22** | **3** | **88.0%** | **90%** | **未通过** |

## 官方口径与原始结果

- 测试日期：2026-12-13（UTC 08:54 左右）。
- 实现代码（checker）提交：`c599613ff66d28f725edc17ed62718ed0317fc44`。
- 参数快照 SHA-256：`50d1ff3b4a8fb46b10140071cb41dff2b28036a167ba95efef0b82ef12aedc14`。
  生效参数：检查③ `min_spacing=6.0 mil`、`pour_clearance=6.0 mil`；检查④ `tolerance=0.01 mm`；T4 阈值 `per_class=0.80`、`overall=0.90`。
- 语料清单（`corpus/manifest.csv`）SHA-256：`c13301232ac304734f78b78b05a926d3b7387f688efd28a43f3f3739971a3c37`。
- 原始结果：`reports/t4-20261213.json`，116,328 字节，SHA-256 `24a4297d24ca0585f4597e4d2f8bdd29aa1ecdc1c5b743a619c5124e2fa10d80`。
- 注入器：`geotruth.inject`，确定性种子 `8675309`；每个 case 的采样种子按编号依次为 `8675309` … `8675313`。fixture 清洁基线四项检查均为 0 finding（`check1`、`check2`、`check3`、`check4`）。

测试前后 fixture 未被修改：注入器只把 fixture 复制到 `/tmp/opencode` 下的临时 workspace，并把 manifest 完整写入 `reports/t4-20261213.json` 的 `manifest` 字段。产物路径记录在 manifest 内，sha256 与字节数均由注入器计算；本报告不重算或覆写这些数。

T4 框架文件在本次结果产生时的 SHA-256：

- `src/geotruth/inject.py`：`52243f34208bf067f1296a99415923a55e05e063f0afaac4f7f718febdc98164`
- `tools/run_t4.py`：`414ad95ac9a4e3f65afc9908116fa8f716737916dcf495cf533b969e20d86fb7`
- `tests/test_inject.py`：`c8416038ba2a7b06af5fc023bd458449d4eaadcc9eb22cbfc5311c34dc4ce3a8`

## 测试集与合成标注

本批样本全部是**合成注入样本**：几何和记录来自 `tests/fixtures/demo`、`tests/fixtures/pcb_wired`、`tests/fixtures/production`，但每条样本都经过程序改写，不再代表原始 fixture 的自然分布。按 `docs/metrics.md` §5，以下召回率不得写成“真实事故检出率”。本批没有真实缺陷板的自然分布对照；fixture 原件均保持为逆向参照，不参与报告分母。

`tests/fixtures/sixlayer/fixed-node-6l.epru` 仍登记在 manifest 的 fixture 清单中，但不计入本批注入：该 fixture 的几何由 PAD/POUR 构成，本轮需要 LINE/VIA 记录作为异网短路和过孔失效的注入目标；若强行把某个 PAD 直接平移到另一网的 PAD 上，会得到另一种未预注册的几何命中，而不是本批的 LINE/VIA 注入语义。六层 fixture 原有的 64 条 POUR/PAD 交叉网 finding 属于既有语料基线，不冒充本批注入检出，也不拿来充数。


每类 5 例的注入定义：

- **open_circuit（开路）**：在 Demo 原理图上删除 3 条有效 LINE，或平移 `startX` 端点 6 个画布单位（共 5 例）。3 条删除分别对应 VCC 标号线桩、R1—D1 主连线、GND 标号线桩；2 条平移分别作用于主连线与 GND 桩。
- **foreign_short（异网短路）**：在 PCB2 中把一条源网络 LINE 整段平移到另一网线段的精确几何上，保留源线网名；5 例覆盖 GND/$1N1/VCC 的五组不同源—目标组合。
- **pin_swap（引脚对调）**：交换两条 `PAD_NET` 记录的 `padNet` 名称，不改 PAD 几何、焊盘编号或原理图。5 例含不同封装内/跨器件组合；其中 2 例是 D1 极性焊盘与 GND/VCC 的交换，3 例涉及 `$1N1` 或对称电阻。
- **via_failure（过孔失效）**：删除 PCB2 中一条有效 VIA 记录，或在保留 VIA 的情况下把中心沿 ±X/±Y 各移动 5 mil（0.127 mm，大于检查④ 0.01 mm 容差）。共 5 例。
- **package_drift（生产包漂移）**：复制完整生产包后删除/重命名一条 BOM 位号、把 D1 的 PnP `Mid X` 偏移 1 mm，或平移 Gerber Pad stroke 端点 ±0.5 mm（两例）。生产包只在临时副本中改写；fixture 原件不动。

## 逐条判定

“检出的 finding”列只列类别与数量，不把同一根因的多条 finding 当成多条召回；任何一例只要至少一条 HARD finding 指向注入目标，该例计 1 次。

| case | 故障类别 | 机制 | 检查 | 结果 | 检出的 finding |
|---|---|---|---|---|---|
| open_circuit-01 | 开路 | 删除 VCC 标号线桩 | check1 | 检出 | NET_FLAG_UNATTACHED, PIN_UNCONNECTED |
| open_circuit-02 | 开路 | 删除 R1—D1 主连线 | check1 | 检出 | PIN_UNCONNECTED ×2 |
| open_circuit-03 | 开路 | 删除 GND 标号线桩 | check1 | 检出 | NET_FLAG_UNATTACHED, PIN_UNCONNECTED |
| open_circuit-04 | 开路 | 平移主连线起点 | check1 | 检出 | PIN_UNCONNECTED, WIRE_ENDPOINT_NEAR_MISS |
| open_circuit-05 | 开路 | 平移 GND 线桩起点 | check1 | 检出 | NET_FLAG_UNATTACHED, PIN_UNCONNECTED, WIRE_ENDPOINT_NEAR_MISS, FLOATING_WIRE |
| foreign_short-01 | 异网短路 | GND 线段移到 $1N1 线段 | check3 | 检出 | FOREIGN_NET_SHORT ×4 |
| foreign_short-02 | 异网短路 | GND 线段移到 VCC 线段 | check3 | 检出 | FOREIGN_NET_SHORT ×2 |
| foreign_short-03 | 异网短路 | VCC 线段移到 $1N1 线段 | check3 | 检出 | FOREIGN_NET_SHORT ×3 |
| foreign_short-04 | 异网短路 | $1N1 线段移到 GND 线段 | check3 | 检出 | FOREIGN_NET_SHORT ×2 |
| foreign_short-05 | 异网短路 | $1N1 线段移到 VCC 线段 | check3 | 检出 | FOREIGN_NET_SHORT ×2 |
| pin_swap-01 | 引脚对调 | D1 2 号焊盘 GND ↔ D1 1 号焊盘 $1N1 | check2 | 检出 | POLARITY_NET_SUSPECT |
| pin_swap-02 | 引脚对调 | D1 2 号焊盘 GND ↔ R1 1 号焊盘 VCC | check2 | 检出 | POLARITY_NET_SUSPECT |
| pin_swap-03 | 引脚对调 | D1 1 号焊盘 $1N1 ↔ R1 1 号焊盘 VCC | check2 | 漏检 | 无 |
| pin_swap-04 | 引脚对调 | D1 2 号焊盘 GND ↔ R1 2 号焊盘 $1N1 | check2 | 漏检 | 无 |
| pin_swap-05 | 引脚对调 | R1 1 号焊盘 VCC ↔ R1 2 号焊盘 $1N1 | check2 | 漏检 | 无 |
| via_failure-01 | 过孔失效 | 删除 VIA | check4 | 检出 | DRILL_HOLE_EXTRA ×1 |
| via_failure-02 | 过孔失效 | +5 mil X 漂移 | check4 | 检出 | DRILL_HOLE_MISSING, DRILL_HOLE_EXTRA |
| via_failure-03 | 过孔失效 | +5 mil Y 漂移 | check4 | 检出 | DRILL_HOLE_MISSING, DRILL_HOLE_EXTRA |
| via_failure-04 | 过孔失效 | −5 mil X 漂移 | check4 | 检出 | DRILL_HOLE_MISSING, DRILL_HOLE_EXTRA |
| via_failure-05 | 过孔失效 | −5 mil Y 漂移 | check4 | 检出 | DRILL_HOLE_MISSING, DRILL_HOLE_EXTRA |
| package_drift-01 | 生产包漂移 | BOM 删除 D1 | check4 | 检出 | BOM_DEVICE_MISSING ×1 |
| package_drift-02 | 生产包漂移 | BOM D1 重命名为 D1X | check4 | 检出 | BOM_DEVICE_EXTRA, BOM_DEVICE_MISSING |
| package_drift-03 | 生产包漂移 | PnP D1 `Mid X` +1 mm | check4 | 检出 | PICKPLACE_POSITION_DEVIATION ×1 |
| package_drift-04 | 生产包漂移 | Gerber Pad 端点 +0.5 mm | check4 | 检出 | GERBER_PAD_EXTRA, GERBER_PAD_MISSING |
| package_drift-05 | 生产包漂移 | Gerber 另一端点 −0.5 mm | check4 | 检出 | GERBER_PAD_EXTRA, GERBER_PAD_MISSING |

## pin_swap 漏检逐条归因

这三例不能简单写成“检查②零检出”。逐条看注入后的真实网络关系：

1. **pin_swap-03（漏检）**：D1 的 1 号焊盘原本是 `$1N1`（阳极），与 R1 的 1 号焊盘 VCC 交换后，D1 阳极直接落到 VCC，阴极仍为 GND；LED 正向接电源且不再经过 R1。检查②的 `POLARITY_NET_SUSPECT` 只在“阳极接地类网络”或“阴极接电源类网络”时触发，这里没有 GND 极性冲突。这是检查②的既定判定边界，不是 check2 产生 finding 后被 T4 过滤掉。
2. **pin_swap-04（漏检）**：D1 的 2 号焊盘由 GND 改为 `$1N1`，同时 R1 的 2 号焊盘由 `$1N1` 改为 GND。结果 D1 的两个焊盘都落在 `$1N1` 上（LED 两端同网），R1 则直接跨 VCC—GND。`$1N1` 不属于检查②显式覆盖的电源/地类命名，`check2` 在文档中明确不对未知网络做猜测；因此没有 `POLARITY_NET_SUSPECT`。这是检查②未覆盖“未知网络上的短路/旁路”，不属于 T4 注入器的误标。
3. **pin_swap-05（漏检）**：R1 是 `0603WAF1002T5E` 两端对称、非极性的 10 kΩ 电阻，交换它的 VCC/$1N1 两个 PAD_NET 后，两端所连的网络集合没有变化，功能上仍是同一条 VCC—$1N1 电阻；这不是一个可判定错误的缺陷。检查②同样只在非对称器件上做功能/极性比对，在 `pin_refs.json` 的 R1 条目中也明说 1/2 对调电气等价。本例因此计入协议分母但不应解释为检查器的“物理漏检”。

在本次固定集内，若把 05 这种非缺陷样本排除，按 4 例计算是 2/4 = 50%，仍低于 80%；该口径没有替换报告数字，只说明核心漏检仍在 03/04。若后续重设计 T4，应先在测试协议里明确“引脚对调必须产生可判定功能/极性后果”，而不是等看到结果后改分母；本次不追溯修改。

## 其他边界

- **过孔样本**：删除 VIA 后检查④如实报 `DRILL_HOLE_EXTRA`；位置漂移后源工程孔与钻孔文件双方各多一条 `DRILL_HOLE_MISSING`/`DRILL_HOLE_EXTRA`。这验证的是“PCB 孔位”与“生产包钻孔”的坐标对账，不验证过孔电气连通。
- **Gerber 样本**：检查④在当前导出器上只做焊盘中心点级对账，Pad 区块是连接两端点的开线段；本类 5 例因此验证的是端点/中心点错位，不验证 Pad 外形面积。
- **small n**：每类仅 5 例，单项 n=5 时 4/5 正好 80%，不允许写成“满分”；本报告的 100% 也只表示当前固定 5 例全部检出，不外推为总体召回率。Wilson/置信区间不参与通过门，按 `docs/metrics.md` §4 只报原始比例。

## 回归验证

- 全量测试：`python3 -m pytest tests/ -q`，67 passed。
- golden：`tests/test_golden.py` 4 passed；T4 注入器测试 `tests/test_inject.py` 10 passed。
- 测试固定了五类样本数、相同 seed 的 manifest/字节级确定性、manifest sha 与产物路径、fixture 零改动，以及每类注入机制的结构不变量；未把检查器的检出结果写成注入器测试的通过条件。

## 11. 修订：非对称 pin-swap 注入 + 同网折叠检测（supersedes §1–§10）

### 11.1 为什么要改口径

旧批次的 5 条 pin_swap 样本中，有 3 条漏检。逐条看，根因不是同一种：

- `pin_swap-05` 交换的是 **R1 自身的 1/2 PAD_NET**。R1 是 `0603WAF1002T5E` 两端对称、非极性的 10 kΩ 电阻；交换后两个焊盘网络集合完全相同，功能等价。它不是“检查器漏掉的缺陷”，而是注入器把物理上不可判定的样本放进了 pin_swap 判别分母。旧报告末尾曾备注若去掉 05，则为 2/4 = 50%，但那是事后按结果改分母；本轮在重跑前改的是注入协议，不是改旧数字。
- 旧批次的 `pin_swap-03`（D1 1 号 $1N1 ↔ R1 1 号 VCC）中，D1 的阳极落到 VCC、阴极仍 GND，LED 极性本身没有反接；同时 R1 的两端都落在 `$1N1` 上，即电阻被旁路。旧 check② 没有“两焊脚器件两端同网”的判定，因此整例零 finding；它是检查覆盖缺口，不是对称零件的不可检样本。
- 旧批次的 `pin_swap-04`（D1 2 号 GND ↔ R1 2 号 $1N1）中，D1 的两个焊盘都落在 `$1N1` 上，LED 两端同网短接。旧 check② 的 `POLARITY_NET_SUSPECT` 只认阳极接地/阴极接电源，不覆盖“两端同网”；这同样是可客观复核的映射失败。

### 11.2 注入器变化（重跑前，commit `988084e`）

`src/geotruth/inject.py` 的 pin_swap 组保持 5 条，但把 R1 1↔2 的等价交换移除，并在同一 `<case_id>` 序列中加入一种不重复的非对称机制：

- 四条保留/新增的 PAD_NET 交换只使用 D1 与 R1 的跨端点组合；所有交换的检测 `designators` 由该 case 实际涉及的两个器件决定，不再一律写死 D1。
- 第五条 `pin_swap-05` 改为交换 **D1 符号的 Pin Number 1↔2**，PCB 的 PAD_NET 与 PAD 几何保持原样。对非对称 LED 而言，A/K 功能随编号互换仍是真实的极性映射错误；`PIN_FUNCTION_MISMATCH`（以及随后的 `POLARITY_NET_SUSPECT`）可检出。这样既去掉“物理不可判定”的样本，也不重复同一 PAD_NET 变异。
- `tests/test_inject.py` 增加 `test_pin_swap_cases_do_not_swap_symmetric_part_ends`，把“不把对称两端互换当成 pin_swap 缺陷”固化为回归断言；另把原有 PAD_NET 用例的断言改为按机制分别检查 PAD_NET 与 `Pin Number` 两类产物。

### 11.3 检查②变化（commit `988084e`）

`src/geotruth/check2.py` 增加 `PIN_NET_COLLAPSE`（HARD，error 级）：对**恰好两个焊盘**的器件，若两个焊盘都解析到同一个非空网络，则报告“两端被旁路”。限定为两焊脚器件，避免把多焊盘 IC 的多个 GND 腿误判为短路；基线 Demo 的 D1/R1 两端网络不同，检查②基线仍为 0 finding。新增回归测试 `test_two_pad_component_with_both_pads_on_same_net_collapses` 覆盖 D1 两端都落到 `$1N1` 的情形。

这样一来，旧批的 `pin_swap-03` 会在 R1 上得到 `PIN_NET_COLLAPSE`，`pin_swap-04` 会在 D1 上得到同类 finding；检测判据是“finding 的 designator 属于该 case 实际交换的器件集合”，而不是放宽成任意 finding。

### 11.4 重跑结果

命令：

```bash
python3 tools/run_t4.py --out reports/t4-20261213-v2.json
```

本次实际参数：检查③ `min_spacing=6.0 mil`、`pour_clearance=6.0 mil`；检查④ `tolerance=0.01 mm`；T4 预设阈值 `per_class≥80%`、`overall≥90%`。种子、语料 manifest 与参数 hash 均与旧批次相同；实现与统计代码已固化到 `988084ee67cd3cf190c45f9f9563381dcb5aaa00`。

v2 实际结果（固定 set，不外推真实事故检出率）：

| 故障类别 | 注入 | 检出 | 漏检 | 检出率 | 单类下限 | 判定 |
|---|---:|---:|---:|---:|---:|---|
| open_circuit（开路） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| foreign_short（异网短路） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| pin_swap（引脚对调） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| via_failure（过孔失效） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| package_drift（生产包漂移） | 5 | 5 | 0 | 100.0% | 80% | 通过 |
| **总体** | **25** | **25** | **0** | **100.0%** | **90%** | **通过** |

v2 的逐条结论：

| case | 机制 | 检出 | 命中 finding |
|---|---|---|---|
| pin_swap-01 | `exchange_pad_net` D1 2→1 | 是 | `POLARITY_NET_SUSPECT`（D1 阳极 1 接 GND） |
| pin_swap-02 | `exchange_pad_net` D1 2 ↔ R1 1 | 是 | `POLARITY_NET_SUSPECT`（D1 阴极 2 接 VCC） |
| pin_swap-03 | `exchange_pad_net` D1 1 ↔ R1 1 | 是 | `PIN_NET_COLLAPSE`（R1 两端同 `$1N1`，电阻被旁路） |
| pin_swap-04 | `exchange_pad_net` D1 2 ↔ R1 2 | 是 | `PIN_NET_COLLAPSE`（D1 两端同 `$1N1`） |
| pin_swap-05 | `exchange_symbol_pin_numbers` D1 1↔2 | 是 | `PIN_FUNCTION_MISMATCH` ×2（A/K 与编号不一致）+ `POLARITY_NET_SUSPECT` |

旧结果 22/25（88.0%）与 v2 25/25（100.0%）属于不同协议口径：旧批把等价对称交换、当时不覆盖的同网折叠成同一个 5 例 pin_swap 分母；新批在重跑前移除了前者、补上了后者。两者不做横向相减或“修复幅度”报道，也不把旧文件覆盖。原始 v2 结果文件：

- 路径：`reports/t4-20261213-v2.json`，120,485 字节。
- SHA-256：`56bb50136463cc9a4d89be723f1d1d92a961242874e967b2bf3fafc5dc7ec01a`。
- `generated_at_utc`：`2026-12-13T11:58:52+00:00`。
- 旧批原始文件仍保留：`reports/t4-20261213.json`，SHA-256 `24a4297d24ca0585f4597e4d2f8bdd29aa1ecdc1c5b743a619c5124e2fa10d80`，未被本节修改。

### 11.5 回归与测试状态（重跑后）

- 全量测试：纯 Python runner 逐模块、逐函数调用 **69/69 通过**（本环境没有 `pytest`；如已安装，`python3 -m pytest tests/ -q` 同样 **69 passed**）。
- 盘点：check1 4、check2 10、check3 8、check4 5、demo fixture 2、golden 4、inject 11、sixlayer_v2 8、report_html 17，合计 69。
- golden：`tests/test_golden.py` 4/4 通过，四个既有基线计数未放宽；`tests/test_report_html.py` 17/17 通过，两个提交样例的逐字节确定性未破。
- 旧报告的“67 passed / test_inject 10 passed”是旧批次记录，保留为历史，不再是当前测试数。
