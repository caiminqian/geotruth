# Round TA 报告（队列 H step 124）

基线 HEAD 137e624（Round SZ 报告）。代码提交 39cdeaf
（本报告单独提交，no push）。任务五项（SZ §3 提
案）：钻孔第二槽端点轴间段与第三槽/尾段工具序组
合、G085 第二槽定义段 E 链 R 槽同族复核，E 参数
空格指数链第二槽端点同族复核，%AM 纯 "0" 链后
%ADD/%AB 嵌套救援计数复核，%AB 余段纯链后
%SR/%FS 与嵌套块纯链 ADD 深度。合成证明先行，
改前一洞坐实，其余形态已正确 pin 住。

## 1. 改动（代码提交 39cdeaf）

第二槽轴间模式码被第三槽清掉（本轮洞）：改前
parse_tail_segments 每遇 G85 codes.clear()，第
三槽把第二槽端点轴间已收集的 G91/G93 一并清掉
——X10Y10G85X3Y3G85X4G91Y4G85X5T3Y5 次点走绝
对 (1,1)，与无第三槽时 SZ pending (4,4)、第一
端点轴间后接第二槽仍 pending 均不一致，R 槽同
形态同丢。现轴间段收集的模式码标记受保护，清码
只清未保护段（槽前普通码维持 SS 不 pending 口
径）；序末个为准（第二槽 G91+第三槽 G90 走绝对、
反序走增量），畸形段仍降级 None，尾段工具序
（轴间后 T2、尾 T3）照常 pending。

G085 第二槽定义段 E 链 R 槽同族与 E 参数空格指
数链第二槽端点同族复核此前已正确（合法链入表不
切换、链中畸形降级，裸槽/R 槽/Y 首三处同口径）。

%AM 纯 "0" 链后 %ADD/%AB 嵌套救援计数复核：此
前已正确 pin 住（闭合纯链零计数，未闭合纯链救援
计 unclosed_macro_blocks 一，AB 内 ADD 不入
表）。%AB 余段纯链后 %SR/%FS 与嵌套块纯链 ADD
深度：此前已正确 pin 住（余段 SR 展开/FS 生效，
嵌套内 ADD 不生效不计深度）。

新增 TA pin（check4 +1，87→88）：
test_ta_drill_third_slot_axis_and_pure_chain，
覆盖五项全部口径与计数对账。

## 2. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全
rc=0：check1 26、check2 51、check3 60、
check3_dedup 12、check4 88、kicad 14、
disposition 16、transform 8、report_html/inject/
attribute PASS、coverage audit rc=0，其余
arc/pad/pour/demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 137e624）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段、
sort_keys）四文件逐字一致，无 malformed 键、无
unclosed 键：check1 16B 6e96a492bc9f…、check2
1095B 75aeab6c6f98…、check3 292B 5ff4c2b1233f…、
check4 5990B b71c9c54ac8d…（本轮剥路径口径，改
前/改后同法；字节数与 SZ 报告口径不同、不可
跨轮比）。

## 3. 下轮提案（TB 轮，队列 H step 125）

钻孔第三槽端点轴间段与第四槽/尾段工具序组合、
G085 第三槽定义段 E 链 R 槽同族复核，E 参数空
格指数链第三槽端点同族复核，%AM 纯 "0" 链后
%SR/%FS 嵌套救援计数复核，%AB 余段纯链后
%ADD/%AB 嵌套与嵌套块纯链 SR 深度。合成量化、
pin + 计数对账，两提交，no push。
