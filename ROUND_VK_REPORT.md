# Round VK 报告（step 186）

基线 `de3f881`。代码+测试+README 提交 `f2bf5ab`（8 文件，539+/22−），本报告独立提交。未 push，stage 按文件名，未碰无关脏报告 EQ/ES/EX/FL/HS/IA/JE。

## 1. KiCad 电源符号 Footprint/Datasheet property 重复畸形与 check2 型号仲裁

合成证明（改前）：原理图 Footprint 声明 `Resistor_SMD:R_0805_2012Metric`、PCB 落 `Resistor_SMD:R_0603_1608Metric` 且 Value 一致时 check2 零封装 finding 静默假绿（型号仲裁只比 Value）；Datasheet property 解析入表却无任何出口；property 未知附属列表节点（如 `(bogus_node 1)`）静默忽略；PCB 侧 Value 双形态/重复异值首个静默胜、封装名带首尾空白原样入表、property Footprint/Datasheet 重复异值整段忽略。

修复：原理图组件入 Footprint/Datasheet、PCB 组件入实际封装名，新增 `FOOTPRINT_MISMATCH` 对账（两侧在场且归一后不一致才报；去首尾空白精确比较、大小写敏感，一侧无 `Lib:` 前缀只比封装名段、两侧有前缀全名比较同名异库不放行，一侧缺失不猜不报；LCEDA 路径两侧 None 零案例不变）。Datasheet 入 scan 放置表与 check2 组件摘要动态披露（非空才入键）。property 合法附属仅 id/at/effects，其余列表节点逐个计 `kicad_sch_malformed_properties`。PCB 侧封装名去首尾绑定，空白/非字符串名、Value 冲突、Footprint/Datasheet property 重复异值逐项计新键 `footprint_property_conflict_count`（入披露白名单，首声明胜）。

## 2. KiCad zone priority 与 netclass clearance/via 声明侧内联空白网名逐区披露

合成证明（改前）：`(net 1 " ")` 纯空白内联名使 via/segment 整条静默丢弃、zone 网名成 None；`(net 1 (GND))` 非标量名被 `str()` 伪造成幻影网名 `"['GND']"`；`(net 1 "GND" extra)` 额外 token 静默——clearance/via_dia/via_drill 规则按声明名键控全落空、netclass unknown 零计数，zone priority detail 逐区归因查无。

修复：`_net_name` 纯空白/非标量内联名回退网表声明名绑定（元素不丢、规则照常判定，net 0 空名口径不变），逐处计 netclass unknown 归因声明网（无声明归因空名、板级总数同账），额外 token 逐个同计（zone 侧另计 zone_unknown，两账非互斥同 duplicate 口径）。zone `net_name` 纯空白/非标量值同计 unknown 归因 net 声明名，区网名以 net 为准回退，priority detail 逐侧同账。

## 3. check3 anchor rect 与 gr_line 宽描边舌形 gap

几何探针全口径正确 pin 锁定：矩形锚点边/描边端帽/侧边舌尖正间隙 0.5 精确、锚点与描边之间环带重叠负 gap、零宽描边只剩锚点矩形、退化同点宽描边成圆盘端帽 gap 精确。真洞在解析层：重复 `primitives` 节点只取首个、后续节点 gr_line 舌形铜整段静默消失；pad size 缺维/负值/畸形（或 at 畸形）整焊盘含 anchor rect 与图元静默丢弃零信号。现重复 primitives 节点逐个计 `custom_primitive_unknown_count` 且图元全合并入判定（铜不丢），畸形焊盘逐个计新键 `malformed_footprint_pad_count`（入披露白名单，scan 同账，不猜几何口径不变）。

## 4. VJ 交叉验证窄残留四项

1. 纯空白内联名/zone net_name 计数披露：§2 已落地，segment 纯空白内联名不静默丢段 pin（回退声明名+计数）。
2. 内联名与 zone net_name 列表形态计数不 `str()` 伪造网名：§2 已落地，非标量名回退声明名+计数 pin。
3. property 额外未知列表子节点计数：§1 已落地，合法 id/at/effects 零计数 pin。
4. 图元裸标量 token 计数：`(gr_line bogus ...)`/`(gr_poly bogus ...)` 裸词此前静默忽略，现逐个计 `custom_primitive_unknown_count`、几何照常入表，scan 同账 pin。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 / check2 62→63 / check3 108→109 / check4 131 / kicad 65→66，含 coverage audit；测试函数 629→632，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive f2bf5ab` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VL 提案（实质面）

1. KiCad 电源符号 Description property 与 lib 符号描述/型号回退仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 与 netclass diff_pair_gap 声明侧内联空白网名逐区披露复核。
3. check3 anchor rect 与 gr_arc fill 扇区舌形 gap 复核，各补 pin。
