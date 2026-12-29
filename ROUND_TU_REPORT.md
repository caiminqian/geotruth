# Round TU 报告（queue H step 144，实质面）

基线 `88d0d19`，代码提交 `0101b05`。合成证明先行，三面真洞 + TT 交叉验证窄残留四项，全部修 + pin。

## 1. Gerber G36/G37 region 内 modal/极性作用域

- region 内 `%LPC*%`/`%LPD*%` 此前被应用：后续环点静默丢弃、环截断仍按原极性判，且极性泄漏出 region 污染块后 flash。现 region 极性在 G36 固定，块内 LP 计数披露（动态键 `malformed_region_commands`，非零才出现）、不应用、不 flush stroke。
- region 内 `D11*` 光圈选择泄漏出块污染块后 flash；现计数、不应用。
- 嵌套 `G36*` 此前静默放弃首个 region（只剩第二个）；现计数且前一 region 的暗/清环以 `unclosed=True` 落账后开新 region，SR crossing pending 索引保留。孤立 `G37*` 此前静默，现计数。
- 同行紧凑块 `G36*X0Y0D02*…*G37*` 此前 G37 永不求值（elif）、环点成单点环、region 未闭合吞后续行；现含 G36/G37 块 token 的行（无 `%`、非 `G04` 开头）按 `*` 拆逻辑块行再解析，单块行不变。
- region 内 G02 插补在 G37 后持续是合法 modal 语义，pin 锁定不“修”。

## 2. KiCad zone priority 重叠与 filled_polygon 多环洞面

- `(priority N)` 此前整段忽略：异网未填充 zone 外框重叠（priority 1 vs 2）与同优先级同报 HARD SHORT；KiCad fill 按优先级裁决、低优先级外框被切，重叠是正常意图。现 `Zone.priority` 解析（畸形/bool 按 0 不猜），异网 POUR/FILL 对、至少一侧 POUR、两侧优先级齐备且不同时降 WARN 并标 `zone-priority-resolved`（detail 带 `zone_priority_a/b`，不误置 `pour_clearance_assumed`）；同优先级维持 HARD，filled–filled 实际铜皮相交维持 HARD。
- `filled_polygon` keyhole 环（外环→桥→洞环）此前整环单多边形、`holes=()`，桥段成幻影铜边可假报距离。现按重复点切分子环、规范签名去重、包含深度分类（偶=外环、奇=最近偶祖先的洞）进 `Polygon.holes`；多 island 仍各自成 FILL 元素，甜甜圈+洞内岛上异网焊盘维持 HARD。

## 3. check3 POLY/FILL/POUR 洞环奇偶复核

- 重复外环（含反向）此前两环深度皆奇、整铜消失、异网落内零 finding；重复洞环深度变偶成铜元素、洞内异网多报 HARD。现多环分类前按规范签名（旋转/反向/闭合点不变）去重只留首环再算深度：重复外环 = 1 元素 + SHORT，重复洞环 = 1 元素 1 洞 + 仅 SPACING，洞内岛口径不变。洞环穿外环边界仍属畸形歧义（成独立铜元素），未改。

## 4. TT 交叉验证窄残留四项

- 相交环重叠区重复 finding 去重：同一 POLY/POUR/FILL 记录多环相交、异网元素落重叠区此前逐环各报一条（甚至 WARN+HARD 并存）；现同记录同异网元素（以异网中心区分实例）只留最强 level 一条。
- zone 规则多处冲突声明披露计数：`thermal_gap`/`thermal_bridge_width`/`min_thickness` 在 fill/connect_pads/zone 直挂多处声明且值不一致此前静默取首个；现逐规则计 `zone_rule_conflict_count`，取值优先级不变（fill > connect_pads > zone 直挂，min_thickness 仍 zone 直挂为准；同值多处不计）。
- thermal detail 单位标注统一：`thermal_bridge_width_mm`/`min_thickness_mm`/`threshold_mil`，键名带单位后缀，数值口径不变（旧无后缀键移除）。
- 多环部分退化环计 `malformed_degenerate_polygon_inputs`：此前只在全部退化时计一条、部分退化环静默丢弃；现逐退化环计数，有效环照常进几何。

## 5. 测试与零案例

- 全套 20 脚本 plain runner 全绿（先 `rm -rf /tmp/gtverify`，`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）：check1 36 / check2 60 / check3 66→67 / check4 105→106 / kicad 23→24，coverage audit rc=0。
- 零案例改前基线（`git archive 88d0d19`）vs 改后同法序列化 `cmp` 四文件逐字一致：check1 63B `f1526b192434…`、check2 1204B `142f32167c9c…`、check3 376B `c3f3eb1e7bba…`、check4 5275B `9802ead07670…`，无 malformed/unclosed/discarded 键。

## 6. TV 提案（实质面）

Gerber %SR 块内 G36/G37 region 与块关闭交叉作用域（region 跨 SR 边界、SR 内 LP/Dnn 与 region 计数交互）+ KiCad zone `filled_polygon` 与 outline 不一致/陈旧填充披露（fill 面积与外框、zone 未填充但有 filled_polygon）+ check3 弧线 POLY path（A token 弧段进多环分类的奇偶与洞环）复核，各补 pin；交叉验证窄残留追加。
