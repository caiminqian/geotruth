# Round SR 报告（队列 H step 115）

基线 HEAD 3d4040f（Round SQ 报告）。代码提交 bcd0fbb
（本报告单独提交，no push）。注：SR 为轮次字母，与
Gerber %SR（step-repeat）无关。任务三项（SQ §3 提
案）：钻孔中段/尾段工具段与 G 码文本序、R 槽孔多
G 尾段 pending 边界，定义参数指数边界尾段/R 尾段
同族与 E 参数序，%AM 纯 "0" 链后 %LP/%MO 救援与
同行纯链 %SR 计数，%AB 余段纯链后 %ADD 与嵌套块
纯链 %SR 深度；追加 SQ 交叉验证窄残留（E 参数空
格无符号值过拒）。合成证明先行，改前实测两洞坐实
（中段/尾段畸形工具段静默沿用旧直径、S1E 2 过
拒），其余形态已正确 pin 住。

## 1. 改动（代码提交 bcd0fbb）

钻孔中段/尾段工具段与 G 码文本序、R 槽孔多 G 尾
段 pending：中段工具+G 与 R 段码文本序、尾段多工
具段末个选择、G93 pending 零点为本行末点、R 槽
孔多 G 尾段末个模式为准、非模式忽略、第二 G85
畸形尾不猜，此前已正确 pin 住。

定义参数指数边界尾段/R 尾段同族与 E 参数序：E 参
数序此前已正确（E 在 C 前/空格分隔 E 为参数、C
值粘连 E 为直径指数）；唯尾段/中段畸形工具段
（X1Y1T2S 1e -2 指数符号空格、X1Y1T2XYZ 垃圾
尾、R 尾段 ..R2X5Y0T2S 1e -2、中段
..T2S 1e -2R..）整尾不匹配，pending 选择静默丢
弃、次点沿用旧工具直径，与同选择独立成行整行降
级 None 及工具表移除条目不一致。现畸形工具段
pending 降级 None 不沿用旧直径，畸形段前已消费
的模式码按文本序 pending（X1Y1G91T2XYZ 次点增
量、直径 None），畸形段后内容不猜；无工具段的畸
形尾（第二 G85 槽等）维持旧口径不降级。

追加残留（SQ 交叉验证）：T2C1.1S1E 2 大写 E 参数
字母后空格接无符号值被 SQ 新负前瞻过拒、直径
None。定口径：大写 E+空格+无符号数字放行作 E 参
数（选择段/尾段/直径粘连 C1.1E 2 同口径），小写
e+空格（S1e 2）与 e/E+空格+符号（S1E -2、
C1.1E -2）仍整段畸形移除。

%AM 纯 "0" 链后 %LP/%MO 救援与同行纯链 %SR 计
数：此前已正确 pin 住（LPC 清除极性计数、LPD 照
常、MO 单位生效，同行纯链真终结零未闭合计数、SR
展开计数对账）。%AB 余段纯链后 %ADD 与嵌套块纯
链 %SR 深度：此前已正确 pin 住（余段 ADD 入表可
选、嵌套内 SR 不泄漏不计深度、余段 SR 展开计数
对账）。

新增 SR pin（check4 +1，78→79）：
test_sr_drill_mid_tail_tool_order_and_pure_chain，
覆盖三项+追加项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 79、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 3d4040f）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 63B f1526b192434…、check2
1204B 142f32167c9c…、check3 341B f33d84e708a1…、
check4 6605B c008740369df…（本轮剥路径口径，改
前/改后同法；字节数与 SQ 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SS 轮，队列 H step 116）

钻孔畸形尾段工具降级与第二槽孔/G85 组合边界、E
参数空格小数/负值序与定义参数 E 链，%AM 纯 "0"
链后 %ADD/%AB 嵌套救援计数，%AB 余段纯链后
%LP/%MO 与嵌套块纯链 ADD 深度。合成量化、pin +
计数对账，两提交，no push。
