# Round SX 报告（队列 H step 121）

基线 HEAD a901306（Round SW 报告）。代码提交 76aa9f0
（本报告单独提交，no push）。任务五项（SW §3 提
案）：钻孔 R 偏移空指数与槽孔分隔前段交错、G085
轴间多模式码序与第二槽 E 链组合，E 参数空格指数
链第二槽前同族复核，%AM 纯 "0" 链后 %SR/%FS
嵌套救援计数复核，%AB 余段纯链后 %ADD/%AB 嵌
套与嵌套块纯链 SR 深度。合成证明先行，改前一洞
坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 76aa9f0）

钻孔坐标段轴间工具段：改前轴 token 之间只认 G
码（SP），合法选择 X3T2Y3、槽端点
X10Y10G085X3T2Y3、R 基点轴间 T2 的 pending
静默丢失、次点沿用旧直径，畸形段 X3T2XYZY3、
端点 E 链畸形段 X3T2C1.1E -2Y3 不降级，与分
隔前段（SS 合法 pending/畸形清槽降级）及 R 偏
移轴间段不一致。现记录同组轴间段、尾段解析处合
并：合法段 pending（基点组序在分隔前段之前、端
点组序在其后），定义段入表不切换，畸形段降级
None（端点组畸形清第二端点，基点/重复照常同 R
偏移轴间畸形口径），无 T 段垃圾维持旧口径忽略，
G 码仍由 coord_codes 计入不重复。R 偏移空指数
与分隔前段交错此前已正确（合法/定义/E 链段
pending、畸形段清槽降级、多段序末个为准）。

G085 轴间多模式码序与第二槽 E 链组合、E 参数空
格指数链第二槽前同族复核：此前已正确 pin 住
（多码末个为准、G93 与模式正交，第二槽前 E 链
合法入表/畸形与链中畸形降级同分隔前口径，R 偏
移空指数+第二槽 E 畸形同）。

%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数复核：此
前已正确 pin 住（闭合纯链 SR 展开/FS 格式生效
零计数，未闭合纯链救援计 unclosed_macro_blocks
一，AB 嵌套内 SR 不泄漏外层点）。%AB 余段纯链
后 %ADD/%AB 嵌套与嵌套块纯链 SR 深度：此前已
正确 pin 住（余段 ADD 入表、嵌套模板不泄漏，嵌
套纯链 SR 不展开外层点）。

新增 SX pin（check4 +1，84→85）：
test_sx_drill_axis_tool_segment_and_pure_chain，
覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 85、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 a901306）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1190B 9e90ac9200da…、check3 322B b70c1afcdc8f…、
check4 4671B b89b7b0a7719…（本轮剥路径口径，改
前/改后同法；字节数与 SW 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SY 轮，队列 H step 122）

钻孔轴间工具段与 R 偏移/槽端点轴间段序统一、
G085 轴间定义段 E 链与第二槽轴间段组合，E 参数
空格指数链轴间同族复核，%AM 纯 "0" 链后
%ADD/%AB 嵌套救援计数复核，%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度。合成量化、pin +
计数对账，两提交，no push。
