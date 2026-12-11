# 生产包语料（检查④ v1）

本目录是一套**真实由嘉立创EDA导出**的生产包，用于检查④（生产包一致性对账）v1 的基线与变异测试。本目录没有手工拼写的 Gerber/BOM/坐标数据。

## 来源

- 导出环境：本机嘉立创EDA专业版 Linux **4.1.126**（编辑器 4.1.126.e878aa07），无头会话（Xvfb :99，`lceda-pro open --headless true`）。
- 工程：`CLI Demo 最小闭环`，PCB 页 **PCB2**，uuid `2252f6134e304b2c`。
- 源工程快照：`tests/fixtures/pcb_wired/PCB2.epcb2`（sha256 `419841fd501997f6d35555f116c8578977e533d33cd4aa8da53377763e87b0ed`）。导出前后该文件与本机 `~/LCEDA-Pro/projects/CLI Demo 最小闭环/pcb/PCB2.epcb2` 逐字节相同，确认导出的是当前布线状态（7 条有效 `LINE` + 1 条 `VIA` + 4 个 `PAD`）。
- 导出时间：2026-12-11（UTC 04:41 左右；本机时区显示为 12:41）。
- 导出接口：
  - Gerber：`eda.pcb_ManufactureData.getGerberFile('Gerber_cli-demo.zip')`，导出器默认“一键导出”（单位 mm，数字格式 4:5，板内真实使用的层及钻孔图层）；保留 zip 原样。
  - 坐标文件：`eda.pcb_ManufactureData.getPickAndPlaceFile('PickAndPlace_cli-demo.csv', 'csv')`（mm）。
  - BOM：`eda.sch_ManufactureData.getBomFile('BOM_cli-demo.csv', 'csv')`（在原理图页导出）。

## 本目录文件

- `Gerber_cli-demo.zip` — Gerber 包，14 个条目：铜皮 Top/Bottom、丝印 Top/Bottom、钢网 Top/Bottom、Paste Top、板框、Document、Drill Drawing、钻孔 `Drill_PTH_Through.DRL`、`Drill_PTH_Through_Via.DRL`、飞针 `FlyingProbeTesting.json`、`PCB下单必读.txt`。sha256：`ef46fb49c998e8c046e3b79fc7751e4344758149f72ce7969851ea92c26ee34d`。
- `BOM_cli-demo.csv` — UTF-16LE（带 BOM）+ TAB 分隔；两行器件 D1/R1。sha256：`f9521fd1fcbb0cd7f74028765d42b600f3b250807d887a8f3dbce86141ba2a58`，与 `../demo1/out/BOM_cli-demo.csv` 逐字节相同。
- `PickAndPlace_cli-demo.csv` — UTF-16LE（带 BOM）+ TAB 分隔，CRLF 行尾；2 行 D1/R1，`Mid X`/`Mid Y` 为 mm。sha256：`7bd25713f78506371618d08b8b03792ee559d81edd8824643f390d60ed48c0e1`，与 `../demo1/out/PickAndPlace_cli-demo.csv` 逐字节相同。

## 为什么有这套新语料、以及与 demo1/out 的关系

`../demo1/out/Gerber_cli-demo.zip` 是 2026-12-08 “PCB 导入器件后”早期导出；其顶层铜皮只有焊盘区块（无走线、无过孔），而当前 PCB 已完成布线（7 条 `LINE` + 1 条 `VIA`），两者不一致。因此按任务书要求用当前 PCB 重新导出；本次运行的 BOM 与坐标文件恰好与旧导出完全相同，只有 Gerber 的铜皮/钻孔层发生了实际更新。新旧 Gerber zip 的 sha 不同（新 `ef46fb49...`，旧 `7f0e2d82...`）。旧 `demo1/out` 保留为历史快照，不作为检查④基线。

## 数据使用约定

- 检查④的基线对账读取本目录；变异测试只改写临时副本，不修改本目录文件。
- 本目录记录的是真实生产包；未包含任何人工构造的 Gerber 坐标。测试中若出现故意改写的副本，报告会分别注明。
- 板框、丝印、钢网、Paste/BOM 的其他层只作格式盘点，不参与走线/焊盘几何判定。
