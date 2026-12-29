# Round TZ 报告（queue H step 149，实质面）

基线 `b91b96f`，代码提交 `6d8356b`。合成证明先行，三面真洞 + TY 交叉验证窄残留三项，全部修 + pin。

## 1. Gerber %SR 边界 region/pad stroke 与 %AB 模板 bounds 跨界组合复核

- 真洞：模板内畸形极性/region 命令此前只计数不应用，`_expanded_aperture_bounds_mm` 降级清单未含两计数，bounds 照常判尺寸。SR 块内 region 内 D03 flash 被丢弃时 bounds 系统性偏小（合成坐实 15×5 假判），region 内 `%LPC`、SR 内外畸形 `%LP` 后 flash 按 dark 入 bounds，极性/图元去向不可判。
- 现 `malformed_polarity_command_count` 与 `malformed_region_command_count` 同入 bounds 降级清单，整块 `unknown_aperture_shape` 不猜几何；干净 SR 内 region/flash 展开判尺寸不变，跨界 region/draw 与 pad/via stroke 既有口径不变（TX/TY pin）。

## 2. KiCad zone filled 岛组与 keepout 多层/通配归因复核

- 真洞：pad `primitive_id` 是 `pad:<封装名>:<脚号>`，同封装多实例同脚号共用 keepout 去重键（kind+id+限制集）——第二实例落另一 keepout 区的违规被吞（合成坐实两区只报一条）。
- 现去重键带网名与锚点：多实例各报一条；同焊盘通配 `"*.Cu"` 多层、重复区、padstack 逐层元素（锚点/网名相同）仍合并一条，POUR/FILL 岛组共享 id 合并口径不变（TX/TY）。

## 3. check3 POUR margin 弧边/圆元素多环归因复核

- 真洞：异网多边形带洞时 margin 此前只算外环边到铜边段距。pour 洞环落元素洞内、与元素洞边仅 2 mil 时 margin 误报 42 mil 假降 WARN，anti-pad 实际挖不出（合成坐实）。
- 现元素洞环边同入段距（铜皮边界含洞环）：该形态 margin 2.0 维持 HARD，洞边余量 8 mil 仍 WARN。圆元素 margin 到最近铜边（洞环）计，pin 锁定（12.0 WARN / −3.0 HARD）。

## 4. TY 交叉验证窄残留

- 多环去重 WARN 优先改为强度比较前仲裁：此前先按强度替换后仲裁，WARN 先到、HARD 后到时 WARN 已被覆盖无从恢复，逆序假报 HARD（合成坐实）；现两序同判 WARN，逆序 pin 已补。TU 旧 pin 中 POUR 相交环期望 HARD 依赖该逆序 bug，按 TY 并集口径更新为 WARN 并注明，POLY/FILL 仍 HARD。
- 展开 via 点入账同步 region id：此前展开点只入 `via_points` 不入 `via_point_region_ids`，两序列失同步，第二 SR 块 `via_start` 切片错位截断、块内 via 点整段不展开（合成坐实双块只展开第一块）。现基点带 region id 成对展开，撤回删除同步删 region id；双 SR 块 via 展开与撤回后第二块展开 pin 已补。
- POUR margin 段距纳入元素洞环边：即 §3 本轮修复，pin 已补。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 71→72 / check4 110→111 / kicad 28→29，coverage audit rc=0。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 334B `01cb17fda6a7…`、check4 6563B `0adaddcc52f8…`，无 malformed/unclosed/discarded 键。

## 6. UA 提案（实质面）

Gerber %ADD 光圈重定义 × %SR/%AB 作用域 bounds 缓存失效复核 + KiCad keepout 未知限制项/未知层名披露复核 + check3 环形圆元素（hole_radius）POUR margin 归因复核，各补 pin；交叉验证窄残留追加。
