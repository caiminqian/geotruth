# Round SE 报告（队列 H step 102）

基线 HEAD 24733bc（Round SD 报告）。代码提交 c6ad40f
（本报告单独提交，no push）。任务三项（SD §3 提案）
+ 追加一项（SD 交叉验证真残留）：%AM 未闭合披露
计数、钻孔工具其余参数畸形边界、%AM 次行真命令
形态泄漏披露评估、空行消耗首行豁免修复。合成证明
先行，改前实测四洞坐实。

## 1. 改动（代码提交 c6ad40f）

%AM 未闭合披露计数：改前前瞻判无闭合零披露，真
未闭合与误判皆无从归因。现与 SD %AB 同口径逐块
计数进 unreconciled_counts 动态键 unclosed_macro_
blocks；闭合/单行闭合不计，两未闭合计 2，真命令
救援口径不变（未闭合后 %ADD 入表、坐标入账）。
计数为「判无闭合」口径，零计数 schema 不变。

钻孔工具其余参数边界：改前直径后尾随垃圾
（T1C0.5XYZ/.5/Fabc/F）与 F/S 畸形（F1e/F1e999）
全忽略、直径照常入表；C 前参数序 T1F00S00C0.5
不匹配不入表，畸形前参重定义 T1FabcC0.5 沿用旧
条目。现 C 前/后参数须字母+有限数值序列（F 进
给/S 转速等只验形态不消费，Z 负深度/S-1 等带号
数值不判），尾随垃圾（连写/空格分隔）与畸形参
数同畸形直径口径移除、diameter=None 降级，其后
正直径恢复。合法形态不误伤：T1C0.5F00S00、空格
参数、H/Z 参数、同行多定义空格/连写
（T1C0.5T2C0.6 连写此前第二定义不匹配，现逐个
处理）均入表。直径/参数数值后加非数字点前瞻，
防正则回溯把尾数让给垃圾组。

%AM 次行真命令形态泄漏披露评估：G04/X 数值类真
命令形态宏体行（次行起）与未闭合后真命令不可区
分，触发门、注释几何泄漏幻影 via (3,4) 的 SD
量化口径不变（不猜、不另设键区分真未闭合与误
判）；本轮计数 1 使泄漏可归因，pin 住泄漏+计数
同现。首行真坐标+次行真命令同计 1。

追加（SD 交叉验证）：%AM 后空行/纯空白行消耗
首行豁免修复。改前 offset==0 被空行消耗，闭合宏
首行坐标 X300000Y400000D03 触发门判无闭合、泄
漏幻影 via (3,4)；现首个非空体行标志替代
offset==0，空行不消耗豁免，体内坐标吞噬、计数
0。空行后 %ADD 救援与计数 1 不变。

新增 SE pin（check4 +1，65→66）：
test_se_am_unclosed_drill_params_and_blank_first_line，
覆盖四项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 66、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前抓基线（git archive 24733bc 基线树）、
改后同法序列化 cmp：cli 四检查好样本（剥路径
字段、sort_keys）四文件逐字一致，无 malformed
键、无 unclosed 键：check1 16B 6e96a492bc9f…、
check2 1089B 9c851eb30df2…、check3 322B
b70c1afcdc8f…、check4 6135B c1e7b6695d51…
（本轮剥路径口径，改前/改后同法；与 SD 报告
字节数口径不同、不可跨轮比）。

## 3. 下轮提案（SF，队列 H step 103）

%AM 开行形态变体边界（无 * 终结 %AMFOO%/%AMFOO、
宏名含空格/符号时前瞻与计数口径）；钻孔工具选择
行参数畸形与定义行同行坐标边界；%AB/%AM 块内
空行与注释行对深度/终结判定的同族审计。合成量
化、pin + 计数对账，两提交，no push。
