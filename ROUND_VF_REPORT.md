# Round VF 报告（queue H step 181）

基线 `63428f2`，代码+测试提交 `207aa4f`（check1/check2/kicad + 三测试文件 + README，7 文件），未 push。

## 1. KiCad bus_entry 虚拟段端点并岛与直连引脚/标号端点附着组合仲裁

合成证明先行：双侧标号时直连引脚恰落 entry 端点得网、落虚拟段身中点不附着、标号落段身不毒化传播，pin 锁定。真洞：电源符号网名点此前 check1 不入 label_points、check2 无条件入 net_points——电源落桩/entry wire 端点时 check1 虚拟连接不建、误报同名异岛而 check2 正确传播；电源落 entry bus 端点时两边都不配对。修复：共享路由 `_kicad_net_point_route`（wire/bus/both），电源点同标号口径——落桩/wire 点入 label_points/net_points 参与虚拟配对，落 bus 端点/段计 bus_labels 入 bus 侧直连候选且不作实例（不报 NET_FLAG_UNATTACHED），异名电源+同桩标号冲突计 1 不配对。check1/check2 同账。pin：`test_vf_kicad_sch_virtual_endpoint_direct_power_label`。

## 2. KiCad zone priority 与 netclass 同类重复声明首胜/额外 token 未知逐区披露

合成证明先行：重复声明首合法胜、首畸形后续合法补位，pin 锁定。真洞三处：首合法后重复声明的畸形值/额外 token 此前不再计数且额外 token 无论几个只计 1（add_net 同）；类名/描述后裸标量子项整项静默（裸规则名整条消失零信号）；同名 net_class 重复声明同值零信号。修复：全声明逐项校验计数（重复本身另计）、额外 token 逐个计、标量逐个计、重名类逐个计（异值再加跨类冲突计 2），绑定口径不变，priority detail/scan 同账，无 add_net 时不虚构逐区归因。pin：`test_vf_zone_priority_netclass_duplicate_extra_token`。

## 3. check3 anchor rect 与 gr_rect fill none 描边舌形 gap

探针全口径正确 pin 锁定，无代码修复：fill solid 整矩形 gap -0.75、fill none 对描边内缘间隙 1、零宽 none 只剩锚点矩形 gap 4 且元素只剩锚点、宽描边够到舌尖负、非方锚点 20x10 不改间隙而 10x20 长边盖腔负、内/外缘相切 gap 0、角部对角间隙 1、偏心旋转一致、退化/薄矩形不幻影、大锚点盖过内腔负。pin：`test_vf_annulus_custom_anchor_rect_gr_rect_fill_none_gap`。

## 4. VE 交叉验证窄残留四项

1. 虚拟-真实并岛容差与 0.01mm 附着口径统一：此前虚拟-真实并岛用 point_on_segment（EPS=1e-6）、附着虚拟端点用 0.01mm，entry wire 点垂偏桩段 0.005mm 时附着成立并岛不成立、且 wire_roots 空使 entry 整条不参与虚拟配对。现共享 `_kicad_virtual_real_connect` 端点距真实段 <=0.01mm 并岛，entry 端点分量归属同容差（标号归分量仍精确落段）；垂偏 1mm 仍不并岛 pin。
2. 冲突去重键容差归一：重复 entry 端点偏 0.005mm 的同名集直连冲突此前精确键重复计数，现两端点各在 0.01mm 内且名集相同即同一冲突（不用 round 量化避舍入界分裂），只计 1 pin。
3. 虚拟段包围盒预筛：共享 `_segments_bbox_disjoint`，虚拟参与的逐对判定先扩 0.01mm 包围盒预筛、不交跳过，check1/check2 同用。
4. 虚拟对无序去重：entry 声明序 A/B/B/A 时同一对以两序出现此前各留一条，现按无序端点对去重保留首序，单元 pin。

## 5. 测试与零案例对账

- 全套 20 脚本 plain runner 全 rc=0（先 `rm -rf /tmp/gtverify`，TMPDIR 指定）：check1 46→47、check2 62、check3 103→104、check4 131、kicad 60→61，含 coverage audit；测试函数 614→617，README 计数同步。
- 零案例改前基线 vs 改后同法 cli 四项 sort_keys JSON 序列化 cmp 四文件逐字一致：check1 56B `a98f66e6aee5`、check2 1236B `09f9fc9c7f52`、check3 334B `01cb17fda6a7`、check4 6563B `0adaddcc52f8`；无 malformed/unclosed/discarded 键。
- 结案门：提交版树 `git archive 207aa4f` 解包等长路径（52 字符）复跑全套 20 脚本全 rc=0。

## 6. VG 提案（实质面）

1. KiCad .kicad_sch 电源符号多引脚点与 bus_entry 双侧直连组合仲裁复核（合成证明先行，真洞修+pin）。
2. KiCad zone priority 降级与 netclass 类名/描述畸形形态未知逐区披露组合仲裁复核。
3. check3 环形圆与 custom anchor rect + gr_arc fill 扇区组合舌形 gap 取样边界复核。
