# LogicPI FPGA G1 真板扫描 · 第二轮残余归因

> **第三轮更新（2026-12-14）**：同一语料继续核对后，HARD 从 1,389 降到
> **1,346**（−43）。完整的第三轮取证、修复与残余清单见 `LOGICPI3_REPORT.md`；
> 本页下文继续保留第二轮的原始数字与推演，作为前一轮的历史档案。

## 结论摘要

在 `LOGICPI_REPORT.md`（上一份 G1 验收报告）所用的同一份语料
`logicpi-fpga-g1.epru`（SHA-256
`218850439c973d91f05481e552b0df372f444f3bd1cb91a48bb911b235d33ce7`）
上，完成了一轮“残余 HARD 逐类归因 + 可证明的语义修复”。

| 指标 | 第一轮报告 | 本轮修复后 |
|---|---:|---:|
| 几何元素 | 11,309 | 11,309（不变） |
| findings 总数 | 5,475 | 5,310（−165） |
| **HARD** | **1,554** | **1,389（−165）** |
| WARN | 3,921 | 3,921（不变） |
| FOREIGN_NET_SHORT | 4,926 | 4,754 |
| SPACING_VIOLATION | 549 | 556 |

没有降低任何阈值，没有合并网络名，也没有删除任何发现。165 条减少全部来自
一个可证明的焊盘外形建模错误：修复前把 `PAD` 记录的 `relativeAngle` 当作绝对
旋转累加到了 `padAngle` 上；该字段在同一封装内与 `null` 并存，而两者在
各自焊盘上的宽高完全相同。修正后，PAD-PAD 与 LINE-PAD 中由这部分“虚假
旋转”造成的重叠消失。真实的几何断言仍全部保留：**1,389 条 HARD 是本轮
可复现、可逐条解释的残余，不是把任何条目降级或豁免掉的结果。**

## 1. 本轮改了什么

### 1.1 `relativeAngle` 不是绝对旋转

`PAD` 的外形应由 `defaultPad.width` / `defaultPad.height` 表示，再加上
`padAngle`。源文件里至少同时存在以下两种写法：

- 同一封装的部分焊盘 `relativeAngle = null`；
- 同一封装的其他焊盘 `relativeAngle = 90`，但宽高字段完全相同（例如
  `width=19.685, height=47.244`）。

在全板 34 个铜层（`LAYER` 表中 `TOP / BOTTOM / SIGNAL`）共 783 条
`PAD` 中，有 140 条带非零 `relativeAngle`，其中 100 条的矩形宽高不等。取
一个真实连接器封装为例：10 脚、0.5 mm 斐距（19.685 mil）的脚垫为
`width=7.874, height=26.181`（垂直长条）。旧实现把 `relativeAngle=90` 再加到
`padAngle=0` 上，旋转后变成 **26.181 mil 宽、7.874 mil 高**，比 19.685 mil
的间距还宽，于是相邻焊盘必然“接触”。这是几何上不可能存在的读数：真实焊盘
的宽度在前后两条记录中保持不变，不应因这一字段变宽。

本轮把 `angle` 收敛为 `padAngle` 本身，`relativeAngle` 不再参与旋转：

```python
# src/geotruth/check3.py
angle=_float(body.get("padAngle")),   # absolute pad rotation only
```

注意这不是“忽略数据”，而是把该字段从“旋转角”的错误用途中移除；它可能在
另一点语义上记录相对/镜像信息，但不是 PAD 几何的绝对旋转角。

### 1.2 变异测试守门

新增 `tests/test_pad_geometry.py`（3 项），覆盖：

- 两只 `width=7.874`、`height=30`、间距 19.685 的相邻焊盘，`relativeAngle=90`；
  修复后不应产生任何 `FOREIGN_NET_SHORT`。恢复旧的“`padAngle +
  relativeAngle`”实现时，这条测试会失败（已实测），因此该修复有回归门；
- `padAngle=90` 单独生效（10×30 → 30×10），防止以后误把两个角度字段都丢掉；
- `padAngle=90 + relativeAngle=90` 仍为 90°，不会退化成 180°。

变异验证方式：把同一文件临时改回旧表达式
`_float(body.get("padAngle")) + _float(body.get("relativeAngle"))` 后运行
`python3 tests/test_pad_geometry.py`，第一条用例立即失败。实际执行过，退出码
为 1。修复版下 3 项全部通过。

### 1.3 复现、脚本与样例

