# Round AAB 报告（queue H step 307）

基线 `559e453`，代码+测试+README 提交
`d3efa5d`（4 文件 +583/−4），残留提交
`260a731`（3 文件 +127/−5）与 `21d3a42`
（2 文件 +54/−1），本报告为末提交。提交版
树为 `git archive 21d3a42`。

## 1. footprint model 路径段首缅甸文形态

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定。段首缅甸文（字母/独立元
音/小节记号/缅甸数字）为标识符字面形态合
法零计（`မော်ဒယ်.step`、
`dir/မော်ဒယ်/c.step`、单字基名 `က.step`、
`${FOO}/မော်ဒယ်.step`），叠字记号后置/缅甸
数字字面合法；不设段首字符账、不与段首合
并账双计（口径同 YZ..AAA），段首连字符/竖
线/裸 $ 各入本账一不因缅甸文漂移，缅甸文
组合记号（Mn/Mc，含前置元音符 U+1031）段
首照孤儿账计一，ZWJ/ZWNJ 照 Cf 账计一，
全角空格 U+3000 与 NBSP 照空白账计一。基
名 `မော်ဒယ်`/`က` 无扩展名账计一、尾随空
格/首空格/尾随点照计一，与绝对/UNC/盘符/
scheme/%VAR%/glob/保留名/空段/扩展名/内
部点段/上跳/8.3 别名逐项叠加（8.3 前缀恰
六字计一、七字合法零计对照），重复 model
逐个判。只入披露账、非 finding。无代码改
动（仅混合分隔账处口径注释；真修见 §5），
既有期望无更新。README 账目枚举补段首缅甸
文口径，测试计数行同步更新（见 §4）。

## 2. 板框标注 dimension 重复 orientation 节点

合成探针复核结论：现行口径无静默洞，本轮
为 sound pin 锁定（ZT 首畸形仲裁/ZX 类型
错挂口径的内部值扩展面）。orthogonal 必备
槽重复内部照核叠加：重复超一整圈/inf/nan/
溢出指数/多余 token/嵌套/空在重复一外另计
一共二，重复整圈界 ±360 合法只计重复一
（单整圈界零计、单超界一对照），重复字符
串数值只计重复一（单字符串数值零计对照）；
首畸形/首超界/首空时重复合法不救必备性共
二，三节点末畸形共三。aligned 非专属槽单
挂一、重复共三对照。非 Edge.Cuts
dimension 重复 orientation 不计条数不计
数。gr_text_box 直挂 orientation 逐个计一
入板框账、重复共二；fp_text_box 直挂在其
基线一上逐个加一，footprint 账不计。无代
码改动，pin 防仲裁判定漂移。既有期望无
更新。

## 3. check3 anchor circle 与 gr_poly SE 偏移舌

几何精确 pin（ZH NW 偏移面双轴镜像，
circle×gr_poly 四向闭合）：锚圆短边半径 5
+ SE 偏移方块 gr_poly (16.5,-6.5)..
(26.5,-16.5) 描边宽 2 fill solid，实心外
廓 15.5..27.5/-17.5..-5.5。南/东舌与锚圆
顶舌精确 0.5，锚圆对角舌 (7.5/√2,-7.5/√2)
精确 0.5 为 circle 判别探针，块心精确 -2；
fill none 腔心舌 2.0 对照，宽描边 4 南舌
外移、原舌精确 -0.5，零宽 solid 仍成二元
素、原南舌 1.5，旋转 90° 块随转至 NE。
元素 type 序/锚圆/包围盒逐项断言；文件解
析同 mm 几何（anchor circle
0.762x0.254 + SE 偏移 gr_poly 四点
(0.4191,-0.1651)..(0.6731,-0.4191) 描边宽
0.0508 fill solid）零 unknown、精确十元
素，包围盒与南/东/块心探针精确断言。

## 4. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直
调 demo fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）
逐字一致：check1 53 B、check2 1158 B、
check3 304 B、check4 6167 B，四文件
sha256 改前改后相同；无
malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定；限定：
coverage audit 72 真跑）：check1 51 /
check2 69 / check3 230→231 / check4 132 /
kicad 315→320，总函数 1009→1015。结案门：
提交版树 `git archive 21d3a42` 解包 52 字
符等长路径复跑全套全 rc=0，验证树已清理。

## 5. 残留处置

1. AAA 交叉验证阻断残留（三席同指，实测
   真 bug）：多上标分支 `int(stem_upper[3:])`
   可崩解析——`COM①¹¹.step` 报 ValueError
   （isdigit 对圈号数字为真、int 不可解
   析），COM+4301 个上标 ¹ 触 int 位数上
   限 ValueError。已修：避 int，改 ASCII
   数字判定 + 任一非零字符判保留。圈号混
   入不计保留零计不崩，超长上标序列保留
   一与段长/总长账叠加共三不崩，
   `COM¹¹`/`LPT²³` 仍计一、`COM⁰` 不计
   回归，pin 锁定。畸形输入只入披露账。
2. Discovery XN–XO Qwen/DeepSeek 席
   （chat/4065327、chat/4065319）Cs/非法
   UTF-8 残留：原始字节写文件探针实锤真
   洞——非法字节/CESU-8 代理字节读入
   replace 为 U+FFFD（类别 So 不入路径
   账）静默变异零计数。已修：逐替换计
   `decode_replacement_count` 入披露白名
   单（scan/summary 动态键，零不虚构），
   字面 U+FFFD 合法零计（原始字节
   EF BF BD 区分），CESU-8 逐字节替换计
   三；Cs 孤代理经 UTF-8 解码不可达、只
   以字节形态入账。Cn 可分配空位
   U+0378/U+0530 期望改类别派生（XO 测
   试同改），永久非字符 U+FDD0/U+FFFF/
   U+1FFFE 恒计一为主 pin。F1 非 finding
   未断言、F4 解析半几何弱断言为完整性
   级，注明不强制。
3. Discovery XN–XO Kimi 席（chat/4065372）
   WS text_box 期望指控探针裁决：指控基
   于 XO 时点 fixture/期望（共七），现行
   树已随 XO uuid/XQ render_cache 必备更
   新为共九（gr 缺五 + fp 只 start 缺
   end/effects/uuid/render_cache 四），注
   释与 fixture 一致；第二块注释「重复
   start」与 fixture 重复 start（畸形坐
   标）一致，分解实测空 start/end 共五、
   重复 start 共三、合计八。fp_text_box
   end 识别探针：完整零计、缺 end 一、畸
   形 end 一、空 end 二、重复 end 一、只
   start 四，end 非静默丢弃，pin 锁定。

## 6. AAC 提案

KiCad footprint model 路径段首高棉文形态
（高棉文标识符式段首，段首合并账口径）完
整性披露 + 板框标注 dimension 重复
leader_length 节点内部完整性披露 + check3
anchor circle 与 gr_rect SE 偏移舌形 gap
精确 pin，三面实质复核。
