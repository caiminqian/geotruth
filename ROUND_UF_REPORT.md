# Round UF 报告（queue H step 155，实质面）

基线 `64f3bd5`，代码提交 `491a8de`。合成证明先行，三面复核 + UE 交叉验证追加。

## 1. Gerber 标准光圈 R/C/O/P 参数个数/孔径退化与 %AB bounds 组合复核

- 真洞：此前标准光圈只解析到首个畸形段即截断——孔径位/旋转位畸形被静默忽略（`C,1Xabc`、`R,2X1Xabc`、`P,2X6Xabc` 旋转按缺省 0 猜几何）照常判尺寸，孔径吞全铜（`C,1X2`、`R,2X1X5`、`P,2X6X30X5`）同样照常判外尺寸，`C,1_0` 按 Python 下划线数字判 10mm；%AB 模板引用时 bounds 幻影展开。合成探针逐项坐实。
- 现合法位内每段严格十进制校验（拒下划线/inf/nan 字面量、空中间段）：必需位为正、孔径位非负（0 为无孔）且不吞全铜（C/P 孔径 < 直径、R 孔径 < 对角线、O 孔径 < 长边，等号即无铜），畸形整光圈降级 `unparsable_aperture_params`，%AB 引用整块 unknown、bbox 只剩 flash 中心。孔径等于短边（铜瓣仍在）、合法孔径/旋转照常判外尺寸；合法位外多余参数维持 extra 披露照常判、尾部空段维持 TR 口径。既有 pin「R 孔径 inf 忽略照常判」随真洞修复更新为降级，合法位外多余 inf 仍 extra 忽略。

## 2. KiCad zone 未知 name/uuid/locked/min_thickness 子节点形态披露复核

- 真洞：四子节点此前只认名字不验取值——重复声明首胜、缺值/多余项/嵌套列表、locked 未知值、uuid 空、min_thickness 畸形（回退 None 失去热焊盘桥宽判定依据）全静默，合成探针逐项坐实零计数。
- 现逐项计数 `zone_unknown_meta_count` 入 board 字段与 summary 动态键，判定口径不变（首声明胜、畸形 min_thickness 不猜）；`(locked)`/`(locked yes)`/`(locked no)`、空 name、min_thickness 0 为合法形态不计数，计数零时 summary schema 不变。

## 3. check3 环形圆与多边形舌形包络 margin 归因复核

- 合成探针全口径正确，pin 锁定：多边形舌形整落钻孔内按最远顶点距内边计间隙（20−√229≈4.867）、舌宽包络压内边与舌形穿铜环带判负；带洞多边形包住环形圆按洞边距外边计间隙 5；POUR 内环形圆 margin 逐铜边段净距（20−√200≈5.858）、多边形元素舌形跨洞边/包洞环 margin 为 None 维持 HARD、铜区内矩形 margin 按边段距计。

## 4. UE 交叉验证追加

- arc 子节点坐标个数严格校验：start/mid/end 各须恰两坐标，多余坐标此前被 `_coord` 静默忽略，现逐 arc 计数 `zone_unknown_polygon_count` 丢弃。
- arc 链连续性校验：arc 起点须与链上前一点重合，不连续此前照常采样、弦接几何无从归因，现计数丢弃不猜连接几何；连续 arc 照常采样入环不计数。
- list 型层名计数后不追加 `layer_names`：此前 `str(list)` 入层名集污染并在未知层计数重复计，现 `(layer ("F.Cu"))` 只计 net/layer 一项、层名集为空，`(layers "F.Cu" ("B.Cu"))` 只留合法层名。
- net/layer 三组合计数口径 pin：缺 net 计 1、缺 layer 计 1、双缺计 2。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 77→78 / check4 116→117 / kicad 34→35，coverage audit rc=0。
- 结案门：提交版树（`git archive 491a8de` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，计数与工作树一致。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 2159B `ec26bbc66d5d…`、check3 369B `18d10b724994…`、check4 5233B `2e6a60f3364a…`，无 malformed/unclosed/discarded 键。

## 6. UG 提案（实质面）

Gerber 标准光圈单位切换×孔径缩放与 %AB bounds 组合复核 + KiCad zone 未知 filled_areas_thickness/attr/clearance 子节点形态披露复核 + check3 环形圆与凹多边形 POUR 舌形铜 margin 归因复核，各补 pin；交叉验证窄残留追加。
