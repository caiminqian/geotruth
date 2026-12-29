# Round SY 报告（队列 H step 122）

基线 HEAD c40d6e6（Round SX 报告）。代码提交 ff37e00
（本报告单独提交，no push）。任务五项（SX §3 提
案）+追加项（SX 交叉验证窄残留）：钻孔轴间工具段
与 R 偏移/槽端点轴间段序统一、G085 轴间定义段
E 链与第二槽轴间段组合，E 参数空格指数链轴间同
族复核，%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计
数复核，%AB 余段纯链后 %SR/%FS 与嵌套块纯链
ADD 深度。合成证明先行，改前一洞坐实，其余形态
已正确 pin 住。

## 1. 改动（代码提交 ff37e00）

R+槽端点轴间段第二轴丢失（追加项）：改前救援
axis_seg 只认 G 码轴间段、无分隔前段 repeat 槽组
只认首轴，端点 X3T2Y3/T2C1.1E 2Y3/ZZY3 的第
二轴落尾段丢失、端点误继承基点轴——
X10Y10R2X5Y0G085X3T2Y3 端点 (3,10) 应 (3,3)，
Y 首端点同；畸形段 T2XYZY3/T2C1.1E -2Y3 保留
单轴端点照常入账，与无 R 清第二端点不一致。现
端点首轴后段+第二轴延伸救援（不跨第二 G85，
纯空指数碎片 e/e+ 维持 SV 单轴口径），段记
axis_between 端点组同 SX 合并：合法段 pending、
定义段入表不切换、畸形段清槽降级 None（基点/
重复照常同 R 偏移轴间畸形口径），无 T 垃圾段维
持旧口径忽略；无分隔前段与分隔前段两形态同。

轴间段序统一此前已正确（基点/R 偏移/槽端点轴
间工具段与模式码文本序末个为准）。G085 轴间定
义段 E 链与第二槽轴间段组合此前已正确（定义入
表不切换、第二槽轴间合法 pending/畸形降级）；
R 槽同形态端点几何现同裸槽。E 参数空格指数链
轴间同族复核此前已正确（合法链入表、链中畸形
降级，基点/R 偏移/槽端点三处同口径）。

%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计数复核：
此前已正确 pin 住（闭合纯链零计数，未闭合纯链
救援计 unclosed_macro_blocks 一，AB 模板不泄
漏）。%AB 余段纯链后 %SR/%FS 与嵌套块纯链 ADD
深度：此前已正确 pin 住（余段 SR 展开/FS 生
效，嵌套内 ADD 不生效不计深度）。

新增 SY pin（check4 +1，85→86）：
test_sy_drill_axis_order_and_pure_chain，
覆盖五项+追加项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 86、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 c40d6e6）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1149B 9535b934ae30…、check3 292B 5ff4c2b1233f…、
check4 4191B 3e7dddc61326…（本轮剥路径口径，改
前/改后同法；字节数与 SX 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（SZ 轮，队列 H step 123）

钻孔 R 槽端点轴间段与第二槽端点轴间段组合、
G085 端点定义段 E 链 R 槽同族复核，E 参数空格
指数链端点同族复核，%AM 纯 "0" 链后 %SR/%FS
嵌套救援计数复核，%AB 余段纯链后 %ADD/%AB 嵌
套与嵌套块纯链 SR 深度。合成量化、pin + 计数对
账，两提交，no push。
