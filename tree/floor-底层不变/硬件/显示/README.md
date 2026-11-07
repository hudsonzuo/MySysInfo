# 显示  
  
路径：底层不变/硬件/显示  
来源：实测 TOOL:lspci, DIR:/sys/class/drm  
验证：2026-10-24  
  
显示输出硬件大类：信号生成（显卡）与呈现（显示器）。  
  
## 子节点  
  
- [显卡.md](显卡.md) — RTX 3060  
- [显示器.md](显示器.md) — HDMI 接 1080p  
  
## 当前环境实测（输出通道）  
  
| 通道 | 状态 |  
|---|---|  
| card0-DP-1/2/3 | disconnected |  
| card0-HDMI-A-1 | **connected**（当前唯一活动输出） |  
