# 外设  
  
路径：bootup-系统启动/07-用户会话阶段/外设  
定位：外设接入与运行的服务层——USB 存储/蓝牙/打印/扫描/输入（硬件本体 → floor-底层不变/硬件；枚举绑定 → 03-内核阶段/硬件驱起）  
来源：实测 TOOL:lsusb, udisksctl, systemctl；FILE:/proc/bus/input/devices  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
### USB（lsusb，7 设备）与存储（udisksctl status）  
  
| 设备 | 说明 |  
|---|---|  
| Genesys Hub | 外接集线器 |  
| Semico 键盘（有线）/ Rapoo 2.4G | 输入 |  
| Kingston DTR30G2 | U盘 = **sdc**（即插入的 livegui 安装介质，iso9660） |  
| Intel AX201 Bluetooth | 蓝牙适配器（CNVi，硬件 ✓） |  
| sda SUV400S37240G / sdb HTS545050A7 | 系统盘/数据盘 |  
  
### 服务态（均未激活，按需启用）  
  
| 子系统 | 状态 |  
|---|---|  
| 蓝牙 | bluetooth.service **inactive**；bluez 5.86 已装；用时 `systemctl start bluetooth` |  
| 打印 | cups.service **inactive**（起后 http://localhost:631） |  
| 扫描 | scanimage **未安装**，无扫描功能 |  
| 输入测试 | evtest **未安装**（排查按键需 emerge） |  
  
### 输入栈与输入法  
  
- 栈：evdev(内核事件) → **libinput** → KWin 合成器；事件源 /proc/bus/input/devices  
- 键盘布局：默认 us（localectl 两项均 unset）；持久化 `localectl set-keymap` 或 /etc/conf.d/keymaps  
- 中文输入：**fcitx5 运行中**（自启动见 XDG自启动/；软件归属 → pkg-软件信息）  
  
## 通用知识  
  
- **USB 存储自动挂载**：桌面会话内 udisks2 + polkit 授权（弹出挂载归本节点；fstab 静态挂载归 05-init阶段/分区挂载）  
- **蓝牙判定链**（tree_base 例）：硬件（floor）→ 内核（OS，dmesg | grep -i bluetooth）→ 软件（pkg）→ unit（bootup）  
- **热插事件流**：内核 uevent → udev → udisks2/bluetoothd 会话代理（监听 `udevadm monitor`）  
  
## 调查方法  
  
- `lsusb`、`udisksctl status`、`udevadm monitor`（热插）  
- 蓝牙：`systemctl status bluetooth` + `bluetoothctl show`；打印：`systemctl status cups`  
  
## 子节点规划（待建）  
  
- USB存储挂载/ — udisks2+polkit 策略；蓝牙配对/ — bluetoothctl/bluedevil；输入/ — libinput、布局、fcitx5  
  
## 交叉  
  
- 输入/蓝牙硬件清单 → floor-底层不变/硬件/输入、网络；usbhid 警告等内核侧 → 03-内核阶段/硬件驱起；输入法软件 → pkg-软件信息  
