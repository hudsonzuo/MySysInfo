# 端口与负载  
  
路径：net-网络/端口与负载  
定位：本机对外暴露面（监听/连接/扫描）与协议负载读数——网络侧"资源占用"  
来源：实测 TOOL:ss, nmap, nstat, ip, netstat；FILE:/etc/services  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-26
  
### socket 全景（ss -s）  
  
| 类 | 数量 | 说明 |  
|---|---|---|  
| 总 socket | 854 | 含文件描述符类 |  
| TCP | 9（**estab 8**，timewait 0，closed 0） | 全 IPv4，IPv6=0 |  
| UDP | 1 | DHCP 客户端口（68→67，wlo1 上） |  
| 监听 | 仅 `127.0.0.1:11434`（ollama） | 回环绑定，外部不可达 ✓ |  
  
外联 established 全为 443（https），如 34.107.243.93 / 39.106.105.100 / 111.62.185.151——桌面浏览/云服务流量，无异常外联端口。  
  
### 协议计数器（nstat，开机 2 天累计）  
  
| 计数器 | 值 | 判读 |  
|---|---|---|  
| TcpInSegs / TcpOutSegs | 300580 / 315776 | 收发段数 |  
| TcpRetransSegs | 822 | **重传率 ≈ 0.26%**（822/315776）——WiFi 环境下健康（>1~2% 才追） |  
| TcpExtTCPTimeouts | 337 | 超时重传次数，量级正常 |  
| TcpExtListenDrops | 0 | 监听队列零丢弃 ✓ |  
  
- 端口号↔服务名对照库：/etc/services（本机 1196 行，`getent services 443`）  
  
## 工具三角  
  
| 问题 | 工具 | 要点 |  
|---|---|---|  
| 本机监听什么 | `ss -tlnp` | **-p 看进程**；`0.0.0.0`/`*`=对外，`127.0.0.1`=仅本机 |  
| 连接着谁 | `ss -tun state established` | `-i` 加看 rtt/cwnd（每连接质量） |  
| 外部看开了什么 | `nmap` | -sT 全连 / -sS 半开 / -sU UDP / -sV 探版本；从**网关侧**扫本机才真（预期全闭） |  
| 流量统计 | `nstat` / `ip -s link` | 计数器走势=数据面证据 |  
  
## TCP 状态诊断（通用知识）

| 状态大量出现 | 含义 | 处置 |  
|---|---|---|  
| TIME-WAIT | 主动关闭方正常等待（60s） | 短连接风暴的特征；量大才调优 |  
| **CLOSE-WAIT 堆积** | **对端已关、本端应用不 close()** | 应用 bug，查持有着进程 |  
| SYN-RECV 泛滥 | 半连接洪水（SYN flood） | 防火墙限速（→ 网络安全/） |  

### 连接计数与 conntrack（2026-11-22 实测）

- 连接总数/TIME_WAIT 计数：`ss -s`（汇总行含 estab/closed/timewait 计数）；逐条口径 `ss -t state timewait`、`ss -tun state established`
- conntrack 表：`cat /proc/sys/net/netfilter/nf_conntrack_count` → **123**；`cat /proc/sys/net/netfilter/nf_conntrack_max` → **262144**（用量率 <0.1%）
- 注意：sysctl 的 net.netfilter 点键形式在本机报"没有那个文件"，**须用 /proc 文件路径口径**（如上两条 cat）

```
ss -s
ss -t state timewait
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

## 排错场景  
  
1. **"服务外面连不上"**：ss 看绑定地址（127.0.0.1 陷阱 #1）→ nftables 入站规则（→ 网络安全/）→ 网关侧 nmap 复核  
2. **"网络慢"**：nstat 重传率 → `ss -ti` 看单连接 rtt/cwnd → 无线信号（→ 基础配置/无线/）  
3. **"这端口谁开的"**：`ss -tlnp 'sport = :11434'` → 进程 → `systemctl status <pid>` 回溯 unit（→ bootup/05-init阶段/unit编排）  
  
## 判定示例  
  
- "本机开了什么口" → 本节点监听面；"流量异常/被连了" → 本节点计数器 + established 对账  
  
## 交叉  
  
- 防火墙 → 网络安全/；服务 enable 面 → bootup/05-init阶段/unit编排；系统资源侧 → health-系统健康/资源占用  
