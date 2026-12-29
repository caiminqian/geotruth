# Round VQ 报告（step 192，实质面）

基线 `4919c4a`，代码提交 `b2dcf33`（9 文件 +616/−49）。
三面合成证明先行、真洞修+pin；VP 交叉残留四项全落地
（§4）。未 push，stage 按文件名，未碰无关脏报告
EQ/ES/EX/FL/HS/IA/JE。

## 1. KiCad dnp/in_bom 标志与 check4 BOM 对账披露

合成证明改前：footprint `(attr smd dnp)` 与
`(attr smd exclude_from_bom exclude_from_pos_files)`
整段忽略，BOM/坐标文件合法缺席照报
`BOM_DEVICE_MISSING`/`PICKPLACE_DEVICE_MISSING`
假 HARD（R1 dnp、R2 双排除均误报）。

现 `(attr ...)` 合法 token 绑定
`FootprintPlacement.dnp/exclude_from_bom/
exclude_from_pos_files` 入 check4 模型：

- dnp/exclude_from_bom 器件不在 BOM、
  dnp/exclude_from_pos_files 器件不在坐标文件：
  不报 finding，位号入结果 `excluded_designators`
  动态披露（`bom_missing_excluded`/
  `pickplace_missing_excluded`，空时不虚构键）。
- exclude_from_bom 器件出现在 BOM 报新
  `BOM_DEVICE_EXCLUDED`、exclude_from_pos_files
  出现在坐标文件报 `PICKPLACE_DEVICE_EXCLUDED`
  （summary 键零时不出现，零案例 schema 不变）。
- dnp 出现在 BOM/坐标文件只披露
  （`dnp_in_bom`/`dnp_in_pickplace`）不报——
  BOM 标注 DNP 合法，与排除声明不一致分开。
- 未知/重复 attr token、重复 attr 节点、列表项
  逐项计 `footprint_unknown_attr_count` 入披露
  白名单；cli scan 放置表动态带三标志。

pin：`test_vq_dnp_exclude_bom_pickplace_reconciliation`
（check4 131→132）。

## 2. zone priority 与 netclass microvia 声明解析逐区披露

合成证明改前：`microvia_dia/microvia_drill` 计
netclass unknown 2 不绑定，`(via micro ...)` 按
通孔 `via_dia 0.6` 判定假 HARD（microvia 声明
0.3 时阈值取错规则；声明更大时反向假绿）。

现 microvia_*（含旧版 `uvia_*` 别名合并校验）同
via_* 口径绑定：零值畸形计数、dia<drill 组合
计数（类内+跨类）、跨类冲突精确归因、内联空白
回退绑定同账。via 类型 token
（micro/blind/buried）绑定，未知标量计
`via_unknown_type_count` 不猜类型；micro via 只
按 microvia_* 判定（无声明不回退 via_*），
blind/buried/通孔按 via_*。zone-zone detail
逐侧 `microvia_dia_a/b`、`microvia_drill_a/b`
非零披露；via finding detail 带 `via_type` 与
四项声明逐项披露。

pin：`test_vq_zone_priority_microvia_inline_blank`
（kicad 72→73），含 uvia 别名、零值/重复/组合
计数 3、未知类型计数。

## 3. check3 anchor oval 与 gr_rect fill none 舌形 gap

几何 sound pin 锁定：矩形框外缘/内腔四向舌尖
gap 精确 0.5、角部圆 join 对角 gap 0.828、胶囊
顶边主导 0.5、零宽 none 只剩胶囊、fill solid
内腔实心负 gap、描边宽 40 吞腔退回实心负 gap、
旋转 90° 胶囊随转、退化点矩形成圆盘舌尖 0.5。
文件解析 anchor oval + gr_rect fill none 零
unknown、锚点+四边+四角九元素。

pin：`test_vq_annulus_custom_anchor_oval_gr_rect_fill_none_gap`
（check3 115→116，runner 硬编码计数同步）。

## 4. VP 交叉残留四项

- 同值重复标志仅冲突时计：`_kicad_symbol_flags`
  同值重复不计、冲突重复计一，畸形重复值只计
  畸形本身不叠加（同位号/型号冲突口径）。
- 非法首值+合法次值仲裁表述与 pin 对齐：注释
  明示首合法胜含非法首值不阻断次值绑定，VP
  测试补 `(dnp yes)(dnp yes)` 零计数与
  `(in_bom maybe)(in_bom no)` 计 1 且 no 绑定
  三路同账 pin。
- poly2 复用 poly：删 VP 测试重复定义。
- check1 计数调用显式丢弃返回值：`_ =` 明示。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
cmp 一致：check1 53 B、check2 1158 B、check3
304 B、check4 6167 B，四文件 sha256 改前改后
相同；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 116 / check4 132 / kicad 73，
总函数 650→653，coverage audit rc=0，README
计数同步。结案门：提交版树 `git archive b2dcf33`
解包 52 字符等长路径复跑全套全 rc=0，验证树
已清理。

## 6. VR 提案

KiCad footprint attr smd/through_hole 与 pad type
一致性对账披露 + KiCad board setup 全局设计规则
（min_clearance/min_track_width/min_via_diameter/
min_via_drill）声明解析判定 + check3 anchor oval
与 gr_poly fill none 舌形 gap，三面实质复核。

待协调方：`push_github.py 4919c4a` 同步 + 真 diff
交叉验证 + 派 VR。
