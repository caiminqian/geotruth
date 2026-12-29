# Round UN 报告（queue H step 163，实质面）

基线 `5cfac4a`，代码提交 `d6be26f`。合成证明先行，三面复核 + UM 交叉验证 LOW 残留追加。

## 1. Gerber %AB 模板内宏前向首定义快照与 %SR 实例展开时序组合复核

- 模板内组合全口径正确 pin 锁定：前向引用后首定义 2、重定义 8，SR 内/外 flash 与主层 SR flash 模板皆按首定义快照判（宽 22 = pitch 20 + 2），主层宏重定义不回溯模板快照。
- 真洞在主层：前向宏 flash 在宏定义前入 %SR 展开时几何角点整段缺失（bbox xmin 0 对真 -1），宏首定义后尺寸判定按首定义快照而 bbox 系统性偏小、零披露。现待回填登记（中心/形状/参数/单位/所在 SR 块序号/实例偏移），首定义时记宏体，解析末按首定义快照回填基础与实例角点；宏在 SR 内定义、SR 后定义、非 SR flash 同回填，宏始终未定义维持 unknown 降级不猜几何。UA 旧 pin 首 flash 角点缺失期望随口径更新并注明。

## 2. KiCad zone priority 降级与 connect_pads/thermal 声明组合仲裁复核

- 真洞：UM 裁决文案与声明披露只在 netclass/pad/diff 在场分支内——只有 connect_pads/thermal 声明（或无声明）时 priority SPACING message 无裁决文案、detail 无声明值，fill 裁决须维持的间隙无从归因。
- 现独立 pass：priority SPACING 补裁决文案后缀（已带不重复），两 zone 的 connect/thermal 声明逐侧披露（`connect_pads_clearance_a/b`、`thermal_gap_a/b` mil，`thermal_bridge_width_mm_a/b` mm）；level/threshold 口径不变，connect/thermal 不管 zone-zone 间距、只披露不改判。connect 余量重判不覆写 priority 裁决 tag/level。

## 3. check3 环形圆与椭圆洞环 POUR 舌形 margin 取样边界复核

- 真洞：椭圆洞环偏心旋转 45°/135° 时环带真铜占比约 50.5% 过半，72 点取样相位恰得 36.0 判未包住（margin None），与 0°/90° 负 margin 同几何旋转跳变。
- 现近半带 [30, 36] 以 720 点错相位加密复核，加密过半返 36.5 只承载过半决策；恰半形态加密仍恰半、不过半口径不变，真未过半（30°/150° 约 48%）仍 None。同心椭圆洞环、舌尖切边、椭圆外框加椭圆洞环组合 pin 锁定。

## 4. UM 交叉验证 LOW 残留

- 畸形 %AM 缓存失效口径 pin：未闭合 %AM 不注册、不失效已缓存 bounds 与快照，首个合法定义为首定义（畸形在前/在后/前向 flash 后三形态）。
- register_macro 待补集合索引化：快照等待者与待回填 flash 按形状索引，注册只取本形状等待集合；重定义改标准形状摘等待者、改另一前向宏按新形状首定义补快照，口径 pin 锁定。
- 测试临时文件清理改单文件断言：新增 `_cleanup_temp_file` 只删本文件并摘登记，两处用例断言带哨兵文件不受影响，全量清理只留 atexit。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0：check1 36、check2 60、check3 85→86、check4 124→125、kicad 42→43，含 coverage audit。
- 零案例改前抓基线、改后同法 cli 四项 sort_keys JSON 序列化 cmp 逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 7526B `5462fb5fe220`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive d6be26f` 解包等长路径复跑全套 20 脚本全 rc=0。

## 6. UO 提案（实质面）

1. Gerber 前向宏 draw/region 几何与 %SR 实例展开时序组合复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 keepout/fill 声明组合仲裁复核。
3. check3 环形圆与椭圆洞环元素舌形 gap 近半取样边界复核。
