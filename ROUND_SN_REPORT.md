# Round SN 报告（队列 H step 111）

基线 HEAD 6dfc388（Round SM 报告）。代码提交 6cabd65
（本报告单独提交，no push）。任务三项（SM §3 提案）
加 SM 交叉验证追加一窄残留：钻孔尾段多工具段 G 码
交错与 R 中段 T/G 组合 pending 边界；%AM 注释链后
%MO/%LP 救援与同行图元注释链 % 命令计数同族审计；
%AB 余段注释链后 %SR/%FS 与嵌套块空格 0/G04 混合
注释深度；同行 %AM 纯 "0" 尾段未闭合计数对齐分行。
合成证明先行，改前实测三洞坐实（多工具段 G 码交错
定义段误删选择条目、R 尾段非模式 G 码重复整段丢失、
纯 "0" 尾段同行多计未闭合），其余形态已正确 pin 住。

## 1. 改动（代码提交 6cabd65）

钻孔多工具段 G 码交错：此前尾段/行首/R 中段
T2G91T3C1.1（G05/F00 变体同）被 tool_re 作畸形垃圾
整段匹配，选择段 T2 条目被移除、次点直径 None，与
分行等价（选 T2+增量、定义 T3 不切换）不一致。现
工具表扫描前剥独立 G 码（空格占位防 token 粘连，
G 码非工具参数、SL 选择段排除 G 同口径），定义段
照常入表、选择段不误移除；畸形尾 T1G91XYZ 剥后仍
垃圾移除。R 中段 T/G 组合（T2G91R..T3G90）pending
此前已正确，pin 住。R 尾段 G 码边界：此前尾段只认
G90/G91/G93，X10Y10R2X5Y0G05T2 非模式 G 码使
repeat_match 整式不匹配，重复点与尾随选择一并丢失，
与 R 中段 G05/坐标尾段 G05T2 不一致。现尾段任意
G 码，模式码 pending、其余忽略；无端点 G85 尾只
降级槽段、重复照常；垃圾尾 ZZ/GXYZ 仍整段不认。

%AM 注释链 %MO/%LP 救援与同行图元链计数同族审计
此前已正确，pin 住：%MO 单位/%LP 极性分行与同行
图元+注释链均救援生效计未闭合一，%TF/%IR/%ABD
同行图元链计数同族一致。追加残留：同行纯 "0" 尾段
%AMFOO*..*0*%ADD.. 此前被当注释链尾计未闭合一，
分行等价形态（0*%ADD.. 行）*% 为真终结零计数；
现纯 "0" 段后 *% 对齐分行真终结不计（注释链在前
同），"0 note"/G04 尾段计一不变。

%AB 余段注释链后 %SR/%FS 与嵌套空格 0/G04 混合
深度此前已正确，pin 住：余段链后 %FS 小数位/%SR
展开/%MO 单位/%LP 极性照常生效，嵌套块内空格/Tab
0/G04 混合注释（两序）假开/假闭 token 不计深度，
模板几何不泄漏、光圈入表口径不变。

新增 SN pin（check4 +1，74→75）：
test_sn_drill_multi_tool_g_interleave_and_comment_chain_mo_lp，
覆盖三项+追加残留全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 75、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 6dfc388）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1130B 43325403bf8c…、check3 292B 5ff4c2b1233f…、
check4 5961B be13f9562ebe…（本轮剥路径口径，改
前/改后同法；字节数与 SM 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SO，队列 H step 112）

钻孔工具表 G 码剥离与定义参数边界、R 尾段多 G 码
交错 T 段 pending，%AM 纯 G04/0 尾段计数同族与
注释链后 %AB/%AM 嵌套救援，%AB 余段注释链后
%LP/%MO 与嵌套块纯 "0" 段深度。合成量化、pin +
计数对账，两提交，no push。
