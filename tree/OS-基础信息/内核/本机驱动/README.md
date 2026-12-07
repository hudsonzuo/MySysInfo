# 本机驱动  
  
路径：OS基础信息/内核/本机驱动  
来源：实测 DIR:/sys/**/driver（lshw_byroot 存档）  
验证：2026-10-24  
  
本机硬件→驱动绑定表（静态对应关系；运行态探测日志归 03）。  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 硬件 | 驱动（模块） |  
|---|---|  
| RTX 3060 | nvidia（ proprietary，见 pkg/nvidia-drivers） |  
| RTL8125 2.5G 网卡 | r8169 |  
| CNVi WiFi (AX201) | iwlwifi（固件 so-a0-hr-b0-89.uc） |  
| AX201 蓝牙 | btusb |  
| USB 控制器 | xhci_hcd |  
| SATA AHCI | ahci |  
| 键盘/鼠标/RGB 控制器 | usbhid（MBoard=1-7 警告源） |  
| U盘 | usb-storage + uas |  
| 板载音频 | snd_hda_intel + snd_sof_*（SOF 栈） |  
| GPU HDMI 音频 | snd_hda_intel (card1) |  
| CSME HECI | mei_me |  
| PMT / SPI / SMBus | intel_vsec / intel-spi / i801_smbus |  
| PCIe 桥 | pcieport |  
  
## 查询方法  
  
- 单设备：`readlink /sys/bus/pci/devices/0000:02:00.0/driver`  
- 全景：`lspci -k`（每设备显示 in use 驱动）  
