# MySysInfo 介绍和使用

MySysInfo 是一个基于本地模型运行的agent程序，功能是：回答用户的关于当前运行的Linux操作系统的系统信息方面的提问。


## 硬件建议配置
 - 独立显卡，显存12G
 - 内存，15G
 - 
## 软件环境
 - OS：当前支持gentoo linux，其他发行版需要用户自己更新tree知识库
 - 依赖：ollama.service 处于运行状态，systemctl status ollama.service检查
 - 依赖：安装requirements.txt中的python依赖。
## 启动
  python3 MySysInfo.py
  
## MySysInfo 提问的文字
- 输入内容应属于：这台电脑系统运行配置和运行状态方面的问题或者调查需求。
- 单次对话尽量只涉及一个问题或者一条需求。
- 本次对话，不继承上一轮的语境。

