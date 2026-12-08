# 显示器  
  
路径：底层不变/硬件/显示/显示器  
来源：实测 TOOL:kscreen-doctor, DIR:/sys/class/drm/card0-HDMI-A-1/  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- 接口：RTX 3060 → **HDMI-A-1**（card0，DP-1/2/3 均 disconnected）  
- EDID 能力上限：1920x1080@120Hz；当前生效 1920x1080@60  
- VRR/HDR/WCG：incapable；缩放 1；无 ICC  
  
## 通用知识  
  
- EDID 原文：DIR:/sys/class/drm/card0-HDMI-A-1/edid（TOOL:edid-decode 解析）  
- 生效值由桌面会话选择（→ 03/用户应用配置/显示设置）  
- 内核运行态：同目录 status/enabled/modes（→ 03/设备信息/DRM）  
