# 音频栈  
  
路径：bootup-系统启动/07-用户会话阶段/音频栈  
定位：登录后才激活的音频子系统——PipeWire 全家桶（内核 ALSA/SOF 侧 → OS-基础信息/内核）  
来源：实测 TOOL:wpctl, systemctl --user；FILE:make.conf（USE）  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- **PipeWire 1.6.7**；三进程全在跑：pipewire / wireplumber / pipewire-pulse（用户服务，enabled 见 用户级systemd/）  
- wpctl status：  
  - 客户端：plasmashell、xdg-desktop-portal、Firefox×2、libcanberra×2、speech-dispatcher…  
  - ALSA 设备：**GA106 High Definition Audio**（RTX 3060 HDMI 输出）+ **内置音频**  
- USE 含 pipewire pulseaudio（Pulse 客户端经兼容层全兼容）  
  
## 通用知识  
  
- **架构链**：应用（native / pipewire-pulse / JACK）→ **PipeWire**（GRAPH 调度）→ **WirePlumber**（会话管理：策略/路由/默认设备）→ ALSA（内核）→ SOF 固件路径（Intel 板载）  
- 三进程分工：pipewire=服务器、wireplumber=策略大脑、pipewire-pulse=PulseAPI 兼容_socket  
- **无声四查**：服务起否（systemctl --user）→ 默认设备对否（wpctl set-default <ID>）→ 应用流静音否（wpctl status 看 [MUTED]）→ 内核报错否（dmesg | grep -i sof）  
  
## 调查方法  
  
- `wpctl status`（设备/流全景）、`wpctl set-volume @DEFAULT_AUDIO_SINK@ 50%`  
- `systemctl --user status pipewire wireplumber pipewire-pulse`；`journalctl --user -u pipewire`  
- ALSA 层直查：`alsamixer`  
  
## 交叉  
  
- intel SOF/内核音频驱动（静态）→ OS-基础信息/内核/本机驱动；服务 enable 状态 → 用户级systemd/；音量自启（kmix×2 autostart）→ XDG自启动/  
