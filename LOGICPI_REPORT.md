# LogicPI FPGA G1 真板扫描报告

## 结论摘要

`check3`（检查③）在公开的六层 FPGA 开发板 `logicpi-fpga-g1.epru` 上完成一次
真实语料验收。本次修改没有降低阈值，也没有删除或改写既有发现：

- 修复前基线：11,261 个几何元素，5,431 条发现（HARD 3,996 / WARN 1,435）。
- 修复后：11,309 个几何元素，5,475 条发现（HARD 1,554 / WARN 3,921）。
- 对两份结果做逐条身份比对：基线 5,431 条全部保留，新增 44 条，且全部来自
  此前未参与判定的 `FILL` 记录；没有发现被静默丢弃或几何坐标被改写。
- LINE-POUR 的 2,683 条中，2,486 条在扣除线宽、保留至少 6 mil 余量后，
  由“几何接触”降为带 `pour-clearance-assumed` 标签的 WARN；其余 197 条
  仍然是 HARD（50 条完整落入但 keepout 余量不足，116 条未建立完整
  包络，31 条属于间距型 finding）。
- `PAD-PAD`（320 条）与 `LINE-PAD`（623 条）的几何事实保持不变；两者
  仍全部是 HARD。本次没有把“可能同属描边层/同一焊盘”等未经证实的语义
  差异当成自动豁免。
- 实测整次 CLI 扫描约 4.3 秒，满足“真实板形扫描 < 10 秒”的性能要求；
  新增语义回归 6 项、全量测试 86 项，均通过。

需要特别说明：POUR 记录表示“铺铜意图”，而不是编辑器 DRC/翻空之后的最终铜皮。
因此 `pour-clearance-assumed` 是一种保守的待复核标记，不等于“已确认没有短路”。
WARN 的存在也不表示可以忽略：它要求在编辑器 DRC/铜皮回读中抽查，而不是把
几何重叠直接视为安全。

## 1. 板子来源与登记

样本来自 OSHWHUB 的公开项目
`https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-luo-ji-pai-g1-kai-fa-ban`
（本次取数时 HTTP 200），下载日期为 2026-12-13。

| 项目 | 值 |
|---|---|
| 文件名 | `logicpi-fpga-g1.epru` |
| 大小 | 10,361,020 字节 |
| SHA-256 | `218850439c973d91f05481e552b0df372f444f3bd1cb91a48bb911b235d33ce7` |
| 层数 | 6 |
| 协议 | `https` |
| 取数日期 | `2026-12-13` |
| synthetic 标记 | `real` |

该记录已写入 `corpus/manifest.csv`：

```csv
logicpi-fpga-g1,6,https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-luo-ji-pai-g1-kai-fa-ban,https,218850439c973d91f05481e552b0df372f444f3bd1cb91a48bb911b235d33ce7,2026-12-13,real
```

原始 board 文件不进入仓库，只登记 URL、SHA-256、层数和 provenance；这样既保留
可复现的来源信息，也不把十 MB 的第三方文件提交进 Git。若后续需要复核，可由
URL 和哈希重新取回并逐字节比对。

board 的 6 个物理铜层由 source 中 PCB 块的 `LAYER` 记录（`TOP` /
`BOTTOM` / `SIGNAL`）推导，而不是按层号区间猜测。`layerId=12`（MULTI）是
通孔焊盘/贯穿过孔的多层选择位，不是第 12 层铜；对应的过孔仍按其几何圆柱覆盖
全部已知铜层。

## 2. 修复前基线

基线是在同一份文档上、关闭本次的 LINE 包络语义、FILL 几何参与与层元数据
展示时测得的可复现结果：

| 指标 | 基线 |
|---|---:|
| 几何元素 | 11,261 |
| 元素组成 | LINE 9,522；PAD 1,030；VIA 697；POUR 12 |
| findings 总数 | 5,431 |
| HARD | 3,996 |
| WARN | 1,435 |
| FOREIGN_NET_SHORT | 4,896 |
| SPACING_VIOLATION | 535 |

其中 HARD 的 3,996 条等于 3,461 条短路型 HARD 加 535 条间距型 HARD；
1,435 条 WARN 全部是短路型。按元素组合，基线发现为：

