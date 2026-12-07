# 显卡  
  
路径：底层不变/硬件/显示/显卡  
来源：实测 TOOL:lspci  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- NVIDIA GA106 [GeForce RTX 3060 Lite Hash Rate]（01:00.0，PCIe x16）  
- i5-14400F 无核显（F 后缀），系统唯一图形输出源  
- 驱动栈：专有驱动（VIDEO_CARDS="nvidia"；nvidia_drm/nvidia_uvm 已加载）  
- USE 含 cuda/nvenc/vdpau/vulkan → AI 推理用途（ollama）  
  
## 关联  
  
- 软件层：06-软件信息（nvidia-drivers、cuda）  
- 运行态：03-系统启动/设备信息（DRM）；驱动绑定：02/内核/本机驱动  
  
## 工具  
  
TOOL:`lspci | grep VGA`、`nvidia-smi`  
