# Round VN 报告（queue H step 189，实质面）

基线 `c0fc314`（VM 报告），代码提交 `3cd283d`（8 文件，+706/−121）。
三面合成证明先行，真洞修 + pin；VM 交叉验证窄残留五项并入。

## 1. KiCad lib ki_fp_filters / ki_locked / ki_description 回退与过滤器仲裁

合成证明（改前）：lib `Device:R` 声明 `ki_fp_filters "R_0603* R_0805*"`、
`ki_locked ""`、`ki_description "chip resistor"`，落板封装
`Package_QFP:LQFP-48`。改前三名不在已知名集（空白/大小写异写不归一、
不计数），解析入表无任何出口，声明过滤器与实际封装不匹配整段静默
（仅 FOOTPRINT_MISMATCH 因原理图/PCB 封装不一致而报；两者一致但双双
落在过滤器外、或原理图未声明封装而落板越界均假绿）。

修复：三名入 `_KICAD_KNOWN_PROPERTIES`（异写归一计数同既有六名）；
`ki_fp_filters`/`ki_description` 实例非空胜、空/缺失回退 lib，
`ki_locked` 值恒空、实例或 lib 任一侧声明即锁定；三键动态披露于
scan placements 与 check2 component summary。新增
`FOOTPRINT_FILTER_MISMATCH`：声明过滤器时，实际封装（PCB 侧优先、
缺失回退原理图声明）不在任一空白分隔通配模式内即报（模式对全名或
`Lib:` 后名段任一命中通过，大小写不敏感同 CvPcb 口径）；无声明或
两侧封装皆缺失不猜不报；detail 带过滤器、目标封装、来源与
ki_locked（锁定时）。pin：
`test_vn_ki_fp_filters_locked_description_arbitration`。

## 2. zone priority × netclass via_dia / via_drill 内联空白逐区披露

合成证明（改前）：USB_P/USB_N netclass 声明 `via_dia 0.8`、
`via_drill 0.4`，USB_P zone（priority 2）与 via 均内联空白网名
`(net 1 " ")`。绑定正确（板级 `netclass_unknown_by_net == {"USB_P": 2}`），
但 `VIA_DIAMETER_VIOLATION`/`VIA_DRILL_VIOLATION` detail 只剩本项
threshold，配对声明哪项在场、空白名回退计数逐网多少全不可见；
zone-zone 项无 via 规则逐侧披露。

修复：via 两类 finding detail 非零逐项带 `via_dia`、`via_drill`、
`netclass_unknown_count`（per-net 总账语义同 VM）；zone-zone 差分对
项逐侧补 `via_dia_{a,b}`/`via_drill_{a,b}`。判定与 threshold 不变，
干净形态不带 unknown 键。pin：
`test_vn_zone_priority_via_dia_drill_inline_blank`。

## 3. check3 anchor oval × 整圆 gr_arc stroke/fill 舌形 gap

合成证明（改前）：custom pad `(options (anchor oval))` 计 unknown 并
回退 rect，锚点四角幻影铜使舌尖 gap 低估（假 HARD 方向），整圆
gr_arc 精确圆/环元素在场但锚点形态错误。

修复：anchor 接受 `oval`，按胶囊构造（抽 `oval_stadium_points` 与
shape oval 焊盘共用同一自适应采样、弦高 ≤0.02mil）；长轴端舌尖 gap
精确 0.5，fill none 环带内腔 gap 1.0，零宽 fill none 只剩锚点；
等宽高退化为圆，零尺寸锚点不产铜、图元照常（同 rect/circle
口径）；未知 anchor 仍计数回退 rect。pin：
`test_vn_annulus_custom_anchor_oval_full_gr_arc_gap`。

## 4. VM 交叉验证窄残留五项

1. 实例 pin 未知子节点计数口径明示：无 alternate 的 pin 内未知子
   节点/裸 token 照常逐项计数（行为不变，docstring 与行为对齐；
   普通 pin 仅 uuid 不计数）。pin 见残留测试。
2. 空/缺失 lib_id 回退计数披露：此前 `lib_id and ...` 守卫短路，
   `(lib_id "")` 与无 lib_id 节点回退零信号；现同未注册逐实例计
   `kicad_sch_unregistered_lib_ids`（check1/check2/scan 同账）。
3. 首选未知时次选合法仲裁统一：selections 改候选序列表，共享
   `_kicad_resolve_pin_alternates` 语义仲裁——首个在表内候选胜，
   胜者前未知与胜者后多余逐项计数（首畸形不阻断后续合法口径）。
   VM 测试期望同步更新（BOGUS+PWM1 现 PWM1 胜、计数 4→3）。
4. color alpha 范围校验：R/G/B ≤255、alpha ≤1（此前 alpha 2、
   R 300 静默通过），畸形 color 每节点计一。
5. 多 stroke 节点内部畸形逐项展开：逐 stroke 节点仲裁未知子
   节点/type/color/重复项（重复节点计数不变、width 取值仍首
   stroke；此前重复 stroke 内畸形全静默）。

pin：`test_vn_vm_residual_pin_unknown_empty_lib_id_arbitration`
（1–3）与 VN check3 测试 stroke 段（4–5）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调 demo/production
fixture，`json.dumps(sort_keys=True, ensure_ascii=False,
separators=(",", ":"))`）逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，四文件 sha256 改前改后
相同；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner（先 `rm -rf /tmp/gtverify`，
`TMPDIR=~/workspace/jlceda-ai-competition/tmp_verify`）全绿：
check1 51 / check2 67 / check3 112 / check4 131 / kicad 70，
总测试函数 643（基线 639，+4）。提交版树门：`git archive
3cd283d` 解包 52 字符等长路径复跑全套 20 脚本全 rc=0，验证树
已清理。README 测试数同步更新。未 push（协调方同步）。

## 6. VO 提案（实质面）

KiCad 符号 Footprint 空值与 ki_locked 锁定仲裁（锁定但封装空缺/
与过滤器冲突披露）+ zone priority 与 netclass clearance 内联
空白逐区披露复核 + check3 anchor oval 与 gr_arc 非整圆扇区
舌形 gap 复核。
