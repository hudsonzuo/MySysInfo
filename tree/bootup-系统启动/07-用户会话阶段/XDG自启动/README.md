# XDG 自启动  
  
路径：bootup-系统启动/07-用户会话阶段/XDG自启动  
定位：会话就绪后自动拉起桌面组件的规范机制（.desktop 文件）；与 systemd 用户单元并行的另一条自启动轨  
来源：实测 DIR:/etc/xdg/autostart, ~/.config/autostart  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- `/etc/xdg/autostart/`（系统级）**23 项**，关键项：  
  
| 类别 | 条目 |  
|---|---|  
| 桌面核心 | plasmashell、kglobalacceld、kaccess、powerdevil、plasma-fallback-session-restore |  
| 输入法 | org.fcitx.Fcitx5 |  
| 密钥/钱包 | gnome-keyring×3、pam_kwallet_init（PAM 解锁 kwallet，→ pam-授权管理） |  
| 认证代理 | ⚠ polkit-gnome 与 polkit-kde **并存**（功能冗余，可禁其一） |  
| 音量/其他 | kmix×2、xembedsniproxy、xwaylandvideobridge、user-dirs、baloo、at-spi |  
  
- `~/.config/autostart/`（用户级）**为空** → 当前全部走系统级默认，无用户自启项  
  
## 通用知识  
  
- **规范**：XDG autostart——会话启动器扫描两个 autostart 目录，逐个 Exec  
- **过滤**：OnlyShowIn/NotShowIn（按桌面名，如 `KDE`）；**禁用** = 用户目录放同名 .desktop 写 `Hidden=true` 或 `X-GNOME-Autostart-enabled=false`（覆盖而非删除系统级）  
- **三条自启动轨并存**：XDG autostart、systemd 用户单元（见 用户级systemd/）、Plasma 会话恢复（fallback-session-restore）  
- KDE 系统设置→自启动 GUI 实际写的还是 ~/.config/autostart/  
  
## 调查方法  
  
- 盘点：`ls /etc/xdg/autostart/ ~/.config/autostart/`；看命令：`grep -l Exec /etc/xdg/autostart/*.desktop`  
- 禁用审计：同名覆盖法（上）；生效验证：`ps -eo comm | grep <名>`  
  
## 交叉  
  
- 认证代理/polkit → pam-授权管理；fcitx5 软件归属 → pkg-软件信息；自启动滞后排查 → 06-login阶段/图形登录  