| 组合 | 数量 | 级别构成 |
|---|---:|---|
| LINE-POUR | 2,683 | 2,683 HARD |
| VIA-POUR | 1,220 | 143 HARD + 1,077 WARN |
| LINE-PAD | 623 | 623 HARD |
| POUR-PAD | 415 | 57 HARD + 358 WARN |
| PAD-PAD | 320 | 320 HARD |
| VIA-LINE | 114 | 114 HARD |
| VIA-PAD | 39 | 39 HARD |
| VIA-VIA | 9 | 9 HARD |
| POUR-POUR | 8 | 8 HARD |

这是同一份文件在旧判定口径下的结果，不是另一套 fixture 或替代版本。

## 3. 逐类审查与修复

### 3.1 LINE 在 POUR 内的铜包络

旧实现对 PAD/VIA 使用完整铜包络（圆半径 / 凸多边形），但对 LINE 判断
“完全落在 POUR 内”时没有把走线 `width` 从边界余量中扣除。真实 board 的
LINE 数量远大于 fixture（9,522 条），若仍按线中心距判“足够挖空”，容易把
一条宽线贴近铺铜边缘的接触误判为可豁免。

本次实现按 `Segment.width` 重算 containment margin：

- 线段两端都必须在 POUR 多边形内；
- 先求线段到 POUR 各条边的最小距离 `boundary`；
- 返回 `boundary - width / 2`；仅当该值不为负且
  `boundary - width / 2 + EPS >= pour_clearance` 时，才把接触降为 WARN。

因此：线心距边界 10 mil、线宽 4 mil 时，铜包络到边界剩 8 mil，6 mil
keepout 可以完整落在平面内，判 WARN；线宽改为 12 mil 时只剩 4 mil，
不足以容纳 6 mil keepout，仍为 HARD；线段越过 POUR 边界时不能建立
containment margin，按 HARD。相关回归测试：

- `test_fully_enclosed_line_with_keepout_margin_is_warn`
- `test_line_width_consumes_keepout_margin`
- `test_line_crossing_pour_boundary_stays_hard`

真实板结果：

| LINE-POUR 状态 | 数量 |
|---|---:|
| 线段完全位于 POUR 内且 margin ≥ 6 mil → WARN | 2,486 |
| 完全位于 POUR 内，margin < 6 mil → HARD | 50 |
| 未建立完整包络（边界切割 / 仅部分落入）→ HARD | 116 |
| 间距型发现（`d > 0`，不参与 keepout 判定）→ HARD | 31 |
| 合计 | 2,683 |

其中 116 条因未完整包络、50 条因 keepout 余量不足，合计 166 条接触型
保持 HARD；另加 31 条间距型。2,486 条降级后的
`containment_margin` 均不小于默认 `pour_clearance = 6.0 mil`，并带有
`pour-clearance-assumed` 标签。

### 3.2 FILL 的网络与铜层过滤

此前 `FILL` 被整体跳过，注释只说明“FILL 不承诺等价于电镀铜”。这避免了
“所有 FILL 都是铜皮”的错误假设，但也漏掉了有明确网络且落在真实铜层上的
明确填充。实际 board 中有 48 条可参与记录；空网名或落在非铜辅助层的
`FILL` 没有网络归属，或不属于可判断的物理铜图层。

本次处理规则：

1. `netName` 为空的 `FILL` 不进入几何图元；没有网络时无法判断是否异网。
2. `layerId` 必须落在 PCB 块 `LAYER` 表推导出的铜层集合（`TOP` /
   `BOTTOM` / `SIGNAL`）中；`50`/`51` 等辅助描画层不参与。
3. 路径必须能解析为至少 3 个点的闭合多边形；`ARC`/`CARC` 等曲线仍按
   既有保守口径截断，不把未采样的曲线猜成折线。

结果：48 条 FILL 记录参与判定，新增 44 条发现（全部 HARD）：

| 新组合 | 数量 | 说明 |
|---|---:|---|
| FILL-PAD | 36 | 填充区与异网焊盘：其中 28 条接触/重叠、8 条间距不足 |
| VIA-FILL | 6 | 填充区与异网过孔：6 条间距不足（3.97–5.69 mil） |
| POUR-FILL | 2 | 填充区与 POUR 宣布包络之间的直接接触 |
| 合计 | 44 | 30 条 FOREIGN_NET_SHORT + 14 条 SPACING_VIOLATION |

