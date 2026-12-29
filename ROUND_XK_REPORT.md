# Round XK 报告（queue H step 238）

基线 `3378ad7`，代码提交 `146906d`（4 文件 +428/−120），
本报告为第二提交。提交版树为 `git archive 146906d`。

## 1. footprint model 路径目录形态

合成证明改前真洞：XJ 只核扩展名/变量形态，
`/home/user/a.step`、`C:/models/a.step` 绝对路径、
`../a.step`、`dir/../a.step` 上跳段、`dir//a.step`
空段与变量相对合法形态同零计数静默，模型路径不可移植/
目录声明偏差无从归因。

现逐项计 `footprint_unknown_count`：绝对路径（首 `/`、
`\` 或盘符 `X:` 前缀，含 `//server` UNC）计一、每个
`..` 段计一、每个内部空段计一（根部空段不与绝对双计、
尾空段已由基名扩展名账计）；`./a.step` 点段、
`dir\a.step` 反斜杠相对、`..a.step` 合法不收紧；
坏扩展名与绝对叠加不合并（`/a.txt` 共二），路径畸形
只计路径一不叠加，重复 model 逐个判。只入披露账、
非 finding。

## 2. dimension format prefix/suffix/suppress_zeroes 必备性

合成证明改前真洞：format 只必备 units，缺
prefix/suffix/suppress_zeroes 与 KiCad 写出全形态同
零计数静默。

现非空 format 缺三槽逐个计 `board_edge_unknown_count`
（空节点已计一不叠加、畸形在场不叠加缺失、重复
format 逐个判），format 必备槽至此四槽；
override_value 可选不虚构，非板框不计数。只入披露账、
非 finding。

既有 fixture 更新注明：canonical format 全形态补三槽
（36 处）；WA 15→18、WC 11→13/10→11、WI 串槽 3→6
且重复 format 3→9、WM 重复 format 3→6、WU 4→6/2→4、
XB 畸形各案 +3、XA/XC/XD 合法形态补槽保原计数。

## 3. anchor oval × gr_rect fill solid NE 偏移

几何 sound pin（XF 为同锚 SW 面、XJ 为同锚 gr_poly
NE 面，本轮 NE 镜像防方向符号漂移）：横胶囊 30x10 +
NE 偏移矩 (16.5,6.5)..(26.5,16.5) 描边宽 2 fill
solid，块北/东舌尖、胶囊底/西端帽舌精确 0.5，块心
负 gap（fill none 腔心舌 2.0 对照），宽描边/零宽/
旋转 90° 至 NW，元素 type 有序 + 包围盒断言，文件
解析零 unknown 二元素。

## 4. XJ 交叉验证窄残留

五项全落地：扩展名白名单核对后补 vrml/x3d（VRML
家族），idf/emn/glb/3ds/brep 非 KiCad 写出模型格式
明示收窄计披露；`${FOO}.step` 变量作主干合法口径
明示 + pin；叠加/全路径扫描注释（扩展名/变量/目录
逐项独立计、变量扫描走全路径）；双坏变量 pin
（`${KICAD_3DMODEL_DIR}/${KICAD6_3DMODEL}/a.step`
共二）；测试三空行收敛两空行、full.replace 前加
子串在场断言。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 161→162 / check4 132 / kicad
173→175，总函数 798→801，coverage audit rc=0。
结案门：提交版树 `git archive 146906d` 解包 52 字符
等长路径复跑全套全 rc=0（88/51 字符路径
report_html 确定性字节假 FAIL 已按等长口径复验），
验证树已清理。

## 6. XL 提案

KiCad footprint model 路径 URL/协议形态
（http://、file://）完整性披露 + 板框 dimension
format units_format/precision 必备性披露 + check3
anchor circle 与 gr_rect fill solid NE 偏移舌形
gap，三面实质复核。
