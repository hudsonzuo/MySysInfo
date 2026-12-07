# 插槽  
  
路径：底层不变/硬件/主板/插槽  
来源：实测 DIR:/sys/bus/pci/devices/*/, DIR:/sys/class/ata_*  
验证：2026-10-24  
  
## /sys 数据源（免 root）  
  
- PCIe 链路协商：`/sys/bus/pci/devices/<bdf>/{current,max}_link_{speed,width}`  
- SATA 链路速率：`/sys/class/ata_link/link*/sata_spd`  
- ata→盘映射：`readlink /sys/block/sdX`  
- 物理槽位编号：/sys/bus/pci/slots/ 本机为空；权威需 root `dmidecode -t slot`（/sys/firmware/dmi/tables/DMI 为 0400）  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 槽/口 | 链路实测 |  
|---|---|  
| CPU PCIe x16（01:00.0，RTX 3060） | **当前 2.5 GT/s ×16**（idle 省电降速），**能力 16 GT/s ×16**（PCIe 4.0）；负载时自动升速 |  
| 芯片组 Root Port #15（00:1d.0） | 下游 = **RTL8125 2.5GbE 网卡**（02:00.0，lshw 确认） |  
| SATA 口 ×8（ata1-8） | ata5=**6.0 Gbps**（sda SSD，SATA3）；ata8=**3.0 Gbps**（sdb HDD，SATA2）；其余 6 口空 |  
| M.2 | **已被 sda 占用**（SMART Form Factor: M.2，SATA 协议模式）；无 NVMe 设备（见 ../存储/其他） |  
| DIMM ×4 | 2×DDR4-3200 8G（双通道），2 空槽（详见 ../存储/内存） |  
  
### DMI 物理槽位（root_dmidecode 存档，2026-10-24）  
  
- **Slot 1–5：PCIe x1 ×5，全部 Available**（芯片组出线；DMI 未列 CPU 直连 x16 与 M.2，Bus Address 均为占位 00:00.0）  
- 原始存档：[root_dmidecode](root_dmidecode)  
  
## 工具  
  
TOOL:`lspci -t`（总线树）、`lspci -vv -s 01:00.0`（链路详情，部分需 root）；dmidecode -t slot（root，物理槽名）  
