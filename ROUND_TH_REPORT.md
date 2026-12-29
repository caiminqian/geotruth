# Round TH 报告（队列 H step 131，实质面）

基线 `753ac5c`，代码+测试提交 `da25dd2`。合成证明先行，三面横扫坐实真洞后修+pin，另含 TG 交叉验证四条窄残留；零案例逐字不变。

## 1. Gerber zip 包面畸形横扫（check4）

改前坐实（合成探针）：

1. 目录里只有损坏 zip + 散装 Gerber：`_pick_zip` 回退损坏的 `zips[0]`，下游无守卫打开裸崩 `BadZipFile`，散装顶层陪葬。
2. 散装 Gerber + 无关 zip（readme/空包）：整包只读 zip，顶层静默丢失（coverage 只报 unavailable，无原因）。
3. 重复成员：同名解析两遍，铜皮层双记、钻孔清单双记（`read()` 取末条，两遍同内容）。
4. CRC 损坏的顶层/钻孔成员裸崩 `BadZipFile`（铜皮循环有守卫，顶层与钻孔没有）；加密/不支持压缩同路径。
5. 嵌套 zip 静默忽略；超大成员整段读入内存无界（60MB 成员探针 2.3s，无上限）。
6. 路径穿越成员（`../evil.gtl`）与反斜杠成员此前已正确（不落盘、只按名解析），pin 住。

修复：`_pick_zip` 只回退可读 zip，无 Gerber 的 zip 不压过散装 Gerber；成员去重只入账一次；顶层/钻孔/散装读取统一守卫。包面畸形计数披露（`package_notes` → coverage 动态键，非零才出现）：`duplicate_zip_member_count`、`nested_zip_member_count`、`oversized_package_member_count`（单成员 256MB 上限，超限跳过不截断解析）、`unreadable_package_member_count`、`unparseable_gerber_candidate_count`、`non_copper_gerber_candidate_count`。

## 2. 钻孔与 Gerber 层名映射面

改前坐实：

1. 层名判定看全路径：目录名 `top_layer/` 劫持顶层选择（`top_layer/bottom.gbr` 胜真实顶层），目录名 `silkscreen/` 误杀 `board.gtl`；敏感子串误杀无歧义扩展名（`maskless.gtl`/`silk_top.gtl`/`paste_board.gtl` 顶层 rank 全 None）。
2. 扩展名与文件名冲突不判：`TopLayer.gbl`（底铜扩展名）、`inner_top_layer.g2`（内层扩展名）冒充顶层被选中，错层对账无披露。
3. 内层 `.g2` 无 Layer 头整层静默丢弃；`.gbr` 无 Layer 头同样静默（KiCad %TF.FileFunction 形态 Layer 头为空）。
4. 钻孔只认 `.drl`：`.nc`/`.xln` 与 Altium `.txt` 钻孔静默忽略，孔对账整段缺席无披露。

修复：判定只看 basename；`.gtl` 扩展名优先于敏感子串；`.gbl`/`.g<数字>` 与 basename 含 bottom/inner 者不作顶层候选（顶层缺失走既有 not_covered 披露，不错层）；`.g<数字>` 无 Layer 头按内层铜皮入账（映射不到源工程走既有 unmapped 披露），Layer 头明确非铜皮才排除；非铜皮候选计数（见 §1）；钻孔认 `.drl/.nc/.xln/.exc`，`.txt` 按 M48/FILE_FORMAT 头内容嗅探（普通说明 txt 不误认）。NPTH/PTH 钻孔仍合并入账（孔位对账口径不变，清单如实列名）。

## 3. check2 pin_refs 加载面

改前坐实：UTF-8 BOM/UTF-16 参照表裸崩解码异常；重复 JSON 键静默覆盖（`"parts"` 重复整表被后写空表吞掉、引脚号 `"1"` 重复静默改功能名）；`NaN`/`Infinity` 常量被接受并 `str()` 成 `"nan"`/`"inf"` 当型号/功能名入账；超深嵌套 `RecursionError`、超长整数裸 `ValueError` 无路径。

修复：UTF-8 BOM/UTF-16 BOM 正常解码；重复键后写为准但计数披露（coverage 动态键 `reference_duplicate_keys`）；非有限常量、语法错误、超深嵌套、超长整数统一 `ValueError` 带路径；`_as_text` 拒非有限浮点（直传 references 列表同口径）。

## 4. TG 交叉验证窄残留（追加项）

1. `_parse_length_mm` 的 `strip('"')` 剥掉英寸记号：`1"` 此前读 1.0mm（错 25.4 倍）。现只剥成对包裹引号，`″`（U+2033）入单位正则，`1"`/`1″` 均 25.4，`"1mm"` 仍 1.0。
2. 千分位口径二选一：`1,000`/`12,345` 此前按逗号小数读 1.0/12.345，与 TG 报告"千分位拒绝"表述矛盾。现定为二义形态拒绝降级 None（上游计 malformed 披露），`1,5`/`1000,5` 无二义逗号小数保留，报告表述与代码一致。
3. 分隔符选择引号感知+表头校验回退：表头 `Designator,Comment;Note;More` 此前分号计数胜出、Designator 整列丢失；引号内分隔符此前参与计数。现引号内不计数，候选按计数降序试解析、首个表头含 Designator 者胜，无一命中回退计数最高者旧口径。
4. BOM/PnP 重复计数同口径：PnP 此前只计坐标合法行内重复（畸形行首现位号的重复被低估，探针 1 vs BOM 口径 2）。现全部行位号出现次数减去重数，首个合法坐标为准不变。

各补 pin（test_check4 +1、test_check2 +1）。

## 5. 测试与零案例对账

20 脚本 plain runner 全 rc=0：check1 27 / check2 **52**（+1）/ check3 60 / check4 **95**（+1）/ kicad 16 / coverage audit rc=0，其余全过。

零案例：git archive 基线 `753ac5c` 与改后同法序列化（sort_keys、剥路径）cmp 四文件逐字一致，无 malformed/unclosed 键：check1 63B `f1526b192434…`、check2 1204B `142f32167c9c…`、check3 376B `c3f3eb1e7bba…`、check4 5275B `9802ead07670…`（本轮口径，不可跨轮比字节数）。

## 6. TI 提案（实质面）

源工程 `.eprj3`/`.esch2`/`.epcb2` 容器面畸形横扫（zip 容器重复成员/超大成员/成员编码与 parse 入口守卫）+ check3 几何面新鲜横扫（退化图元/自交多边形/零长线段静默口径）+ report_html 注入面复核（finding 字段全集转义）。
