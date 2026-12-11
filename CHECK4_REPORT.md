# 检查④ v1 最终报告：生产包一致性对账

> 实现由 opencode（EXAONE k-exaone_v2.5）按 `BRIEF_CHECK4.md` 完成并提交
> （`d6cbc4e`）；本报告由主代理在独立复验后补写，数字均为复验实测。

## 结论

检查④ v1 已落地：对一份生产包目录（Gerber zip + BOM csv + 坐标文件 csv +
可选钻孔文件）与源工程 `.epcb2` 做一致性对账（含几何偏差容差），覆盖
BOM 位号集合、坐标文件位号集合与位置偏差、顶层铜皮焊盘中心、钻孔四类
对账项。基线真实生产包对账零发现；变异用例能抓出删行、挪位、假位号。

## 语料来源（真实导出，非合成）

- `tests/fixtures/production/`：2026-12-11 由本机嘉立创EDA专业版 4.1.126
  无头会话从 Demo 工程 PCB2（当前布线状态：7 条有效 LINE + 1 条 VIA +
  4 个 PAD）重新导出，含 Gerber 包（14 条目）、BOM、坐标文件；导出前后源
  `.epcb2` 逐字节相同，细节与 sha256 见该目录 README。
- 旧 `demo1/out/` Gerber 为布线前早期导出（无走线/过孔），与当前源工程
  不一致，未作基线，仅保留为历史快照。

## 格式盘点（实测，详见 check4.py docstring）

- Gerber：RS-274X，`%FSLAX45Y45*%` + `%MOMM*%`（毫米、4+5 位、省略前导
  零）；顶层铜皮有 Pad/Via/Track 注释分区，SMD 焊盘为开放线段、两端落在
  焊盘中心，过孔为单点，走线为折线——可做焊盘中心级对账，不能可靠比较
  焊盘外形/面积。
- 钻孔：Excellon 变体，`METRIC,LZ,0000.00000`，重复文件按坐标+直径去重。
- BOM / 坐标文件：UTF-16LE + TAB；位号键取 `Designator`，坐标取
  `Mid X/Mid Y`（mm 带后缀）。

## 坐标标定（实测锚点）

源工程 mil ↔ 生产包 mm 固定 `mm = mil × 0.0254`，五组锚点（D1/R1 焊盘
中心、D1/R1 元件中心、通孔中心）换算值与生产包实测值差异均在导出精度
内（坐标文件打印到 0.001 mm），锚点表见 check4.py docstring。
默认容差 0.01 mm，依据导出打印精度，非逐案调参；`--tolerance` 可配置，
findings 携带实际偏差值。

## 验证结果（主代理独立复验，2026-12-11）

- CLI 基线：`check4 tests/fixtures/production tests/fixtures/pcb_wired/PCB2.epcb2`
  → 9 类 finding 计数全 0；顶层铜皮计数 pad_strokes 2 / pad_endpoints 4 /
  via_points 1 / track_segments 9，与源工程一致。
- 测试：`test_check4.py` 5 个用例（基线 + 变异：BOM 删行、坐标挪位、
  假位号等）；全仓四套测试（check1/check3/check4/demo fixture）逐个重跑
  退出码全 0。

## 覆盖边界（诚实局限）

- Gerber 侧只解析顶层铜皮线段与点；弧线（G02/G03）、铺铜/填充、异形
  焊盘、底层铜皮、丝印/钢网不进入 v1 几何比对；Gerber 无网络名，不做
  同网/异网判定。
- 焊盘只对中心点，不对形状/面积；BOM 只对位号集合与数量，不对库存/
  价格/供应商字段。
- 语料仍是 2 器件小板；大板/多层/拼板语料（T2/T3）未覆盖，性能口径
  沿用小板量级，未做规模压测。
