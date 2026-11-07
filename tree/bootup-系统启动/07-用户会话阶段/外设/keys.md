subject: 蓝牙  
intent: 状态, 在跑  
alias: 打印, U盘挂载, 蓝牙服务, 打印机, 扫描仪  
keys: USB, udisks2, udisksctl, bluetoothctl, CUPS, libinput, lsusb, evtest  
route: 外设硬件本体→floor-底层不变/硬件; 设备枚举与驱动绑定→bootup-系统启动/03-内核阶段/硬件驱起  
scope: 本节点回答：外设接入与运行的服务层（USB 存储自动挂载、蓝牙/打印/扫描服务态实测、输入栈与键盘布局）  
not: 外设硬件本体（→ floor-底层不变/硬件）；设备枚举与驱动绑定（→ bootup-系统启动/03-内核阶段/硬件驱起）  
