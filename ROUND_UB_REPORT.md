# Round UB 报告（queue H step 151，实质面）

基线 `f1150f9`，代码提交 `82042f6`。合成证明先行，三面真洞 + UA 交叉验证 LOW 残留两项，全部修 + pin。

## 1. Gerber %AM 宏图元曝光/旋转与 %AB 模板 bounds 组合复核

- 真洞一：圆图元（1）任意角旋转此前与矩形/线图元一同降级——旋转绕宏原点只转中心、包围盒恒为直径方框本可精确判，%AB 模板内 flash 此类宏整块 `unknown_aperture_shape`（合成坐实中心 (1,0) 转 45° 降级、模板尺寸不可判）。
- 现圆图元任意角按旋转后中心 ± 半径入 bounds，模板组合判尺寸 2×2；曝光关闭/畸形曝光、矩形任意角（AABB 与源焊盘宽高不可比）仍降级不猜，pin 锁定。
- 真洞二：无铜图元幻影入 bounds——零宽向量线端点撑大 bounds（合成坐实 2×2 宏撑成 20 宽）、无环无十字莫尔按外径入 bounds、热焊盘十字间隙不小于外径时全铜已吞仍按外径判。现只取实际有铜分量：零宽线不入、莫尔无环时只计十字线、热焊盘间隙吞全铜不入；只有无铜图元的宏降级。

## 2. KiCad zone 未知 fill/connect_pads 形态披露复核

- 真洞：fill 取值非 yes/no 此前静默当 yes、重复 fill/connect_pads 首声明静默胜、connect_pads 模式未知与未知嵌套项静默丢弃、clearance 缺值/畸形静默回退全局余量——判定无从归因且零信号（合成坐实九形态 summary 全无计数）。
- 现逐项计数 `zone_unknown_fill_count` / `zone_unknown_connect_pads_count` 入 board 字段与 summary 动态键，判定口径不变（未知 fill 保守按有铜、首声明胜、connect_pads 模式不改 clearance 口径）；已知 smoothing/island 填充选项与 `thru_hole_only` 模式不计未知，计数零时 summary schema 不变。

## 3. check3 环形圆与弧段/多边形洞环距离归因复核

- 弧采样段落钻孔内按铜包络距铜环内边计（包络压环 SHORT、留隙 5.0 SPACING）、带洞多边形框落孔内按外环顶点距内边计、包住环形圆的洞环边距计（10.0），归因 pin 锁定。
- 真洞：`hole_radius` 不小于 `radius` 的无铜环，源头 `_pad_is_copper_free` 已排除建元素，但 `scan_elements` 公开复用面直构元素仍按环间隙报 SPACING 1.0（合成坐实对圆/线段/多边形三形态）。现无铜即无距离归因恒 inf（同空多边形口径），三形态零 finding。

## 4. UA 交叉验证 LOW 残留

- 圆环负间距量级口径文档化：负值是三分离项的最大者，只判符号、量级不是重叠深度跨形态不可比（异网圆恰切铜环内外边负值 -10、压内边 -7、外侧重叠 -3，皆 HARD），docstring 明示并 pin。
- via 同步断言改显式检查：两处 `assert len(via_points) == len(via_point_region_ids)` 改显式 `raise RuntimeError`，python -O 下检查不消失；双 SR 块 via 展开 pin 复跑不触发、展开计数不变。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 73→74 / check4 112→113 / kicad 30→31，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. UC 提案（实质面）

Gerber %AM 轮廓图元退化/自交与 %AB bounds 组合复核 + KiCad zone hatch/island_removal 未应用形态披露复核 + check3 环形圆与 POUR 舌形铜/洞环 margin 归因复核，各补 pin；交叉验证窄残留追加。
