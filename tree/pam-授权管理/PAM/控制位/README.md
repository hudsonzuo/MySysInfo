# 控制位  
  
路径：pam-授权管理/PAM/控制位  
定位：control 字段——单行成败如何汇成整栈结论  
来源：FILE:man 5 pam.conf（Linux-PAM control 语法）  
验证：2026-10-25  
  
## 简单词  
  
| control | 行失败时 | 行成功时 |  
|---|---|---|  
| required | **记录失败，继续走完本栈**，最终拒 | 不一定通过（看全栈） |  
| requisite | **立即拒绝**，不再走后续行 | 同 required |  
| sufficient | 忽略，继续 | **立即通过本栈**（若之前无 required 失败） |  
| optional | 不影响成败（常为副作用行） | 同左 |  
| substack | 整组嵌套，组内独立汇总结论（失败不波及外栈行） | 同左 |  
  
## 精细词 `[value=action …]`  
  
按模块返回值逐一定向，例（system-auth 实测行）：  
  
```  
auth [success=1 new_authtok_reqd=1 ignore=ignore default=bad] pam_unix.so nullok try_first_pass  
```  
  
- `success=1`：成功 → **跳过下一行**（那行是 authfail 收尾）  
- `new_authtok_reqd=1`：需要新令牌 → 跳一行继续  
- `default=bad`：其余返回值按 bad 计（记录失败但不中断）  
- action 取值：ignore / bad / die / ok / done / N（跳 N 行） / reset  
  
## 阅读心法  
  
1. 先看 type 分段，逐段独立汇总  
2. required=「攒着算总账」，requisite=「当场出局」，sufficient=「一票通过」  
3. 排错时对照模块**实际返回值**（man pam_unix 的 RETURN VALUES）预演走栈  
  
## 交叉  
  
- 实战走栈演示 → ../本机栈剖析/system-auth逐行.md；模块返回值 → 模块/  
