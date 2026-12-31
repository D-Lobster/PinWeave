# H08 · 摆件前后对照

自绘原理示意，线条表示连接意图，器件尺寸与间隔不可照抄。

## 63 · 相向扇出

![相向扇出](p63.svg)

同时检查两侧焊盘和通道中还要放的元件，不能只量芯片中心。

## 64 · 负载端子顺序

![负载端子顺序](p64.svg)

比较驱动朝向和端子顺序。旋转封装时保持引脚映射，复核反侧的供电和控制线。

## 65 · 旁路电容

![旁路电容](p65.svg)

沿供电与回流两端找最小高频环路。电容位置随拓扑而定。

## 66 · 射频出口

![射频出口](p66.svg)

确认原厂匹配网络方向和天线净空，再安置邻近数码器件。

63、64 为通道与飞线比较示例。65 参考 [TI SLYP762](https://www.ti.com/lit/ml/slyp762/slyp762.pdf) 的电流环路分析。66 综合 [Nordic 匹配布局](https://devzone.nordicsemi.com/cfs-file/__key/communityserver-discussions-components-files/4/nRF52-matching-network.pdf) 与 [乐鑫 PCB 设计](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html) 的分区思路。厂商特定晶振间距、地开窗与元件参数仅用于对应设计。
