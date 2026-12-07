# USE 系统  
  
路径：OS基础信息/包管理/USE系统  
来源：实测 FILE:/etc/portage/make.conf, DIR:/etc/portage/package.use/  
验证：2026-10-25  
  
## 展开链（最终 USE 逐层叠加）  
  
profile 基线（23.0/plasma/systemd 预置）→ make.conf 全局增量 → **package.use 逐包覆盖**（目录内按文件名排序，后覆盖前）  
  
## 历史实测（快照，勿作现状）
> 原分区：本机实测（package.use/ 5 文件，00 前缀=排序占位）
快照日期：2026-10-25
  
- make.conf 全局增量仅 `modules-sign secureboot dist-kernel markdown cuda torch`——桌面全家（plasma/systemd/wayland/pipewire/nvidia…）由 **profile 预置**（逐变量详表 → [包管理配置/](../包管理配置/)）  
  
| 文件 | 内容 | 意图 |  
|---|---|---|  
| 00cpu-flags | `*/* CPU_FLAGS_X86: aes avx avx2 avx_vnni bmi1 bmi2 f16c fma3 …` | 指令集能力声明（world 中的 resolve-march-native 生成，呼应 -march=native） |  
| 00video_cards | `*/* VIDEO_CARDS: -* nvidia`；`*/* nvidia vdpau nvenc` | 只留 nvidia 显卡栈，硬解/编码全开 |  
| 00installkernel | `>=sys-apps/systemd-260.1-r2 boot` | installkernel 流水线需要（链条见 OS/引导器/systemd-boot） |  
| dist-kernel | `*/* dist-kernel` | 全局 dist-kernel → 内核 ebuild 代理配置安装（OS/内核 为 gentoo-dist 产物） |  
| apps | 杂项逐包覆盖 | — |  
  
- USE_EXPAND 家族：CPU_FLAGS_X86/VIDEO_CARDS/L10N/PYTHON_SINGLE_TARGET(python3_14)——写成"变量名: 值"形式，本质仍是 USE 条件开关  
  
## 通用知识  
  
- ebuild 侧 IUSE 声明可用 flag；条件依赖 `flag? ( dep )`、`!flag? ( dep )`  
- 改 USE 后重建：`emerge -uDN @world`（全量）或 `--changed-use`（仅 USE 变化者）  
- 查看某包最终 USE：`equery uses <pkg>` / `emerge --info <pkg>`（详表 → pkg-软件信息）  