- 扫描命令：`PYTHONPATH=src python3 -m geotruth.cli check3
  /home/hatch/workspace/jlceda-ai-competition/corpus-files/logicpi-fpga-g1.epru`
  （默认 `--min-spacing 6`、`--pour-clearance 6`）。
- 完整 CLI 扫描约 3.4 秒，仍满足 < 10 秒要求。
- `reports/sample-demo.html` 因为示例板两枚
  `relativeAngle=90` 的 PAD 轮廓改变而重新生成以保持“样例与当前代码可复现”
  测试通过（测试 `test_committed_samples_reproducible`）。`sample-sixlayer.html`
  不受影响；其余 golden 样本零改动。
- 每轮扫描的完整原始输出未入库；本报告的数量与 `reports/logicpi2-residual-hards.json`
  均由同一份 `check3` JSON 生成。
- 残余列表：`reports/logicpi2-residual-hards.json`（1,389 条 HARD 的完整
  detail，外加按组合分组的汇总）。

## 2. 结果对账

### 2.1 分级前后

- HARD 减少 165 条，全部来自以下组合（左列修复前、右列修复后）：

| 元素组合 | 修复前 | 修复后 | 减少 |
|---|---:|---:|---:|
| PAD-PAD | 320 | 224 | −96 |
| LINE-PAD | 623 | 565 | −58 |
| FILL-PAD | 36 | 31 | −5 |
| VIA-PAD | 39 | 35 | −4 |
| POUR-PAD | 57 | 55 | −2 |
| 其余 7 类（LINE-POUR、VIA-POUR、VIA-LINE、VIA-VIA、POUR-POUR、VIA-FILL、POUR-FILL） | 479 | 479 | 0 |
| 合计 | **1,554** | **1,389** | **−165** |

- WARN 全部是 POUR 假定 keepout 兜底类，不受 `relativeAngle` 影响：仍 2,486
  条 LINE-POUR + 1,077 条 VIA-POUR + 358 条 POUR-PAD = **3,921**。
- 发现总数 5,475 → 5,310；其中 1,389 HARD + 3,921 WARN。
  SPACING_VIOLATION 549 → 556 也是同一阈值下按修复后的焊盘轮廓重算
  的结果，不是新增阈值或放宽规则。

### 2.2 元素数量

元素没有增减：`VIA 697 + LINE 9,522 + POUR 12 + FILL 48 + PAD 1,030 =
11,309`。修复只改变几何外形，不改变元素集合；没有因为“减少发现”而丢弃任何
记录。`LINE` 的 `0` 宽、`a == b` 等原有过滤规则保持不变。

## 3. 残余 HARD 逐类归因

下表是同一轮 CLI 的完整 HARD 分布。contact 指最小距离 ≤ 0（接触/重叠）；
spacing 指 `0 < d < 6.0` mil（当前 `min_spacing`）。二者都是同一套
`FOREIGN_NET_SHORT` / `SPACING_VIOLATION` 判定规则的结果，不存在第二套
容差。

| 组合 | HARD | contact | spacing | 主要层 | 说明 |
|---|---:|---:|---:|---|---|
| LINE-PAD | 565 | 372 | 193 | 507 条含 layer 1；另 64 条线与多层通孔焊盘同层 | 线端/线身压在异网焊盘；372 条与大尺寸电镀孔焊盘直接重叠，193 条同层小于 6 mil |
| PAD-PAD | 224 | 139 | 85 | 190 条 layer 1 同层；34 条两侧均为全层通孔 | 两个不同器件焊盘的几何关系；139 条为零/负最小距离，85 条为正距离 |
| LINE-POUR | 197 | 166 | 31 | layer 16×82，17×52，1×31，2×18，18×14 | 166 条包络相交且无完整 keepout 余量（容差无法拿出完整 anti-pad）；31 条为 `0 < d < 6` 且不参与包络判定 |
| VIA-POUR | 143 | 84 | 59 | 81 条在 layer 18；其余约 12–13 条在 layer 1/2/15/16/17 | 通孔铜柱为全层覆盖；层兼容按完整覆盖集合求交，交叠即为真实异网几何关系 |
| VIA-LINE | 114 | 0 | 114 | 全部 VIA 覆盖全部 34 层，单线任一层均可能同层 | 114 条全部是 `5.995 ≤ d < 6.0 mil` 的临界间距，全部成立但其中没有一条是接触 |
| POUR-PAD | 55 | 36 | 19 | 30 条 layer18，15 条 layer1 | 36 条相交；其余为 keepout 余量不足的真实间距 |
| VIA-PAD | 35 | 4 | 31 | 31 条 VIA 均为贯穿全层的通孔 | 4 条接触，其余 31 条为 4.9–5.95 mil 的间距 |
| FILL-PAD | 31 | 24 | 7 | 全部 layer 1 | `FILL` 记录带明确网络且在真实铜层；`isBridgingCopper=false`，但 `fillStyle=SOLID` 且存在 `netName`，按实心铜面参与判定 |
| VIA-VIA | 9 | 0 | 9 | 同一全层 VIA 覆盖集合 | 4.0–5.326 mil，全部为间距型，无接触 |
| POUR-POUR | 8 | 6 | 2 | 7 条 layer18 + 1 条 layer17 | 不同网络的可声明平面直接相交（如 GND/VTT_DRAM、+3.3V/+5V_IN） |
| VIA-FILL | 6 | 0 | 6 | 全部通过 FILL 的真实铜层 | 3.97–5.65 mil，均为间距型 |
| POUR-FILL | 2 | 2 | 0 | layer 1、layer 2 各 1 条 | 两条直接接触，netName 为 GND vs +5V_IN / VTT_DRAM |

