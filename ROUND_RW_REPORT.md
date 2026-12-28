# Round RW 报告（队列 H step 94）

基线 HEAD 8dc4900（Round RV 报告）。代码提交 f40727b
（本报告单独提交，no push）。任务：aperture 单位钉住
评估+窄修（RV §4 提案）。

## 1. 合成量化（改前实测）

中途 %MO 切换 Gerber，`_aperture_size_mm` 按 layer
最终 units 缩放全部光圈：

- mm 定义 C1.016/R2X1 后切 %MOIN：得 25.8064 与
  (50.8, 25.4)，大 25.4 倍；切后 inch 定义 C0.04
  正确 1.016mm。
- inch 定义 C0.04/R0.1X0.05 后切 %MOMM：得 0.04 与
  (0.1, 0.05)，小 25.4 倍；切后 mm 定义正确。
- 判界双向翻转：mm 定义 C50000000（界内）切 inch
  被误拒 unparsable；inch 定义 C50000000（真值
  1.27e9mm、界外）切 mm 被误放行 5e7。
- %ADD 前无 %MO、后 %MOIN：同样误放大 25.8064。

## 2. schema 代价评估与改动

评估：apertures 字典 {shape, raw} 直出 summary
（_top_layer_summary 原样输出），且 coverage audit
有多处 apertures 精确相等 pin；往字典加 units 键
动全量 summary schema 与零案例序列化，代价大于
收益。改走平行内部表，一片落全、无残留：

- GerberLayer 新增 aperture_units: dict[int, str]
  （默认空表，不入 summary）；parse_gerber 在 %ADD
  时把当前 units 随编号入表，同号重定义与 apertures
  同步覆盖；%ADD 前无 %MO 按初始 mm 钉住。
- _aperture_size_mm 按定义时单位缩放，判界仍缩放后
  mm 口径（含界 1e9mm）；未入表（手工构造）回退
  layer.units，既有口径不变。
- 新增 RW pin（check4 +1）：双向切换 C/R 真值、
  aperture_units 表与 apertures schema 不变、双向
  重定义、无 %MO、判界双向、手工构造回退。既有
  pin 无语义更新。

改后合成对账：双向切换三光圈全 1.016mm/(2,1)/
(2.54,1.27) 真值；判界 mm 5e7 放行、inch 5e7 拒。

## 3. 测试与零案例

plain runner（TMPDIR=~/workspace/jlceda-ai-competition/
tmp_verify，先 rm -rf /tmp/gtverify）20 脚本全 rc=0：
check1 26、check2 51、check3 60、check4 58（+1）、
kicad 14、report_html/inject/attribute PASS、coverage
audit rc=0。

零案例改前抓基线、改后同法序列化（cli 四检查好样本，
剥路径字段、sort_keys）cmp 四文件逐字一致，无
malformed 键：check1 16B 6e96a492bc9f…、check2
2159B ec26bbc66d5d…、check3 322B b70c1afcdc8f…、
check4 4624B e6727ea43ba9…。

## 4. 下轮提案（RX，队列 H step 95）

钻孔单位判定钉住评估+窄修：_parse_drill_text 以
全文子串 "METRIC" in text.upper() 判公制，注释/
文件名式文本含 METRIC 即把英制钻孔整表误判公制
（合成 INCH 钻孔带 "; METRIC note" 注释：坐标/直径
不除 25.4，大 25.4 倍，已实测）；评估改为头行锚定
（METRIC/INCH 头声明）+ 无头回退口径，合成量化
注释误判/双声明/无声明三态，pin + 计数对账，
两提交，no push。