这些新增记录不属于旧基线的“重分类”：旧实现因 `FILL` 没有进入几何而
不存在这些 finding。FILL 的绘图样式或填充率不决定电气语义；有明确网络且
位于真实铜层的填充仍应进入几何检查。相反地，这次修复也没有把 FILL 与 POUR
视为完全等价——它们各自保留独立网络与包络，仍需按本文件的完整性规则判断。

### 3.3 VIA 的层信息与元数据

board 共有 705 条 `VIA` 记录；其中 697 条网络非空、直径为正并进入
`check3`。VIA 记录本身没有 `layerId`，因此 finding 的 `layer_a`（或
`layer_b`）对 VIA 持续为 `null`。本次没有强行猜测单一层：

- `layers_a` / `layers_b` 新增为该元素已知的全部铜层；
- 对 VIA，其覆盖集合来自 PCB 块的铜层集合；
- 判定时 `_layers_compatible` 仍接受 `None`（只在两侧都已知且无交集时跳过），
  不会因展示字段缺失而误杀真实异网关系。

board 上共有 1,388 条 finding 涉及 VIA（含 9 条 VIA-VIA，两侧均为 null；
其余为与 LINE/PAD/FILL 等组合）。因此“VIA finding 仍为 1,388”与“VIA 没有
单一 layerId”并不矛盾。需要区分的是：`layer_a`/`layer_b` 是源记录的显式层，
`layers_a`/`layers_b` 是已知覆盖层的集合；后者不是把“null”猜成某一层，
也不是把“所有层”伪造成单层数据。

### 3.4 未对 PAD-PAD / LINE-PAD 做批量降级

`LINE-PAD` 共 623 条（438 条接触型、185 条间距型），全部保持 HARD；
`PAD-PAD` 共 320 条（235 条接触型、85 条间距型），也全部保持 HARD。
它们是直接的异网几何事实，本次没有证据表明这些接触在编辑器中已被
anti-pad / 清除规则消除，因此不能仅因“相邻同类元素”而下调级别。

这也意味着本报告不会把“几何接触”“间距不足”“声明意图叠加”混成一个
WARN 池：只有 POUR 的完整 keepout 包络能够建立可解释性；其余冲突仍按
HARD 保留，等待后续 DRC/电镀数据确认。

## 4. 两批结果对照

| 指标 | 基线 | 修复后 |
|---|---:|---:|
| 几何元素 | 11,261 | 11,309 |
| 元素新增 | — | FILL 48 |
| findings 总数 | 5,431 | 5,475 |
| HARD | 3,996 | 1,554 |
| WARN | 1,435 | 3,921 |
| FOREIGN_NET_SHORT | 4,896 | 4,926 |
| SPACING_VIOLATION | 535 | 549 |
| `line_pour` WARN | 0 | 2,486 |
| `line_pour` HARD | 2,683 | 197 |
| FILL 相关发现 | 0（未入图元） | 44 |

数量对账：

- 未区分级别的发现量增加 44 条（5,431 → 5,475），正好等于新增 FILL
  相关条目。
- HARD 的净减少为 2,442：LINE-POUR 从 2,683 条 HARD 变为 197 条 HARD，
  净降 2,486；同时新增 44 条 FILL HARD。其余类型 HARD 数不变。
- WARN 的净增加为 2,486：LINE-POUR 从 0 条 WARN 变为 2,486 条，
  与对应的 HARD 降级一一对应。VIA-POUR 原有的 1,077 条 WARN、
  POUR-PAD 原有的 358 条 WARN 保持不变。
- 新增的 44 条中包含 14 条 SPACING_VIOLATION：其中 8 条来自 FILL-PAD、
  6 条来自 VIA-FILL；其余 30 条为接触型（FILL-PAD 28 条、POUR-FILL 2 条）。
  两批数据因此在总数、类别与逐条分级上均能闭合。
