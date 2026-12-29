# Round TQ 报告（step 140，实质面）

基线 `18c19d3`，代码提交 `8087431`。三项实质面横扫 + TO/TP
交叉验证窄残留，合成证明先行，真洞修 + pin，动态键仅非零出现。

## 1. check3 弧线/椭圆铜皮

1. 真洞：ELLIPSE/ROUND 焊盘宽≠高时 `_pad_element` 整条返回
   None，oval 焊盘铜皮不可见、异网接触漏报。修：椭圆轮廓采样
   多边形（弦高上限 0.02 mil、封顶 8192、步数取 4 倍数保轴端点，
   旋转口径同 RECT）；孔两向吞全才无铜（同 RECT 口径）。
2. ARC 整圆（sweep 为 360° 非零整数倍、起终同点）半径不可恢复、
   此前静默丢弃。修：计数披露
   `unsupported_full_circle_arc_inputs`，几何不猜；270° 等照常采样。

## 2. check4 钻孔槽/铣槽

1. 真洞：G85 槽与 route（G00 定位 + G01/G02/G03 进给、G05 回钻孔，
   裸模式行同样切换）此前只记端点，源孔中心落段上时双假
   `DRILL_HOLE_MISSING` + `DRILL_HOLE_EXTRA`。修：`DrillPoint`
   记 `segment_to` 伙伴（槽逐组配对含 R 重复、route 链式成段），
   对账按点到段距离匹配；远段两端照报 EXTRA。

## 3. KiCad arc/dimension/keepout

1. 真洞：顶层 `(arc ...)` 圆弧走线整段跳过、铜皮不可见。修：
   三点定圆采样折线逐段作 Trace 进判定（弦高自适应、共线退化弦），
   宽度/层/网口径同 segment。
2. pin：dimension 非铜标注不进判定；bowtie（自交）keepout 叶内
   焊盘判 `KEEPOUT_VIOLATION` HARD。
3. 口径明示（TO 残留）：B.Cu 镜像局部 y 取负后叠加旋转（未独立
   验证翻转轴语义）；custom gr_rect 不分 filled/unfilled 一律
   外框加半宽；anchor circle 短边半径、rect 外接矩形。均为保守
   包络，不宣称与 KiCad 渲染逐像素一致。

## 4. TO 交叉残留处置

1. 超长 `%ABD<5000 位>*%` 不再吞后续 `%ADD`（过长编号不入捕获
   栈、不增深度，游离闭合忽略，同行余段救援）。
2. `%AB` 重定义失效缓存重展开：探针证实基线已正确（2×2→4×4
   尺寸/bbox/展开计数皆对），pin 锁定。
3. 前向 flash（定义在后、无 Pad Start 段）中心点入 bbox。
4. extra 参数空段（尾部 `X`）不计参数。
5. check2 回退/任选计数披露：`symbol_template_fallbacks`、
   `symbol_model_fallbacks`、`symbol_model_conflicts_undesignated`
   三动态键；两处旧归一化期望随新键更新并注释。

## 5. TP 交叉残留处置

1. zone/keepout `(layers "*.Cu")` 通配展开全部铜层（填充环与
   外框、keepout 同口径），此前查无层 id 整区丢弃。
2. P 光圈合法参数上限 4（外径/边数/旋转/孔径）：探针证实基线
   已按 4 计、孔径不误披露，第 5 参才计 extra，pin 锁定。
3. keepout finding 去重：通配多层/重复区同元素同限制只报一条。
4. 莫尔 6 参无十字线形态（中心/外径/环厚/间隙/环数）：按无
   十字线接受，包围盒即外径圆；8/9 参形态不变。

## 6. 测试与零案例

1. 全套 20 脚本 plain runner 全 rc=0（含 coverage audit）：
   check1 35、check2 58→59、check3 64→65、check4 100→101、
   kicad 18→19。
2. 零案例改前基线/改后同法序列化 `cmp` 四项逐字一致：
   check1 63B `f1526b192434`、check2 2127B `5b6bcd847b2e`、
   check3 376B `c3f3eb1e7bba`、check4 5275B `9802ead07670`；
   无 malformed/unclosed/discarded 键。（本轮序列化口径，
   不跨轮比字节数。）

## 7. TR 提案（实质面）

check1/check2 层次页与端口跨页连接面横扫（hierarchical sheet
pin/port 跨页同名网传播与未连端口披露）+ check4 Gerber
%SR 步进重复与 %LP 极性几何面 + KiCad netclass/规则区与
padstack 多层焊盘面；追加 TQ 交叉验证窄残留，各补 pin。
