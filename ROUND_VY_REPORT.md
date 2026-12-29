# Round VY 报告（queue H step 200）

基线 `bc12601`。三面实质复核：KiCad
footprint 级 clearance 默认声明与逐焊盘
clearance 覆盖仲裁披露 + 板框 Edge.Cuts
段 fill 非 none 完整性披露 + check3
trapezoid 焊盘 rect_delta 舌形 gap；含 VX
交叉验证窄残留四项。

## 1. footprint 级 clearance 默认与逐焊盘覆盖仲裁

合成证明改前真洞：footprint 节点直挂
`(clearance 0.3)` 整段忽略——焊盘边距
0.2mm 只按全局 6mil 判零 finding 假绿，
畸形重复声明零计数、scan 放置表不可见，
默认间隙加严的封装与未声明不可区分；逐
焊盘 clearance 只取首声明，畸形首声明
（`(clearance bogus) (clearance 0.3)`）阻
断后续合法、重复/多余 token 静默。

现同余量口径绑定仲裁：

- footprint 级非负解析（零合法、负值畸
  形），绑定入 `FootprintPlacement`，未
  声明/畸形为 None 不猜；畸形/重复/多余
  token 逐项计
  `footprint_clearance_unknown_count`，首
  合法胜、畸形首声明不阻断后续合法；
- 绑定成功声明 footprint 数（含零声明）
  计 `footprint_clearance_count`，入披露
  白名单动态入 summary/scan；
- 覆盖仲裁：逐焊盘声明在场（含零声明）
  胜，缺失/畸形无合法声明时继承
  footprint 默认，有效值入 Pad 照常入间
  距对阈值判定；逐焊盘畸形/重复/多余
  token 逐项计
  `pad_clearance_unknown_count` 首合法胜，
  `pad_clearance_count` 为有效值在场焊盘
  数（声明或继承）；
- scan 放置表 footprint 默认非零值以
  `footprint_clearance_mm` 键与逐焊盘有
  效值去重表 `pad_clearances_mm` 分开披
  露，零/未声明不虚构键。

## 2. 板框 Edge.Cuts 段 fill 非 none 披露

合成证明改前真洞：`gr_rect`/`gr_poly`/
`fp_rect` 板框 `(fill solid)` 整段忽略零
信号——切割轮廓与填充面口径含糊（KiCad
板框应为 fill none）无从归因。

现 gr_*/fp_* Edge.Cuts 图元逐图元计
`board_edge_non_none_fill_count`（段数无
关，gr_curve/fp_curve 几何不猜与 fill 披
露分开同账），入披露白名单；`(fill
none|solid)` 首合法胜，畸形（缺值/多余
token/未知值）/重复 fill 逐项计
`board_edge_unknown_count`；fill none/未
声明不计，非 Edge.Cuts 图形不计；段表仍
按轮廓绑定、铜边距判定不变。

## 3. check3 trapezoid 焊盘 rect_delta 舌形 gap

几何 sound pin 锁定：40×20 mil、dx=20
（底半宽 30、顶半宽 10）底边/底角/顶边
舌尖精确 0.5、顶角外角平分线舌尖精确
0.5，斜边外矩形角舌正 gap（斜切无幻影
铜）、斜边内舌负 gap；双轴 delta
(20, 10) 外扩角/顶边法向舌尖 0.5，负
delta 外扩侧翻转舌尖随侧，delta=宽退化
三角顶舌尖 0.5，旋转 90° 包络长轴随
转；文件解析零 unknown 一元素。

合成另发现真洞：`rect_delta` 缺分量/非
数/多余 token/重复声明此前静默回退矩形
或首胜零信号（外扩舌形铜消失/幻影角铜
无从归因），`|dx|` 超焊盘宽或 `|dy|` 超
高时四边形自交亦静默。现逐项计
`pad_rect_delta_unknown_count` 入披露白
名单，首合法胜、畸形首声明不阻断后续合
法；超范围数值照常绑定产铜（铜包络不猜
消失）并计数披露，无合法声明回退矩形照
常产铜；边界 `|dx|=宽` 与负值合法零计
数。

## 4. VX 交叉验证窄残留四项

- cli footprint 默认披露统一显式零过滤：
  余量三键与 clearance 键均改
  `is not None and != 0.0`，不靠真值隐式
  过滤，零默认计数在场、放置表无键 pin
  锁定；
- stroke 跨形态优先级注释+pin：收集序
  stroke 内 width 在前、直挂 width 在后，
  与文档书写序无关，两形态并存 stroke 形
  态首合法胜、直挂计重复 unknown；
- 去重键舍入口径注释：`round(x, 6)` 半
  偶舍入受二进制浮点表示影响，恰在
  0.5e-6mm 网格边界的书写值归格由浮点
  表示决定（5e-7 归 0 格判重复、1.5e-6
  归 2e-6 格判异段共线兜底），pin 锁定；
- 畸形声明继承语义明示：畸形声明本身不
  产生有效值、也不阻断继承（只计
  unknown 披露），只有合法声明（含零）
  才覆盖 footprint 默认，余量与 clearance
  同口径注释+pin。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，
四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先清
`/tmp/gtverify`，TMPDIR 指定）：check1 51
/ check2 69 / check3 123→124 / check4 132
/ kicad 85→88，总函数 672→676，coverage
audit rc=0。结案门：提交版树
`git archive 6324552` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. VZ 提案

KiCad pad drill oval 长圆孔尺寸解析判定
披露 + 板框 Edge.Cuts 图元未知子节点完
整性披露 + check3 anchor rect 与 gr_poly
fill solid 舌形 gap，三面实质复核。
