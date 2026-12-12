# 内核模块加载

路径：bootup-系统启动/05-init阶段/内核模块加载
定位：用户空间的模块加载编排——强制清单（modules-load.d）+ 参数/黑名单（modprobe.d）+ systemd-modules-load 服务（探测绑定机制 → 03-内核阶段/硬件驱起；=m 清单静态 → OS/内核/内核模块）
来源：实测 DIR:/etc/modules-load.d, /run/modules-load.d, /usr/lib/modules-load.d, /etc/modprobe.d；TOOL:lsmod
验证：2026-12-12

## 历史实测（快照，勿作现状）

快照日期：2026-10-25
再验证命令：ls /etc/modules-load.d /run/modules-load.d /usr/lib/modules-load.d
再验证命令：lsmod
再验证命令：ls /etc/modprobe.d

- 快照当时：modules-load.d 三处（/etc、/run、/usr/lib）均为空 → 无强制加载清单，模块全靠 udev 按需（modalias）加载
- 快照当时已加载 123 个模块（lsmod）
- /etc/modprobe.d/ 快照当时三件：
  - `nvidia.conf` — blacklist nouveau/nova_core；nvidia 参数（NVreg_UseKernelSuspendNotifiers=1、DeviceFile* 权限组）；alias char-major-195 → nvidia
  - `ppp.conf`、`tuned.conf`
- 服务：systemd-modules-load.service

快照日期：2026-12-11
- 快照当时：/run/modules-load.d 不存在（ls 命令失败）
- 快照（2026-12-11 复测）：/etc/modules-load.d 和 /usr/lib/modules-load.d 仍为空 → 无强制加载清单，模块全靠 udev 按需（modalias）加载
- 快照（2026-12-11 复测）：已加载 123 个模块（lsmod | wc -l）
- /etc/modprobe.d/ 快照当时三件：
  - `nvidia.conf` — blacklist nouveau/nova_core；nvidia 参数（NVreg_UseKernelSuspendNotifiers=1、DeviceFile* 权限组）；alias char-major-195 → nvidia
  - `ppp.conf`、`tuned.conf`

快照日期：2026-12-12
- 快照（2026-12-12 复测）：/run/modules-load.d 不存在（ls 命令失败）
- 快照（2026-12-12 复测）：/etc/modules-load.d 和 /usr/lib/modules-load.d 仍为空 → 无强制加载清单，模块全靠 udev 按需（modalias）加载
- 快照（2026-12-12 复测）：已加载 123 个模块（lsmod | wc -l）
- /etc/modprobe.d/ 快照当时三件：
  - `nvidia.conf` — blacklist nouveau/nova_core；nvidia 参数（NVreg_UseKernelSuspendNotifiers=1、DeviceFile* 权限组）；alias char-major-195 → nvidia
  - `ppp.conf`、`tuned.conf`

## 通用知识

- **两条加载路径**：udev 冷插回放（modalias 匹配，主流）vs modules-load.d 强制清单（喂给 systemd-modules-load，适合无设备触发的模块）
- **modprobe.d 五类指令**：options（参数）、blacklist（黑名单，仍可被别名拉起，需配 install /bin/false 才彻底）、alias、install、remove
- **依赖链**：modules.dep（depmod 生成）→ modprobe 递归解析
- 配置优先级：/run > /etc > /usr/lib（同名后者被覆盖）

## 调查方法

- `journalctl -b -u systemd-modules-load.service`（加载失败明示）
- `ls /etc/modules-load.d /run/modules-load.d /usr/lib/modules-load.d`（强制加载清单——空=无强制加载）
- `lsmod`（当前已加载模块清单）
- `modprobe -c | grep <mod>`（生效配置）；`modprobe --show-depends <mod>`
- 参数实际值：`/sys/module/<mod>/parameters/`；黑名单核查：`modprobe --showconfig`

## 子节点规划（待建）

- nvidia栈/ — nouveau 对黑、NVreg 参数、与 DRM/KMS 时序（本机最大特化点）

## 交叉

- 总线枚举与 probe → 03-内核阶段/硬件驱起；模块清单与签名机制（静态）→ OS/内核/内核模块