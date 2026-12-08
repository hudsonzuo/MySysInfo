# 内存（主存）  
  
路径：底层不变/硬件/存储/内存  
来源：实测 TOOL:free -h, FILE:/proc/meminfo  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- 物理内存 16Gi（MemTotal 16174708 kB）  
- **DIMM 布局（lshw root）**：4 槽，2 条七彩虹 **BA08G3200D4TP16 DDR4-3200 8GiB**（序列号同为 4F67C241），插在 Controller0-ChannelA-DIMM1 与 Controller1-ChannelA-DIMM1（**双通道**）；DIMM0 两槽空，可再扩 2 条  
- swap 8.0G（/dev/sda2，当前用量 0）  
- 本次采样：已用 2.7Gi，可用 12Gi  
  
## 通用知识  
  
- /proc/meminfo 是内核内存统计权威来源；free 是其人读版  
- vm.swappiness 控制换页倾向（本机=10，见 OS-基础信息/内核）  
- 运行态内存分析归 health-系统健康/资源占用  
  
## 工具  
  
TOOL:`free -h`、`cat /proc/meminfo`、`slabtop`（容量/占用视角，普通用户）  
TOOL:`lshw -C memory`（DIMM 槽位/型号/代际——即"规格"；root 全量，普通用户仅见容量汇总）  
- 问"规格/型号/频率/槽位"时必须用本条工具；无权限时如实陈述需提权，**不要退回 free/meminfo 用容量顶替**  
