# Round SW 报告（队列 H step 120）

基线 HEAD e26c294（Round SV 报告）。代码提交 171de4a
（本报告单独提交，no push）。任务三项（SV §3 提
案）：钻孔 R 偏移空指数与槽端点空指数降级口径统
一、G085 轴间交错与第二槽定义段组合，E 参数空格
指数链分隔前同族复核，%AM 纯 "0" 链后 %ADD/%AB
嵌套救援计数复核，%AB 余段纯链后 %SR/%FS 与嵌
套块纯链 ADD 深度。合成证明先行，改前一洞坐实，
其余形态已正确 pin 住。

## 1. 改动（代码提交 171de4a）

钻孔 R 偏移空指数与槽端点统一：改前偏移
X5eY0/X5e+Y0/Y0e/Y0e+ 指数 \d+ 使 repeat 整式
不匹配，重复点整组丢失、尾段 G91 一并丢、尾随
合法 T2 降级 None，与槽端点空指数截尾数保几何
（SV）不一致。现偏移组指数可空、token 截尾数同
槽端点，重复照常逐轮累加、尾段合法工具/G 码
pending，畸形尾 T2XYZ 仍降级；槽端点空指数维
持 SV 单轴/截尾口径（畸形尾 G91 不 pending），
R 次数空指数 R2e 仍畸形重复整段跳过、基点不
丢，完整指数 X5e-1 与首组空指数 RQ 整行不入账
不变。G085 轴间交错（X3G91Y3/X3G93Y3）与第二
槽定义段组合（合法定义入表、畸形指数空格定义段
清槽降级）此前已正确 pin 住。

E 参数空格指数链分隔前同族复核：此前已正确 pin
住（链中畸形指数空格分隔前/第二槽前同口径降级
清槽，完整指数后 E 参数与空格分隔 E 参数仍合法
入表）。

%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计数复核：此
前已正确 pin 住（闭合纯链 ADD 入表/AB 嵌套模板
不泄漏零计数，未闭合纯链救援计
unclosed_macro_blocks 一）。%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度：此前已正确 pin
住（余段 SR 展开/FS 格式生效，嵌套内 ADD 不入
外表）。

新增 SW pin（check4 +1，83→84）：
test_sw_drill_offset_empty_exponent_g085_and_pure_chain，
覆盖三项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 84、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 e26c294）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1130B 43325403bf8c…、check3 292B 5ff4c2b1233f…、
check4 5731B 81530f254f4f…（本轮剥路径口径，改
前/改后同法；字节数与 SV 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SX 轮，队列 H step 121）

钻孔 R 偏移空指数与槽孔分隔前段交错、G085 轴间
多模式码序与第二槽 E 链组合，E 参数空格指数链第
二槽前同族复核，%AM 纯 "0" 链后 %SR/%FS 嵌套
救援计数复核，%AB 余段纯链后 %ADD/%AB 嵌套与
嵌套块纯链 SR 深度。合成量化、pin + 计数对账，
两提交，no push。
