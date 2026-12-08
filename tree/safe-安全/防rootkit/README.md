# 防 rootkit  
  
路径：safe-安全/防rootkit  
定位：特征码扫描——chkrootkit 定时扫描、**告警处置 SOP**、已知局限（补盲 → 行为审计/）  
来源：实测 TOOL:systemctl, journalctl, chkrootkit  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-26
再验证命令：equery list app-forensics/chkrootkit
再验证命令：systemctl list-timers chkrootkit.timer
再验证命令：journalctl -u chkrootkit.service --since -1w --no-pager

- 快照当时 chkrootkit 0.58b 已装；timer 每日自动（触发时间以再验证为准）
- rkhunter 未装（同族，重叠暂不引入）
  
## 每日自动结果的核对 SOP（每周看一眼即可）  
  
```  
journalctl -u chkrootkit.service --since -1w --no-pager | grep -iE 'infected|vulnerable'  
# 输出空 = 一周净；有输出 → 走下方处置  
```  
  
## INFECTED 告警处置 SOP（勿慌，先排误报）  
  
```  
1 定位条目   journalctl -u chkrootkit --since -1w | grep -B2 -A2 -i infected  
2 误报三查（chkrootkit 已知误报模式不少）：  
   a. 涉及文件归属：qfile <路径> —— 属正常包？  
   b. bindshell 检测惯误报：报 33535 端口？本机 ss -tlnp | grep 33535 无进程即误报  
   c. 时间对照：告警文件 mtime 与 emerge.log 升级时间吻合 → 预期  
3 交叉验证   sudo aide --check（→ 防篡改/）同路径是否也报  
4 仍不可解释 → 🔴 红，走 README 总纲应急响应  
```  
  
## 手动全量核查 SOP（红/橙事件时）  
  
```  
sudo chkrootkit 2>&1 | grep -vE 'nothing found|no suspect'   # 只看异常行  
```  
  
## 定时频率调整  
  
- 修改触发时间：`systemctl edit chkrootkit.timer`（OnCalendar 覆写）——本机每日已合理，无需动  
  
## 局限与升级路线（重要通用知识）  
  
- 特征码滞后：**无文件（fileless）/内存驻留型**检测有限 → 行为审计/ 三件套补盲  
- 深度路线：内存取证（volatility）属事件响应级工具，平日不备，红事件时再取  
  
## 交叉  
  
- 交叉验证 → 防篡改/；行为补盲 → 行为审计/；应急总流程 → README  
