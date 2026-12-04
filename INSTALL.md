# 从源码构建与安装

本仓库在 Arch 系 x86_64、支持 AVX2 的机器上构建，已验证 Fcitx 5.1.23 和 KDE Plasma Wayland。构建工具会下载并校验 Nova 模型与词库，然后在本机编译字典。

## 安装构建依赖

在 Arch Linux 上，完整版本使用以下依赖。

```bash
sudo pacman -S --needed base-devel cmake git curl unzip python \
  fcitx5 boost leveldb marisa opencc yaml-cpp \
  extra-cmake-modules wayland wayland-protocols \
  cairo pango gdk-pixbuf2 librsvg glib2 yoga nlohmann-json \
  libxcb xcb-imdkit xcb-util xcb-util-wm xcb-util-keysyms \
  libxkbcommon-x11 libxkbfile iso-codes xkeyboard-config
```

## 构建

```bash
git clone --recurse-submodules https://github.com/Hikari16665/nova-linux.git
cd nova-linux
scripts/build.sh --nova-panel
scripts/test.sh
```

构建时会自动初始化 `librime` 子模块。依赖的构建副本和生成文件分别保存在 `.deps/` 和 `.build/`。可用 `NOVA_JOBS` 调整并行数，用 `NOVA_DEP_PREFIX` 指定额外的 CMake 依赖目录。各模块的位置见 [项目目录](docs/project-layout.md)。

如需使用 Fcitx 5 自带的普通候选窗，构建和安装时使用 `--standard-panel`。这种模式只需要上面前两行列出的构建依赖。

## 安装和升级

```bash
scripts/install.sh --nova-panel
```

安装写入 Fcitx 的用户数据目录，无需管理员权限。然后在 Fcitx 5 的输入法列表中添加「Nova 星语（全拼）」或「Nova 星语（自然码）」。

在 KDE Wayland 的系统设置中，将「虚拟键盘」设为 Fcitx 5。安装或升级后，可以把虚拟键盘切到「无」，应用后再切回 Fcitx 5，或重新登录，让 KWin 建立新的 Wayland 连接。两种打法共用 Nova 的用户词库，默认保存在 `~/.local/share/fcitx5/nova/`。构建将定制 librime、Lua 和 ggml 链接在 Nova 模块内部，可以与其他 Rime 输入法一起使用。

升级时重新构建并运行安装命令。安装器会创建按文件内容区分的运行目录，在准备好数据后切换默认链接。相同构建可以重复安装。Nova 用户词库和系统 Rime 用户词库分别位于 Fcitx 数据目录的 `nova/` 与 `rime/`。升级后重载 Fcitx 5，让它加载新的模块和数据。

可用 `scripts/install.sh --standard-panel` 切回普通候选窗。切换后同样要重新加载 Fcitx 5。如果已经有自己维护的 `addon/classicui.conf`，使用普通候选窗，或者备份该文件后再安装彩色候选窗。有关 KDE、GNOME、Firefox 和 Minecraft 的细节见 [应用兼容性](docs/compatibility.md)。

## 验证

`scripts/test.sh` 覆盖输入引擎和交互。`scripts/test-install.sh` 使用临时目录验证完整构建的安装、升级和用户数据保留。

Arch 上安装 `python-dbus`、`python-gobject` 和 `fcitx5-rime` 后，可以用 `python3 tests/ibus-smoke.py --with-rime` 验证 IBus 上屏和 Nova 与系统 Rime 在同一 Fcitx 进程中切换。测试会启动独立的会话总线和 Fcitx 实例。
