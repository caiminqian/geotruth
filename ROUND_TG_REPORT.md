# Round TG 报告（队列 H step 130，实质面）

基线 `d9c66c5`，代码+测试提交 `2c071d0`。合成证明先行，三面横扫坐实真洞后修+pin；零案例逐字不变。

## 1. BOM/PnP CSV 畸形横扫（check4）

改前坐实（合成探针）：

1. 分号分隔（欧式 CSV）、小写表头（`designator`）、UTF-16 无 BOM 三形态均使 Designator 不命中，BOM 静默当不存在（coverage 报 not present），对账整段跳过无披露。
2. 重复表头 `Designator,Designator` 后列覆盖首列，首列位号静默丢失。
3. `_parse_length_mm` 任意位置取数：`abc5`→5.0、`- 5`→+5.0、`1.2.3`→1.2、`1,000.5`→1.0、`5mmjunk`→5.0，静默错值进 PnP 几何；`1inch`→1.0 未缩放。
4. BOM Quantity 完全不读：垃圾值、与位号数不一致、空位号行带数量均静默；重复位号行无披露（下游 set 吞掉）。
5. PnP 重复位号不同坐标首行静默为准；有位号无坐标行静默跳过。
6. 超大字段（>131072）`csv.Error` 裸崩 `parse_bom` 直调（`_find_csv` 路径已跳过）。

修复：分隔符按表头行计数选（tab/逗号/分号）；表头规范键（大小写/空白不敏感）取值与 `_find_csv` 命中；UTF-16 无 BOM 按 NUL 奇偶启发式解码；重复表头首列为准；长度整段锚定（数字+可选 mm/mil/inch/in/″ 单位，逗号小数保留、千分位拒绝降级 None）；`csv.Error` 转 `ValueError`。披露动态键（零计数不出现）：BOM `duplicate_designator_count`/`malformed_quantity_rows`/`quantity_mismatch_rows`，PnP `duplicate_designator_count`/`malformed_position_rows`。位号集合与首行坐标口径不变，只加披露。

## 2. report_html / inject / attribute / CLI 参数面

1. `render_html` 畸形输入裸崩：非 dict result、非 list findings、非 dict finding、`detail` 非 dict、`element_counts` 非 dict 均 AttributeError。现按空结果/空 findings/跳过非 dict finding 降级渲染；注入面此前已转义（`<script>`/属性引号探针均未穿透），pin 住。
2. CLI 输入文件缺失：scan/check1–4 裸抛 FileNotFoundError traceback，只有 report 捕获且误标「写入失败」。现统一 rc=1 + stderr 一行。
3. inject/attribute 横扫无新洞：`_finite_number` 严格有限、`normalize_model_proposal` 越界引用整份拒绝、深嵌 JSON 抛 AttributionModelError、evidence 畸形 finding 降级，均已有守卫，如实报。

## 3. TF 交叉验证窄残留（追加项）

`_size_mm` 显式拒 bool（`float(True)=1.0` 此前当 1mm 入几何；`_angle_deg` 同口径拒 bool 不猜 1°）；`Record.type` 加 head 非 dict 守卫（直接构造 Record 绕过 iter_records 校验时 `.get` 裸崩）。各补 pin（test_kicad 15→16）。

## 4. pin_refs 新语料扩充路径评估

零扩充，如实报：仓内可核实来源仍穷尽（TF 已核 sixlayer epru 无符号文档、kicad fixture 无符号库）；新语料路径只有两条——(a) 用户在嘉立创EDA 导出含符号引脚定义的工程文件进 fixture，(b) 官方 datasheet 人工策展并在 pin_refs.json 写明来源。无来源不编造引脚，维持 4 条。

## 5. 测试与零案例对账

20 脚本 plain runner 全 rc=0：check1 27 / check2 51 / check3 60 / check4 **94**（+1）/ kicad **16**（+1）/ report_html +1 pin / coverage audit rc=0，其余全过。

零案例：git archive 基线 `d9c66c5` 与改后同法序列化（sort_keys、剥路径）cmp 四文件逐字一致，无 malformed/unclosed 键：check1 63B `f1526b192434…`、check2 1204B `142f32167c9c…`、check3 376B `c3f3eb1e7bba…`、check4 5275B `9802ead07670…`（本轮口径，不可跨轮比字节数）。

## 6. TH 提案（实质面）

Gerber zip 包面畸形横扫（zip 路径穿越/重复成员/超大解压/嵌套 zip/成员编码）+ 钻孔文件与 Gerber 层名映射面新鲜横扫 + check2 pin_refs 加载面畸形横扫（参照表本身畸形时降级口径）。
