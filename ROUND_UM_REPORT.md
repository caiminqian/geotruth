# Round UM 报告（queue H step 162，实质面）

基线 `99559d0`，代码提交 `3128004`。合成证明先行，三面复核 + UL 交叉验证窄残留追加。

## 1. Gerber %SR 内新定义块外持久作用域与时序降级边界复核

- 合成探针全口径正确 pin 锁定：SR 内新定义 ADD/AM/ABD 闭块后持久可引用（UK 口径延伸），定义持久但选择 modal 闭块恢复不随之持久；SR 内先 flash 后同号缩小重定义，展开实例 bounds 按 flash 时几何入账（pitch 200 展开端达 205 对终表 200.5），与 UL 模板内时序降级分界——主层 flash bounds 逐时入账、不降级；先引用未定义后定义端点照常展开、尺寸按终表；嵌套/畸形/未闭合 SR 内定义同持久、展开降级计数不变。

## 2. KiCad zone priority WARN 降级与 pad/netclass clearance 组合仲裁复核

- 真洞：声明（netclass/pad/diff）在场时 SHORT message 被间距文案覆写——priority WARN 与 pad-pad SHORT 皆报「间距 0.000 小于阈值」，裁决/接触语义全丢；priority 降级 detail 无声明值，fill 须维持的间隙无从归因。
- 现 SHORT 保留原 message，SPACING 按对阈值重写（scan_threshold 为全场最大声明、非本对阈值）并明示 priority 裁决，降级项逐项披露 netclass/diff 声明值；level 仲裁口径不变（priority 不同降 WARN、低 FILL 对高外框 HARD）。

## 3. check3 环形圆与椭圆采样元素凹舌 margin 取样边界复核

- 合成探针全口径正确 pin 锁定：椭圆尖舌入钻孔/压环带/切外边在旋转与长宽比下判定一致，同心椭圆洞环压环带负半环宽、整环落洞内间隙按洞边距计；椭圆外框 POUR margin 按短半轴边距计（采样弦内切略偏小、保守方向），椭圆洞环整环落洞内 margin None；极端长宽比（长半轴 500/5000）步数自适应、四象限轴端点必采样。

## 4. UL 交叉验证窄残留

- 宏前向定义后又重定义：此前只回退宏终表，先行 flash 按终表改判（模板内宽 28 对真 25、缩小形态 bounds 偏小假绿）。现首定义快照优先——%AM 首定义时给无快照的前向引用光圈补快照（单/多行注册统一入口），后续重定义不回溯，新 %ADD 仍快照当时宏体；模板/主层同口径 pin。
- 占优标签相等口径明示：多声明相等同为 required 时 message 标签按 pad > diff_pair_gap > netclass > connect_pads > 全局假设优先序取一（netclass 与 connect 相等归 connect），detail 逐项披露全部声明值，代码注释与 pin 锁定。
- 取样短路返回值 docstring：`_annulus_sample_inside` 短路返回已取样部分计数、非全量 72 点计数，调用方只许以 >36 判过半，不得当全量点数/比例引用。
- 测试临时文件登记改局部：此前 monkeypatch 全局 `tempfile.NamedTemporaryFile`，同进程其它测试模块一并被登记；现本模块 12 处调用点改走 `_tracked_named_temporary_file` 辅助，全局 tempfile 不动，pin 锁定。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 85（+1）、check4 124（+1）、kicad 42（+1），含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 7526B `5462fb5fe220`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 3128004` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UN 提案（实质面）

1. Gerber %AB 模板内宏前向首定义快照与 %SR 实例展开时序组合复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 connect_pads/thermal 声明组合仲裁复核。
3. check3 环形圆与椭圆洞环 POUR 舌形 margin 取样边界复核。