合计 `372+139+166+84+0+36+4+24+0+6+0+2 = 833` 条接触型，
`193+85+31+59+114+19+31+7+9+2+6+0 = 556` 条间距型，
合计 **1,389**。

## 4. 对任务清单中各项“残余来源”的判定

### 4.1 焊盘形状（矩形 / 圆形 / 异形）

- **矩形**：已按 `defaultPad.width/height` 建立四边形，`padAngle` 控制绝对
  旋转；本轮修复的正是同一问题中的角度累加错误。
- **圆形**：宽高相差 < 1e-6 的 `ELLIPSE`（以及 `ROUND`）按圆处理；不同圆
  间使用几何距离。这部分没有发现可改的地方。
- **非圆椭圆、OVAL/胶囊形、POLYGON**：局部 `padType` 为 `OVAL`（64 条）或
  `POLYGON`（4 条），当前按“不猜外形”原则不生成铜几何；因此它们不会在
  本表里制造额外的 HARD，反而是潜在漏报。没有用矩形外接或内切圆替代。

### 4.2 同一封装内的焊盘

残余中**不存在同一器件实例（component id）内两个焊脚之间的接触**。有 3
对案例共享同一 footprint 定义，但两侧的 component id 不同，属于两块实际放置
在板上的器件；它们的焊盘几何确实相交，不是单个封装内部“两个脚并网”。

### 4.3 FILL / 描边层元素

48 条 `FILL` 在参与判定前已过滤：必须 `netName` 非空、`layerId` 在 PCB 块
的铜层集合中、路径能闭合为多边形。本谱系的 FILL 层为 1、2、16、17；没有
任何 FILL 落在 `50/51` 描边/浮动层，也没有把 `POLY` 丝印误当铜皮。FILL 的
31 条 HARD 是“明确网络的实心铜面”与异网焊盘的真实关系，不是层选择错误。

### 4.4 差分对、测试点、机械孔/槽

- 差分对：当前 `PAD_NET` / `LINE` 网络名不存在大小写、空白或常见别名重复
  （已做 canonicalization 比对，0 条同名不同键）。因此出现的 P/N 相邻属于
  两个不同网络；本轮没有证据把它们合并或豁免。
- 测试点：测试点焊盘按普通 PAD 参与几何；没有把“测试点”当作可豁免网络，
  也没有用测试点单独降级。少数测试点相关条目属于普通接触/间距。
- 机械孔/槽：非电镀安装孔（`plated=false`）不生成铜，已排除；电镀多层孔
  保留为全层铜柱。要说明：当前实现仍把孔当作不挖洞处理（沿用轮 1 的保守
  口径），因此穿过大孔空洞但未触及圆环的真金属仍可能被保守报为接触。本轮
  没有声称未来可直接降低这些条目；如要建模“铜环减去孔”根需新的空心图元，
  而不是调阈值。

### 4.5 层映射

- 铜层只来自 PCB 块中 `LAYER` 的 `TOP`/`BOTTOM`/`SIGNAL`：本谱系为
  `1, 2, 15..46`（34 个铜层），未使用“1..N 连续号”假设。
