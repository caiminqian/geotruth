# Round TB 报告（队列 H step 125）

基线 HEAD f67784d（Round TA 报告）。代码提交 2dafbae
（本报告单独提交，no push）。任务五项（TA §3 提
案）：钻孔第三槽端点轴间段与第四槽/尾段工具序组
合、G085 第三槽定义段 E 链 R 槽同族复核，E 参数
空格指数链第三槽端点同族复核，%AM 纯 "0" 链后
%SR/%FS 嵌套救援计数复核，%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 SR 深度。合成证明先行，
改前一洞坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 2dafbae）

%AM 纯 "0" 链未闭合同行 %SR/%FS 救援失效（本轮
洞）：改前 %AMFOO*1,1,1,0,0,0*0*0%SRX2Y2I1J1*%
无 "*%" 分隔，find_am_terminator 把 %SR 自身
"*%" 当宏终结整吞——SR 不展开计
step_repeat_malformed_blocks 一、%FS 不生效（坐标
按旧格式错位十倍）、未闭合零计数，与纯链后分行
% 命令救援+计数、注释链同行救援（SL）均不一致；
体行纯链、空格变体（*0 %SR、* 0%SR）同丢，ADD/AB
同族（AB 模板几何泄漏）。现 find_am_terminator
认纯 "0" 段后 % 扩展命令作救援点（返回其 "%"
位置，调用方以 segment[end]=="%" 区分真终结
"*%"），吞噬与单行扫描两路径均计
unclosed_macro_blocks 一并插回救援；纯链真终结
*%SR/*%ADD 零计数不变，"0 note"/图元段后 % 不
触发。

钻孔第三槽端点轴间段与第四槽/尾段工具序组合此前
已正确（TA 受保护码口径泛化：第三槽轴间 G91/G93
不被第四槽清掉，序末个为准，畸形段仍降级，尾段
工具序照常）。G085 第三槽定义段 E 链 R 槽同族与
E 参数空格指数链第三槽端点同族复核此前已正确
（合法链入表不切换、链中畸形降级，裸槽/R 槽/Y
首三处同口径）。

%AB 余段纯链后 %ADD/%AB 嵌套与嵌套块纯链 SR 深
度：此前已正确 pin 住（余段 ADD 入表、嵌套内
SR/ADD 不生效不计深度）。

新增 TB pin（check4 +1，88→89）：
test_tb_drill_fourth_slot_axis_and_pure_chain，
覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 89、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 f67784d）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段与根路
径、sort_keys）四文件逐字一致，无 malformed 键、
无 unclosed 键：check1 54B 58259a9f7997…、check2
1108B ddf91657e374…、check3 335B 62db1ebe1952…、
check4 4792B 52b244eae562…（本轮剥路径口径，改
前/改后同法；字节数与 TA 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（TC 轮，队列 H step 126）

钻孔第四槽端点轴间段与第五槽/尾段工具序组合、
G085 第四槽定义段 E 链 R 槽同族复核，E 参数空
格指数链第四槽端点同族复核，%AM 纯 "0" 链后
%LP/%MO 嵌套救援计数复核，%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度。合成量化、
pin + 计数对账，两提交，no push。
