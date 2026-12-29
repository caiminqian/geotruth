# Round VU 报告（queue H step 196）

基线 `022306b`。三面实质复核：KiCad setup
min_annular_width 环宽判定 + fp_text/gr_text
Edge.Cuts 标注与板框未闭合完整性披露 +
check3 anchor oval 与 gr_poly fill solid
舌形 gap；含 VT 交叉验证窄残留三项。

## 1. setup min_annular_width 环宽判定

合成证明改前真洞：环宽规则不在 VT 九规则
名单整段静默、unknown 零计数。声明
0.15mm 环宽下 via 外径 0.6/钻孔 0.5
（环宽 0.05mm）、通孔焊盘 1.0/钻孔 0.8
（环宽 0.1mm）全假绿、零 finding。

现十项名单绑定 `setup_min_annular_width`
（mil，零声明合法同 min_clearance，畸形/
重复/多余 token 逐项计
board_setup_unknown_count 首合法胜）入
判定，新增 `ANNULAR_WIDTH_VIOLATION`
（HARD）：

- via 环宽 = (外径 - 钻孔) / 2；
- 通孔焊盘环宽 = (短边 - 钻孔) / 2，
  padstack 逐层取最小短边（保守口径）；
- NPTH 无铜环、smd 无环、custom 锚点
  尺寸非铜外廓不判；钻孔未声明不猜；
- 等值不报；detail 逐项披露
  annular_width/diameter/drill/threshold/
  board_min_annular_width。

pin：via+焊盘各一违规（环宽
0.05/0.1mm）、NPTH 不判、等值不报、零
声明合法、畸形/重复/多余 token 计三首
合法胜。

## 2. Edge.Cuts 文字标注与板框未闭合披露

合成证明改前真洞：fp_text/gr_text 写在
Edge.Cuts 上整段静默；三边矩形板框
（缺一边）段表照常供铜边距判定、缺失
边无从判定却零信号，scan 无 edge 键。

现两项动态披露计数入
ZONE_DISCLOSURE_KEYS 白名单（非零才入
summary/scan，零时 schema 不变）：

- `board_edge_text_count`：gr_text/fp_text
  layer Edge.Cuts 逐条计数（非 Edge.Cuts
  文字不计数，reference/value 绑定照常，
  文字不入段表不参与闭合判定）；
- `board_edge_open_endpoint_count`：段表
  端点度数奇偶计数（坐标 0.1μm 舍入
  归并，弧采样首尾浮点差不误计）。
  闭合矩形/圆板框/多环挖孔全偶度为
  零；三边矩形两悬空端点计二；单段
  槽孔计二。只披露不报 finding、不猜
  意图（槽孔/内切口合法形态同计）。

pin：三边矩形 open=2、gr_text+fp_text
各一 text=2 入 scan、丝印文字不计数、
闭合矩形+圆 open/text 零且 scan 无键、
单段槽孔 open=2。

## 3. anchor oval × gr_poly fill solid

几何 sound pin 锁定（胶囊 30x10 mil）：
实心矩形舌 y 10..14 与胶囊之间舌尖
gap 精确 0.5、舌上方 0.5、侧舌 2.5
（多边形/胶囊端同在 x=15）；凹口 U 形
口内舌尖距口壁 0.5、口底内铜负 gap
（实心不挖腔）；宽描边 4 外扩后舌上方
0.5、胶囊舌被吞负 gap；旋转 90° 舌转
左两舌尖精确 0.5。文件解析 anchor
oval + gr_poly fill solid 零 unknown、
锚点+多边形两元素。

## 4. VT 交叉验证窄残留三项

1. 零长段计数区分解析重合点与采样重合
   段：弧/圆采样相邻重合段入表前静默
   剔除（`_edge_sampled_segments`），
   gr_poly/fp_poly 含采样点的重合段同
   口径剔除；gr_line 起终重合、poly
   相邻 xy 重合是解析声明退化，保留
   收尾逐段计 board_edge_unknown_count。
   pin：解析两形态各计一共二、poly arc
   采样端点与相邻 xy 重合零计数。
2. fp_rect 退化（x1==x2）/fp_circle 零
   半径 unknown 补断言：各计一共二、
   无段入表。
3. element.net 归一空串再比同网：孔铜距
   同网比较 `(element.net or "") == hnet`，
   zone FILL 等元素 net 为 None 时与未
   连接孔空串同网不误判。pin：未连接
   孔对空网 zone 填充零 HOLE_CLEARANCE、
   异网 VCC 填充照报一。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，
四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 119→120 /
check4 132 / kicad 76→77，总函数
659→661，coverage audit rc=0，README 已
同步。结案门：提交版树 `git archive
8909816` 解包 52 字符等长路径复跑全套
全 rc=0，验证树已清理。

## 6. VV 提案

KiCad setup pad_to_mask_clearance/
solder_mask_min_width 声明解析披露 +
dimension Edge.Cuts 标注与板框多环自交
完整性披露 + check3 anchor oval 与
gr_circle fill solid 舌形 gap，三面实质
复核。
