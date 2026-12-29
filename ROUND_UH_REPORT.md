# Round UH 报告（queue H step 157，实质面）

基线 `7011b0a`，代码提交 `5147f74`。合成证明先行，三面复核 + UG 交叉验证追加。

## 1. Gerber %FS 格式命令畸形/零省略模式与坐标小数位作用域复核

- 真洞：任意两大写字母模式（`%FSZZX46Y46*%`、增量记法 `%FSLIX46Y46*%`）照常生效且只取 X 小数位；尾零省略 `%FSTAX46Y46*%` 按首零省略解码，`X0001` 判 1e-6 而非 1.0；畸形形态（小写/空格/缺字段/缺模式）静默忽略，坐标按默认 5 位错位十倍零披露；X/Y 小数位不同（`%FSLAX46Y45*%`）时 Y 按 X 位解码判 0.1 而非 1.0；region 内 `%FS` 照常生效使环点混缩放且泄漏 region 后。
- 现格式状态元组化（X/Y 各自整数/小数位 + 尾零省略标志），规范 `%FSLA`/`%FSTA` 按轴解码（坐标/IJ/SR 步距同口径，`%SR` 闭块恢复、`%AB` 模板上下文快照含格式）；增量/任意字母/畸形形态逐条计 `malformed_format_commands` 入 unreconciled 动态键不应用（不猜模式），`%AB` 模板内畸形整块 bounds 降级；region 内 `%FS`（规范形态亦然）按畸形 region 命令计数不应用。

## 2. KiCad zone 未知 priority/keepout 子节点重复与嵌套形态披露复核

- 真洞：重复 `(priority ..)` 静默首胜、空 `(priority)` 与多余项静默忽略；重复 `(keepout ..)` 只取首个，后续限制整段丢失（`(keepout (vias not_allowed))` 第二子节点使 vias 限制不可见）；空 keepout、限制项多余项、同名限制重复（含 allowed/not_allowed 冲突）全静默。
- 现 priority 每个声明逐个验形态（重复/空/多余项/负值/非整数逐项计 `malformed_zone_priority_count`，判定仍首声明胜）；keepout 限制取全部子节点并集，重复子节点/空 keepout/多余项/同名重复逐项计 `keepout_unknown_restriction_count`，冲突时 not_allowed 并集胜。

## 3. check3 环形圆与凹多边形元素舌形包络 margin 归因复核

- 真洞：多边形-铜环距离此前只有整块落钻孔内按内边计间隙，其余退回圆盘判定——圆心落凹元素铜内恒返 `-radius`，舌形自外伸入钻孔（必穿铜环）clearance 判 -30、岛形舌尖刚压内边判 -25，量级与穿环深度无关、归因误导（等级不变）。
- 现逐铜边段（外环+洞环）按段到圆心距离区间计净距，同 UC POUR margin 公式：段全在孔内取内边距、全在外取外边距、穿铜环取负穿深（量级同 UB 口径只判符号）；整环被元素包住（边净距为正但取样点在铜区）返负半环宽不假绿。凹 L 形整落钻孔内间隙、C 形凹口包环间隙 3、带洞元素洞环包环间隙 3 口径不变，pin 锁定。

## 4. UG 交叉验证追加

- connect_pads clearance 已声明但畸形时不回退直挂值：此前畸形 connect 值使回退生效、旧形态值冒充 connect 声明；现畸形计数披露、余量回全局口径，未声明 connect clearance 才回退直挂。
- 直挂/connect 冲突比较加 1e-9mm 容差（表述差 1e-10 不计冲突、差 1e-6 计冲突 connect 优先）；thermal/min_thickness 多处冲突比较同容差。
- attr 合法形态集按 KiCad 规范核定：`(attr (teardrop (type pth|via)))` 为唯一规范形态，type 未知取值、teardrop/type 重复、空 teardrop 逐项计数（UG 旧 pin 空 teardrop 计数随口径更新 1→3 并注明）。
- filled_areas_thickness 组合畸形计数 pin：重复+畸形值+多余项计 3、畸形+空节点计 3，逐项不合并。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 79→80 / check4 118→119 / kicad 36→37，coverage audit rc=0。
- 结案门：提交版树（`git archive 5147f74` 解包至与 `geotruth` 等长路径）复跑全套 20 脚本 plain runner 全 rc=0，计数与工作树一致。
- 零案例改前基线 vs 改后同法序列化（cli 四项 sort_keys JSON）`cmp` 四文件逐字一致：check1 56B `a98f66e6aee5…`、check2 1236B `09f9fc9c7f52…`、check3 369B `18d10b724994…`、check4 5233B `2e6a60f3364a…`，无 malformed/unclosed/discarded 键。

## 6. UI 提案（实质面）

Gerber %ADD 光圈定义与 %FS 尾零省略/单位切换作用域 bounds 组合复核 + KiCad zone 未知 connect_pads thermal 子节点重复与嵌套形态披露复核 + check3 环形圆与凹多边形 POUR 洞环舌形 margin 归因复核，各补 pin；交叉验证窄残留追加。
