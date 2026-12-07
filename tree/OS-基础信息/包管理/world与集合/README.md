# world 与集合  
  
路径：OS基础信息/包管理/world与集合  
来源：实测 FILE:/var/lib/portage/world（120 行）  
验证：2026-10-25  
  
## 语义  
  
- world 文件 = **显式安装**的原子包清单（依赖树不入档）；emerge 默认 --select 记入，`--oneshot(-1)` 不记  
- 集合关系：**@world = @system + @selected**；@system = @profile（profile 的 packages 统领，新版 portage 另含 @kernel/@bootloader）；@selected = world 文件 + /etc/portage/sets/ 自定义集  
- --depclean 只删"不在任何集合且无人依赖"的包；显式移除记录用 `emerge --deselect`  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- world 120 行，剖面：ML/编译链（rust、nvidia-cuda-toolkit、typescript、gopls、uv）、取证全家（aide/chkrootkit/lynis/volatility3/yara）、中文输入（fcitx 全套）、编辑器（vim/neovim/nano 并存）、浏览器（firefox/microsoft-edge）  
- **引导/内核组件全在 world**（显式管理，非依赖引入）：gentoo-kernel、installkernel、shim、mokutil、efibootmgr、intel-microcode、modprobed-db——与 OS/引导器、OS/内核 的双轨现状互相印证  
- /etc/portage/sets/ 不存在 → 无自定义集合，@selected = world 文件  
  
## 通用知识  
  
- 自定义集：/etc/portage/sets/<name>.conf，可用 @world 等既有集合作成员；`emerge @name` 直呼  
- 判定"某包为何在系统中"：equery depends 反查（查询面 → pkg-软件信息）  
