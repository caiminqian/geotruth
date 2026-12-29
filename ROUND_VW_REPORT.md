# Round VW 报告（queue H step 198）

基线 `c3a511b`。三面实质复核：KiCad pad
solder_mask_margin/solder_paste_margin 逐
焊盘声明解析披露 + 板框重复/共线重叠段
完整性披露 + check3 anchor oval 与
gr_rect fill solid 舌形 gap；含 VV 交叉验
证窄残留三项。

## 1. 逐焊盘阻焊/钢网余量声明披露

合成证明改前真洞：`(solder_mask_margin
0.05)` / `(solder_paste_margin -0.02)` 整
段忽略，Pad 无字段、scan 放置表无键，畸
形重复声明零计数——声明开窗收缩/钢网内
缩的焊盘与未声明不可区分。

现逐焊盘绑定 `solder_mask_margin_mm` /
`solder_paste_margin_mm`（同族
`solder_paste_margin_ratio` 一并绑定，同
VT fp 家族泛化口径）：

- 带符号解析，负值合法（开窗小于焊盘/钢
  网内缩），零声明绑定 0.0；未声明/畸形
  为 None 不猜；
- 畸形/重复/多余 token 逐项计
  `pad_margin_unknown_count`，首合法胜、
  畸形首声明不阻断后续合法，多余 token
  整项不绑定（同 setup 声明口径）；
- 绑定成功声明焊盘数（含零声明）计
  `pad_solder_mask_margin_count` /
  `pad_solder_paste_margin_count` /
  `pad_solder_paste_margin_ratio_count`，
  入披露白名单动态入 summary/scan；
- scan 放置表按 footprint 归组非零声明值
  去重排序披露（mm/比值），零/未声明不
  虚构键。开窗/钢网几何未建模，只解析披
  露不判定（同 setup 阻焊声明口径）。

pin：正/负值绑定入 Pad 与放置表、重复畸
形计一、畸形首声明后合法照常、多余 token
不绑定、零声明计数在场无值键、未声明全
零无键。

## 2. 板框重复/共线重叠段披露

合成证明改前真洞：整框复制一份端点全偶
、自交为零，与完好单环不可区分；单边重
复/共线部分重叠只表现为未闭合端点二，
误读为缺边，scan 无重复/重叠键。

现两项动态披露计数入披露白名单（非零才
入 summary/scan），只披露不报 finding，
段表与铜边距判定不变：

- `board_edge_duplicate_segment_count`：
  端点无序全等的完全重复段逐冗余份计数
  （整框复制计四、单边反向重复计一）；
- `board_edge_collinear_overlap_count`：
  去重后逐对计共线正长度重叠（投影交叠
  大于 1e-6 mm；部分重叠/子段包含/竖边
  重叠计一，端点相接延续/T 接交叠为零
  不计，完全重复已去重不双计）。x 包围
  盒排序预筛同自交口径。

pin：整框复制四、单边反向重复一、三种共
线重叠各一、延续/T 接零、完好环全零无
键。

## 3. anchor oval × gr_rect fill solid

几何 sound pin 锁定（胶囊 30x10 mil、实
心矩形 30x30）：边/顶/角对角舌尖 gap 精
确 0.5、矩形内舌负 gap；宽描边 4 圆角
外扩 2 后边舌尖 0.5、对角采样口径 0.5；
零宽 solid 仍成矩形两元素（与 fill none
零宽只剩胶囊对照）；偏心矩形右舌/顶舌
0.5、胶囊尖没入负 gap；小矩形胶囊尖外
露轴向舌尖 0.5、顶舌对矩形边 0.5；旋转
90° 胶囊随转、顶舌/侧舌精确 0.5。文件
解析 anchor oval + gr_rect fill solid 零
unknown、锚点+矩形两元素。

## 4. VV 交叉验证窄残留三项

1. 端点聚类传递性与切比雪夫口径：旧并查
   集链式传递合并，端点每步 0.09μm 链移
   可并任意远端点掩盖悬空，切比雪夫方形
   容差对角 0.127μm 亦合并。现改代表点
   （簇首点）+ 欧氏 0.1μm 判定，链移不
   传递、对角不合并，轴向容差内照常合并。
   pin：链移形态（底端点 0 一次、0.09μm
   两次、0.18μm 一次）悬空二（旧口径
   零）、对角偏移悬空二、轴向偏移闭合零。
2. 自交 y 方向最坏复杂度注释降级：x 包围
   盒预筛只剪 x 区间不交叠对，同 x 区间
   密集段（竖线阵/长横段穿全宽）y 方向
   无剪枝、最坏仍 O(n^2) 逐对比较，注释
   明示不宣称近线性（共线重叠循环同注）。
   pin：五十条同 x 区间竖线零自交，横线
   穿阵真交叉五十处不漏。
3. 巨型测试函数拆分粒度：本轮 kicad 侧
   按面拆四小函数（余量披露/重复重叠/聚
   类口径/自交同 x 扫），共享 `_vw_parse`
   与 `_VW_HEAD` 辅助，不再单函数堆三面。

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
/ check2 69 / check3 121→122 / check4 132
/ kicad 78→82，总函数 663→668，coverage
audit rc=0，README 已同步。结案门：提交
版树 `git archive 4895a0f` 解包 52 字符等
长路径复跑全套全 rc=0，验证树已清理。

## 6. VX 提案

KiCad footprint 级 solder_mask_margin/
solder_paste_margin_ratio 默认声明与逐焊
盘覆盖仲裁披露 + 板框 Edge.Cuts 段 stroke
width 非零完整性披露 + check3 roundrect
焊盘圆角舌形 gap，三面实质复核。
