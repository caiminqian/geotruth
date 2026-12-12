# 检查②修复报告：符号引脚 ↔ 封装焊盘 ↔ 参照表引脚定义核验

> 本报告是对 `f620a4a`（检查② v1）的修复后最终报告。实现仍在
> `src/geotruth/check2.py`，fixture 与参照表未改；本次改动只处理确定性配对缺陷、
> 修正覆盖边界说明，并补两项回归测试。修复提交为 `8996973`
>（“检查②: 修复重复位号静默跳过与符号引脚跨实例共享”），本报告单独提交。
> 仓库环境没有 `pytest`，全部测试由纯 Python runner 逐项调用；结果为
> **27/27 通过、0 失败**。

## 1. 结论摘要

- `geotruth check2 <file.esch2> <file.epcb2>` 仍可完成逐器件对账：读取符号
  `Pin Number`/`Pin Name` 及几何推导的网络，读取 `PAD.num` 与 `PAD_NET` 给出的
  焊盘编号/网络，与仓内策展的 `pin_refs.json` 比对。
- Demo 真实语料基线 `R1`、`D1` 两个器件均配对成功，`0` 条 error、`0` 条 info；
  两个器件都有参照表，无 `NO_REFERENCE`。
- 本次修复的两处确定性缺陷已关闭：重复位号不再静默 `continue`，同模板的多个符号
  实例不再共用可变的引脚对象。
- 镜像分支按任务要求保持算法不动，只在 `check2.py` 覆盖边界和本报告中明示未实测。
- 全量测试已在修复提交后重跑，包括新增的重复位号与跨实例引脚回归测试。

## 2. 格式盘点结论

### 2.1 符号侧（`.esch2`）

- `PIN` 记录是符号引脚模板；`body` 提供 `partId`、相对坐标 `x`/`y`、`rotation`
  和线条外观。编号与名称不在 `PIN` body 中，而来自 `ATTR` 记录：`parentId`
  指向 `PIN` 的 head id，`key` 为 `Pin Number` / `Pin Name`，`value` 为字符串。
- 引脚 `ATTR` 同时带 `partId`；不同符号文档可复用 head id（Demo 中 `e11` 同时
  出现在 LED 与电源/地符号），因此 pin 属性按 `(partId, parentId)` 关联。
- `COMPONENT` 实例的 `body` 有 `x`、`y`、`rotation`、`isMirror`、`partId`；
  `Designator` 是实例级 `ATTR`。型号先由同文件 `SYMBOL` 文档的 `Symbol` ATTR
  取得，缺失时回退到 `partId` 去掉最后一段点号后的库内型号。
- 网络不在 `PIN` 上。当前实现把 PIN 模板按实例变换投影到画布，找落在模板点上的
  `LINE`；仅当该线段上恰有一个互不重复的 `Global Net Name` 标号时，才把该名称
  写入该实例引脚的网络。没有标号的线段保持 `None`，不从 PCB 回填。
- Demo 原理图有 5 个符号实例：`R1`、`D1` 与 3 个无位号的电源/地符号
  （`Power-5V`、`Ground-GND` 等）。后三者按既有口径只进入 coverage，不要求与 PCB
  一一配对；在本次修复前后该行为未改变。

### 2.2 封装侧（`.epcb2`）

- PCB `COMPONENT` 没有 `partId`。`x`、`y`、`angle`、`isMirror` 在 body；
  `attrs.DeviceName` 的 JSON 字符串给出型号，`Designator` ATTR 给出位号。
- `PAD` 几何位于 `FOOTPRINT` 文档，`body.num` 是焊盘编号，`centerX`/
  `centerY` 是相对器件原点的偏移；本语料的 `PAD.netName` 为空。
- 网络来自 `PAD_NET`，其 head id 形如
  `["PAD_NET", 元件 uuid, 焊盘编号, pad 图元 id]`；实现用第四段图元 id 归类并
  取 `body.padNet`。第二段焊盘编号不覆盖 `PAD.num`，保留给输出明细。
