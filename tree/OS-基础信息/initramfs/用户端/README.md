# 用户端（initramfs 面向 init system 的内容）  
  
路径：OS基础信息/initramfs/用户端  
来源：实测 FILE:/proc/1/cmdline, TOOL:journalctl -b 0（Running in initrd/Switching root/Freeing initrd）, DIR:/run/initramfs/；通用知识  
验证：2026-10-25  
  
initramfs 内 /init 的**运行期行为**及其对后续系统的**最终影响**——initramfs 与 init system 的界面。（生产者 dracut → [../README](../README)；内核装载 → [内核端/](../内核端/)）  
  
## 运行期行为（→ init system 交棒）  
  
- /init 消费 `root=`（双消费参数，→ init系统/1号进程/kernel_parameters）挂真实根（本机 ext4 单盘直挂）  
- 挂 /usr（如分离）  
- **switch_root**：chroot 到真实根、删除 initramfs 旧根内容、exec /sbin/init（本机 = systemd）——交棒后 `rd.*` 参数失效  
  
## 最终影响（initramfs 决定了什么）  
  
| 影响 | 说明 |  
|---|---|  
| 根的初始挂载 | 挂载点/选项由 initramfs 先行决定，systemd 期由 fstab 校正/remount |  
| **/run 通道** | tmpfs 不随 switch_root 销毁——initramfs 与 systemd 的状态传递带（生成器输出、随机种子等） |  
| 关机对称性 | dracut-shutdown.service 把 initramfs 环境备好在 /run/initramfs，关机时回炉做卸载清理（→ init系统/基础服务） |  
| 失败面 | root= 无效/盘未就绪 → 卡 initramfs emergency shell（排查归 bootup-系统启动） |  
  
## 历史实测（快照，勿作现状）
> 原分区：交棒痕迹解剖（本机 PID1 argv 实测）
快照日期：2026-10-25
  
```  
/usr/lib/systemd/systemd --switched-root --system --deserialize=52 # splash  
```  
  
| 片段 | 含义 |  
|---|---|  
| `--switched-root` | **本实例出生于 initrd→真实根切换**（switch_root 时前任 systemd exec 了新根的自己） |  
| `--system` | 系统实例（区别于用户实例 --user） |  
| `--deserialize=52` | fd 号：前任管理器的**序列化状态流**（已启 unit/作业/socket 激活 fd）经此传入——udev 等在 initramfs 期已启动的服务**无缝续跑不重启**；PID 不变（exec 换映像，仍是 PID1） |  
| `# splash` | 内核 cmdline 尾随附着（→ init系统/1号进程/kernel_parameters） |  
  
- **物证**（2026-10-25 解包 UKI）：`init -> usr/lib/systemd/systemd`（符号链接，前任 PID1 就是 systemd 二进制本体）；initramfs 内含 **79 个 unit/target**，编排 systemd 化——initrd.target.wants 挂 7 个 dracut-* 服务（cmdline → pre-udev → pre-trigger → pre-mount → mount → pre-pivot → cmdline-ask）+ initrd-*.target 链（root-device/root-fs/usr-fs/switch-root）  
- **machine-id 三位一体**：UKI 文件名 entry token = cmdline 参数 systemd.machine_id= = initramfs 内 etc/machine-id（均 39a471c9…）  
- **root= 消费实证**：usr/bin/dracut-cmdline 脚本 `getarg root=` 逐字可读（journal 实证 → initramfs/README 解包实测）  
- **/run/initramfs 实测**：cmdline.d/、log/、systemd/——关机回炉环境的留痕（dracut-shutdown 用）  
- **辨析**：`--deserialize` 单独出现（无 --switched-root）才是运行期 re-exec（升级/daemon-reexec 自迁移）；本机两者并存 = 启动交棒痕迹  
  
## 边界  
  
- 交棒后 PID1 语义（deserialize/cmdline 尾随）→ init系统/1号进程  
- initramfs 期时序与排障 → bootup-系统启动  
