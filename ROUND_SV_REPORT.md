# Round SV 报告（队列 H step 119）

基线 HEAD b45062f（Round SU 报告）。代码提交 5beb5be
（本报告单独提交，no push）。任务三项（SU §3 提
案）：钻孔直径指数空格与槽孔分隔前定义段交错、
G085 与第二槽/G93 组合边界，E 参数空格指数链尾
段同族，%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数
复核，%AB 余段纯链后 %ADD/%AB 嵌套与嵌套块纯
链 SR 深度；追加 SU 交叉验证窄残留（无分隔前段
空指数槽/裸槽整组丢基点）。合成证明先行，改前
残留坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 5beb5be）

追加残留（SU 交叉验证）：无分隔前段空指数槽
X10Y10R2X5Y0G85X3eY3 与裸槽 X10Y10G85X3eY3
改前外层 repeat/轴扫描指数 \d* 认槽 token 值
"3e"、float 失败整组丢基点、次点不降级，与 SU
分隔前段形态（基点+单轴端点照常、余段畸形尾降
级）不一致。现 repeat 外层偏移/槽正则指数统一
\d+，尾段救援分隔前段可空，R 槽落 SU 单轴端点
整组逐轮偏移（无工具段畸形尾不降级同 SR 口
径）；裸槽端点空指数截尾数、端点 (3,3) 同 ZZ
垃圾口径，首组空指数维持 RQ 整行不入账。基点
不丢，X3e+/Y3e 变体同 pin。

钻孔直径指数空格与槽孔分隔前定义段交错、G085
与第二槽/G93 组合边界：此前已正确 pin 住（畸形
指数空格定义段分隔前/第二槽前同口径清槽降级、
段前模式码文本序 pending，G085 第二槽整段跳
过、G93 零点为本行末点，G0085 同 G085）。

E 参数空格指数链尾段同族：此前已正确 pin 住
（链中畸形指数空格尾段/分隔前/第二槽前同口径
降级清槽，完整指数后 E 参数与空格分隔 E 参数仍
合法入表）。

%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数复核：此
前已正确 pin 住（闭合纯链 SR 展开/FS 格式生效
零计数，未闭合纯链救援计 unclosed_macro_blocks
一，SR 内嵌 AB 模板不泄漏）。%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 SR 深度：此前已正
确 pin 住（余段 ADD 入表/AB 嵌套模板不泄漏，
嵌套内 SR 不生效、尾随 unmatched 关闭计
step_repeat_malformed_blocks 一）。

新增 SV pin（check4 +1，82→83）：
test_sv_drill_exponent_slot_g085_and_pure_chain，
覆盖三项+追加残留全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 83、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 b45062f）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1204B c59259307a25…、check3 292B 5ff4c2b1233f…、
check4 7038B 65b51363e299…（本轮剥路径口径，改
前/改后同法；字节数与 SU 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SW 轮，队列 H step 120）

钻孔 R 偏移空指数与槽端点空指数降级口径统一、
G085 轴间交错与第二槽定义段组合，E 参数空格指
数链分隔前同族复核，%AM 纯 "0" 链后 %ADD/%AB
嵌套救援计数复核，%AB 余段纯链后 %SR/%FS 与嵌
套块纯链 ADD 深度。合成量化、pin + 计数对账，
两提交，no push。
