# Round SO 报告（队列 H step 112）

基线 HEAD 27dcf08（Round SN 报告）。代码提交 03b5e33
（本报告单独提交，no push）。任务三项（SN §3 提案）：
钻孔工具表 G 码剥离与定义参数边界、R 尾段多 G 码
交错 T 段 pending，%AM 纯 G04/0 尾段计数同族与
注释链后 %AB/%AM 嵌套救援，%AB 余段注释链后
%LP/%MO 与嵌套块纯 "0" 段深度。合成证明先行，
改前实测四洞坐实（非模式 G 定义/选择降级当前工具、
G 后/空格垃圾畸形重定义沿用旧直径、R 尾段多 G
交错定义段 G91 pending 丢失、%AM G04+0 序不对称
零计数、%AB 纯 "0" 余段 LP/MO 静默丢失），其余
形态已正确 pin 住。SN 一处旧 pin 语义更新注明
（G04+纯 "0" 链计未闭合一）。

## 1. 改动（代码提交 03b5e33）

钻孔 G 码剥离统一 strip_g_codes：此前工具表扫描
只剥非字母后 G 码且空格占位、行首选择段只剥模式
码，T2G05C1.1/T2G85C1.1/T2G05 定义入表却序列
校验不过、当前工具降级 None 次点直径丢失，
T2CG91 1.1 字母后 G 码不剥定义不入表，
T2G91XYZC1.1 空格占位使垃圾不相邻、T2 XYZC1.1
裸空白终结判合法选择，畸形重定义均沿用旧直径。
现任意位置 G 码整段剥除（两侧数字/点号时空格
占位防数值粘连，T2C1G91.1 不拼 1.1 垃圾移除
不变），工具表/行首 pre 同口径，模式码生效不变；
tool_re 负前瞻终结符认下一 T 段（剥后多工具段
相邻 T2F00T3C1.1 不误移除，SN 回归修复）、空白
终结须后随行尾/下一 T 段、垃圾 token 不吞下一
T 段。R 尾段多 G 交错：此前尾段工具段内只抽
G90/G91/G93，T2G05G91C1.1/T2G91G05C1.1 非模式
G 码使 C 续段无段可归、整尾不匹配、G91 pending
静默丢失；现任意 G 码交错，模式 pending、其余
忽略，定义不切换，与 R 尾段任意 G 码 SN 口径
一致。其余多 G 序（G05G91T2/T2G91G05/G93 交错）
此前已正确 pin 住。

%AM 纯 G04/0 尾段计数同族：此前 SN 纯 "0" 豁免
含注释链在前，G04 note*0*%ADD 同行零计数，分行
等价与逆序 0*G04 note*%ADD 均计一，序不对称。
现尾随注释链全为纯 "0" 段才豁免（0*0* 同行/
分行零计数不变），链内含 G04/0 note 段计一，
图元段后 G04+0 链同计。注释链后 %AB 嵌套开块/
%AM 宏救援此前已正确 pin 住（嵌套模板不泄漏、
宏入表、未闭合计一）。

%AB 余段注释链后 %LP/%MO 与嵌套纯 "0" 深度：
此前 strip_g04_comment 的 0 注释须后随空白，纯
"0" 段不剥，闭合余段 0*%LPC*%/G04 note*0*
%MOIN*%/0*G04 note*%MOIN*% 极性/单位静默丢失，
与 0 note 链不一致。现段首/"*"/"%" 后纯 "0" 段
（0 后即 "*" 分隔）同剥至分隔符，余段 % 命令
照常生效；"0.5" 数值段不误剥。嵌套块内纯 "0"
段后 G04 注释内假开/假闭 token 不计深度 pin 住。

新增 SO pin（check4 +1，75→76）：
test_so_drill_g_strip_am_pure_tail_and_ab_pure_zero，
覆盖三项全部口径与计数对账；SN 旧 pin 一处语义
更新（G04+纯 "0" 链 {}→未闭合一）。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 76、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 27dcf08）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
2072B 070de4491138…、check3 322B b70c1afcdc8f…、
check4 4737B 91db48fbf5bb…（本轮剥路径口径，改
前/改后同法；字节数与 SN 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SP，队列 H step 113）

钻孔 G 码剥离与坐标段/槽孔段组合、定义参数空格
序与多定义 G 交错，%AM 纯 "0" 链后 %AB/%AM
嵌套救援计数同族，%AB 余段纯 G04/0 链后 %SR/%FS
与嵌套块纯段混合深度。合成量化、pin + 计数对账，
两提交，no push。
