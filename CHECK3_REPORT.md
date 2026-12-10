# 检查③ v1 报告：PCB 异网几何间距与短路扫描

## 1. 结论摘要

- 在现有 GeoTruth 仓库内落地了 `geotruth check3 <file.epcb2> [--min-spacing N]`：新增 `src/geotruth/check3.py`，并在 `src/geotruth/cli.py` 接入 `check3` 子命令。
- 获得一份**真实导出**的 PCB 语料：`tests/fixtures/pcb_wired/PCB2.epcb2`，来自嘉立创 EDA 专业版 4.1.126 实测工程 `CLI Demo 最小闭环`（Board2/PCB2），大小 **96,138 字节（403 行）**。这是从本机 EDA 会话中保存并复制的 PCB2，不是手工拼写的合成语料。
- 在默认最小间距阈值 **6 mil** 下，该好样本零发现；把阈值抬到 **10 mil** 时，真实存在的一条 **9.569 mil** 通孔—GND 焊盘间距被升级为 `SPACING_VIOLATION`。该距离在 6 mil 门下本来就放行，判定按实际实测值，没有为了“零误报”硬凑。
- 两类真实格式变异测试均成立：把 GND 走线移到 `$1N1` 走线上时检出 `FOREIGN_NET_SHORT`；把同一走线移到 3 mil 平行距离但不接触时检出 `SPACING_VIOLATION`，且不误报短路。
- 全部既有测试与新检查③测试共 **13/13 通过**。

## 2. 语料来源与制造过程

1. 从现有安装包安装并启动本机 `lceda-pro 4.1.126`。使用 `lceda-sandbox.sh start` 启动无头会话，随后 `doctor` 返回 `connected: true`。
2. 打开工程 `~/LCEDA-Pro/projects/CLI Demo 最小闭环`。注意：`open --path` 只建立会话，还需调用 `dmt_Project.openProject(uuid)` 才会切换前端当前工程；否则后续打开文档会作用在错误工程上。
3. 打开 `PCB2.epcb2` 文档。对空白板执行 `pcb_Document.importChanges(undefined, true)`，确认导入后出现 2 个器件：`R1 = 0603WAF1002T5E`（10 kΩ）和 `D1 = KT-0603R`（红 LED）。
4. 在 **Top Layer** 上用 Source API 实际布线并放置一个通孔：
   - `VCC`：从 R1 的 VCC 焊盘向左引出短走线；
   - `$1N1`：从 R1 的 `$1N1` 焊盘向上绕行至 y=−185，经过一个直径 40 mil、孔径 20 mil 的通孔，再绕到 D1 的 `$1N1` 焊盘；
   - `GND`：从 D1 的 GND 焊盘向下引出短走线。
   走线宽度 10 mil。导入后的 `R1`/`D1` 焊盘网络由 `PAD_NET` 记录给出（`VCC` / `$1N1` / `GND`），走线和过孔的网络名保存在 `LINE`/`VIA` 的 `netName` 字段。
5. 调用 `pcb_Document.save()`，返回 `true`；等待文件落盘后按原名复制到 `tests/fixtures/pcb_wired/PCB2.epcb2`。fixture 自带的 `README.md` 同时说明来源、布线内容和记录删除标记；`check3.py` 模块 docstring 也明确写明“真实导出、非合成语料”。
6. 检查完成后执行 `lceda-sandbox.sh stop`，随后 `doctor` 返回 `connected: false`。

构建过程中对走线做过两轮重排。撤销/覆盖会留下空 body 的删除记录，这是该文件日志格式的正常现象；语料保留这些记录，解析器在遇到 `body` 为空的 `LINE`/`VIA` 时直接跳过，不把历史行当成有效几何。

## 3. `.epcb2` 记录盘点（实测）

`parse.inventory()` 的全文件计数摘要：

| 类型 | 数量 |
|---|---:|
| `DOCHEAD` | 7 |
| `META` | 7 |
| `LINE` | 18 |
| `VIA` | 3 |
| `PAD` | 4 |
| `PAD_NET` | 4 |
| `COMPONENT` | 2 |
| `NET` | 4 |
| `ATTR` | 29 |
| `LAYER` / `LAYER_PHYS` | 169 / 17 |
| `POLY` / `FILL` | 18 / 12 |
| 其余 | `PRIMITIVE` 52、`RULE` 16、`CANVAS` 5、`PIN` 4、`ELE_PLACEHOLDER` 19 等 |

按 `DOCHEAD` 的 `docType` 切分后，几何语义比总计更关键：

