# 蓝牙（射频硬件）  
  
路径：底层不变/硬件/网络/蓝牙  
来源：实测 TOOL:lsusb, systemctl  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- Intel **AX201 Bluetooth**（USB 8087:0026，usb@1:14，驱动 btusb，与 CNVi WiFi 同封装）  
- 蓝牙硬件 ✓、bluez 5.86 + bluez-qt 已装；bluetooth.service **inactive**  
- 服务层/配对见 03/外设  
  
## 通用知识  
  
- 蓝牙与 WiFi 共存于同一无线模块（2.4GHz 频段协调）  
- 启用：systemctl start bluetooth；hciconfig -a 查射频状态  
