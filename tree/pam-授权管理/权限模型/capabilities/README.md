# capabilities  
  
路径：pam-授权管理/权限模型/capabilities  
定位：把 root 大权拆成可单独授予的细粒度能力——setuid 的现代替代  
来源：实测 TOOL:getcap, setcap；FILE:/etc/security/capability.conf, man 7 capabilities  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
```  
/usr/bin/ping = cap_net_admin,cap_net_raw=p    # 非 setuid、仅网络能力——良好实践样本  
```  
  
- capability.conf 存在（/etc/security/，pam_cap 用，本机未在栈中启用）  
  
## 通用知识  
  
- **能力示例**：cap_net_raw（原始套接字）、cap_net_admin（改网络配置）、cap_sys_time（改时钟）、cap_dac_override（越 DAC）、cap_sys_admin（大杂烩≈半个 root）  
- **附加集标记**：=p（ permitted，执行时生效）、=ep、=ei（继承）  
- 三集模型：permitted / inheritable / effective——文件能力位串含义见 man 7  
- 授予：`setcap cap_net_raw+ep <bin>`；回收：`setcap -r`；审计：`getcap -r / 2>/dev/null`  
  
## 与 setuid 对比  
  
| | setuid root | capabilities |  
|---|---|---|  
| 授权粒度 | 全部 root 权力 | 单项能力 |  
| 攻击面 | 二进制漏洞=全权沦陷 | 漏洞只能用该能力作恶 |  
| 典型 | passwd（须写 shadow） | ping（只须 raw socket） |  
  
## 交叉  
  
- 内核能力全集 → OS-基础信息/内核/安全/访问控制；bpf LSM 亦在活动列表（bootup/03-内核阶段/安全管理）  
