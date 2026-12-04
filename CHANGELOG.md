# 更新记录

## v0.2.0-rc.1

- 收录与其他平台共享的候选窗、模型插件和输入方案源码，并使用固定的 librime 子模块。
- 增加 Arch Linux CI，以及安装升级、IBus 上屏和系统 Rime 共存检查。
- 安装器按构建内容识别版本，支持换目录后重复安装和切换候选窗。
- 补充 KDE、GNOME、Firefox 和 Minecraft 的输入法连接说明。
- 提供 Arch Linux、Ubuntu 26.04 LTS 和 Debian 13 的 x86_64 安装包。Arch 包包含 Nova 彩色候选窗，Ubuntu 和 Debian 包使用 Fcitx 5 普通候选窗。

## v0.1.0

- 提供面向 Arch 系 x86_64 和 Fcitx 5 的 Linux 源码构建。
- 支持全拼、自然码双拼和本地 GPT‑2 整句重排。
- 支持在 KDE Wayland 下显示彩色分块候选窗，通过键盘或鼠标逐块改词。
- 支持用户级安装和升级，提供隔离的 Fcitx 5 验证脚本。