- `layerId=12 (MULTI)` 不参与同层比较；`plated=True` 的 `layerId=12` 按覆盖
  的全部铜层处理。多层通孔的 `layers` 显式给出完整集合，单层 SMD/矩形焊盘
  仍按单层记录比较，因此不会因为 `12 != 15` 而跳过真实的层内相交。
- `LAYER_PHYS` / 介质层（361–365）只用于解释叠层，不进入几何。因此层号空间
  和叠层说明各自独立；本轮未把 `LAYER_PHYS` 当作铜网。

## 5. 为什么没有把剩下的 HARD 继续降级

本轮唯一一处可证伪、可机械修复的系统性几何缺陷是 `relativeAngle`；修复后
剩余 1,389 条里没有继续发现同形的系统性假阳性。逐条抽查显示：

- LINE-PAD / PAD-PAD 的接触大多落在大尺寸电镀孔焊盘、高密度连接器焊盘或
  两个实际器件焊盘的真实重叠区域；
- 有 31 条 VIA-LINE 的最小距离在 `5.995–6.0` mil，它们是“刚过阈值”，但
  严格低于 6.0，不能在不改阈值的前提下降级；
- 31 条 FILL-PAD 中 FILL 不是 `POUR` 占位符，而是实心填充；
- 没有任何发现通过删除/合并网络名、只改变 `relativeAngle`（坏路径）或
  放宽 `EPS` 消失。

因此本轮没有新增 `level='WARN'` 路径；所有 1,389 条仍是 HARD，报告中逐类
列出它们。

## 6. 测试与回归

| 模块 | 结果 |
|---|---|
| test_check1 / test_check2 / test_check3 / test_check4 | 4 + 10 + 8 + 5 = 27 passed |
| test_demo_fixture / test_golden | 2 + 4 = 6 passed |
| test_inject / test_kicad / test_sixlayer_v2 | 11 + 11 + 8 = 30 passed |
| test_pour_semantics / test_report_html / test_pad_geometry | 6 + 17 + 3 = 26 passed |

合计 **89 passed, 0 failed**（原 86 + 新增 3 项 PAD 几何测试）。沙箱没有
`pytest`，采用仓库自带的逐模块纯 Python runner 执行（每个模块都有
`if __name__ == "__main__"` 入口）。`test_golden` 的 golden 快照未改；
`reports/sample-demo.html` 是唯一因元素轮廓变化而重生的可再生产样例。
变异测试如上节所述，恢复旧行为后由 `test_pad_geometry.py` 立即失败。

## 7. 仍未覆盖 / 下一步

1. 铜环减孔：把大孔/长孔从 PAD 的多边形中扣掉后，可消除部分“线穿过大
   孔却未碰圆环”的保守报告。当前轮不做，因为现有 `Circle`/`Polygon` 没有
   空心表示，需要引入环形/多边形差集；先做可能同时引入新的相邻外接问题。
2. `OVAL` / `POLYGON` 焊盘：64 条椭圆胶囊 + 4 条多边形焊盘仍按
   “未建模”跳过；若升级到真实轮廓，应先补测试并与现有 fixture 做同源对比。
3. 曲线 `ARC/CARC`：仍按直线/首点近似，报告中已注明该保守性；不是 HARD
   的来源，但会限制跨曲线密集板的结论。
4. `FILL` 的电镀/清除语义：本轮把带明确网络的实心 `FILL` 当铜面，保留
   HARD；如果拿到编辑器 DRC/铜皮回读，可单独复核。
5. 产品层面的 DRC 基准：PAD-PAD / LINE-PAD 的大量条目属于“几何接触”断言，
   例如大面积 GND 电镀焊盘区里的异网焊盘/走线压在同一铜面上；
   后续需要编辑器 DRC 或生产回读才能确认；本轮不做任何无证据豁免。

## 8. 结论

固定语料上，本轮从 **1,554 条 HARD 降到 1,389 条 HARD**（−165，约
10.6%），WARN 保持 3,921 条不变，元素总数不变。修复改变的只是 PAD 的绝对
旋转归属；变异测试把该语义锁定。剩余条目已经按
“接触 833 / 间距 556”、“12 种元素组合”逐一归类；没有一条因为缺乏证据
被降级。由于语料本身在 PAD-PAD、LINE-PAD、多层通孔、POUR/FILL 交叠
方面存在大量真实几何关系，**1,389 条不能在不删条目、合并网络或放宽阈值
的前提下继续压到 0**；本报告如实保留这一残余，并建议后续单独开“空心孔
与 OVAL/POLYGON 轮廓”窗口。
