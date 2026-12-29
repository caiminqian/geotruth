# Round WM 报告（queue H step 214）

基线 `4bc0194`。三面实质复核：KiCad
segment/arc start/end/mid 声明仲裁（重复
节点/畸形坐标披露）+ 板框 Edge.Cuts
dimension format/style 节点必备性完整性
披露 + check3 anchor oval 与 gr_rect fill
none 偏移舌形 gap。追加 Discovery 书生
-A1.5 席残留三项（§4）、Discovery
Qwen3.8-Flash 席残留 B1/B4/B6/B7/B10/B11
与计数字面量派生（§5；B2/B3/B5/B8/B9 已
在 WI/WJ 闭合）、WL 交叉验证窄残留四项
（§6）。

## 1. segment/arc start/end/mid 声明仲裁

合成证明改前真洞：只取首个
`(start/end/mid ...)` 节点经 `_coord` 解
析——重复静默首胜，畸形首节点
`(start bogus 0) (start 0 0)`、arc
`(mid bogus 10) (mid 5 10)` 阻断后续合法
整条走线消失（铜判定假绿），多余
token/缺节点零信号。

现按文档序首合法胜，逐项计新键
`trace_point_unknown_count` 入披露白名单
动态入 summary/scan（同 WL via at 口
径）：坐标分量缺失/畸形/超界逐槽计且不
阻断后续合法，多余 token 逐个计，重复
计一且内部照核，缺节点计一（segment 须
start/end、arc 另须 mid）。仲裁先于 net
空名丢弃；无合法坐标仍整条丢弃不猜。

## 2. dimension format/style 节点必备性

合成证明改前真洞：WC 只核两节点内部值
槽，节点整体缺失整段静默 unknown 为零
——无 format 的单位/精度声明、无 style
的箭头/线宽声明偏差无从归因（KiCad 规
范 dimension 恒写两节点）。

现缺 format 计一、缺 style 计一入
`board_edge_unknown_count` 同账；空节点
已计一不叠加（seen 在位），重复内部照
核口径不变，非 Edge.Cuts 不计数，条数/
段表不变。既有 dimension 测试 fixture 补
format/style 或断言随新口径更新（WA/WB/
WI/WL 各处注明）。

## 3. check3 anchor oval × gr_rect fill none 偏移舌形 gap

几何 sound pin 锁定（WI 只 pin 横长胶囊
+轴向偏移矩）：竖长胶囊 10x30（段
y-10..10 半径 5）+ 斜偏移矩
x10..26/y5..13 描边宽 4 环带外扩 2（外
x8..28/y3..15、腔 x12..24/y7..11），腔
心双相切 gap 0（fill none 不填腔）、矩
右/顶外壁与胶囊顶端帽/侧边舌尖精确
0.5、环带内与两铜间隙带舌负 gap、角胶
囊对角 -1.5、零宽 fill none 只剩锚点
（solid 成面对照）、反序角点同环、旋转
90° 随转、文件解析零 unknown 九元素。

## 4. Discovery 书生-A1.5 席残留三项

1. pad at/size 双畸形双计：此前 at 无合
   法坐标即 continue，size 畸形不再计。
   现 at 丢弃判定推迟到 size 仲裁之后，
   两账逐项双计，malformed 丢弃仍逐焊
   盘计一；双畸形/单畸形对照 pin。
2. check3 舌形 gap 元素断言样本：WM 测
   试在探针点 gap 外补元素 type 序列、
   锚点包围盒、环带四角 Circle 圆心/半
   径（描边半宽 2）、环带包围盒与
   kind/net/layers 断言。
3. 报告计数不一致指控为假，驳回：
   688+4+3+3+3+3+3=707，逐轮增量与总
   数自洽，无不一致。

## 5. Discovery Qwen3.8-Flash 席残留

B2/B3/B5/B8/B9 已在 WI/WJ 闭合（WI/WJ
报告注明）。新残留逐项处置：

- B1 角度槽口径明示+pin：`_signed_mm`
  与 `_angle_deg` 同界（有限、|值|≤1e9），
  替代不改界；负角/≥360 不归一照绑（三
  角周期等价），超界/畸形计一回 0。
- B4 pad net 仲裁前移至 at 仲裁之前：被
  at/size 丢弃焊盘的 net 畸形照计 pin。
- B6 无铜焊盘丢弃专用计数新键
  `pad_no_copper_count` 入白名单：layers
  只声明非铜或 smd 缺 layers 逐丢弃计。
- B7 footprint 原点捏造分离计数新键
  `footprint_at_missing_count`：缺 at 或
  全畸形无合法坐标逐 footprint 计，与
  at_unknown 逐项偏差分离。
- B10 net=None 下游判定 pin+注释：未连
  接焊盘铜不入 check3 元素，与异网走线
  重叠不报 finding（无网归属口径）。
- B11 gr_text_box 真实语法核查：文本恒
  首裸标量、无 `(text ...)` 子节点形态
  （该形态计未知+文本缺失二 pin）；真实
  `(margins l t r b)` 节点此前不在合法
  集反被误计，现入集四槽非负逐槽核，
  gr/fp text_box 同口径。
- 测试计数字面量改派生断言：check1/
  check2/check3 尾行计数改由 globals 中
  test_ 函数数派生（同 kicad/check4 口
  径），不再手写字面量。

## 6. WL 交叉验证窄残留四项

1. dimension 空专属/非专属槽双计注释明
   示叠加+pin：非专属判定按节点存在性，
   leader 空 height 值槽空一+非专属存在
   一叠加；radial 空 leader_length 只计
   值槽空一（节点存在不计缺失）。
2. valid_pts==0 分账注释+pin：pts 在场
   合法点为零时畸形点逐个已计、点不足
   不另计；空 pts 计一不叠加。
3. 32 位前导零边界 pin：32 位含前导零
   精确照绑，33 位超限不绑（位数上限按
   字符数不按数值）。
4. 重复 at 叠加口径注释+pin：重复计一
   与内部畸形分量/角度/多余 token 逐项
   叠加不合并（footprint/pad at 同口径）。

## 7. 零案例对账与测试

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
/ check2 69 / check3 137→138 / check4 132
/ kicad 121→123，总函数 722→725，
coverage audit rc=0。结案门：提交版树
`git archive 82a1627` 解包 52 字符等长路
径复跑全套 20 脚本全 rc=0，验证树已清
理。

## 8. WN 提案

KiCad segment/arc 未知子节点完整性披露
（裸标量/未知附属逐项计数）+ 板框
Edge.Cuts dimension gr_text 必备性完整性
披露 + check3 anchor oval 与 gr_arc fill
none 偏移舌形 gap，三面实质复核。
