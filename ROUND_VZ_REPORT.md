# Round VZ 报告（queue H step 201）

基线 `77f66ea`。三面实质复核：KiCad pad
drill oval 长圆孔尺寸解析判定披露 + 板框
Edge.Cuts 图元未知子节点完整性披露 +
check3 anchor rect 与 gr_poly fill solid
舌形 gap；含 VY 交叉验证窄残留四项。

## 1. pad drill oval 长圆孔解析判定

合成证明改前真洞：`(drill oval 1.6 0.6)`
经 `_size_mm("oval")` 为 None 整孔静默消
失——声明孔距/孔铜距/环宽下 oval 孔全假
绿（合成：oval 尖到圆孔边 0.4mm 对声明
0.5、环宽 0.05mm 对声明 0.15 均零
finding）；圆孔 `(drill d (offset x y))`
的 offset、重复/畸形/多余 token 亦全静
默首胜或消失。

现同余量/clearance 仲裁口径绑定判定：

- 首合法胜（畸形首声明不阻断后续合法），
  畸形/重复/多余 token/未知形态/零尺寸逐
  项计 `pad_drill_unknown_count`；oval
  `(w, h)` 与 offset 绑定入 Pad，绑定成
  功计 `pad_oval_drill_count`，两键入披
  露白名单动态入 summary/scan；
- 孔表胶囊化：oval 长轴段端点
  ±(|w−h|/2) 沿焊盘本地长轴、半径短边
  /2，offset 孔心偏移与镜像/旋转变换同
  pad transform 口径；孔距段段距离精确、
  孔铜距以宽 2r Segment 入 `_distance`
  胶囊精确距离，不猜等效圆；等值不报；
- 环宽逐轴：min((w−dw)/2−|ox|,
  (h−dh)/2−|oy|)（圆孔 dw=dh=drill，
  padstack 铜层逐层同式取小），offset 小
  环照报；detail oval 另带 `drill_oval`
  双维披露。

## 2. 板框 Edge.Cuts 图元未知子节点披露

合成证明改前真洞：gr_rect 板框
`(bogus 1)`/重复 `(start …)`/裸标量
token 整段静默、unknown 为零，板框声明
与绑定段表的偏差无从归因。

现 gr_*/fp_* Edge.Cuts 图元逐项计数入
`board_edge_unknown_count` 同账：合法附
属（几何点/pts/layer/stroke/width/
fill/uuid）之外的子节点、裸标量 token、
重复几何点/pts/uuid、stroke 内未知子节
点（合法仅 width/type/color，重复
type/color 逐项计）、layer 多余 token；
段表绑定不变（几何点首声明胜、重复只计
数），layer/stroke width/fill 既有重复
计数不叠加；非 Edge.Cuts 图形不计数，
合法形态零计数（真实 sht40 板框
stroke type/fill none/layer 零误计）。

## 3. check3 anchor rect × gr_poly fill solid 舌形 gap

几何 sound pin 锁定（VH 凹 L 形之外补凸
矩形舌）：锚点 20×10 与实心矩形舌间隙
带双相切 gap 0、舌外侧/上方舌尖精确
0.5、角对角舌尖精确 0.5、舌内负 gap
（实心不挖腔）；宽描边 4 外扩 2 后舌外
侧 0.5、间隙带被吞没负 gap；旋转 90°
舌随转；文件解析 anchor rect + gr_poly
fill solid 零 unknown、锚点+多边形两元
素。

## 4. VY 交叉验证窄残留四项

- fill 合法值集扩 hatch/outline/
  background：KiCad 图形 fill 合法形态此
  前按未知值计 unknown 且不入 non-none
  披露，现与 solid 同入
  `board_edge_non_none_fill_count`、零
  unknown，未知值照计 unknown 不入，逐
  形态 pin；
- rect_delta 超范围拆独立计数键
  `pad_rect_delta_out_of_range_count`：
  绑定成功产铜不算 unknown，与畸形
  unknown 分账入白名单，VY 测试断言同
  步更新；
- `pad_clearance_count` 注释再明示含继
  承：有效值在场焊盘数含继承 footprint
  默认者、非逐焊盘声明数，pin 锁定（默
  认 0.3 两焊盘计数二、零覆盖仍计入）；
- footprint 负 clearance 专项断言：
  负默认计 unknown 不绑定、焊盘不继承负
  值、畸形首声明不阻断后续合法默认；逐
  焊盘负值计 pad unknown 后继承默认；只
  有负默认时计数零、有效值缺失不虚构。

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
/ check2 69 / check3 124→125 / check4 132
/ kicad 88→91，总函数 676→680，coverage
audit rc=0。结案门：提交版树
`git archive d4a373b` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 6. WA 提案

KiCad via drill 声明仲裁（重复/畸形/多
余 token/offset 形态披露）+ 板框
Edge.Cuts gr_text/fp_text/dimension 未
知子节点完整性披露 + check3 anchor rect
与 gr_circle fill solid 舌形 gap，三面实
质复核。
