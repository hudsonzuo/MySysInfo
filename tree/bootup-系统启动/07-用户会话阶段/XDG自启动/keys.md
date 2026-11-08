intent: 哪些, 清单  
alias: 自启动, 自启动项, 桌面组件, 输入法, 密钥环, 钱包, 认证代理, 音量, 会话恢复, 开机自启, 开机启动, 自启, 随会话启动, 自动启动, 输入服务, 输入法服务, desktop文件, 系统级自启, 用户级自启  
keys: autostart, XDG, plasmashell, fcitx5, org.fcitx5, keyring, gnome-keyring, kwallet, polkit, polkit-gnome, polkit-kde, kmix, fallback-session-restore, .desktop, Exec, OnlyShowIn, NotShowIn, Hidden, /etc/xdg/autostart, ~/.config/autostart, input method  
route: 键盘硬件/鼠标等输入硬件→floor-底层不变/硬件/输入; systemd用户单元是另一条自启动轨→bootup-系统启动/07-用户会话阶段/用户级systemd; fcitx5软件包归属→pkg-软件信息  
scope: 本节点回答：哪些程序随桌面会话自启动（系统级+用户级清单）；指定组件（fcitx5输入法/plasmashell/polkit认证代理等）是否自启；如何禁用/过滤自启项；自启动目录位置  
not: 键盘/鼠标等输入硬件（→ floor-底层不变/硬件/输入）；systemd用户单元是另一条自启动轨（→ 07-用户会话阶段/用户级systemd）；fcitx5软件包归属（→ pkg-软件信息）  