- 本文件含 7 个块级文档：`SYMBOL` ×2、`FOOTPRINT` ×2、`DEVICE` ×2、`PCB` ×1。因此不能只按图元名判断几何层级，必须先确定 `docType`。
- `PAD` 记录（4 条）全部位于 FOOTPRINT 文档；PCB 文档自己的 `PAD` 记录数为 0。PCB 侧通过 4 条 `PAD_NET` 记录把 `PAD` 图元 ID 与网络名、父元件关联起来。
- PCB 文档的 `LINE` 共 18 条：有效 7 条，另外 11 条为空 body 的撤销/删除标记；`VIA` 共 3 条：1 条有效，2 条为空 body 删除标记。
- PCB 文档 `NET` 共 4 条：3 条带网络名（`GND`、`$1N1`、`VCC`），1 条空 body 的网名清空标记。
- PCB 文档没有独立的焊盘几何。实际焊盘形状在 FOOTPRINT 的 `PAD` 记录中，`centerX/centerY` 是相对元件原点的偏移，需要叠加 `COMPONENT.x/y/angle` 得到画布绝对坐标。本数据中两个 `COMPONENT` 的 `angle` 均为 0，无 mirror。
- FOOTPRINT 文档中的 `POLY`/`FILL` 是封装内部图形；它们不属于 PCB 电路铜层，本检查按 `docType` 排除，避免把封装轮廓当作铜皮或障碍。

## 4. 实现范围与判定口径

实现文件：`src/geotruth/check3.py`。

- **几何元素**：`LINE` → 线段；`VIA` → 以 `centerX/centerY` 为圆心、`viaDiameter/2` 为半径的圆形过孔铜圈；`PAD` → 以焊盘中心并叠加 `relativeAngle`、`padAngle` 与元件旋转角度后的矩形近似。网络名保存在元素的 `net` 字段。
- **网络来源**：走线与过孔读取 `netName`；焊盘先按图元 ID 收集几何，再用 `PAD_NET` 复合 id（`["PAD_NET", component_uuid, pad_number, pad_primitive_id]`）反查网络与父元件，最后叠加 `COMPONENT` 坐标。
- **判定**：对所有网络名不同的元素对，先做图层判断。`LINE` 与 `PAD` 要求层号相同（或任一元素没有层信息）；`VIA` 视为贯穿层，与任意层比较。只有 XY 投影上真正接触的异网组合才报 `FOREIGN_NET_SHORT`；未接触但间距小于阈值的组合报 `SPACING_VIOLATION`。同网元素始终不比较，`netName` 为空的非网络图形（板框、丝印、机械辅助线等）一律跳过。
- **距离计算**：线段—线段、线段—圆、圆—圆、线段—多边形、圆—多边形、多边形—多边形；多边形包含点、边相交等情况均返回距离 0。所有成对比较均按 O(n²) 完成；本语料几何量很小，没有引入空间索引。
- **简单 `POLY`**：若 PCB 文档里存在带网络名的简单线段 `POLY`，按闭合多边形近似处理；`FILL`/`POUR`/`REGION` 等多环、电镀或非铜填充不当作电气铜区。FOOTPRINT 文档中的 `POLY`/`FILL` 因不在 PCB 电路层而排除。
- **阈值**：`DEFAULT_MIN_SPACING = 6.0` mil，对应嘉立创 EDA 常规两层板细线的最小线间距量级（约 0.15 mm）；这是可配置参数，Python API 与 CLI 的 `--min-spacing` 都可以覆盖。默认 6 mil 不是由本板 DRC 规则文件现算出来的，而是工艺通用值。

## 5. 测试结果

测试环境未安装 `pytest`，因此按任务书第 3 步的要求使用纯 Python runner 逐项调用 `tests/` 下所有 `test_*` 函数。测试文件本身保持为纯 Python、可用 pytest 的普通函数式风格；本次数字来自一次完整的本地运行。

| 测试文件 | 结果 |
|---|---|
| `tests/test_demo_fixture.py` | 2/2 通过 |
| `tests/test_check1.py` | 4/4 通过 |
| `tests/test_check3.py` | 7/7 通过 |

检查③新增的 7 项测试具体为：

1. 真实语料在默认 6 mil 阈值下零发现，且没有任何同网比较产生伪阳性；
2. 元素计数门：7 条 `LINE` + 1 条 `VIA` + 4 条 `PAD`；
3. 把阈值抬到 10 mil 时，必须报出实测 9.569 mil 的 `SPACING_VIOLATION`；
4. 把 GND 走线改成与 `$1N1` 走线重叠 → `FOREIGN_NET_SHORT`；
5. 把同一走线改到 3 mil 平行距离且不接触 → 只报 `SPACING_VIOLATION`，不报短路；
6. CLI `check3` 的 JSON 结构、元素计数和阈值配置字段；
7. 缺失或非数值的 `--min-spacing` 返回退出码 2。

合计 **13 passed / 0 failed**。

