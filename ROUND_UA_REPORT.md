# Round UA 报告（queue H step 150，实质面）

基线 `c8c9dc4`，代码提交 `e6dabe1`。合成证明先行，三面真洞 + TZ 交叉验证 LOW 残留三项，全部修 + pin。

## 1. Gerber %ADD 光圈重定义 × %SR/%AB 作用域 bounds 缓存失效复核

- 真洞：bounds 缓存只按自身编号失效。%AB 模板引用父层光圈时，flash 模板后重定义被引用光圈、再 flash 仍按旧尺寸判 bbox 与 `_aperture_size_mm`（合成坐实 2×2 沿用、应为 10×10）；SR 块内重定义同理。引用未定义宏先 flash 缓存降级、其后 %AM 定义再 flash 仍降级，且 flash 展开门只认宏快照、宏后定义整段跳过 bbox。
- 现任一 %ADD/%ABD/%AM 定义注册全清 bounds 缓存，展开门同认宏表回退；宏重定义不回溯已快照光圈（TN 口径不变）。定义本身全局作用域（SR 内 ADD 闭块后保留，与 TS ABD 内 SR 口径一致）、modal 选择恢复不变，pin 锁定。

## 2. KiCad keepout 未知限制项/未知层名披露复核

- 真洞：限制项拼写错误（`track`）、未知取值（`forbidden`）、zone 层名不在层表（`Top.Cu`、尾随空格）此前整区静默零 finding 且无任何信号。
- 现逐项计数 `keepout_unknown_restriction_count` / `zone_unknown_layer_count` 入 board 字段与 summary 动态键，判定不猜未知语义；已知项、allowed 取值与 `"*.Cu"` 通配口径不变，计数零时 summary schema 不变。

## 3. check3 环形圆元素（hole_radius）POUR margin 归因复核

- 真洞：圆-圆距离忽略 `hole_radius`。异网小圆整体落环形焊盘钻孔内（距铜环内边 15 mil）按实心圆盘判 −35 假报 `FOREIGN_NET_SHORT`，与线段/多边形对铜环的既有口径分裂；环-环同理。
- 现 `_circle_circle_annulus_gap` 三分离形态（外部分离/落入对方孔内/反之）取最大值，实心圆退化原口径；压铜环带仍接触、外部近距仍 SPACING。margin 外环口径（70.0）与 pour 洞环落元素洞内铜区重叠维持 HARD 不降级，pin 锁定。

## 4. TZ 交叉验证 LOW 残留

- keepout 去重锚点改精确坐标：此前 round 到 0.001 mil，同封装同脚号同网两实例锚点相距小于舍入粒度仍共用去重键；现精确坐标入键，同焊盘逐层合并口径不变，pin 已补。
- via region id 同步改断言：`via_points` 与 `via_point_region_ids` 成对 extend 处及 SR 展开切片前加等长断言，失同步当场暴露不静默错位；双 SR 块 via 展开 pin 复跑不触发。
- 弧边 margin 补用例：POUR 外框为弧采样圆（半径 100、720 点），异网圆近弧边 margin 与真圆余量差在弦高内，余量 15 WARN / 3 HARD pin 已补。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 72→73 / check4 111→112 / kicad 29→30，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 369B `18d10b724994…`、check4 5233B `2e6a60f3364a…`，无 malformed/unclosed/discarded 键。

## 6. UB 提案（实质面）

Gerber %AM 宏图元曝光/旋转与 %AB 模板 bounds 组合复核 + KiCad zone 未知 fill/connect_pads 形态披露复核 + check3 环形圆与弧段/多边形洞环距离归因复核，各补 pin；交叉验证窄残留追加。
