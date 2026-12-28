# Round RY 报告（队列 H step 96）

基线 HEAD 4538d91（Round RX 报告）。代码提交 5949f3c
（本报告单独提交，no push）。任务两项（RX §4 提案）：
%FS/%ADD/%LP/%SR 前缀+余段同物理行推广 RX 口径、
钻孔注释内工具定义入表窄修。

## 1. 合成量化（改前实测）

Gerber 同物理行前缀+余段整行进 % 分支 continue：

- "%FSLAX22Y22*%G04 Via Start*"：小数位与节名全吞，
  via 空（分行真值 (1.0, 2.0)）。
- "%ADD10C,1.0*%X100000Y200000D03*"：光圈与坐标全吞；
  "%ADD10C,1.0*%%ADD11R,2.0X3.0*%" 更甚——10 号 raw
  被污染为 "1.0*%%ADD11R,2.0X3.0"、11 号丢失。
- "%LPC*%X100000Y200000D03*"：坐标吞、clear 图元计数
  0（分行 1），后续 dark 点正常。
- "%SRX2Y1I100000J0*%X100000Y200000D03*"：开块参数因
  余段解析失败，实例 0、malformed 1、块内点吞；
  "%SR*%X300000Y200000D03*" 闭块被当新开块（块数 2、
  malformed 2），块外点吞、原块未闭合。
- 未知前缀 "%TF.FileFunction,Copper*%+坐标" 同样整吞
  （本轮不拆，pin 披露，见 §4）。

钻孔 tool_re 全文 finditer，注释参与工具表：

- 注释行/行尾 ";T1C9.9" 覆盖真 T1C1.0，直径 9.9；
  仅注释定义时直径凭空 9.9（真值 None）。
- 坐标行尾注释 ";T2" 还切换当前工具：本点与后续点
  直径先错为 2.0（真值 1.0）。

## 2. 改动

Gerber 前缀拆逻辑行（`parse_gerber` 逐行入口，替代
RX 的 %MO 专用剥离）：已知前缀 FS/MO/LP/SR/ADD 与
非空余段拆成两条逻辑行，前缀走原 % 分支、余段紧随
按正常逐行解析，余段可再带前缀链式拆。同行口径与
分行逐字等价：LP/SR 图元边界 flush、FS 小数位、
ADD 定义时单位（RW）的先后语义不变——ADD 在 MO 前
定义时单位为旧单位、MO 在 ADD 前为新单位，双向 pin。
未知 % 前缀（%TF/%AM 等）不拆，保持整行吞既有口径。

钻孔注释排除（`_parse_drill_text`）：工具表逐行只取
";" 前代码段匹配；坐标行同样先剥行尾注释再选工具/
读坐标。与 RX 单位判定同口径。

新增 RY pin（check4 +1）：同行 FS/ADD/ADD+ADD/链式
FS+ADD+G04/ADD+MO/LP/SR 开/SR 闭/未知 TF 披露九例，
钻孔注释五例计数对账（点数与直径逐一）。既有 pin
无语义更新。改后合成全回分行真值。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全 rc=0：
check1 26、check2 51、check3 60、check4 60（+1）、
kicad 14、report_html/inject/attribute PASS、coverage
audit rc=0。

零案例改前抓基线、改后同法序列化（cli 四检查好样本，
剥路径字段、sort_keys）cmp 四文件逐字一致，无
malformed 键：check1 16B 6e96a492bc9f…、check2
2159B ec26bbc66d5d…、check3 322B b70c1afcdc8f…、
check4 4624B e6727ea43ba9…（与 RW 同口径逐字同；
RX 的 check4 4750B 系剥字段口径差，RX 报告已注）。

## 4. 下轮提案（RZ，队列 H step 97）

同行余段残留收尾评估+窄修：未知 % 前缀（%TF/%TA/
%TD 属性、%AM 光圈宏）+余段仍整行吞，评估泛化为
任意 %..% 扩展命令拆行（注意 %AM 宏体含 * 分隔、
属性值含 * 的截断风险）或维持 pin+披露；非 % 前缀
同行：G04 注释+坐标同行仍吞坐标（合成已实测 via
空），双坐标命令/D 代码+坐标同行已正确（补 pin）。
合成量化、pin + 计数对账，两提交，no push。
