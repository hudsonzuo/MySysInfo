# 硬件驱起  
  
路径：bootup-系统启动/03-内核阶段/硬件驱起  
定位：内核子系统就绪后的设备枚举与驱动绑定——总线探测 → probe → /sys 设备树 →（配合 udev）模块按需加载  
来源：实测 TOOL:lspci, lsusb, udevadm；DIR:/sys/bus  
验证：2026-10-25（框架节点，待逐级充实）  
  
## 通用知识  
  
- **总线枚举**：内核为每条总线（PCIe/USB/ACPI/I2C/SPI…）扫描设备，生成 struct device  
- **驱动绑定**：driver core 按 `modalias`/`compatible` 匹配驱动 → 调用 probe()；依赖未就绪时 **deferred probe** 挂起重试  
- **内置 vs 模块**：built-in 探测即绑定；模块由 udev 依 modalias 触发 `modprobe`（冷插 coldplug 回放）  
- **/sys 设备树**：`/sys/devices` 真实层级，`/sys/bus/*/devices` 为符号链接视图  
- 显卡等晚期设备就绪后才有 DRM/KMS 接管控制台（ Plymouth→sddm 的前提）  
  
## 调查方法  
  
- `lspci -k`（PCIe 设备+绑定驱动）、`lsusb`  
- `udevadm info /sys/...`、`udevadm monitor`（热插事件）  
- `journalctl -b -k | grep -i 'probe\|deferred'`  
- 模块明细 → OS-基础信息/内核/内核模块  
  
## 交叉  
  
- udev trigger 的用户空间侧 → 05-init阶段；模块静态清单 → OS-基础信息/内核/内核模块  
- 热插拔运行态（USB/蓝牙）→ 07-用户会话阶段/外设  
