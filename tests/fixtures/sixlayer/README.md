# 六层固定节点主板 fixture（检查③ v2）

`fixed-node-6l.epru` 是自有的固定节点 6 层主板设计文件，由 `~/workspace/xiangshu/fixed-node-pcb/gen_eda.py`
直接生成（EDA Pro V3 记录格式：逐行 `外层 JSON || 内层 JSON |`，`docType` 切分文档）。
本副本与生成器输出逐字节一致，SHA-256：

```
b62f80f4dbf9d3dee3e87ebe55f9a7adff9de29112e442a22251e589c25c74d8
```

文件规模：640 行、184,609 字节。按生成器版本（2026-10-25 v1.5）为：

- 90 × 90 mm 的 6 层板：L1 信号、L2 地、L3 电源（5V 区 1–61 mm、3V3 区 63–89 mm）、
  L4 信号、L5 地、L6 信号；
- 29 个器件 + 4 个 M3 非镀铜安装孔；
- 86 条 `PAD`，其中 80 条 `layerId=12`（`MULTI`，通孔/多层焊盘：79 条电镀 +
  1 条 3.2 mm 非镀铜安装孔），6 条 `layerId=1`（贴片/端子表面焊盘）；
- 64 条 `PAD_NET`（22 个不同网络名，全部解析到对应封装焊盘）；
- 4 个 `POUR`：GND 在 L2（`layerId=15`）和 L5（`layerId=18`），5V/3V3 各一块在
  L3（`layerId=16`）；
- 1 个板框 `POLY`（`layerId=11`）。

该 fixture 是**布局阶段的完整源文件**，不是合成语料：共线/pad/**POUR** 均由生成脚本
按真实几何写入。注意生成器 README 明确说明 Stage 1 只做布局，**没有信号走线**，也没有
运行 DRC 或添加异网隔离开槽；因此 POUR 的外框多边形与跨网焊盘的几何关系必须由检查③
如实量测，不能把生成器静默避让当作已验证的 DRC 结果。

## 复现/重新生成

```bash
python3 ~/workspace/xiangshu/fixed-node-pcb/gen_eda.py
```

再按上面的 SHA-256 引用复制输出即可。fixture 内容直接来自 EDA 文件的原始记录；没有手工
改动任何坐标或网络名。