- Demo PCB 有 4 个 `PAD`、2 个 `COMPONENT`，与原理图的 `R1`、`D1` 一一对应。
  绝对中心由局部 `centerX/centerY` 经 `COMPONENT` 的 `x/y/angle` 换算后输出；
  形状、面积、孔位不参与判定。

### 2.3 配对与覆盖

- 两侧用 `Designator` 建索引，比较前做首尾空白裁剪，再用 `casefold()` 忽略
  大小写。两侧都有且各只有一个的同一位号才进入逐器件对账。
- 无位号实例、单侧没有对应实例分别进入 `unmatched_schematic` /
  `unmatched_pcb`，只影响 coverage，不自行制造 error finding。
- 重复位号仍不做猜测配对；但现在它会成为显式 error finding，而不是被无声跳过。

## 3. 参照表来源与内容

`src/geotruth/pin_refs.json` 是仓内策展表，当前 `schema_version: 1`，共 2 条：

| 型号 | LCSC | 引脚定义 | 判定属性 | 来源 |
|---|---|---|---|---|
| `KT-0603R` | `C2286` | 1=A、2=K | `symmetric=false`，`polarity_sensitive=true`；A=阳极、K=阴极 | 嘉立创 EDA 4.1.126 实测同工程库内 `SYMBOL` 文档；LCSC 号与生产 BOM 中 D1 的 `Supplier Part` 一致 |
| `0603WAF1002T5E` | `C25804` | 1=1、2=2 | `symmetric=true`，`polarity_sensitive=false` | 嘉立创 EDA 4.1.126 实测同工程库内 `SYMBOL` 文档；LCSC 号与生产 BOM 中 R1 的 `Supplier Part` 一致 |

每条记录用 `source` 显式写出取数方式和日期；没有条目时只生成信息级 `NO_REFERENCE`，
不猜测功能名。需要说明的是，这两条的功能定义来自同一 EDA 会话的库内符号文档，并
非额外下载厂商 PDF 后逐页交叉核对；因此“库内符号本身写错”的情形不会被同一份数据
自动纠正。LCSC 编号只用于产品身份对照，不参与引脚功能判定。

## 4. 实现范围

对外入口为 `check_pin_mapping(...)`，CLI 子命令为
`geotruth check2 <file.esch2> <file.epcb2>`；返回 JSON 包含逐器件
`components`、`matched`、双向 `unmatched_*`、`findings`、`summary` 与 `coverage`。
逐器件明细给出符号引脚的编号/名称/网络/画布坐标，以及焊盘编号/网络/局部与
绝对中心。

判定分为四类：

- `PIN_PAD_NUMBER_MISMATCH`（error）：同一器件的符号编号集合与焊盘编号集合不等。
- `PIN_FUNCTION_MISMATCH`（error）：非对称器件上，同时出现在符号、焊盘与
  参照表中的编号，其符号功能名与参照功能名不一致（大小写不敏感）。
- `POLARITY_NET_SUSPECT`（error）：极性器件上，阳极接 GND 类网络或阴极接 VCC
  类网络；只使用常见电源/地命名正则，不覆盖的网络名（如 `$1N1`）不猜。
- `NO_REFERENCE`（info）：已配对但型号不在参照表中，单独计入
  `summary.no_reference` 与 `info_findings`。

`PIN_FUNCTION_MISMATCH` 的比较只覆盖符号、焊盘、参照表三者的编号交集；它不把缺失
功能名补成“任何可能”的名称。对称器件跳过功能名逐条比较，因为双端对调在电气上
等价，仍会接受编号集合/几何与网络的常规检查。网络侧只在判定极性时读取焊盘网络，
不把检查②变成完整连通性检查。

本次修复之外，没有改变上述判定口径，也没有新增 BGA/异形封装分支。

## 5. 评审问题的逐项处置

### 5.1 重复位号静默跳过

`src/geotruth/check2.py` 原先在同一 designator 的任一侧出现多于一个实例时直接
`continue`，只把这些实例留在 `unmatched_*`，与“另一侧没有此位号”混在同一 reason 中。
修复后仍不做猜测配对，但会为该 designator 产生一个：

```text
DUPLICATE_DESIGNATOR
severity=error
detail: designator, schematic_count, pcb_count,
        schematic_component_ids, pcb_component_ids
```

