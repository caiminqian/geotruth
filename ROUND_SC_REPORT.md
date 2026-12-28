# Round SC 报告（队列 H step 100）

基线 HEAD 14b0f0a（Round SB 报告）。代码提交 fb9def1
（本报告单独提交，no push）。任务五项（SB §3 提案
+ SA 交叉验证残留）：属性值含 "%" 余段扫描、钻孔
畸形重定义一致性、%AB 块内定义入表边界、未闭合
%AM 前瞻误吞、%TO 排除正则一致性。合成证明先行，
改前实测四洞坐实、%AB 边界改前已然。

## 1. 改动（代码提交 fb9def1）

属性值含 "%" 扫描拆行：改前 %TF/%TA/%TD 值含 "%"
（如 50%）同行余段整吞 via 空、分行正常（SB 只修
%AM）。现与单行 %AM 同法逐个扫描 "*%"、首个余段
过块首门（% G X Y D M I J *）或行尾者为终结：值内
"*%" 后续文非块首不误拆、真终结救回余段；值内
"*%" 后恰为块首字样与真终结不可区分，按终结口径
（同 SB）。%TO 纳入同口径：属性前缀与未知前缀
排除正则统一 T[AFDO]，不再走未知泛化。RZ/SA/SB
三处旧 pin（%TF 50% 整吞）语义更新并注明。

未闭合 %AM 前瞻限定（SA 交叉残留）：改前 any()
扫全部后续行，未闭合宏后文任意无关 "*%"（如
%ADD10C,1.0*%）即进吞噬、ADD 不入表，坐标在前
时整吞。现逐行前瞻限定到下一块首门行之前：真
命令（% G X Y D M I J 起）先于 "*%" 出现判无闭合
不进状态、维持旧逐行口径；宏体行以图元码数字/$
变量起不触发门，正常多行宏吞噬不变。终结行本身
以门字起（如 %ADD..*%）同判真命令、不作宏终结。

%AB 块内定义入表边界（评估+pin，无代码改动）：
块内 %ADD/%AM 为模板作用域定义，不入块外光圈表
（改前已然）：块光圈本身入表判 unknown_aperture_
shape，块内编号块外 flash 判 undefined_aperture
如实披露，不泄漏模板定义。同行开块余段内 %ADD、
块内 %AM+宏 ADD 同口径 pin 住。

钻孔畸形重定义移除旧条目：改前重定义为 inf
（T1C1e999）/超界（T1C1e308）/不完整指数（T1C1e）
时沿用旧直径 0.5，与 SB 非正移除口径不一致。现
统一移除、点 diameter=None 既有降级披露；其后正
直径重定义恢复，首定义畸形同降级。编号先解析，
超长编号仍跳过不中断整批。

新增 SC pin（check4 +1，63→64）：
test_sc_attribute_percent_am_lookahead_ab_inner_
and_drill_malformed，覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 64、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前抓基线、改后同法序列化 cmp：cli 四
检查好样本（剥路径字段、sort_keys）四文件逐字
一致，无 malformed 键：check1 16B
6e96a492bc9f…、check2 1135B 1fb690f46b9b…、
check3 322B b70c1afcdc8f…、check4 6198B
1f305ed2a4c3…（本轮剥路径口径，改前/改后同法；
与 SB 报告字节数口径不同、不可跨轮比）。

## 3. 下轮提案（SD，队列 H step 101）

钻孔非数值重定义一致性：T1Cabc/T1C 后无数字不
匹配工具正则、旧条目仍沿用，与 SC 畸形移除口径
的边界量化（合法 Excellon 工具定义形态门）；%AB
无闭合块光圈已入表时块外 flash 边界（定义成立
vs 块未闭合披露）；%AM 前瞻门字行误判量化（宏体
注释图元以门字起的非规范形态）。合成量化、pin
+ 计数对账，两提交，no push。
