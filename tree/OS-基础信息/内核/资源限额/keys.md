subject: 资源限额
intent: 状态
alias: 文件描述符, fd, 打开文件数, 描述符上限, 同时打开文件, fd总数, file-max, 进程数上限
keys: file-nr, file-max, lsof, fs.file-max
route: 通用 sysctl 机制→OS-基础信息/内核/配置变量; 进程资源热点→health-系统健康/资源占用
scope: 本节点回答：文件描述符限额与用量实测（file-nr 三列判读、file-max 上限、lsof 全量口径、与 ulimit 的层级关系）
not: 通用 sysctl 读写机制（→ OS-基础信息/内核/配置变量）；进程资源热点（→ health-系统健康/资源占用）