该 finding 与其它 finding 一起进入 `findings`，自动计入 `summary.by_kind` 与
`summary.error_findings`。一侧恰一实例、二侧多实例（或反向）即可触发；该位号不进入
逐器件对账，避免把同一物理位号错误地绑到多个网络/器件。

回归测试 `test_duplicate_designator_is_reported_not_silently_skipped` 在临时副本中
克隆 D1 的 `COMPONENT` 与 `Designator` ATTR，得到符号侧 2 个、PCB 侧 1 个的
D1。断言生成 1 条 `DUPLICATE_DESIGNATOR`，`detail` 中双方数量正确，
`summary.error_findings == 1`、`summary.by_kind` 中同时出现该类别；同时确认剩余
唯一配对 `R1` 仍不报错。fixture 原件未改写。

### 5.2 同一模板多实例共享引脚对象

`_load_schematic` 原先把 `pins_by_part[part_id]` 的同一批 `_SchematicPin` 列表
直接交给每个 `COMPONENT`。随后逐器件推导网络时会写
`pin.net = ...`；同一 `partId` 的多个实例因此共享同一个列表和同一个可变 pin
对象，后一个实例的网络会覆盖前一个实例。Demo 的 `Power-5V` 与 `Ground-GND` 使用
同一个电源/地符号模板，正是这条路径的已发生实例。

修复在实例化前用 `dataclasses.replace` 为每个 `COMPONENT` 复制一份浅层 pin
列表；网络推导只修改该实例自己的副本，模板列表保持不变。同一个 pin 的标量
几何/名称/编号不变，`net` 字段按实例独立赋值。删除的问题是“实例间共享可变状态”，
不是取消多实例支持；不同实例此前也没有各自的网络对象。

回归测试 `test_symbol_pins_are_not_shared_between_instances` 直接调用
`_load_schematic`，选取 Demo 中同 `partId` 的两个电源/地实例，断言两个组件的
`pins` 列表不是同一个对象，且两个列表中的 pin 对象没有任何 `is` 相同的元素，
长度保持 2。若实现退回 `pins_by_part.get(part_id, [])` 共用列表，测试会立即失败。

### 5.3 PCB 镜像分支的诚实边界

未修改 `_load_pcb_components` 的镜像坐标计算。`check2.py` 模块 docstring 的覆盖
边界新增说明：Demo 的 `R1`、`D1` 在原理图和 PCB 两个 fixture 中均为
`isMirror=false`，因此绝对中心换算只在非镜像路径上与真实导出比对过；镜像分支
当前仍按既有约定参与中心输出，但本语料不把该分支的坐标结果当成已验证事实。

这是“未测”的边界声明，不是把镜像实现改成另一种约定。本轮也没有为了让测试通过
而放宽任何编号/功能/极性判定。

### 5.4 回归测试与全量回归

新增两项测试后，检查②从 v1 的 7 项增至 **9 项**。它们与既有基线、变异、对称电阻、
空参照表和 CLI 用法测试一起跑过；全量为 **27/27 通过、0 失败**。

## 6. 测试矩阵与实际结果

运行环境没有安装 `pytest`（`python3 -m pytest` 返回 `No module named pytest`），因此
按仓库既有报告的纯 Python runner 方式，按文件导入并逐个调用 `test_*` 函数。新测试
不依赖 pytest fixture，也没有改变测试的可收集性。

| 测试文件 | 结果 |
|---|---:|
| `tests/test_demo_fixture.py` | 2/2 通过 |
| `tests/test_check1.py` | 4/4 通过 |
| `tests/test_check2.py` | **9/9 通过** |
| `tests/test_check3.py` | 7/7 通过 |
| `tests/test_check4.py` | 5/5 通过 |
| **合计** | **27/27 通过，0 失败** |

检查②的 9 项中，新增后达到：

