# 网络安全（nftables）  
  
路径：net-网络/网络安全  
定位：防火墙本体——nftables 的服务链、规则装载与核实（safe-安全/防火墙.md 为指向此处的跨类桩）  
来源：实测 TOOL:systemctl, journalctl, nft（需 root）；FILE:/var/lib/nftables/rules-save, /etc/nftables.conf  
验证：2026-10-26  
  
## 当前环境实测（⚠ 修正 10-24 旧记录"防火墙未启用"）  
  
| 服务 | 状态 | 实况 |  
|---|---|---|  
| nftables.service（标准单元） | inactive/disabled | 未走此链 |  
| **nftables-load.service** | enabled，**开机成功执行**（10-24 17:41:19，Result=success） | 从 `/var/lib/nftables/rules-save` **装载了规则** |  
| nftables-store.service | enabled | 停机/变更时回存规则（Gentoo 的 load/store 对） |  
  
- 结论：**规则实际已装载**，"未启用防火墙"为误判（旧记录只看了 nftables.service）  
- ⚠ 待办：规则**内容**需 root 核实——`sudo nft list ruleset`（对照预期：入站默认策略、放行 established/related）  
  
## 通用知识  
  
- **Gentoo 的 load/store 机制**：nftables.sh load 读 rules-save（运行态持久）；store 把当前 ruleset 写回——改规则后 `systemctl start nftables-store` 固化  
- 规则三层：table（inet/）→ chain（input/forward/output）→ rule（含 policy accept/drop）  
- 内核侧：nf_tables 模块已加载；nft 需 CAP_NET_ADMIN（故普通用户 Operation not permitted）  
- 基线策略建议：入站默认丢弃 + 放行 established/related + 回环放行 + ICMP 放行  
  
## 调查方法  
  
- 状态：`systemctl status nftables-load`；本 boot 执行记录：`journalctl -b -u nftables-load`  
- 规则：`sudo nft list ruleset`；计数器：`sudo nft list ruleset -a`（看命中）  
  
## 判定示例  
  
- "外面连不进来" → 先 端口与负载/（绑定地址），再本节点（规则是否丢弃入站）  
- "改了防火墙怎么生效" → nft 改运行态 → nftables-store 固化（否则重启丢）  
  
## 交叉  
  
- 监听面盘点 → 端口与负载/；安全运维总纲（审计/备份/rootkit）→ safe-安全  
