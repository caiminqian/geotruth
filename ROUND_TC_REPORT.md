# Round TC 报告（队列 H step 126）

基线 HEAD 6bc708a（Round TB 报告）。代码提交 3c4584f
（本报告单独提交，no push）。任务五项（TB §3 提
案）：钻孔第四槽端点轴间段与第五槽/尾段工具序组
合、G085 第四槽定义段 E 链 R 槽同族复核，E 参数
空格指数链第四槽端点同族复核，%AM 纯 "0" 链后
%LP/%MO 嵌套救援计数复核，%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度。合成证明先行，
改前一洞坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 3c4584f）

%AB 余段纯 "0" 链无 "*" 分隔救援失效（本轮
洞）：改前 %AB*%0*0%SRX2Y2I1J1*%/%FSLAX24Y24*%/
%LPC*%/%MOIN*%/%ABD11*% 末个纯 "0" 后即 "%"
非空白/"*" 不剥，余段 "0%SR.." 链救援不认——
SR 计 step_repeat_malformed_blocks 一不展开、FS
不生效坐标错位十倍、LP 极性/MO 单位静默丢失、
嵌套 AB 模板几何 (5,6) 泄漏、直跟坐标
0X100000Y200000D03* 整吞，与纯链带 "*" 分隔余
段（SO）及 %AM 纯链同行救援（TB）均不一致。现
strip_g04_comment 认纯 "0" 直跟 % 扩展命令/真命
令形态时只剥 "0" 本身、命令照常救援；"0 %AB*%
fake" 空格形态维持注释口径（假 token pin 不
变）。嵌套内纯链 ADD 不生效不计深度、余段纯链
带分隔 SR/FS 此前已正确。

钻孔第四槽端点轴间段与第五槽/尾段工具序组合此前
已正确（TA 受保护码口径泛化：第四槽轴间 G91/G93
不被第五槽清掉，序末个为准，畸形段仍降级，尾段
工具序照常）。G085 第四槽定义段 E 链 R 槽同族与
E 参数空格指数链第四槽端点同族复核此前已正确
（合法链入表不切换、链中畸形降级，裸槽/R 槽/Y
首三处同口径）。

%AM 纯 "0" 链后 %LP/%MO 嵌套救援计数复核：此前
已正确 pin 住（TB 纯链救援口径泛化：同行/体行/
空格变体均计 unclosed_macro_blocks 一并救援，LP
极性/MO 单位生效，纯链真终结零计数）。

新增 TC pin（check4 +1，89→90）：
test_tc_drill_fifth_slot_axis_and_pure_chain，
覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 90、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 6bc708a）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段与根路
径、sort_keys）四文件逐字一致，无 malformed 键、
无 unclosed 键：check1 63B f1526b192434…、check2
1204B 142f32167c9c…、check3 341B f33d84e708a1…、
check4 6474B 3e4f4f9dac4e…（本轮剥路径口径，改
前/改后同法；字节数与 TB 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（TD 轮，队列 H step 127）

钻孔第五槽端点轴间段与第六槽/尾段工具序组合、
G085 第五槽定义段 E 链 R 槽同族复核，E 参数空
格指数链第五槽端点同族复核，%AM 纯 "0" 链后
%ADD/%AB 嵌套救援计数复核，%AB 余段纯链后
%LP/%MO 与嵌套块纯链 SR 深度。合成量化、
pin + 计数对账，两提交，no push。
