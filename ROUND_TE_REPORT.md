# Round TE 报告（队列 H step 128）

基线 HEAD 3a06ba2（Round TD 报告）。测试提交
cd30de4（本报告单独提交，no push）。任务五项
（TD §3 提案）：钻孔第六槽端点轴间段与第七槽/
尾段工具序组合、G085 第六槽定义段 E 链 R 槽同
族复核，E 参数空格指数链第六槽端点同族复核，
%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数复核，
%AB 余段纯链后 %ADD/%AB 与嵌套块纯链 LP/MO 深
度。合成证明先行，五项改前均已正确，本轮无代
码改动、pin 住。

## 1. 改动（测试提交 cd30de4）

钻孔第六槽端点轴间段与第七槽/尾段工具序组合此
前已正确（TA 受保护码口径泛化：第六槽轴间
G91/G93 不被第七槽清掉，序末个为准，畸形段仍
降级，尾段工具序照常，R 槽同）。G085 第六槽
定义段 E 链 R 槽同族与 E 参数空格指数链第六槽
端点同族复核此前已正确（合法链入表不切换、链
中畸形降级，裸槽/R 槽/Y 首三处同口径，定义段
后接第七槽同）。

%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数复核：此
前已正确（TB 纯链救援口径泛化：同行/体行/空
格/单 "0" 变体均计 unclosed_macro_blocks 一并
救援，SR 展开、FS 生效，嵌套内纯链 SR 不展
开，纯链真终结零计数）。

%AB 余段纯链后 %ADD/%AB 与嵌套块纯链 LP/MO 深
度此前已正确（TC 余段纯链救援口径：ADD 入表
可用、嵌套 AB 模板几何不泄漏，嵌套内纯链
LP/MO 不生效不计深度，余段纯链后嵌套 LP/MO
同）。

新增 TE pin（check4 +1，91→92）：
test_te_drill_seventh_slot_axis_and_pure_chain，
覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 92、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 3a06ba2）/改后同
法序列化 cmp：cli 四检查好样本（剥路径字段与根
路径、sort_keys）四文件逐字一致，无 malformed
键、无 unclosed 键：check1 16B 6e96a492bc9f…、
check2 1149B 9535b934ae30…、check3 292B
5ff4c2b1233f…、check4 6018B e0c44000ce80…
（本轮剥路径口径，改前/改后同法；字节数与 TD
报告口径不同、不可跨轮比）。

## 3. 下轮提案（TF 轮，队列 H step 129）

钻孔第七槽端点轴间段与第八槽/尾段工具序组合、
G085 第七槽定义段 E 链 R 槽同族复核，E 参数空
格指数链第七槽端点同族复核，%AM 纯 "0" 链后
%ADD/%AB 嵌套救援计数复核，%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度。合成量化、
pin + 计数对账，两提交，no push。
