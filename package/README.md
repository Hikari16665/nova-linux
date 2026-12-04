# Nova 星语 Linux 安装包

选择与你的系统匹配的 x86_64 安装包。模型、词库及编译好的输入法都已随包分发。CPU 需支持 AVX2。

| 安装包标识 | 系统 | 候选窗 |
| --- | --- | --- |
| `arch-x86_64` | Arch Linux | Nova 彩色候选窗 |
| `ubuntu-26.04-x86_64` | Ubuntu 26.04 LTS | Fcitx 5 普通候选窗 |
| `debian-13-x86_64` | Debian 13 | Fcitx 5 普通候选窗 |

三个安装包都支持全拼、自然码双拼、Shift 中英文切换和本地 GPT-2 整句重排。

## 依赖

Arch Linux

```bash
sudo pacman -S --needed fcitx5 python leveldb marisa opencc yaml-cpp \
  cairo pango gdk-pixbuf2 librsvg yoga libxcb xcb-util xcb-util-wm wayland
```

Ubuntu 26.04 LTS

```bash
sudo apt install fcitx5 python3 libleveldb1d libmarisa1 libopencc1.1 libyaml-cpp0.8
```

Debian 13

```bash
sudo apt install fcitx5 python3 libleveldb1d libmarisa0 libopencc1.1 libyaml-cpp0.8
```

使用「Nova 星语设置」时，Arch 另装 `gtk4 python-gobject shared-mime-info`，Ubuntu 和 Debian 另装 `gir1.2-gtk-4.0 python3-gi shared-mime-info`。

## 安装和升级

下载 [GitHub Releases](https://github.com/Hikari16665/nova-linux/releases) 的匹配安装包和 `SHA256SUMS`。在两个文件所在目录校验已下载的包，然后解压。

```bash
sha256sum --ignore-missing -c SHA256SUMS
tar -xzf nova-linux-版本-系统-x86_64.tar.gz
```

进入解压出的目录，以普通用户运行 `./install.sh`。完成后重载 Fcitx 5，在输入法列表中添加「Nova 星语（全拼）」或「Nova 星语（自然码）」。应用菜单和 Fcitx 输入法菜单提供「Nova 星语设置」，可切换打法和管理插件。升级时用新版安装包重复同一流程。KDE Wayland 用户可以在系统设置的「虚拟键盘」中切到「无」，应用后再切回 Fcitx 5。包内的 `docs/compatibility.md` 说明了不同桌面和应用的使用方式。

Arch 用户可以用 `./install.sh --standard-panel` 切换到 Fcitx 5 普通候选窗。若已有自己维护的 Classic UI 插件配置，也可以用该模式安装。

## 来源与许可

本项目使用 GPL-3.0。对应源码位于 [nova-linux GitHub 仓库](https://github.com/Hikari16665/nova-linux)，版本见包内 `VERSION`，依赖源码修订记录在该版本的 `scripts/sources.sh` 与 `.gitmodules`。静态依赖和 Fcitx 5 候选窗的上游声明见 `licenses/`。

GPT-2 模型和字表来自 [Nova 模型 v1](https://github.com/nova-ime/nova-model/releases/tag/v1)，上游以 GPL-3.0 发布。校验值见 `licenses/nova-model-SHA256SUMS`。随包词库从 [万象拼音 v18.1.8](https://github.com/amzxyz/rime-wanxiang/releases/tag/v18.1.8) 转换并编译，万象词库采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。转换工具在源码的 `scripts/wanxiang/`。随包插件的来源与授权见 `docs/plugins.md`。共享方案、候选窗主题和品牌资源来自 [Nova 星语](https://github.com/nova-ime/nova-macos)。
