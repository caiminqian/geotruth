# Round SS 报告（队列 H step 116）

基线 HEAD 2484cdd（Round SR 报告）。代码提交 cc00760
（本报告单独提交，no push）。任务三项（SR §3 提
案）：钻孔畸形尾段工具降级与第二槽孔/G85 组合边
界、E 参数空格小数/负值序与定义参数 E 链，%AM 纯
"0" 链后 %ADD/%AB 嵌套救援计数，%AB 余段纯链后
%LP/%MO 与嵌套块纯链 ADD 深度；追加 SR 交叉验证
窄残留（垃圾尾内嵌 T+数字误触发降级）。合成证明先
行，改前实测两洞+追加残留坐实，其余形态已正确
pin 住。

## 1. 改动（代码提交 cc00760）

钻孔畸形尾段工具降级与第二槽孔/G85 组合边界：改
前两洞。槽孔分隔前工具段被坐标扫描吞没——合法选
择 X10Y10T2G85X3Y3 的 T2 pending 静默丢失、次点
沿用旧直径，畸形段 X10Y10T2XYZG85X3Y3 槽端点照
常执行且不降级（带 R 整组重复同），与畸形段后内
容不猜（SR）不一致。第二 G85 落尾段后轴 token 使
整尾不匹配，其后合法工具/G 码一并触发 SR 畸形降
级（..G85X4Y4T2 次点直径 None、G91 丢失），与第
二槽单独出现不降级（SR pin）不一致。现记录槽孔
分隔前段：合法工具段 pending 序在中段/尾段之前，
畸形段清槽孔第二端点与重复整组不猜并降级 None；
尾段第二槽段（G85+轴段）整段跳过不入账，其后合
法段照常 pending、畸形工具段仍降级，第二槽前已
收集模式码维持 SR 口径不 pending（G91 在第二槽前
不切换，工具段照常 pending）。

追加残留（SR 交叉验证）：垃圾尾内嵌 T+数字
X1Y1ABT2 此前误触发畸形工具降级 None，内嵌 T 非
工具段起点。现降级判定加词界 (?<![A-Za-z])T\d，
空格/行首 T 段畸形仍降级，报告已注明。

E 参数空格小数/负值序与定义参数 E 链：此前已正确
pin 住（E 空格小数/点号值合法入表、E 空格符号仍
整段畸形移除、E 链重复参数同 S/F 重复口径忽略、
直径指数后 E/S 负值参数合法、尾段 E 空格小数选择
切换）。

%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计数：此前已正
确 pin 住（纯链真终结后 ADD 入表可选、AB 模板不
泄漏，未闭合纯链 %ADD/%AB 救援计
unclosed_macro_blocks 一）。%AB 余段纯链后
%LP/%MO 与嵌套块纯链 ADD 深度：此前已正确 pin 住
（余段 LPC 清除极性计数、MO 单位生效，嵌套内
ADD/LP 不泄漏不计深度）。

新增 SS pin（check4 +1，79→80）：
test_ss_drill_slot_boundary_e_chain_and_pure_chain，
覆盖三项+追加项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 80、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 2484cdd）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1137B ea5de79c6464…、check3 292B 5ff4c2b1233f…、
check4 5504B 250e38c0525e…（本轮剥路径口径，改
前/改后同法；字节数与 SR 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（ST 轮，队列 H step 117）

钻孔槽孔分隔前 G 码/工具序与第二槽单轴端点尾段边
界、E 参数空格指数值与定义参数重复链同族，%AM 纯
"0" 链后 %SR/%FS 嵌套救援计数，%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 LP/MO 深度。合成量化、
pin + 计数对账，两提交，no push。
