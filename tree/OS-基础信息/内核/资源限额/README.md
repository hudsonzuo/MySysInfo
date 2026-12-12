# 资源限额

路径：OS-基础信息/内核/资源限额
定位：文件描述符的系统级限额与用量（file-nr / file-max / lsof 口径）
来源：实测 TOOL:cat, sysctl, lsof, wc；FILE:/proc/sys/fs/file-nr
验证：2026-12-11

## 历史实测（快照，勿作现状）
快照日期：2026-12-11

| 项 | 实测 | 判读 |
|---|---|---|
| file-nr | `cat /proc/sys/fs/file-nr` → `11586 0 9223372036854775807` | 三列=已分配/已释放未用/上限；已分配 11586 个 |
| file-max | `cat /proc/sys/fs/file-max` → 9223372036854775807 | 内核 6.18 起≈无上限（按内存推大的默认） |
| 用量率 | 11586 / 9.2e18 ≈ 0% | 无压力 |

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| fd 总用量与上限 | `cat /proc/sys/fs/file-nr` | 一行三列全给；比 sysctl 点键更稳 |
| 上限单独读 | `sysctl fs.file-max` | 等价 /proc/sys/fs/file-max |
| 进程级打开文件 | `lsof -n | wc -l` | 全量扫描慢（秒级）；普通用户看不见他人进程→数值是下界 |
| 单进程上限 | `cat /proc/self/limits` | Max open files 行；shell 的 ulimit -n 是同一层的会话值 |

```
cat /proc/sys/fs/file-nr
sysctl fs.file-max
lsof -n | wc -l
```

## 判定示例

- "打开的文件描述符总数" → file-nr 第一列（系统已分配口径）；lsof 口径是"可见进程打开文件"，两者数值不可混用；**进程数（ps 计数）与 fd 总数是不同维度——问 fd 必用 file-nr 或 lsof，禁以进程数作答**
- "fs.file-max 是多少" → file-nr 第三列或 sysctl fs.file-max 直读

## 交叉

- sysctl 通用读写与持久化 → OS-基础信息/内核/配置变量；资源热点定位 → health-系统健康/资源占用

