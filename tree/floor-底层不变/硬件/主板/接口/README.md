# 接口  
  
路径：底层不变/硬件/主板/接口  
来源：实测 DIR:/sys/bus/usb/devices, TOOL:lspci  
验证：2026-10-24  
  
主板对外 I/O 接口（外部端口面板 + 内部插针）。  
  
## /sys 数据源（免 root）  
  
- USB 拓扑/速率：`/sys/bus/usb/devices/usb*/speed`（Mbps）、maxchild（物理口数）  
- USB 设备挂载位：`/sys/bus/usb/devices/N-P/`（N=总线，P=端口链）  
- PCI 控制器清单：lspci；DMI 物理接口（前面板针脚等）需 root  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 接口类 | 实测 |  
|---|---|  
| USB2 根集线器（usb1，480Mbps） | **16 口**；占用（lshw root 修正）：**1-4 Genesys Hub**（4口下行）→ **1-4.3 键盘**、**1-4.4 金士顿U盘**；**1-7 七彩虹 MBoard**（主板RGB控制，usbhid 1-7 警告源）；**1-11(0xb) Rapoo 鼠标接收器**；**1-14(0xe) AX201 蓝牙** |  
| USB 20Gb/s 2x2 根集线器（usb2，实测 10000Mbit/s 协商） | **10 口**；当前**无设备**（无 USB3 设备接入） |  
| SATA（00:17.0 AHCI） | 8 口，2 口占用（ata5=SSD 6G，ata8=HDD 3G） |  
| 显示输出 | 经显卡 DP×3 + HDMI×1（HDMI 在用）+ 显卡自带 HDMI 音频（card1） |  
| 音频 | 板载 3.5mm：后置 Rear Mic / Line / Line Out，前置 Front Mic / Front Headphone 插针（lshw，ALC897） |  
| 网口 | 板载 **2.5GbE RJ45**（RTL8125，enp2s0，NO-CARRIER） |  
| 其他 | SPI flash 控制器（00:1f.5，BIOS 芯片通道）、16550 串口（00:1f.1，机内插针）、SMBus |  
| PS/2、内部插针（前面板/风扇/RGB） | DMI connector 表**全为空值**（七彩虹未填，root_dmidecode 存档佐证）→ 面板布局只能查主板手册 |  
  
## 工具  
  
TOOL:`lsusb -t`（树+速率，等价读上表）；面板物理布局查七彩虹手册  
