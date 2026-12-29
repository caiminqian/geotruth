# Round UJ 报告（queue H step 159，实质面）

基线 `abdf6a1`，代码提交 `f5647be`。合成证明先行，三面复核 + UI 交叉验证追加。

## 1. Gerber %SR 内 %ADD/%AM 定义作用域与 %AB bounds 组合复核

- 真洞：嵌套 %AB 模板内层引用只在最外层定义的光圈时，bounds 回退链在中间层断裂、整块 unknown 降级（含 %AB 模板 %SR 内嵌套 %ABD 形态，SR 实例展开判宽 21 此前不可判）。
- 现 `_expanded_aperture_bounds_mm` 带祖父层回退链逐层回退，三层嵌套同通；内层同号定义遮蔽外层、自引用仍降级不猜。
- %SR 内 %ADD/%AM 定义全局注册、块内 flash 展开、%AB 模板 %SR 内定义后引用判宽 22，口径不变 pin 锁定。

## 2. KiCad zone 未知 fill thermal 与 connect clearance 组合冲突披露复核

- 真洞：重复 fill/connect 父节点（及同父重复声明）内的合法冲突值只计重复未知数、不计 `zone_rule_conflict_count`，与多父节点冲突披露口径不一致；fill/connect 内 `min_thickness` 合法声明整段静默忽略、thermal bridge 宽度违规不判零披露。
- 现 thermal/min_thickness/connect clearance 冲突值集含全部父节点全部声明，首声明合法值胜（fill > connect > 直挂）不变；`min_thickness` 直挂缺席时 fill/connect 回退，直挂已声明但畸形不回退（同 UH connect clearance 口径）。
- fill `thermal_gap` 与 connect `clearance` 是不同规则（同网热焊盘间隙 vs 异网 anti-pad 余量），并存不计冲突，pin 锁定。

## 3. check3 环形圆与凹 POUR 外框舌形 margin 多点取样边界复核

- 真洞：恰半环带在铜内时边界取样点按全内计，对齐形态 37/72 判包住返负 margin、旋转 2.5° 同几何 36/72 判未包住返 `None`，归因随旋转跳变（半平面恰切圆心同理）。
- 现边界取样点计半，恰半环恒 36 不过半；175°/185° 扇形与凹口舌形（舌尖至钻孔内边/环带中线/外边）旋转一致，等级恒 HARD 不变。

## 4. UI 交叉验证追加

- region 内 %ABD 仅跳过注册不 pop 既有 `apertures`/`aperture_block_bodies`（与 %ADD 统一）：此前同号重定义尝试销毁既有 AB 模板/标准光圈，region 后 flash 变 `undefined_aperture`；现既有定义保留、块体仍吞噬不污染环点，同号重定义 pin 锁定。
- 文件末尾无换行无终止符 %FS 计数：分行形态此前已计，坐标块同行尾随 `%FSLAX46Y46`（无 `*%` 终止）此前整行进坐标分支尾随段静默忽略零计数；现拆出余段走 %FS 分支计 `malformed_format_commands` 不应用，G04 注释内字样不拆。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 81→82 / check4 120→121 / kicad 38→39，coverage audit rc=0。
- 结案门：提交版树（`git archive f5647be` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，计数与工作树一致。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. UK 提案（实质面）

Gerber %SR 内 %ABD 定义作用域与 %AB bounds 组合复核 + KiCad netclass clearance 与 zone connect clearance 组合冲突披露复核 + check3 环形圆与多边形元素凹舌 margin 取样边界复核，各补 pin；交叉验证窄残留追加。