默认阈值下的 CLI 输出：

```json
{
  "file": "tests/fixtures/pcb_wired/PCB2.epcb2",
  "min_spacing": 6.0,
  "elements": 12,
  "element_counts": {"LINE": 7, "VIA": 1, "PAD": 4},
  "findings": []
}
```

阈值 10 mil 时，同一命令输出一条 `SPACING_VIOLATION`（节选）：

```json
{
  "kind": "SPACING_VIOLATION",
  "message": "异网间距 9.569 mil 小于阈值 10 mil：'$1N1' 的 VIA 与 'GND' 的 PAD",
  "net": "$1N1",
  "x": 200.0,
  "y": -185.0,
  "detail": {
    "kind_a": "VIA",
    "primitive_id_a": "521e6f62e8a0c5d3",
    "net_a": "$1N1",
    "kind_b": "PAD",
    "primitive_id_b": "e15",
    "net_b": "GND",
    "clearance": 9.569,
    "threshold": 10.0
  }
}
```

## 6. 文档与提交

- `docs/ROADMAP.md`：检查③已从“排队中”移入“已落地”；写明真实语料、覆盖的几何元素（`LINE`、`VIA`、由 `PAD_NET` 关联的 `PAD`）、两种判定类别与 6 mil 默认值，同时保留“2026-12-29 六层 T3 语料零误报验收”的检查点，没有把当前单板结果外推到六层判定。
- `README.md`：检查项表中检查③由“规划”改为“v1 已落地”，并补充 `check3` 命令示例。
- 本地提交：`287cf3c`（“检查③ v1: .epcb2 异网几何间距与短路扫描”），7 个文件，含 `check3.py`、`test_check3.py`、真实 PCB fixture 及其 README、CLI 调整、`docs/ROADMAP.md` 修改。该提交未 push。报告文件随后单独提交；代码、测试与语料以 `287cf3c` 为准。
- 工作区原有的 `BRIEF_CHECK3.md` 与 `opencode-check3.log` 在提交前后均为未跟踪文件；本次提交没有删除或改动它们。

## 7. 诚实限制清单

1. **不是电气/网表检查**：本工具判断的是异网铜元件在 XY 平面上的几何接触与距离，不判断网络是否连通、是否与原理图一致、引脚映射是否正确；这些仍由检查①或后续检查承担。
2. **不做完整 DRC**：只比较异网元素间的一对最小间距，不检查线宽最小值、铜皮净距、板边距、孔壁距、热焊盘规则或工艺规则表；不同厂商不同工艺仍需在 `min_spacing` 上配置。
3. **弧线未采样**：`ARC` 当前不按折线近似；本语料没有 ARC 记录，因此本报告的零发现不包含弧线风险。若以后出现圆弧走线，应单独立项或先做弧线—线段/—圆距离。
4. **焊盘是矩形近似**：焊盘按带旋转的矩形外轮廓处理，孔洞、倒角、异形焊盘、多宫焊盘不从外形中扣除。这使依赖“与焊盘孔洞之间的距离”的判定偏保守（更容易报邻近），但不会夸大外轮廓本身。
5. **铺铜范围有限**：复杂 `FILL`/`POUR`/`REGION` 和多环多边形不进入完整布尔计算；本语料也没有这类 PCB 电路几何，所以本样本结论不受影响。`FOOTPRINT` 文档里的 `POLY`/`FILL` 是封装图形，早已按 `docType` 排除。
6. **样本规模与代表性**：只有 1 块两层 Demo 板，不包含六层板、不同封装、走线密集区或已知坏样本（SHT40）。零发现是这 1 块语料在所设阈值下的结果，不能作为“所有板零误报”的统计结论。
7. **阈值不是本次板的 DRC 规则现算值**：默认 6 mil 是嘉立创常规两层板细线的量级估计；6 mil 与 10 mil 的对比只用于证明阈值生效，9.569 mil 也不是故意调到刚好落在某个区间。
8. **运行环境不是 CI**：本次 `pytest` 未安装，测试由纯 Python runner 执行并报告 13/13；若进入 CI，命令仍推荐 `python -m pytest tests/ -q`，届时结果需由 CI 环境重新给出。

## 8. 复现命令

```bash
# 默认阈值
PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/pcb_wired/PCB2.epcb2

# 自定义阈值
PYTHONPATH=src python3 -m geotruth.cli check3 tests/fixtures/pcb_wired/PCB2.epcb2 --min-spacing 10

# 在无 pytest 的环境中跑全部测试
python3 - <<'PY'
import importlib.util
from pathlib import Path

for path in sorted(Path("tests").glob("test_*.py")):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in sorted(n for n in dir(module) if n.startswith("test_")):
        getattr(module, name)()
        print("PASS", path.name, name)
PY
```
