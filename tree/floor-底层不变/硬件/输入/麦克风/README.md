# 麦克风  
  
路径：底层不变/硬件/输入/麦克风  
来源：实测 TOOL:arecord -l  
验证：2026-10-24  
  
声音输入硬件（机→人的反向通道，物理上属音频子系统）。  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- **无独立麦克风硬件**（lsusb 无麦克风设备，显示器无音频回传）  
- 板载编解码器提供**前后两个 Mic 插孔**（lshw：Rear Mic / Front Mic input，另有 Line/Line Out/Front Headphone）——插 3.5mm 麦即有输入（`arecord -l`：ALC897 Analog）  
- 采集栈与软件层见 03/音频（PipeWire）  
  
## 通用知识  
  
- USB 麦克风/摄像头麦接入后走独立声卡；蓝牙耳机麦走 HFP 档案（音质降）  
