# 行为审计  
  
路径：safe-安全/行为审计  
定位：特征码失效场景下的**行为面**监测——三件套替代链 + 周审清单 + 红旗分级  
来源：实测 TOOL:journalctl, lsmod, ss；FILE:/etc/ld.so.preload（不存在 ✓）  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
> 原分区：能力现状（auditd/eBPF 缺位下的替代链）
快照日期：2026-10-26
  
| 监测点 | 手段 | 状态 |  
|---|---|---|  
| 内核模块加载 | lsmod 基线 diff | ✓ 三件套① |  
| 文件完整性 | aide（基线已建） | ✓ 三件套②（→ 防篡改/） |  
| 认证/外联 | journal + ss 审计 | ✓ 三件套③ |  
| 系统调用 | auditd | ✗ 未装（引入需 systemd -AUDIT 重编，成本高） |  
| eBPF | 需 BPF_FRAMEWORK | ✗ 未编 |  
  
## 三件套落地 SOP（一次配置，长期自动）  
  
```  
# ① 模块基线（今日建）  
lsmod | awk '{print $1}' | sort > ~/.security/lsmod.baseline  
  
# ② aide 已就位（见 防篡改/）  
  
# ③ 写入 ~/.security/audit-weekly.sh，每周跑：  
#!/bin/bash  
D=$(date +%F); O=~/.security/reports/$D; mkdir -p $O  
lsmod | awk '{print $1}' | sort > $O/lsmod.now  
diff ~/.security/lsmod.baseline $O/lsmod.now | tee $O/lsmod.diff  
ss -tunp state established > $O/ss.out  
journalctl --since -1w | grep -iE 'auth.*(fail|invalid)|sudo.*NOT' > $O/auth.log  
find /usr -perm -4000 -newer /var/lib/aide/aide.db > $O/setuid-new.out  
```  
  
## 周审清单（人工判读，每项 1 分钟）  
  
| 看 | 正常 | 异常处置 |  
|---|---|---|  
| lsmod.diff | 空或近期新装硬件相关 | 新模块答不上来路 → 🟠 橙，`modinfo <mod>` 查来源 |  
| ss.out 目的端口 | 443/80 为主 | 非 443/80 且不认识的 IP:port → 🟠 橙，反查归属 |  
| auth.log | 自家操作的失败 | 深夜高频失败（爆破尝试）→ 确认 faillock 已挡 + 评估封禁 |  
| setuid-new.out | 空 | 有内容 = 🔴 红（aide 基线后新出 setuid） |  
  
## 红旗信号分级表  
  
| 级 | 信号 |  
|---|---|  
| 🔴 立即应急 | 基线外新 setuid；ld.so.preload 出现；不认识的监听端口 |  
| 🟠 当日核实 | 不明外联；异常时段 modprobe；history 被清（`-rw------- 0 字节`） |  
| 🟡 记录观察 | 单次认证失败；已知工具误报 |  
  
## 引入 auditd 的决策指引  
  
- 满足其一再上：合规要求 / 需回答"谁在何时动了某文件" / 高价值数据机  
- 成本：装 audit + **systemd 重编加 AUDIT**（USE 改动 → OS-基础信息/包管理/USE系统）——先评估再动，属"重装级"边缘  
  
## 交叉  
  
- 特征码面 → 防rootkit/；faillock 机制 → pam-授权管理/PAM/模块；外联面 → net-网络/端口与负载  
