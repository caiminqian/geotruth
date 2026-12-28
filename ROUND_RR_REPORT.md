# Round RR 报告（队列 H step 89）

基线 HEAD 459de5a（Round RQ 报告）。代码提交 16d6bc0
（本报告单独提交，no push）。四项：extract/check4 超大有限
坐标同阈值收口、RP 交叉验证双角溢出残留、attribute timeout
包装、check3 回退 0.0 评估。

## 1. 合成证明（改前实测）

- extract：`_placement_coordinate(1e308)=1e308`、
  `_transform_angle(1e308)=1e308` 无计数，原样进放置表。
- check3：`_pad_angle(1e308)` 与器件角同为 1e308 无计数；
  `_pad_polygon(..., 1e308+1e308)` 抛
  `ValueError: math domain error`（双角相加 inf），整批中断。
- check4：`_pad_center(1e308)=1e308` 无计数；
  `_decode_axis("1e308")=1e308`；`_parse_length_mm("1e308mm")`
  同；钻孔 `T1C1e308` + `X1e308Y2` 得
  DrillPoint(1e308, 2.0, 1e308)。
- attribute：timeout=None 裸抛 TypeError、"abc" 裸抛
  ValueError，与非有限/溢出的配置错误口径不一致。

## 2. 改动（窄修，正常值不变，阈值 1e9 含界合法）

- `extract.py`：坐标/转角同阈值钳制；超界坐标整条跳过计数
  （既有键），转角计数回退 0.0。
- `check3.py`：角度两站点（padAngle、器件 angle/rotation）
  传 bound，超界计数回退 0.0。RP「角度不钳制」语义变更，
  RP pin 注释同步更新。
- `check4.py`：`_transform_angle` 加 bound 参数，八个源几何
  wrapper（pad 中心/尺寸/孔、器件位置、via 中心/孔、LINE
  端点/线宽）与器件角传 bound，超界计数回退 0.0；文本站点
  `_parse_length_mm`、`_decode_axis`（Gerber 轴/SR 步距/IJ）、
  钻孔直径/坐标、aperture 参数/缩放后尺寸、PnP 入账坐标、
  源 ring/arc token（`_is_number`）超界沿用既有降级
  （None/整行不记录/不入工具表/整点跳过/不入账）。
  SR 步距 1e308 现为畸形块不展开、基图元保留，
  RI inf 展开守卫退为纵深防御，RI pin 期望同步更新。
  残环口径：环点超界行整行不记录，有效轴 modal 照常更新
  （RF 口径），残环按 modal 点入账，pin 明示。
- `attribute.py`：timeout 的 TypeError/ValueError 与
  OverflowError 同包装 AttributionModelConfigError。
- 既有 pin 语义更新三处：RO 超大有限角接受、RH SR 基点
  1e308 保留、RI 1e308 展开入账，均改钳制口径并注明。

## 3. check3 超界回退 0.0 评估（第 4 项，不改）

结论：本轮不与 check1/2 整条跳过对齐，理由三条。其一，
check3 各 loader 结构不同（器件经 PAD_NET 链接、PAD 经封装
模板、VIA/LINE 直入元素表、折线 token 级），整条跳过须逐
loader 改入模门控并重定计数口径，是结构性改动而非窄修，
风险面覆盖全部既有 malformed 计数 pin。其二，假阳性面窄：
回退原点的元素仅当异网铜恰在原点 spacing 内才误报，且
触发需畸形/超界输入，计数键已披露该记录不可信，消费者可
据键降权。其三，部分站点已有等效跳过（via 直径回退 0 被
过滤、LINE 端点回退致退化丢弃、pad 尺寸回退 0 无铜），
残余面主要是器件位置/pad 中心/via 中心/线端点搬原点。
建议 RS 先做原点假阳性合成量化（构造原点异网铜 + 超界
器件，测误报形态），再决定逐 loader 对齐顺序。

## 4. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify，
先 rm -rf /tmp/gtverify）20 脚本全绿：check1 26（+1）、
check2 51、check3 57（+1）、check4 54（+1）、kicad 14、
report_html 21、inject 15、attribute 17（既有测试扩围）、
coverage audit rc=0，其余全 rc=0。

零案例与基线 459de5a 同法序列化逐字一致（改前抓基线、
改后 cmp 四文件相同，无 malformed 键）：check1 56B
a98f66e6…、check3 369B 18d10b72… 与任务书口径吻合；
check2/check4 本轮序列化（sort_keys 紧凑）1236B/6563B，
基线同法对比一致。

## 5. 下轮提案（RS，队列 H step 90）

check3 回退 0.0 原点假阳性合成量化 + 逐 loader 整条跳过
对齐可行性分片（先器件位置一族：超界/畸形器件不入
components 表、PAD_NET 链接随之不可解析的计数口径），
合成证明后窄修 + pin + 计数对账，两提交，no push。
