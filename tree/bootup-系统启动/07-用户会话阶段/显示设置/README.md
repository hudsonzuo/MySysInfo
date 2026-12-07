# 显示设置  
  
路径：bootup-系统启动/07-用户会话阶段/显示设置  
定位：会话内显示器模式/缩放/旋转的配置与生效（图形栈就绪前提 → 03-内核阶段/硬件驱起；显示器硬件 → floor-底层不变/硬件/显示）  
来源：实测 TOOL:kscreen-doctor；DIR:~/.local/share/kscreen  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测（X11 会话）
快照日期：2026-10-25
  
```  
kscreen-doctor -o：  
Output: 444 HDMI-0  enabled  connected  priority 1  
当前模式 1920x1080@60.00*   Scale 1   Rotation 1   Geometry 0,0 1920x1080  
可选高刷：1920x1080@120 / @100 / @75（面板支持，当前用 60）  
```  
  
- ⚠ **输出名随会话类型变**：2026-10-24 Wayland 会话实测为 `HDMI-A-1`，本次 X11 会话为 `HDMI-0`——排查前先 `kscreen-doctor -o` 确认当前名  
- 本机**未装 xrandr**（X11 下本可用，Wayland 下不适用；统一用 kscreen-doctor 即可）  
- 配置持久化：~/.local/share/kscreen/（Plasma kscreen 生成）  
  
## 通用知识  
  
- **kscreen**：Plasma 显示管理模块，GUI（系统设置→显示）与 CLI（kscreen-doctor）同源  
- **改模式**：`kscreen-doctor output.HDMI-0.mode.1920x1080@120`（即时生效，持久化自动）  
- **层级链**：DRM/KMS（内核）→ 合成器（KWin）→ kscreen（策略）——黑屏/分辨率错先分层：`journalctl -b -k | grep -i drm`  
- Wayland/X11 差异：xrandr 仅 X11；Wayland 由合成器独占输出  
  
## 调查方法  
  
- `kscreen-doctor -o`（一览）；`kscreen-doctor --outputs` 帮助  
- 判定："显示器分辨率是多少" → **本节点**，TOOL:kscreen-doctor  
  
## 交叉  
  
- 显示器 EDID/硬件 → floor-底层不变/硬件/显示；DRM 驱起 → 03-内核阶段/硬件驱起；会话类型（Wayland/X11）→ 06-login阶段/图形登录  
