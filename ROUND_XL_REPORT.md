# Round XL 报告（queue H step 239）

基线 `881c69d`，代码提交 `b106bff`（4 文件 +489/−105），
本报告为第二提交。提交版树为 `git archive b106bff`。

## 1. footprint model 路径 URL/协议形态

合成证明改前真洞：协议形态只靠目录空段误账——
`http://example.com/a.step` 空段计一（归因错）、
`file:///home/user/a.step` 空段计二（双计）、
`http:a.step`/`mailto:a.step` 无 `//` 形态零计数静默。

现 scheme 前缀（字母起、字母数字 `+.-` 续、冒号结，
长度大于一以区别盘符 `X:` 绝对账）逐项计
`footprint_unknown_count` 一，协议后的 `//` 权威分隔
空段不另计（`file:///` 只计协议一）；权威后内部空段、
`..` 段、坏扩展名（含查询串污染扩展名）、畸形变量仍
逐项叠加不合并（`http://example.com/a.txt` 共二、
`data:model/step;base64,AAAA` 协议+无扩展名共二）；
反斜杠协议分隔同口径，路径畸形只计路径一不叠加，
重复 model 逐个判。只入披露账、非 finding。

## 2. dimension format units_format/precision 必备性

合成证明改前真洞：两槽只核在场枚举范围（XC），缺失
与 KiCad 写出全形态同零计数静默。

现非空 format 缺两槽逐个计 `board_edge_unknown_count`
（空节点已计一不叠加、畸形在场不叠加缺失、重复
format 逐个判），format 必备槽至此六槽
（prefix/suffix/units/units_format/precision/
suppress_zeroes）；override_value 可选不虚构，
非板框不计数。只入披露账、非 finding。

既有 fixture 更新注明：canonical format 全形态补两槽
（36 处）；WA 18→20、WC 13→14/11→13、WI 串槽 6→8
且重复 format 9→13、WM 重复 format 6→8、WU 6→8/4→6、
XB 畸形各案 +2（4→6、6→8）、XC/XD 合法形态补槽保
原计数、XK 各案按六槽必备更新（缺五槽 5、重复
format 共六）。

## 3. anchor circle × gr_rect fill solid NE 偏移

几何 sound pin（XH 为同锚同图元 SW 面、XI 为同锚
gr_poly NE 面、XK 为 oval 锚同图元 NE 面，本轮 NE
镜像防方向符号漂移）：锚圆短边半径 5 + NE 偏移矩
(16.5,6.5)..(26.5,16.5) 描边宽 2 fill solid，块北/
东舌尖、锚圆底/西舌尖精确 0.5，块心负 gap
（fill none 腔心舌 2.0 对照），宽描边/零宽/旋转 90°
至 NW 且锚圆不变，元素 type/圆心半径/包围盒断言，
文件解析零 unknown 二元素。

## 4. XK 交叉验证窄残留

四项全落地：盘符口径明示（单字母冒号前缀一律按盘符
形态计一，含盘符相对 `X:rel.step` 与 `a:b.step`，
不与协议账双计，pin 锁定）；尾空段口径注释
（尾斜杠使基名为空、已由扩展名账计一，目录账不另
计，`dir/` 与 `a.step/` 各共一 pin）；非板框 replace
子串断言（XK 旧案与 XL 新案均先断言子串在场）；
报告表述对齐（本报告计数与测试断言逐项一致：
check3 162→163、kicad 175→177、总函数 801→804）。

## 5. 零案例对账与测试

零案例改前抓基线、改后同法序列化（CLI 直调
demo/production fixture，`json.dumps(sort_keys=True,
ensure_ascii=False, separators=(",", ":"))`）逐字
一致：check1 53 B、check2 1158 B、check3 304 B、
check4 6167 B，四文件 sha256 改前改后相同、cmp
逐字一致；无 malformed/unclosed/discarded 键。

全套 20 脚本 plain runner 全 rc=0（先
`rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 51 /
check2 69 / check3 162→163 / check4 132 / kicad
175→177，总函数 801→804，coverage audit rc=0。
结案门：提交版树 `git archive b106bff` 解包 52 字符
等长路径复跑全套全 rc=0，验证树已清理。

## 6. XM 提案

KiCad footprint model 路径空白/百分号编码形态完整性
披露 + 板框 dimension gr_text effects font size
必备性披露 + check3 anchor oval 与 gr_circle fill
solid NE 偏移舌形 gap，三面实质复核。
