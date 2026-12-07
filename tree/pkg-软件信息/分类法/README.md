# 分类法  
  
路径：pkg-软件信息/分类法  
定位：软件怎么归类——三体系并存，本树采用用户价值分类  
来源：tree_base.md 分类法 + 实测 DIR:/usr/share/applications（214 项）、/var/db/repos/gentoo  
验证：2026-10-25  
  
## 三体系并存  
  
1. **Gentoo 仓库分类**：/var/db/repos/gentoo/ 目录即分类（media-video、app-editors…）+ eclass 继承  
2. **desktop Categories 字段**：.desktop 元数据（Network;WebBrowser 式），图形菜单按此组织  
3. **用户价值分类**（本树标准，下表）——回答"我的电脑能干什么"  
  
## 用户价值分类（本树标准）  
  
| 类 | 内容 |  
|---|---|  
| 游戏 | — |  
| 文档 | 阅读器、编辑器 |  
| 自然语言 | 本地化、国际化、输入法、字库、词典 |  
| 网络 | browser、email、聊天、传输、远程访问、电子书、网络配置 |  
| 文件 | 文件管理器、加解密、打包 |  
| 系统运维 | 命令行工具、包管理、安全类、备份、性能测试、指标监控 |  
| 多媒体 | 播放器、图形图像、视频编辑、录音 |  
| 科教 | 自然科学、数学、AI、计算器、时钟、日历 |  
| 软件开发 | 开发工具、编程语言 |  
| 外部设备访问 | 手机、平板、笔记本支持 |  
| accessibility | 无障碍 |  
| 虚拟化 | 虚拟机、容器、隔离环境 |  
  
高级用户另关注 CLI 工具与服务程序。  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测（抽样归类）
快照日期：2026-10-25
  
- 网络：firefox-esr、com.microsoft.Edge  
- 多媒体：simplescreenrecorder、ffmpeg、mplayer  
- 自然语言：fcitx5（输入法，zh_CN 环境）  
- 软件开发/AI：cuda、ollama 关键字（make.conf + accept_keywords 佐证）  
- 桌面：KDE Plasma 全家桶（plasma profile）  
  
## 判定示例  
  
- "我的电脑安装了什么程序" → 已装清单/ 取数 + 本节点分类作答  
