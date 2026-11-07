# PAM  
  
路径：pam-授权管理/PAM  
定位：可插拔认证机制本体——授权程序与认证逻辑之间的协议层  
来源：实测 DIR:/etc/pam.d（41 份）；FILE:libpam（man 8 pam, man 5 pam.conf）  
验证：2026-10-25  
  
## 机制总览  
  
**授权程序**（链接 libpam.so 的 login/sddm/sshd/su/sudo…）调用 PAM API 触发认证；实际行为完全由 **/etc/pam.d/同名配置** 决定——程序自身不含认证逻辑。  
  
> 关键理解：一次有效触发后，"配置"的运行完全取决于配置行与 pam 模块代码，与授权程序无关。  
  
## 配置规则（每行四项）  
  
```  
type  control  module-path  module-arguments  
```  
  
| 项 | 说明 | 详见 |  
|---|---|---|  
| type | 四类阶段：auth / account / password / session | [四类阶段/](四类阶段/) |  
| control | 该行失败/成功对栈结果的影响 | [控制位/](控制位/) |  
| module-path | pam_*.so 动态库（/usr/lib*/security/） | [模块/](模块/) |  
| module-arguments | 模块参数（与 type 有对应关系） | 同上 |  
  
## 子节点  
  
- [四类阶段/](四类阶段/) — auth/account/password/session 语义与流转  
- [控制位/](控制位/) — required/requisite/sufficient/optional/substack/[value=action]  
- [模块/](模块/) — 模块理解框架、helper 机制、本机在用清单  
- 本机 41 份配置的组织与逐行拆解 → [../本机栈剖析/](../本机栈剖析/)  
  
## 调查方法  
  
- `man 5 pam.conf`（行格式权威）；`man 8 pam_<模块>` 逐模块手册  
- 语法检查：每行四项、模块文件存在性 `ls /usr/lib*/security/pam_*.so`  
