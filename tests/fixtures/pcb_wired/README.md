# PCB 布线语料（检查③ v1）

`PCB2.epcb2` 来自本机嘉立创EDA专业版 4.1.126 实测工程
`CLI Demo 最小闭环`（uuid `014e61aec542353d436a998222875d02817af480076f7fdb422ad0151809e593`，板子 Board2/PCB2）。
本文件是**真实导出**：先从关联原理图执行 `pcb_Document.importChanges(undefined, true)` 从空白 PCB 导入 R1（0603，10kΩ）
与 D1（KT-0603R 红灯）两个器件，再用 Source API 在 Top Layer 放线与过孔：

- VCC：R1 1 号脚 → 左侧短走线；
- `$1N1`：R1 2 号脚 → 上绕到 y=−185 → D1 1 号脚，绕行段中间有通孔；
- GND：D1 2 号脚 → 下方短走线；
走线宽 10 mil，过孔外径 40 mil / 孔 20 mil，导出后原样复制到本目录。

文件含 18 条 `LINE`（11 条为多次撤销/重布线留下的空体删除标记，几何解析会
跳过；最终有效 7 条）与 3 条 `VIA` 记录（2 条空体删除标记，最终有效 1 条）。
板框/丝印/图层等无网络记录不会参与检查。

记录盘点见 `src/geotruth/check3.py` 模块 docstring。该 fixture 是真实导出，不是
合成语料；后续做变异测试时临时改写副本，不修改本文件。
