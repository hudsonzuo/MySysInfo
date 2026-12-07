# 掩码与许可  
  
路径：OS基础信息/包管理/掩码与许可  
来源：实测 DIR:/etc/portage/package.accept_keywords|package.license|package.mask  
验证：2026-10-25  
  
## 三道闸门  
  
| 闸门 | 文件 | 语义 |  
|---|---|---|  
| KEYWORDS | package.accept_keywords | 逐包放行 `~amd64` 测试分支（本机全局 ACCEPT_KEYWORDS=amd64 稳定） |  
| mask | package.mask / package.unmask | 强制禁用/解禁；上游 profiles/package.mask 是仓库侧屏蔽（移除中/漏洞/licence 变更） |  
| LICENSE | package.license | 许可证白名单，未列入的需交互确认或拒绝 |  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- **accept_keywords**（3 文件，全部 ~amd64）：  
  - apps：neovim/luv、terraform、rustup、shellcheck、**haskell 全家**（dev-haskell/*、ghc、cablo…共 20+ 行）  
  - cuda.conf：dev-util/nvidia-cuda-toolkit  
  - ollama：sci-ml/*（ollama/ggml/pytorch/caffe2）+ cudnn/cutlass/cpuinfo/pocketfft——本机 ML 栈整体走测试分支  
- **license**（5 文件：apps/desktop/kernel/nvidia/security）：nvidia-drivers=NVIDIA-2025、cuda=NVIDIA-CUDA、cudnn=NVIDIA-cuDNN、linux-firmware=linux-fw-redistributable、intel-microcode=intel-ucode、unrar=unRAR、ramspeed=Alasir——专有固件/软件常规放行清单  
- **package.mask：空**（无任何主动禁用项）  
  
## 通用知识  
  
- 稳定/测试判定链：ebuild KEYWORDS 含 amd64 → 稳定可用；只含 ~amd64 → 需逐包 accept_keywords  
- keyword 放行只影响"能不能装"，不影响 world 记录语义（见 world与集合）  
- 仓库 mask 的解除（package.unmask）需自行承担上游屏蔽原因的风险  
