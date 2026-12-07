# 输入  
  
路径：底层不变/硬件/输入  
来源：实测 FILE:/proc/bus/input/devices  
验证：2026-10-24  
  
输入设备大类（人 → 机）。  
  
## 子节点  
  
- [键盘.md](键盘.md)、[鼠标.md](鼠标.md)、[手写板.md](手写板.md)、[麦克风.md](麦克风.md)、[其他.md](其他.md)  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测（事件接口总表）
快照日期：2026-10-24
  
| 设备 | 内核接口 |  
|---|---|  
| Semico 有线键盘 | event3 主键盘 + event4 Consumer + event5 System |  
| Rapoo 2.4G 无线键鼠 | event6=鼠标(mouse0)、event9=键盘、event7/8 控制 |  
| 电源/睡眠按钮（ACPI） | event0/1/2 |  
| PC Speaker | event10 |  
  
- 事件层之上的栈（libinput→KWin、布局/输入法）见 bootup/外设/输入  
