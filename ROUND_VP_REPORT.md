# Round VP 报告（step 191）

基线 `fb419d9`，代码提交 `a3146ce`（9 文件 +551/−17，
含 ROUND_VO_REPORT.md 括号句收窄）。未 push，stage 按文件
名，未碰无关脏报告 EQ/ES/EX/FL/HS/IA/JE。

## 1. KiCad 符号 in_bom/on_board/exclude_from_sim/dnp 标志仲裁披露

合成证明（改前）：标志节点整段忽略——lib `(on_board no)`
+ ki_locked + 封装双空误报 FOOTPRINT_MISSING（不上板器件
无封装依据），in_bom/exclude_from_sim/dnp 无任何出口，
`(in_bom maybe)` 畸形零信号。

修复：共享 `_kicad_symbol_flags`/`_kicad_flag_fallback`
（check1）：合法 yes/no 绑定（大小写异写绑定但计数，同
property 名口径），缺值/非 yes-no/额外 token/重复冲突逐
项计 `kicad_sch_malformed_symbol_flags`（cli 白名单），重
复首合法胜；实例缺失回退 lib、再缺失取默认
（True/True/False/False）。非默认值 check2 摘要 + scan 放
置表动态披露；on_board no 时 FOOTPRINT_MISMATCH/MISSING/
FILTER_MISMATCH 三项不报，引脚/焊盘对账照常；check1 只
计数同账、连通判定不变。pin：
`test_vp_symbol_flags_arbitration_disclosure`（lib 回退、
实例覆盖、畸形四形态计数 4、三路同账、默认零键）。

## 2. zone priority × netclass track_width 内联空白逐区披露

合成证明（改前）：HV/GND track_width 不对称（0.4/0.25
mm）、HV zone 内联空白 `(net 1 " ")` 回退绑定后 zone-zone
间距 detail 有 clearance/via/diff_pair 逐侧披露，唯
track_width 缺席，线宽规则是否生效逐区查无。

修复：zone-zone 披露遍逐侧 `track_width_a/b` 非零披露
（同 via/clearance 口径，只披露不参与间距判定，未声明不
虚构键）。pin：`test_vp_zone_priority_track_width_inline_blank`
（priority 同/异两形态、干净内联名 unknown 键不出现）。

## 3. anchor oval × gr_circle fill none 环带舌形 gap

合成复核几何 sound，pin 锁定：环带外缘 r17 对角舌尖 gap
0.5（采样误差 ≤0.02mil）、+x 轴向精确 0.5、胶囊顶边主导
精确 0.5、小锚点环带内腔 gap 1.0、零宽 none 只剩胶囊、
fill solid 整盘同外缘、描边吞心退回实心盘负 gap、旋转
90° 胶囊随转、竖 oval 长轴舌尖 0.5；文件解析 anchor
oval + gr_circle fill none 零 unknown、两元素。pin：
`test_vp_annulus_custom_anchor_oval_gr_circle_fill_none_gap`。

## 4. VO 交叉残留五项

1. ROUND_VO_REPORT.md 括号句收窄为锁定分支（仅过滤器 +
   PCB 已落封装不报 MISSING），VO 测试补该形态 pin 明示
   口径（命中零封装 finding、越界只报 FILTER_MISMATCH）。
2. FOOTPRINT_MISSING 消息锁定+过滤器双声明时并列提及
   ki_fp_filters，VO 测试补消息断言。
3. zone.net 空时跳过 clearance 查表（同 track_width），
   无名 zone 不入元素、`add_net ""` 声明不误绑，VP kicad
   测试补 pin。
4. color 合法四分量零计数补断言（255/255/255/1 与全零）。
5. color 守卫断言自 VN 测试拆独立函数
   `test_vp_stroke_color_length_guard`。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调 demo/
production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字 cmp 一
致：check1 53 B、check2 1158 B、check3 304 B、check4
6167 B，四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner（先 `rm -rf /tmp/gtverify`，
TMPDIR 指定）全 rc=0：check1 51 / check2 68→69 / check3
113→115 / check4 131 / kicad 71→72，总函数 646→650，
coverage audit rc=0，README 已同步。结案门：提交版树
`git archive a3146ce` 解包 52 字符等长路径复跑全套全
rc=0（51 字符路径 report_html 确定性字节断言假 FAIL 已
按等长口径重跑通过），验证树已清理。

## 6. VQ 提案

KiCad dnp/in_bom 标志与 check4 BOM 对账披露（dnp 器件入
BOM/in_bom no 仍在 BOM 计数）+ zone priority 与 netclass
microvia_dia/microvia_drill 声明解析逐区披露 + check3
anchor oval 与 gr_rect fill none 舌形 gap，三面实质复核。
