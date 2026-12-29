# Round VV 报告（queue H step 197）

基线 `279ebcf`。三面实质复核：KiCad setup
pad_to_mask_clearance/solder_mask_min_width
声明解析披露 + dimension Edge.Cuts 标注与
板框多环自交完整性披露 + check3 anchor
oval 与 gr_circle fill solid 舌形 gap；含
VU 交叉验证窄残留四项。

## 1. setup 阻焊声明解析披露

合成证明改前真洞：两阻焊声明不在 VU 十
规则名单整段静默、unknown 零计数——真实
fixture 声明 `(pad_to_mask_clearance 0)`
亦无从归因，畸形/重复声明零信号。

现十二项名单绑定 `setup_pad_to_mask_
clearance` / `setup_solder_mask_min_width`
（mil）解析披露：

- pad_to_mask_clearance 负值合法（阻焊开
  窗小于焊盘，走带符号解析）、零合法；
  solder_mask_min_width 非负、零合法；
- 畸形/重复/多余 token 逐项计
  board_setup_unknown_count 首合法胜
  （多余 token 整项不绑定，同 VS 口径）；
- 阻焊开窗几何未建模，只解析披露不判定
  （同 allow_* 绑定口径）；scan 非零动态
  披露入白名单，零/未声明不虚构键
  （sht40 fixture 声明 0，scan/check3 输
  出不变，elements=23/raw_hard=2 照常）。

pin：正值绑定入 scan、畸形重复计一、负值
绑定入 scan、min_width 负值畸形计数后合
法照常、双零绑定无键、多余 token 不绑定。

## 2. dimension 标注与板框自交披露

合成证明改前真洞：Edge.Cuts 上
dimension 尺寸标注整段静默（嵌套 gr_text
亦不计数）；bowtie 自交环/双环相交端点
度数全偶、未闭合计数为零，与完好闭合环
不可区分，scan 无 edge 键。

现两项动态披露计数入 ZONE_DISCLOSURE_
KEYS 白名单（非零才入 summary/scan）：

- `board_edge_dimension_count`：顶层
  dimension layer Edge.Cuts 逐条计数（非
  Edge.Cuts 不计数，嵌套 gr_text 不重复
  计 text，不入段表）；
- `board_edge_self_intersection_count`：
  板框段逐对计真交叉（交点在两段内部、
  方向符号严格反号；端点相接是闭合环常
  态、共线重叠另属重复段，均不计不猜）。
  按 x 包围盒排序预筛防圆板框采样段
  O(n^2) 全对比较。只披露不报 finding。

pin：dimension 计一入 scan、丝印标注不
计数、bowtie 自交一、双环相交二、嵌套挖
孔环零、闭合矩形+圆零且 scan 无键、T 接
/共线重叠不计。

## 3. anchor oval × gr_circle fill solid

几何 sound pin 锁定（胶囊 30x10 mil、实
心盘 r15）：轴向/顶舌尖 gap 精确 0.5、
对角采样口径 0.5、盘内舌负 gap；宽描边
4 外扩 r17 后舌尖 0.5；零宽 solid 仍成
盘两元素（与 fill none 零宽只剩胶囊对
照）；偏心盘 center(20,0) r10 顶舌/右舌
0.5、胶囊尖没入盘内负 gap；旋转 90° 胶
囊随转、盘不变两舌尖精确 0.5。文件解析
anchor oval + gr_circle fill solid 零
unknown、锚点+盘两元素。

## 4. VU 交叉验证窄残留四项

1. padstack 环宽短边只取铜层：F.Mask 等
   非铜/未识别层尺寸此前参与取小、铜环
   合格亦假 HARD（合成证明：铜环 0.4mm
   对声明 0.15 报一）。现只认焊盘铜层名
   与 `*.Cu` 通配（同元素展开口径）。pin：
   F.Mask/Bogus.Cu 不报、F.Cu/`*.Cu` 真
   违规照报。
2. connect 焊盘环宽口径明示排除：金手指
   无电镀环，同 smd 排除，带 drill 亦不
   判。pin：connect 环宽 0.05 不报。
3. 端点归并改容差聚类：此前坐标 0.1μm
   舍入归并，角点跨舍入边界（相距
   20nm）拆成两悬空端误计未闭合。现
   0.1μm 容差并查集合并（网格桶预筛）。
   pin：跨边界角点闭合零悬空、超容差真
   缺口照计二。
4. via drill=0 守卫口径明示：drill 缺失
   /零同焊盘侧跳过不猜（drill=0 非真孔，
   环宽按外径/2 判定是假 HARD）。pin：
   drill 0/缺失不报、真钻孔小环照报。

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
check1 51 / check2 69 / check3 120→121 /
check4 132 / kicad 77→78，总函数
661→663，coverage audit rc=0，README 已
同步。结案门：提交版树 `git archive
684ef16` 解包 52 字符等长路径复跑全套
全 rc=0，验证树已清理。

## 6. VW 提案

KiCad pad solder_mask_margin/
solder_paste_margin 逐焊盘声明解析披露 +
板框重复/共线重叠段完整性披露 + check3
anchor oval 与 gr_rect fill solid 舌形
gap，三面实质复核。
