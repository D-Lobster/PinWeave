# PCB 视觉参考

50 张本地原创图。按主题选读，左右为条件对照，图形不按比例。工程比较为自主整理，非厂商强制规范。

- [器件布局](placement.md)
- [走线整理](routing.md)
- [铺铜接地](copper.md)
- [电源](power.md)
- [射频](rf.md)
- [信号完整性](signal.md)
- [制造装配](dfm.md)
- [视觉审核](visual-review.md)

## 方法与工艺来源

- [ST · AN1709](https://www.st.com/resource/en/application_note/an1709-emc-design-guide-for-st-microcontrollers-stmicroelectronics.pdf)
- [ADI · 电感与开关回路](https://www.analog.com/en/resources/analog-dialogue/raqs/raq-issue-164.html)
- [Microchip · MCU 设计检查](https://ww1.microchip.com/downloads/aemDocuments/documents/MCU16/ProductDocuments/SupportingCollateral/Basic-16-Bit-MCU-Design-and-Troubleshooting-Checklist-DS50003274.pdf)
- [NXP · AN14910](https://www.nxp.com/docs/en/application-note/AN14910.pdf)
- [WE · EMC Design Tips](https://www.we-online.com/files/pdf1/22901_emc_design_tips.pdf)
- [JLC · 制造能力](https://jlcpcb.com/capabilities/Capabilities)
- [Altium · 布局与布线](https://www.altium.com/documentation/altium-designer/tutorial/component-placement-routing-board)
- [Nordic · 参考电路](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- [TI · SLLA414A](https://www.ti.com/lit/an/slla414a/slla414a.pdf)
- [乐鑫 · PCB 版图](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html)
- [TI-QFN · SLMA006](https://www.ti.com/lit/an/slma006/slma006.pdf)
- [TI-ESD · SLVA680A](https://www.ti.com/lit/an/slva680a/slva680a.pdf)

## 基础图例

按主题查看本地原创示意图，尺寸不按比例。先对齐当前板的层和网络，再判断是否适用。来源编号对应末尾在线索引，T 为 TI 图号。

## 双层板 · 叠看顶层走线与底层地

![双层板 · 叠看顶层走线与底层地](images/two-layer-ground.svg)

橙线为去程，蓝线为回流示意。也可优先移动底层切槽的走线，恢复参考地。  
参考图 N9 / E04 / T3-3,4

## 换层 · 同网地平面之间的回流

![换层 · 同网地平面之间的回流](images/return-path-transition.svg)

橙色信号孔与两层地绝缘。蓝线绕孔为投影示意。异网参考面禁止直接短接。  
参考图 T3-2,6,8,9

## 射频 · 匹配支路接地与馈线参考

![射频 · 匹配支路接地与馈线参考](images/rf-chain.svg)

绿底示意参考区。分区核对目标封装、叠层和天线净空。连接器地脚也要检查，匹配值需验证。  
参考图 N7–9 / E06–10

## 旁路 · 比较完整供电环路

![旁路 · 比较完整供电环路](images/bypass.svg)

蓝色表示经地平面返回芯片的路径。先确认供电方案，再检查引脚、电容和回流端。  
参考图 N1,2,5 / E02,03

## 晶振 · 两条振荡线独立于射频链路

![晶振 · 两条振荡线独立于射频链路](images/xtal.svg)

蓝线为其他层的干扰源。图示外接负载电容方案，晶体壳地、下方铜皮与负载值按器件资料核对。  
参考图 N7,8 / E05

## 模组 · 先确认馈点方向与天线净空

![模组 · 先确认馈点方向与天线净空](images/module.svg)

仅示意板边天线模组。按对应馈点核对侧向净空、底板开槽、外壳和电池，整机复测。  
参考图 E01,13–15

## 差分 · 先挪障碍，再看对内偏斜

![差分 · 先挪障碍，再看对内偏斜](images/pair.svg)

红蓝为差分两线。分别核对对内偏斜和组间时序，转弯处检查实际间距。  
参考图 T3-1 / T4-3,12

## 串扰 · 识别长距离相邻走线

![串扰 · 识别长距离相邻走线](images/spacing.svg)

下方两线表示普通信号组。按边沿、叠层和并行长度判断风险，UART 无需套用差分约束。  
参考图 T4-1,2 / E11,12

## 高速过孔 · 用剖面找未使用孔壁

![高速过孔 · 用剖面找未使用孔壁](images/barrel.svg)

紫色为残桩。通孔连接器同样检查入线层。只有评估信号裕量、回流及成本后才考虑背钻。  
参考图 T4-4–7

## 支线 · 缩短并联器件的引出

![支线 · 缩短并联器件的引出](images/branch.svg)

仅适用允许并联的节点。射频调谐短截线和规定拓扑要单独确认，不能按残线删除。  
参考图 T4-8 / E08

## 反焊盘 · 观察参考层剩余铜宽

![反焊盘 · 观察参考层剩余铜宽](images/anti.svg)

蓝线为相邻层信号投影。优先调整孔位，避空尺寸需同时满足绝缘、阻抗和板厂要求。  
参考图 T4-9

## 串联耦合 · 比较两线的焊盘过渡

![串联耦合 · 比较两线的焊盘过渡](images/ac.svg)

仅用于需要串联耦合的接口。错位本身不足以判错，局部挖空需有阻抗分析支持。  
参考图 T4-10,11

## 电容触摸 · 电极之外也要看引线

![电容触摸 · 电极之外也要看引线](images/touch.svg)

蓝线为干扰源。按盖板、指腹覆盖和控制器要求确定电极与周围铜皮，装机校准。  
参考图 E16–18

# 原厂图例索引

按任务选图并与当前板同层、同区域截图对照。原图以厂商文档为准，尺寸和工艺按目标设计确认。E 为本地顺序号。

## Nordic · 封装与供电方案 1–6，丝印及上下铜层 7–9

- N1 [Figure 1. QFAA and QFAB QFN48 with internal LDO setup](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- N2 [Figure 2. QFAA and QFAB QFN48 with DC/DC regulator setup](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- N3 [Figure 3. QFAA and QFAB QFN48 with DC/DC regulator and NFC setup](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- N4 [Figure 4. CIAA WLCSP with internal LDO setup](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- N5 [Figure 5. CIAA WLCSP with DC/DC regulator setup](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- N6 [Figure 6. CIAA WLCSP with DC/DC regulator and NFC setup](https://docs.nordicsemi.com/r/bundle/ps_nrf52832/page/ref_circuitry.html)
- N7 [Figure 7. Top silk layer](https://docs.nordicsemi.com/api/khub/maps/gFFVnlC9SHKEvM~W5FSSGg/resources/QuL9Gcaje112V4U1q4gMtg-gFFVnlC9SHKEvM~W5FSSGg/resized-content?v=ddc558109f654ef1)
- N8 [Figure 8. Top layer](https://docs.nordicsemi.com/api/khub/maps/gFFVnlC9SHKEvM~W5FSSGg/resources/drfnf_Iw2EtKtaLyEwbxVQ-gFFVnlC9SHKEvM~W5FSSGg/resized-content?v=e58be7033270be13)
- N9 [Figure 9. Bottom layer](https://docs.nordicsemi.com/api/khub/maps/gFFVnlC9SHKEvM~W5FSSGg/resources/2SqmV48Lu_maYGyjAJ7gHQ-gFFVnlC9SHKEvM~W5FSSGg/resized-content?v=27a32e9c84b94744)

## 乐鑫 · 电源、晶振、射频、模组与触摸

- E01 [ESP32 模组版图参考设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-layout-example.png)
- E02 [ESP32 系列芯片四层板电源设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-power-layout.png)
- E03 [ESP32 系列芯片电源枝节图](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/shared-power-stub.png)
- E04 [ESP32 芯片两层板电源设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/shared-pcb-power-layout-two-layer.png)
- E05 [ESP32 系列芯片晶振设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-crystal-ref-design.png)
- E06 [ESP32 系列芯片四层板射频部分版图设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-rf-layout.png)
- E07 [ESP32 系列芯片 PCB 叠层结构设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/shared-stackup-design__cn.png)
- E08 [ESP32 系列芯片四层板射频短截线设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-stub-layout.png)
- E09 [ESP32 系列芯片 IPEX 天线连接器版图设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-ipex-layout.png)
- E10 [ESP32 系列芯片两层板射频部分版图设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-rf-layout-two-layer.png)
- E11 [ESP32 系列芯片 Flash 及 PSRAM 版图设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-flash-layout.png)
- E12 [ESP32 UART Layout](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-pcb-uart-layout.png)
- E13 [ESP32 系列模组 (天线馈点在右侧) 在底板上的位置示意图](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-module-place-on-base-board-right.png)
- E14 [ESP32 系列模组 (天线馈点在左侧) 在底板上的位置示意图](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-module-place-on-base-board-left.png)
- E15 [ESP32 系列模组 (天线馈点在右侧) 天线区域净空示意图](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/esp32-module-clearance.png)
- E16 [ESP32 典型的触摸传感器应用](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/shared-touch-design__cn.png)
- E17 [ESP32 电极图形要求](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/shared-touch-electrode.png)
- E18 [ESP32 传感器布局布线](https://docs.espressif.com/projects/esp-hardware-design-guidelines/zh_CN/latest/esp32/_images/shared-touch-sensor-routing.png)

## TI · 时延与回流

- T3-1 [Inter versus Intra Pair Skew](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=5)
- T3-2 [Return Path](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=6)
- T3-3 [High Frequency Return Path](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=6)
- T3-4 [Rerun Across Split Plane](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=7)
- T3-5 [AC Capacitor Across Split Plane](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=7)
- T3-6 [Routing Across Different Reference Planes](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=8)
- T3-7 [Routing Across Different Reference Planes with AC Capacitor](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=8)
- T3-8 [Differential Pair Via Return Path Without GND Vias](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=9)
- T3-9 [Differential Pair Via Return Path With GND Vias](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=10)
- T3-10 [VCC Reference Plane](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=11)

## TI · 间距、过孔与布线

- T4-1 [Differential Pair Spacing Next to Other Signals](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=12)
- T4-2 [Differential Pair Spacing Next to Clock or a Periodic Signal](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=12)
- T4-3 [Differential Pair Symmetry](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=13)
- T4-4 [Receptacle Stubs Mitigation](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=14)
- T4-5 [Vias With Long Stubs](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=15)
- T4-6 [Vias With Short Stubs](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=16)
- T4-7 [Long Vias With Back-Drilled Stubs](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=17)
- T4-8 [Reducing Stub Length](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=18)
- T4-9 [Via Anti-Pad](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=18)
- T4-10 [AC-Coupling Capacitor Placement](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=19)
- T4-11 [Void Below Surface Mount Devices](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=20)
- T4-12 [Signal Bending Rules](https://www.ti.com/lit/an/slla414a/slla414a.pdf#page=20)
