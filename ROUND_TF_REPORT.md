# Round TF 报告（队列 H step 129，实质转向轮）

基线 HEAD b280a34（Round TE 报告）。代码+测试提交
3f68ff5（本报告单独提交，no push）。TD/TE 连续两轮
零洞只 pin、槽数递增队列边际递减，本轮换面挖掘
三项：check1/2/3/extract/kicad 畸形新鲜横扫、Gerber
inch 全几何缩放评估、pin_refs 扩充候选核查。

## 1. 横扫方法与真洞（已修）

变异横扫：demo 原理图 + pcb_wired 两 fixture 全部
记录类型逐键（按类型去重）换 14 种畸形值（None/
bool/list/dict/非数字串/空串/10**400/1e308/NaN/
inf/-1/-0.5），跑 inventory/check1/check2/check3/
extract 并验输出 JSON 有限。body 键全安全、非有限
输出 0；崩溃仅记录 head 面 14 例，另 kicad 合成
探针坐实尺寸面真洞：

- parse 记录 head 非 dict（list/str/int/null/bool）
  此前只验 body，全部入口在 Record.type 的 head.get
  上 AttributeError 崩溃；head.type 为 list/dict 让
  inventory 以 unhashable key 崩溃。现 head 非 dict
  行与 JSON 解码失败行同口径跳过，非字符串 type 按
  无类型计（inventory 键 ""），合法记录不受影响。
- kicad segment width 此前只 float() 不验有限：
  inf/nan/1e308 在 copper 包络口径让 check3 崩溃
  （NaN 转 int），负宽静默缩小包络漏报（宽 3mm
  合法形态本应 HARD）。via 直径、pad 尺寸负值同
  静默漏报，pad size 缺高 IndexError 崩溃，超大
  有限角双角相加溢出 inf，非法 UTF-8 严格解码
  崩溃。现尺寸统一有限非负界内（1e9，与 check1/
  2/3/extract 钳制同口径；畸形整元素跳过、负
  drill 回退 None 铜元素保留）、坐标界内、角超界
  回退 0、解码 errors=replace。

新增 pin：test_tf_malformed_record_head_skipped_not_
crash（check1 26→27）、test_tf_malformed_sizes_and_
angles_not_crash_or_silent（kicad 14→15）。

## 2. inch 全几何缩放评估（已闭合，pin 住）

RV 提案遗留口径复核：坐标/IJ（RV）、光圈定义时
单位（RW/RT）、SR 步距（RU/RV）、钻孔（RT）均已
缩放进 mm，不存在未缩放几何混口径。同板 mm/inch
两版合成等价证明：region 环、R/C 光圈尺寸、SR
步距逐值等价（test_tf_inch_full_geometry_
equivalence，check4 92→93）。残留未应用面仅弃用
命令 %OF/%IR/%IP/%MI（SB 计数披露）与宏光圈
unknown shape 降级，均为已披露降级、非静默错账。

## 3. pin_refs 扩充候选核查（零扩充，如实报）

仓内可核实来源穷尽：demo 原理图符号文档仅现有
4 条（KT-0603R/0603WAF1002T5E/Power-5V/Ground-
GND）；sixlayer epru 为 PCB 文档、无 Pin Name/
Number 符号记录（WS2812B-5050 等仅器件标题，
无引脚定义可核）；kicad fixture 无符号库。无可
核实来源不编造引脚，本轮零扩充。扩充须新语料
（带符号文档的工程导出）或 datasheet 策展流程，
列入 TG 提案待材料线一并定。

## 4. 核验

plain runner（TMPDIR=~/workspace/jlceda-ai-
competition/tmp_verify，先 rm -rf /tmp/gtverify）
20 脚本全 rc=0：check1 27、check2 51、check3 60、
check3_dedup 12、check4 93、kicad 15、disposition
16、transform 8、report_html/inject/attribute
PASS、coverage audit rc=0，其余 arc/pad/pour/
demo/golden/sixlayer 全 rc=0。

零案例改前（git archive 基线 b280a34）/改后同法
序列化 cmp：cli 四检查好样本（剥路径字段与根
路径、sort_keys）四文件逐字一致，无 malformed
键、无 unclosed 键：check1 16B 6e96a492bc9f…、
check2 1049B ce0821ef9932…、check3 322B
b70c1afcdc8f…、check4 4511B 2c645e0a5198…
（本轮剥路径口径，改前/改后同法；字节数不可
跨轮比）。

## 5. 下轮提案（TG 轮，队列 H step 130，实质面）

BOM/PnP CSV 畸形横扫（编码/分隔/数值列/位号列
变异找静默错账与崩溃）+ report_html/inject/
attribute/CLI 参数面畸形横扫 + pin_refs 新语料
扩充路径评估（符号文档导出或 datasheet 策展，
无可核实来源不扩）。合成量化、pin + 计数对账，
两提交，no push。
