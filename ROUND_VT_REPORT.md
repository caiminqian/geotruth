# Round VT 报告（queue H step 195）

基线 `2bd5f1a`，代码提交 `69a5a6e`（4 文件
+670/−20）。三面实质复核，合成证明先行，
真洞修 + pin；含 VS 交叉验证窄残留四项。

## 1. setup min_hole_to_hole / min_hole_clearance

合成证明改前：两规则不在 VS 七规则名单，
整段静默——声明 0.5mm 孔距下孔边距
0.2mm、声明 0.5mm 孔铜距下异网走线距孔
边 0.3mm，findings 为空、setup unknown
零计数，全假绿。

修复：九项 min_* 名单绑定（零声明合法同
min_clearance，畸形/重复/多余 token 逐项
计 `board_setup_unknown_count` 首合法胜）。
孔表取 pad/via 钻孔：孔边到孔边小于声明
报 `HOLE_TO_HOLE_VIOLATION`（x 排序扫掠
预筛）；孔边到异网铜小于声明报
`HOLE_CLEARANCE_VIOLATION`（POUR 外框不
判、FILL 照判，同铜边距口径；同网铜即孔
自身焊盘环不判）。等值不报。oval drill
未建模不入孔表（既有口径，不猜等效圆），
报告明示。

## 2. footprint fp_line / fp_arc Edge.Cuts 板框

合成证明改前：板框只写在 footprint 内
（fp_line + fp_arc Edge.Cuts）时
`board_edge_segments` 为空、声明铜边距只
计无板框 unknown 1、压边焊盘零 finding。

修复：fp_line/fp_arc 及同族 fp_rect/
fp_circle/fp_poly 按 footprint 原点/角度/
镜像变换绑定入段表（镜像口径同 pad
transform：y 取反后旋转；fp_rect 本地四
角先构造再逐点变换）；只认 layer
Edge.Cuts，fp_curve 不猜计 unknown，畸形
点逐项计、整图元不猜，重复 layer 逐个
计，同顶层 gr_* 口径。旋转 90° 与 B.Cu
镜像段端点逐字 pin。

## 3. anchor oval × gr_line 宽描边舌形 gap

几何 sound pin 锁定：胶囊 30x10 与水平宽
描边线（y=12、宽 4）之间舌尖 gap 精确
0.5、圆端帽舌尖 0.5、线上方 0.5、胶囊
下方 0.5、斜线垂距舌尖 0.5、零宽只剩
胶囊、宽描边吞舌负 gap、旋转 90° 随
转。文件解析 anchor oval + gr_line 零
unknown、四元素（胶囊+描边矩形+两端帽）。

## 4. VS 交叉验证窄残留四项

1. 铜边距判定包围盒预筛：圆板框采样段
   数千 × 铜元素全对精确距离大板约
   22s；包围盒间隔为精确距离下界，≥
   声明边距先筛后算，判定不变。孔铜距
   同口径预筛。pin：圆板框 >100 段、远
   铜不报近铜照报恰一。
2. 重复 layer 先筛 Edge.Cuts 再计数绑
   定：此前只看首个 layer，首丝印次
   Edge.Cuts 板框整段静默丢弃；现任一
   layer 为 Edge.Cuts 即绑定、重复节点
   逐个计，gr_* 与 fp_* 两处同口径。
3. gr_poly arc 子节点采样入段：pts 内
   (arc (start)(mid)(end)) 此前当畸形点
   计 unknown 且弧段几何丢失；现三点采
   样同 gr_arc 弦高口径入点表，畸形 arc
   逐缺失点计数。fp_poly 同口径。
4. 退化零长板框段计 unknown：起终重合
   /相邻重合点此前成零长段入表按点距
   判定零信号；现逐段计数并剔除，全零
   长则无板框段、声明边距无板框 unknown
   照常叠加。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI
直调 demo/production fixture，
`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字 cmp 一致：check1 53 B、check2
1158 B、check3 304 B、check4 6167 B，
四文件 sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：
check1 51 / check2 69 / check3 118→119 /
check4 132 / kicad 75→76，总函数
657→659，coverage audit rc=0，README 已
同步。结案门：提交版树 `git archive
69a5a6e` 解包 52 字符等长路径复跑全套
全 rc=0，验证树已清理。

## 6. VU 提案

KiCad setup min_annular_width（环宽）与
pad/via 环宽判定 + footprint fp_text
Edge.Cuts 标注与 board outline 完整性
（板框未闭合）披露 + check3 anchor oval
与 gr_poly fill solid 舌形 gap，三面实质
复核。
