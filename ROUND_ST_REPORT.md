# Round ST 报告（队列 H step 117）

基线 HEAD 4d38fa8（Round SS 报告）。代码提交 3986c38
（本报告单独提交，no push）。任务三项（SS §3 提
案）：钻孔槽孔分隔前 G 码/工具序与第二槽单轴端点尾
段边界、E 参数空格指数值与定义参数重复链同族，%AM
纯 "0" 链后 %SR/%FS 嵌套救援计数，%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 LP/MO 深度；追加 SS 交叉
验证窄残留（第二槽前 T2G91 与单独 G91 口径不对
称）。合成证明先行，改前实测两洞+追加残留坐实，其
余形态已正确 pin 住。

## 1. 改动（代码提交 3986c38）

钻孔槽孔分隔前 G 码/工具序与第二槽单轴端点尾段边
界：改前一洞。R 偏移与 G85 之间段（T2/G91/G05/定
义段）使 repeat 正则槽组不匹配、整段落入尾段被当
第二槽跳过，X10Y10R2X5Y0T2G85X3Y3 槽端点整组丢
失、G91 pending 一并丢，与无 R 同形态（SS 分隔前
段 pending、槽端点入账）及 R 后直连 G85（SL 整组
逐轮偏移）均不一致；畸形段 R..T2XYZG85.. 重复点却
照常入账。现尾段首个 G85 前段作分隔前段（合法工
具/G 码 pending 序在偏移码后、槽端点码前，畸形段
清槽与重复整组降级 None 同 SS），其后轴段（单轴
同）作槽第二端点，余段仍作尾段；无轴段不救援。
无 R 分隔前 G/工具序、第二槽单轴尾段此前已正确
pin 住（G93 零点为本行末点，同尾段口径）。

追加残留（SS 交叉验证）：第二槽前 T2G91/G91T2 组
合 G91 此前生效、单独 G91 不 pending，口径不对
称——机制是工具段内 G 抽取吞 G85+轴段作续段，绕
过第二槽清码。统一判定取 SS 既定口径：第二槽前模
式码不 pending、工具段照常 pending（理由：第二槽
段整段不猜，其前模式码与槽段同属被跳过区段，单独
形态已 pin 此口径，组合形态不应因工具段在场改变
模式语义）；内层 G 抽取遇 G85 停、交外层第二槽分
支清码跳段。槽后 G91 照常生效，报告已注明。

E 参数空格指数值与定义参数重复链同族：此前已正确
pin 住（E 空格完整指数值合法入表、指数符号空格/空
格符号仍整段畸形移除，S/F/H/Z/E 重复参数同重复口
径忽略、重复 C 与重复段畸形整段移除，尾段 E 空格
指数选择切换）。

%AM 纯 "0" 链后 %SR/%FS 嵌套救援计数：此前已正确
pin 住（纯链真终结后 SR 展开/FS 格式生效，未闭合
纯链救援计 unclosed_macro_blocks 一）。%AB 余段纯
链后 %ADD/%AB 嵌套与嵌套块纯链 LP/MO 深度：此前
已正确 pin 住（余段 ADD 入表、嵌套 AB 模板不泄
漏，嵌套内 LP/MO 不生效不计深度）。

新增 ST pin（check4 +1，80→81）：
test_st_drill_slot_order_e_repeat_and_pure_chain，
覆盖三项+追加项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 81、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 4d38fa8）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1190B 8c25734b929c…、check3 322B b70c1afcdc8f…、
check4 4671B b89b7b0a7719…（本轮剥路径口径，改
前/改后同法；字节数与 SS 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SU 轮，队列 H step 118）

钻孔 R 槽分隔前多段交错与第二槽前定义段/G93 组合
边界、E 参数空格指数链与重复参数空格序同族，%AM
纯 "0" 链后 %ADD/%AB 嵌套救援计数复核，%AB 余段
纯链后 %SR/%FS 与嵌套块纯链 ADD 深度。合成量化、
pin + 计数对账，两提交，no push。