1. `test_baseline_is_handoff_clean`
2. `test_pin_number_name_and_net_fields_are_readable`
3. `test_swapping_d1_pin_numbers_is_found`
4. `test_mutated_pad_number_breaks_number_set`
5. `test_symmetric_resistor_number_swap_is_not_an_error`
6. `test_missing_reference_is_info_not_error`
7. `test_cli_check2_baseline_and_usage`
8. `test_duplicate_designator_is_reported_not_silently_skipped`
9. `test_symbol_pins_are_not_shared_between_instances`

变异测试仍只写 `tempfile` 创建的副本；对 D1 的 PIN 编号、PAD `num` 改写不会触及
`P1.esch2`、`PCB2.epcb2` 原件。基线 CLI 也已实跑：

```bash
PYTHONPATH=src python3 -m geotruth.cli check2 \
  tests/fixtures/demo/P1.esch2 \
  tests/fixtures/pcb_wired/PCB2.epcb2
```

基线 JSON 的关键计数为 `matched=2`、`findings=[]`、
`summary.error_findings=0`、`summary.info_findings=0`、
`summary.no_reference=0`、`coverage.reference_entries=2`。CLI 中缺少任一路径时仍
返回用法退出码 2。

## 7. 诚实局限

1. **语料规模**：检查②的专项语料仍是同一 Demo 工程中的 2 个成对器件、4 个焊盘。
   它能验证字段接线和已知变异，但不能代表多板、多封装、六层板或生产批量上的零误报
   率。
2. **参照表不是独立在线 datasheet**：两条功能定义来自同一次 EDA 会话的库内符号文档；
   本报告没有声称与厂商 PDF 做了逐页交叉核对。若库内符号与实际器件标号不一致，
   当前 v1 可能同时继承错误，而不是把它判为错误。
3. **镜像几何未经语料验证**：当前 fixture 不含镜像组件，PCB `isMirror=true` 的
   绝对中心分支只有代码路径，没有真实坐标基准；相关数值不应外推为“已验收”。
4. **网络来源有边界**：符号网络来自线段上的 `Global Net Name`。无标号、多标号或
   不是几何端点的情况保持未知；检查②仍不判断网络拓扑、走线连通或电气电位。
5. **编号语义边界**：编号按字符串集合比较，不做 `01`=“1”的前导零归一，也不把
   `2` 与 `2.0` 视为同一数字。功能名比较是大小写不敏感的文本比较，不做痉挛/同义词
   归一。
6. **存储表格式**：`pin_refs.json` 当前只有对称/极性两种标记；对称性是显式策展
   属性，不是用“引脚名相同”自动推断的规避开关。
7. **重复位号仍不自动配对**：修复保证可见、可计数，但不猜测哪一个实例对应哪一个焊盘；
   若设计确实存在重复位号，需要上游修正设计或后续扩展多实例映射规则。重复位号回归
   测试是对 D1 的确定性克隆，验证报告路径；真实语料中不含重复位号样本。

## 8. 文件与提交关系

- 代码、测试变更：`src/geotruth/check2.py`、`tests/test_check2.py`，修复提交
  `8996973`。
- 对照语料与数据未变：`tests/fixtures/demo/P1.esch2`
  （182,586 字节；sha256
  `b8f20b42b7f0825fca938ce9ff6486478859689a35596eeeffe78cd8dd98b0e7`）、
  `tests/fixtures/pcb_wired/PCB2.epcb2`
  （96,138 字节；sha256
  `419841fd501997f6d35555f116c8578977e533d33cd4aa8da53377763e87b0ed`）。
- `CHECK2_REPORT.md` 本身作为报告单独提交，本次任务没有 `push`。

## 9. 复现命令

```bash
# 默认基线
PYTHONPATH=src python3 -m geotruth.cli check2 \
  tests/fixtures/demo/P1.esch2 \
  tests/fixtures/pcb_wired/PCB2.epcb2

# 无 pytest 时的完整测试（逐文件、逐函数）
python3 - <<'PY'
import importlib.util
from pathlib import Path

total = passed = 0
for path in sorted(Path("tests").glob("test_*.py")):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    names = sorted(n for n in dir(module) if n.startswith("test_"))
    total += len(names)
    for name in names:
        getattr(module, name)()
        passed += 1
        print("PASS", path.name, name)
print("TOTAL", total, "PASSED", passed)
PY
```
