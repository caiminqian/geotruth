# Round SZ 报告（队列 H step 123）

基线 HEAD 4b00f9d（Round SY 报告）。代码提交 454f7db
（本报告单独提交，no push）。任务五项（SY §3 提
案）：钻孔 R 槽端点轴间段与第二槽端点轴间段组
合、G085 端点定义段 E 链 R 槽同族复核，E 参数
空格指数链端点同族复核，%AM 纯 "0" 链后
%SR/%FS 嵌套救援计数复核，%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 SR 深度。合成证明先
行，改前一洞坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 454f7db）

第二槽端点轴间段模式码丢失（本轮洞）：改前第二
槽跳段只认轴 token，端点 X4G91Y4/G93/ZZG91/
G05G91 的轴间段使整尾不匹配——无 T 段时模式码
静默丢弃（X10Y10G85X3Y3G85X4G91Y4 次点走绝
对，与第一端点轴间 G91 pending、第二槽尾 G91
pending 均不一致；R 槽 G91/G90 两序亦倒置），
前有合法 T 段（X3T2Y3G85X4G91Y4）更误触发畸
形降级 None。现首轴后段+第二轴延伸跳段（不跨
下一 G85）：合法工具/定义段 pending/入表、模式
码 pending 同第一端点口径，畸形工具段仍降级
None，无 T 垃圾段忽略（ZZ+G91 中模式码照常）；
Y 首端点、R 槽与裸槽两形态同。

R 槽端点轴间段与第二槽工具/定义段组合此前已
正确（序末个为准、畸形第一/第二段均降级）。
G085 端点定义段 E 链 R 槽同族与 E 参数空格指
数链端点同族复核此前已正确（合法链入表不切
换、链中畸形清槽降级，裸槽/R 槽/第二槽三处同
口径）。

%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数复核：
此前已正确 pin 住（闭合纯链 SR 展开/FS 生效零
计数，未闭合纯链救援计 unclosed_macro_blocks
一，AB 嵌套内 SR/FS 不泄漏）。%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 SR 深度：此前已正
确 pin 住（余段 ADD 入表/嵌套模板不泄漏，嵌套
纯链 SR 不展开外层点）。

新增 SZ pin（check4 +1，86→87）：
test_sz_drill_second_slot_axis_and_pure_chain，
覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 87、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 4b00f9d）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1130B 43325403bf8c…、check3 292B 5ff4c2b1233f…、
check4 5993B bc8d46867c06…（本轮剥路径口径，改
前/改后同法；字节数与 SY 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（TA 轮，队列 H step 124）

钻孔第二槽端点轴间段与第三槽/尾段工具序组合、
G085 第二槽定义段 E 链 R 槽同族复核，E 参数空
格指数链第二槽端点同族复核，%AM 纯 "0" 链后
%ADD/%AB 嵌套救援计数复核，%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度。合成量化、pin +
计数对账，两提交，no push。
