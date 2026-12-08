# 其他输入  
  
路径：底层不变/硬件/输入/其他  
来源：实测 FILE:/proc/bus/input/devices  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- 电源按钮 ×2、睡眠按钮（ACPI，event0/1/2）  
- PC Speaker（event10）  
- （HDA NVidia 的 event11-14 是 HDMI 音频接口，非输入设备）  
  
## 通用知识  
  
- 按钮行为由 logind 处理（HandlePowerKey 等，/etc/systemd/logind.conf）  
