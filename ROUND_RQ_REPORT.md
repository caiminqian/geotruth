# Round RQ 报告（队列 H step 88）

基线 HEAD 08a52f1（Round RP 报告，已核验同步）。代码提交 e7525d4
（本报告单独提交，no push）。三项均为交叉验证残留收尾：
RF 重复轴、RD via drill、RO 不完整指数 token。

## 1. 合成证明（改前实测）

- RF：Pad 区 `X200000Y200000X<9×400>D03*` 记录点 (2.0, 2.0)；
  单轴无效 `X<9×400>Y200000D03*` 为 []。边解码边记录使有效对
  先于无效轴落盘，与「整行不记录」口径不符。
- RD：kicad via `(size 0.6 inf)` 与 `(size 0.6 9×400)` 整条
  丢弃（仅合法 via 保留），连带丢 diameter 铜元素；pad drill
  同款畸形则回退 None 且 pad 保留，口径不一致。
- RO：`_parse_length_mm("1e"/"1e+"/"2.5e")` 截断尾数得
  1.0/1.0/2.5；钻孔 `T1C1e` 直径截断 1.0 入工具表；Gerber
  `X1eY200000D03*` 记录 (1e-05, 2.0)；弧 `I1eJ0` 圆心偏移
  截断 1e-05。SR `I1e` 此前已降级 None（锚定正则不匹配）。

## 2. 改动（窄修，正常值不变）

`src/geotruth/check4.py`：
- XY 坐标整行先校验后记录：全行解码完，任一轴非有限则本行
  零记录；有效轴 modal 状态照常更新、无效轴不更新（RF 口径
  不变，pin：无效行后 `Y300000D03*` 拼 (2.0, 3.0)）。
- 五处指数正则 `\d+`→`\d*`（`_parse_length_mm`、SR I/J、
  Gerber I/J、Gerber XY、钻孔工具表、钻孔 XY，共 8 处捕获）：
  不完整指数整段捕获，下游 float 失败/非有限沿用既有降级
  （None/整行不记录/退弦/不入工具表/整点跳过），不截断尾数。
  `_parse_length_mm` 与钻孔两处 float 补捕 ValueError。
  有限指数（"1e5"）真值解析不变。

`src/geotruth/kicad.py`：
- via drill 畸形（inf/nan/超大/非数字）单独回退 None、via
  保留，与 pad drill 口径一致；仅 diameter 畸形整条跳过。
  既有 pin 测试期望同步更新（nan drill via 由丢弃改保留，
  语义变更明示于此）。

`tests/test_check4.py` 新增
`test_rq_repeated_axis_and_incomplete_exponent_degrade_whole`
（52→53）；`tests/test_kicad.py` 新增
`test_rq_pad_via_drill_inf_and_huge_fall_back_none`（13→14，
pad/via drill inf+huge、diameter inf+huge 对照）。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify，
先 rm -rf /tmp/gtverify）全绿：check1 25、check2 51、
check3 56、check4 53、kicad 14、report_html 21、inject 15、
attribute 17、coverage audit rc=0，其余 test_*.py 全 rc=0。

零案例与基线 08a52f1 同法序列化逐字一致（git archive 基线
对照：check1/check3/check4 输出字节相同，check2 仅
reference_file 路径差），无 malformed 键。任务书四哈希口径
（56B a98f66e6…/2159B ec26bbc6…/369B 18d10b72…/
5233B 2e6a60f3…）本轮未复现其序列化法，以基线同法对比
为准，结论同为零案例不变。

## 4. 下轮提案（RR，队列 H step 89）

extract/check4 超大有限坐标同阈值收口：RP 钳制（1e9）只落
check1/2/3 入口，extract placements 与 check4 Gerber/钻孔/
PnP 坐标 1e308 级有限值进几何的溢出面审计，合成证明后按
入口钳制计数或既有降级窄修 + pin 测试 + 计数对账，
两提交，no push。attribute timeout TypeError/ValueError
包装（RE 交叉验证 LOW）可顺带评估。
