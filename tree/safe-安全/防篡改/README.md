# 防篡改  
  
路径：safe-安全/防篡改  
定位：文件完整性基线——aide 的部署、周期核对与**告警处置判定树**  
来源：实测 DIR:/var/lib/aide, /var/log/aide；TOOL:aide, qfile  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-26
再验证命令：equery list app-forensics/aide
再验证命令：ls -l /var/lib/aide

- 快照当时 aide 0.18.8 已装，基线已建：/var/lib/aide/ 有 `aide.db`（生效基线）+ `aide.db.new`（init 残留，可删）
- 核对日志：/var/log/aide/aide.log
  
## 每周核对 SOP  

```  
sudo aide --check | tee /tmp/aide-$(date +%F).txt  
grep -cE '^\S+:.*(added|removed|changed)' /tmp/aide-*.txt   # 差异计数  
find /usr -perm -4000 -newer /var/lib/aide/aide.db           # 免提权替代：基线后新增 setuid 探测（输出空=无新增）
```  
  
- 零差异 → 记录"本周净"即收工  
- 有差异 → 走下方判定树  
  
## 告警判定树（added/removed/changed 三分支）  
  
```  
added   → 是 setuid/属 root 的可执行？ ─ 是 → 🔴 红（应急响应，README 总纲）  
                                   └ 否 → qfile <路径>：无归属（不属于任何包）= 🟠 橙  
removed → 对照 emerge.log：近期卸载/清理过？ ─ 是 → 预期，闭环  
                                        └ 否 → 🟠 橙（谁删的？→ 行为审计）  
changed → 路径属哪个包：qfile <路径>  
        ├─ 属于包 X → grep X /var/log/emerge.log：告警窗口内有升级记录？  
        │    ├─ 是 → 预期变更（包升级），闭环  
        │    └─ 否 → 🔴 红（包文件被动过且非 portage 所为）  
        └─ 不属于任何包（如 /etc 自写配置）→ 检查修改时间与自己操作记录对账  
```  
  
关键心法：**先归因（包系统行为）再定性（攻击）**——90% 告警是升级噪声，但流程必须走完。  
  
## 基线重建 SOP（大升级后 / 半年）  
  
```  
sudo aide --init                          # 生成新 aide.db.new  
sudo mv /var/lib/aide/aide.db.new /var/lib/aide/aide.db  
# 前提：此刻系统可信（升级完、无未闭环告警）  
```  
  
## 首次部署 SOP（本机已完成，复盘留档）  
  
```  
emerge app-forensics/aide  
# 审 /etc/aide.conf 监控范围（建议：/etc /usr/bin /usr/sbin /boot /efi）  
sudo aide --init && sudo mv /var/lib/aide/aide.db.new /var/lib/aide/aide.db  
sudo aide --check  
```  
  
## 调优指引（误报太多时）  
  
- 排除高频合理变更路径（/var/log、/var/tmp 加 `!`）；日志类只监控属主/权限不监控内容哈希（`p+i+u+g` 而非默认全属性）  
- 哈希选择：sha256 足够（sha512 更慢无增益）  
  
## 交叉  
  
- 归因工具 qfile → pkg-软件信息/大小与归属；升级时间线 → /var/log/emerge.log；巡检节奏 → health/健康巡检  
