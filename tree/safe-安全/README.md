# 安全  
  
路径：safe-安全  
定位：安全**防御运维**——防篡改、防rootkit、防火墙、行为审计、数据备份（认证/权限 → pam-授权管理；网络暴露面 → net-网络）  
来源：实测 TOOL:equery, systemctl, journalctl, glsa-check  
验证：2026-10-26  
  
## 子节点  
  
- [防篡改/](防篡改/) — aide：基线、周期核对、告警判定树  
- [防rootkit/](防rootkit/) — chkrootkit：定时扫描、告警处置  
- [防火墙/](防火墙/) — 跨类入口，本体 → net-网络/网络安全（nftables）  
- [行为审计/](行为审计/) — 三件套替代链 + 周审清单 + 红旗分级  
- [数据备份/](数据备份/) — 分层策略 + borg 落地 SOP + 恢复演练  
  
- [磁盘加密/](磁盘加密/) — LUKS 状态/crypttab/解密映射  

## 历史实测（快照，勿作现状）
> 原分区：安全态势实测（2026-10-26）
快照日期：2026-10-26
  
| 面 | 状态 |  
|---|---|  
| rootkit | ✓ chkrootkit 0.58b，timer 每日（上次 10-25 成功） |  
| 篡改 | ✓ aide 0.18.8 基线已建（10-26 核） |  
| 网络 | ✓ nftables 规则开机装载（内容待 root 核实） |  
| 爆破/暴露面 | ✓ faillock 生效；监听仅 127.0.0.1:11434 |  
| 启动链 | ✗ Secure Boot off、无 TPM2（重装级投入，暂记） |  
| 审计/体检 | ✗ auditd、lynis 未装（替代链见 行为审计/） |  
  
## 例行节奏表（照此执行）  
  
| 周期 | 动作 | 命令入口 |  
|---|---|---|  
| 每日（自动） | chkrootkit 扫描 | timer 已设，无需干预 |  
| 每周 | aide 完整性核对 | `sudo aide --check`（→ 防篡改/判定树） |  
| 每周 | 认证与外联审计 | journalctl + ss（→ 行为审计/周审清单） |  
| 每月 | 漏洞通告核对 | `glsa-check -l nc`；SMART `smartctl -H`（→ health） |  
| 每月 | 备份任务核对 | 最近快照时间 + 恢复演练抽样（→ 数据备份/） |  
| 每季 | 恢复演练（真做） | 见 数据备份/演练 SOP |  
| 半年 | 基线重建（大升级后） | 见 防篡改/重建 SOP |  
  
## 应急响应（怀疑被入侵时）  
  
```  
1 断网止损    nmcli networking off（保现场优先；正在泄密则立即）  
2 固定证据    journalctl -b > ~/$DATE-boot.log  
             ps auxw > ~/$DATE-ps.txt；ss -tunap > ~/$DATE-ss.txt  
             sudo aide --check > ~/$DATE-aide.txt  
3 交叉核实    告警文件归属（qfile）+ 安装时间线（/var/log/emerge.log）  
             → 详见各节点"判定树"，先排除预期变更再定性  
4 定性处置    未沦陷：补丁 + 改密 + 复盘加固  
             确认沦陷：按 tree 根范围边界属"重装级"（界外），  
             证据盘只读封存，勿在原系统上"清理"  
```  
  
## 严重度分级  
  
| 级 | 信号 | 动作 |  
|---|---|---|  
| 🔴 红 | chkrootkit INFECTED；aide 报告**基线外新 setuid**；无法解释的外联 | 立即走应急响应 |  
| 🟠 橙 | aide changed 二进制（待解释）；异常时间段 modprobe | 当日核实（判定树） |  
| 🟡 黄 | 日志噪声、已知误报模式 | 记录，周审归档 |  
  
## 待办汇总  
  
1. aide check 纳入定时；2. `sudo nft list ruleset` 核实；3. glsa-check 纳巡检、lynis 引入；4. 备份落地（→ 数据备份/SOP）  
