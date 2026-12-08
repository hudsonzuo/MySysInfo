# unit 编排  
  
路径：bootup-系统启动/05-init阶段/unit编排  
定位：systemd 的服务编排与依赖图——target 层级、enable/wants 机制、generator、启动链分析（systemd 静态配置面 → OS-基础信息/init系统；用户实例 → 07-用户会话阶段）  
来源：实测 TOOL:systemctl, systemd-analyze；DIR:/etc/systemd  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-25
再验证命令：systemctl get-default
再验证命令：systemctl list-unit-files --state=enabled
再验证命令：systemctl list-units --type=service --state=running

- 快照当时：default.target = graphical.target；15 个 running 服务
- enabled 清单（快照当时 `systemctl list-unit-files --state=enabled`）：

| unit | 用途 |
|---|---|
| sddm.service | 图形登录（→ 06-login阶段） |
| NetworkManager(.service/-dispatcher/-wait-online) | 网络栈（→ net-网络） |
| dhcpcd.service | 备用 DHCP（与 NM 并存——已核实：空转无接口可管，enp2s0 插线会抢租约，详见 网络拉起/） |
| nftables-load/store.service | 防火墙装载/回存（→ safe-安全） |
| ollama.service | 本地大模型服务 |
| getty@.service | 字符终端模板实例 |
| remote-fs.target | 远程文件系统汇聚点 |
| chkrootkit.timer | 定时 rootkit 检查（→ safe-安全） |
  
## 通用知识  
  
- **target 层级链**：sysinit → basic → multi-user → graphical；emergency/rescue 逃生 target  
- **enable 机制**：往 `.wants/` 建符号链接（非复制）；`systemctl enable --now` = enable+start  
- **依赖动词**：Requires（硬）/ Wants（软）/ After·Before（顺序）/ BindsTo·PartOf（联动失败）  
- **generator**：开机时把 fstab、getty 等非 unit 配置动态生成为 unit（systemd-fstab-generator 等，`systemctl list-generators`）  
- 模板实例：`getty@tty2.service` 式 `@` 单元参数化  
  
## 调查方法  
  
- 启动链：`systemd-analyze critical-chain` / `blame` / `dot`  
- 状态：`systemctl status/list-units --failed`；`systemctl cat <unit>`（合成视图）/ `systemctl edit`（drop-in）  
- 依赖图：`systemctl list-dependencies graphical.target`  
  
## 子节点规划（待建）  
  
- target依赖图/ — 层级与救援模式  
- 服务治理/ — enable/mask、drop-in、重启策略（Restart=）  
  
## 交叉  
  
- systemd 版本/编译特性（静态）→ OS-基础信息/init系统；服务运行监控 → health-系统健康  
