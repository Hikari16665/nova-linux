# 项目目录

Linux 版沿用 Nova 跨平台组件的目录名，Fcitx 相关代码放在 `sources/` 和 `nova-ui/linux/`。

| 目录 | 内容 |
| --- | --- |
| `nova-ui/` | 跨平台候选布局、Rime 接口、主题和单元测试。Linux 的 Fcitx 候选窗渲染器与 Classic UI 补丁位于 `nova-ui/linux/`。 |
| `nova-lm/` | GPT-2 重排插件、librime 补丁与 Linux 构建配置。 |
| `nova-schema/` | Nova Rime 方案、Lua 处理器与随源词表。 |
| `librime/` | 固定版本的上游 librime Git 子模块。 |
| `plugins/` | 遵循 Nova 跨平台格式的内置插件。 |
| `settings/` | GTK 设置应用、插件管理和校验器。 |
| `sources/` | Fcitx 输入引擎、Rime 运行时与方案部署程序。 |
| `data/`、`resources/` | Fcitx 插件和输入法描述文件，以及品牌资源。 |
| `package/`、`scripts/` | 安装实现、构建脚本和词库转换工具。安装入口为 `scripts/install.sh`。 |
| `tests/` | Fcitx 端到端冒烟测试。 |

共享源码来自 [nova-macos 的 `189a5db` 提交](https://github.com/nova-ime/nova-macos/tree/189a5dba2676e959496fc9e4c7659256d2ff5049)。Linux 的模型线程和静态 ggml 适配保存在 `nova-lm/nova_lm.cc`。自然码键表的上游来源与授权见 [插件清单](../plugins/zrm/manifest.yaml)。

`scripts/sources.sh` 根据 Git 子模块的版本准备 `.deps/librime`，并在这份构建副本中应用 Nova 补丁和接入插件。`scripts/prepare-data.sh` 下载并校验模型和万象词库，再把编译后的词库、模型和主题组装到 `.build/nova-data`。

## 持续集成与依赖更新

推送到 `nova` 或向该分支发起 PR 时，GitHub Actions 会在 Arch Linux、Ubuntu 26.04 LTS 和 Debian 13 的 x86_64 容器里构建，运行界面单元测试、Fcitx 与 IBus 冒烟测试，并验证安装和升级。也可在 Actions 页面手动运行 CI。

Dependabot 每周检查 GitHub Actions，每月检查 `librime` 子模块。合并子模块更新时，同步修改 `scripts/sources.sh` 中供源码压缩包使用的版本。脚本中固定的其他源码版本和模型、词库下载地址由维护者根据构建测试更新。

从默认分支手动运行 **Publish prerelease**，并传入 `vX.Y.Z-rc.N`。流程先构建三个安装包，再用各系统的运行环境解压、安装并重跑 IBus 上屏和系统 Rime 共存测试。全数通过后上传安装包与 `SHA256SUMS`，并将 GitHub Release 标记为预发行。对应的本地打包入口是 `scripts/package-release.sh`。
