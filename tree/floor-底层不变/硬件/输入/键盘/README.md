# 键盘  
  
路径：底层不变/硬件/输入/键盘  
来源：实测 TOOL:lsusb, FILE:/proc/bus/input/devices  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 键盘 | 接入 | eventN |  
|---|---|---|  
| Semico 有线键盘（1a2c:2d23） | USB | event3（主，sysrq+leds）+ event4 Consumer + event5 System Control |  
| Rapoo 键鼠套装键盘面（24ae:2013 接收器） | USB 2.4G | event9（主，sysrq+leds） |  
  
## 通用知识  
  
- 一个物理键盘在内核呈 2-3 个 event 接口（主/消费键/系统控制键），正常现象  
- 布局（localectl）、输入法（fcitx5）见 03/外设/输入；按键调试 TOOL:evtest（未装）  