- 当前：4,926 条 FOREIGN_NET_SHORT = 1,005 条 HARD + 3,921 条 WARN；
  549 条 SPACING_VIOLATION 全部是 HARD，因此 HARD 合计为
  1,005 + 549 = 1,554。
  这几项总数与上游按元素类型聚合一致。

身份比对（同一坐标/primitive pair 级别）显示：基线 5,431 条全部可在新
结果中找到，新增恰好 44 条；没有用“改坐标”“改网络名”或降低阈值来消除
任何基线条目。

## 5. 性能与空间索引

旧实现的候选生成是全体元素两两比较，复杂度 O(n²)。在 board 的 11,261 个
元素上，移除测试覆写后的纯扫描约 199 秒，整次 CLI 更长。这个量级无法作为
日常验收工具使用。

本次加入粗筛双通道：

- 以 `max(1, threshold)` 为边长做统一包围盒网格；普通细走线按实际占用
  的单元入桶，只有覆盖超过 1,024 个单元的大面积多边形进入 `large` 列表；
- 查询每个元素时，只扫描它包围盒外扩 `threshold` 范围内的网格单元，
  并补上 `large` 元素；
- 候选表只负责“可能接近”的候选，最终距离仍由原有的线段-线段、
  圆-圆、圆-线段、点-多边形等精确几何计算给出；
- 没有候选进入判定，不会因为分桶而遗漏交叉或接触，也不会把候选的
  粗距离误当成最终 clearance。

实测整次 `geotruth check3` CLI 约 4.32 秒（包含解析与序列化），显著低于
10 秒目标。同一次前后结果的身份比对也确认候选表没有删除任何基线发现：
5,431 条基线身份全部命中，新增仅 44 条由 FILL 引起。

## 6. 测试与回归

- 新增 `tests/test_pour_semantics.py`（6 项）：完整包络余量、线宽扣除、
  POUR 边界切割、VIA 的圆形保守判断、FILL 的网络/铜层过滤，以及长走线
  跨多个网格单元仍能被索引到。
- 全量套件：`86 passed`（6 项新增语义回归均在其中，其余为既有 check3、
  golden fixture、KiCad、injection 与 report 回归测试）。
- `test_pour_semantics.py` 可单独运行：`python3 tests/test_pour_semantics.py`
  输出 `6 pour-semantics tests passed`。

## 7. 仍不能声称的边界

1. **POUR 不是最终铜皮。** source 没有最终 `POURED` 覆盖层，也没有本次
   语料可用的 antipad/fineness 表达；2,486 条 WARN 只是“在声明包络内存在
   足够空间”，不是“无短路”。
2. **FILL 的物理实现仍依赖网络和层。** 48 条中只有明确网络 + 真实铜层 +
   可解析路径的记录参与；空网或辅助描画层仍被排除，不能把这种排除写成
   “这些区域没有铜”。
3. **`PAD-PAD` / `LINE-PAD` 的 HARD 是几何断言。** 没有编辑器 DRC 或
   最终回读时，不把它们降成 WARN；后续若拿到可信 DRC，可以单独复核。
4. **VIA 仍没有单层 `layerId`。** `layers` 是覆盖集合，`null` 仍表示源
   记录未提供单层值，不能据此推断“只有一层”或“任意一层都可忽略”。
5. **LINE 无 `width` 字段时按 0 宽处理。** 这不会虚增铜包络；若后续
   source 保证提供宽度，再结合真实宽度收紧判断。
6. **路径曲线仍是保守折线/首环近似。** `ARC`/`CARC` 不在本次的无损
   范围内，相关多边形可能低估真实轮廓；这不影响本次实际矩形 POUR 的
   数值，但限制了把结论无条件推广到曲线密集板的范围。

## 8. 结论

`logicpi-fpga-g1.epru` 的验收结果说明：真实六层板的 `LINE-POUR`
大量落在可解释的 anti-pad 窗口内，修正线宽包络后绝大多数可以安全降级为
WARN；但同板的 PAD-PAD、LINE-PAD 与部分 LINE-POUR 仍保持 HARD。
新增 FILL 逻辑让 44 条此前不可见的几何关系重新进入检查，且没有篡改既有
基线。当前口径下仍是 1,554 条 HARD 断言，报告不会把它们隐藏成“全绿”，
也不会用 0 HARD 来替代对真实语料的可信性。
