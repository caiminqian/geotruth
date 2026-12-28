# Round RX 报告（队列 H step 95）

基线 HEAD cab6661（Round RW 报告）。代码提交 f38d5d9
（本报告单独提交，no push）。任务两项：钻孔单位判定
钉住（RW §4 提案）+ RV 交叉验证残留（同行 %MO、
跨单位 modal 继承 pin）。

## 1. 合成量化（改前实测）

钻孔 `_parse_drill_text` 全文子串 "METRIC" 判公制：

- INCH 头 + "; METRIC note" / ";Hole size 1 = 25.4
  METRIC" 注释：坐标/直径 (25.4, 50.8, 25.4)，大
  25.4 倍（真值 (1.0, 2.0, 1.0)）。
- 双声明 INCH→METRIC 与 METRIC→INCH 两序皆判公制
  （子串只认 METRIC 存在，不认顺序/声明位）。
- 无头仅注释含 METRIC（整行/行尾 "; METRIC"）：同样
  误判公制大 25.4 倍。无头无 METRIC：英制默认正确；
  非注释嵌 "G90METRIC"：判公制（既有非标准口径）。

Gerber 同物理行 %MO+余段：整行进 % 分支 continue，
units 不切换且余段全吞：

- "%MOIN*%X100000Y100000D03*"：via 空、units 停 mm，
  后续 Y 行亦按 mm。
- inch 中 "%MOMM*%Y200000D03*"：该点吞、units 停
  inch，后续 Y300000 误按 inch 得 76.2（真值 3.0）。
- "%MOIN*%G02...I100000J0D01*" 弧整段吞；
  "%MOIN*%%ADD10C,0.04*%" 光圈与 units 全吞。
- 跨单位 modal 单轴继承改前已正确（last_x/last_y 存
  mm）：inch→mm (25.4,50.8)→Y 单轴 (25.4,2.0)→X 单轴
  (3.0,2.0)；mm→inch (1,2)→(1,25.4)→(50.8,25.4)。
  本轮只补 pin 防回归。

## 2. 改动

钻孔头行锚定 + 无头回退（`_parse_drill_text`）：

- 首个行首 METRIC/INCH 头声明为准（后随行尾/空白/
  逗号，如 `METRIC,LZ,0000.00000`、`INCH,LZ,2:4`；
  大小写/行首空白不敏感），双声明以首个为准。
- 注释行与行尾 ";" 注释不参与判定。
- 无头声明回退：非注释代码段含 METRIC 子串判公制
  （保留 G90METRIC 类非标准形态既有口径），否则
  英制既有默认。残留披露：无头时非注释文本嵌
  METRIC 仍判公制，属回退兼容取舍，非注释误判。
- 换算/判界口径不变（英制坐标/直径 /25.4 后判界）。

Gerber 同行 %MO 窄修（`parse_gerber` 逐行入口）：

- 行首 %MOMM*%/%MOIN*% 且有余段时先切换 units，
  余段交回正常逐行解析（坐标/弧 IJ/另一 %..% 扩展
  命令皆可）；连续 %MO 前缀逐个剥、后者为准。
  无余段走原精确分支，行为不变。
- 同行 %MO+%ADD 光圈定义时单位为新单位，与 RW
  aperture_units 衔接（0.04 inch → 1.016mm）。

新增 RX pin（check4 +1）：钻孔九例计数对账（每例
恰 1 点、坐标/直径真值）、同行 %MO 五例（双向坐标、
IJ、%ADD、双前缀）、跨单位 modal 双向单轴。既有
pin 无语义更新。

改后合成对账：上列误判/吞段全回真值 (1.0, 2.0, 1.0)
与 via/弧/光圈真值；回退与默认口径不变。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全 rc=0：
check1 26、check2 51、check3 60、check4 59（+1）、
kicad 14、report_html/inject/attribute PASS、coverage
audit rc=0。

零案例改前抓基线、改后同法序列化（cli 四检查好样本，
剥路径字段、sort_keys）cmp 四文件逐字一致，无
malformed 键：check1 16B 6e96a492bc9f…、check2
2159B ec26bbc66d5d…、check3 322B b70c1afcdc8f…、
check4 4750B 8769afa789aa…。（check4 字节/哈希与
RW 不同系剥路径字段口径差，同法改前/改后一致为准；
check1–3 与 RW 逐字同。）

## 4. 下轮提案（RY，队列 H step 96）

同行余段/注释参与解析残留评估+窄修：RX 只剥 %MO
前缀，"%FS...*%+坐标"、"%ADD...*%+坐标"（及 %LP/%SR
前缀）仍整行吞（合成已实测：光圈/坐标全丢）；评估
照 RX 法泛化前缀剥离（注意 %SR/LP 图元边界语义）
或 pin+披露行式限制。钻孔侧 tool_re 全文 finditer，
注释内 ";T1C9.9" 入工具表覆盖真 T1C1.0（合成实测
直径 9.9）；评估注释行排除后工具表对账。合成量化、
pin + 计数对账，两提交，no push。
