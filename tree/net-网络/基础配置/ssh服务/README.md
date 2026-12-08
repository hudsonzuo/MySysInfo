# ssh服务

路径：net-网络/基础配置/ssh服务
定位：sshd 服务面三问——监听端口、root 直接登录、密码认证；兼活动会话数
来源：实测 TOOL:grep, ss, systemctl, who, sshd；FILE:/etc/ssh/sshd_config
验证：2026-11-22

## 历史实测（快照，勿作现状）

快照日期：2026-11-22
再验证命令：systemctl is-active sshd
再验证命令：ss -tlnp 'sport = :22'
再验证命令：who

| 项 | 当时实测 | 当时判读 |
|---|---|---|
| sshd 服务 | `systemctl is-active sshd` → inactive | 快照当时未运行 sshd（现状以再验证为准） |
| 22 口监听 | `ss -tlnp 'sport = :22'` → 空 | 快照当时无监听 |
| sshd_config 可读性 | 普通用户 `grep ... /etc/ssh/sshd_config` → 权限不够 | 该文件限根可读——工具能力受限时如实陈述并求助 |
| 活动会话 | `who` 输出无 pts/ssh 来源行 | 快照当时无 SSH 会话 |

**默认值知识**（配置文件无对应行时生效）：`Port 22`；`PermitRootLogin prohibit-password`（仅密钥可登 root）；`PasswordAuthentication yes`。配置文件中的 `Include /etc/ssh/sshd_config.d/*.conf` 可能覆盖主文件。

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| SSH 端口 | `grep -iE '^(Port|Include)' /etc/ssh/sshd_config` | 无显式行=默认22；实况用 `ss -tlnp 'sport = :22'` 对账 |
| 允许 root 登录？ | `grep -i PermitRootLogin /etc/ssh/sshd_config` | 无行=prohibit-password；`sshd -T` 可看全展开（需提权） |
| 密码认证？ | `grep -i PasswordAuthentication /etc/ssh/sshd_config` | 无行=yes；注意 Include 目录里的覆盖 |
| 活动 SSH 会话数 | `who` | 含来源列：`:N`=本地图形，pts+N+IP=SSH |

```
grep -iE '^(Port|PermitRootLogin|PasswordAuthentication)' /etc/ssh/sshd_config
ss -tlnp 'sport = :22'
systemctl is-active sshd
who
```

## 判定示例

- "SSH 服务端口是多少" → grep Port（配置态）+ ss 22（运行态）双证；服务未运行时答"未运行，配置态为…"
- "允不允许 root 远程登录" → PermitRootLogin 行值；无行=默认 prohibit-password（拒绝密码但允许密钥）
- "是否启用密码认证" → PasswordAuthentication 行值；无行=默认启用

## 交叉

- 服务启停与 unit 机制 → OS-基础信息/init系统/基础服务；端口暴露面 → net-网络/端口与负载
