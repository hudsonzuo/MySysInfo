# 防火墙

路径：safe-安全/防火墙
定位：**跨类入口**——本体在 [net-网络/网络安全/](../../net-网络/网络安全/)（nftables）；本节点给核实与改规则的操作指引
来源：实测（状态详见本体节点）；TOOL:nft
验证：2026-12-12

## 历史实测（快照，勿作现状）

快照日期：2026-12-12
再验证命令：journalctl -b -u nftables-load
再验证命令：systemctl status nftables-load

- 快照当时：规则开机已装载（nftables-load 实证）；内容未核实
- 快照（2026-12-11 复测）：systemctl status nftables-load 退出状态为 3，服务处于 inactive 状态
- 快照（2026-12-12 复测）：systemctl status nftables-load 退出状态为 3，服务处于 inactive 状态

## 核实 SOP（待办，5 分钟）

```
sudo nft list ruleset > /tmp/ruleset-$(date +%F).txt
# 判读三问：
# 1. 有没有 inet filter 表？没有 = 装载了个寂寞（rules-save 空）
# 2. input 链 policy 是 drop 还是 accept？
#    accept = 裸奔式放行（靠"无监听"兜底）；drop = 白名单模式
# 3. 放行规则里有哪些端口？逐条答"为什么放"
```

## 基线规则模板（若核实发现空/裸奔，照此建）

```
# /etc/nftables.conf（gentoo：改完 systemctl start nftables-store 固化）
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;   # 默认丢弃
    ct state established,related accept               # 回程放行
    iif "lo" accept                                    # 回环保留
    ip protocol icmp accept                            # ping 诊断
    tcp dport { 22 } drop                              # 显式拒绝（放行清单按本机实际服务调整）
    # 需要对外服务时再逐条加，加一条答一条"为什么"
  }
}
```

## 改规则防锁死 SOP（远程/头铁场景必看）

```
1 先留退路：sudo systemctl start atd && echo "systemctl restart nftables-load" | sudo at now + 5 minutes
2 再改规则（nft add …或重载 conf）
3 验证连通（另开终端 ssh/新连接测试）
4 无误后撤销 at：sudo atrm <job id>
```

- 本机纯桌面+console 在手，锁死风险低，但流程留档以防未来远程化

## 变更固化纪律（Gentoo load/store 机制）

- 运行态改动（nft add）**重启即丢** → 测试 OK 后 `systemctl start nftables-store` 回存 rules-save
- 改 /etc/nftables.conf 属声明式另一路——两条路径别混用，选定 store 机制就全走它

## 交叉

- 规则三层/服务链详解 → net-网络/网络安全；端口暴露面对账 → net-网络/端口与负载
