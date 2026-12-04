# 项目目录

Linux 版沿用 Nova 跨平台组件的目录名，Fcitx 相关代码放在 `sources/` 和 `nova-ui/linux/`。

| 目录 | 内容 |
| --- | --- |
| `nova-ui/` | 跨平台候选布局、Rime 接口、主题和单元测试。Linux 的 Fcitx 候选窗渲染器与 Classic UI 补丁位于 `nova-ui/linux/`。 |
| `nova-lm/` | GPT-2 重排插件、librime 补丁与 Linux 构建配置。 |
| `nova-schema/` | Nova Rime 方案、Lua 处理器与随源词表。 |
| `librime/` | 固定版本的上游 librime Git 子模块。 |
| `plugins/` | 随输入方案分发的插件资源，目前包含自然码双拼键表。 |
| `sources/` | Fcitx 输入引擎、Rime 运行时与方案部署程序。 |
| `data/`、`resources/` | Fcitx 插件和输入法描述文件，以及品牌资源。 |
| `package/`、`scripts/` | 安装实现、构建脚本和词库转换工具。安装入口为 `scripts/install.sh`。 |
| `tests/` | Fcitx 端到端冒烟测试。 |

共享源码来自 [nova-macos 的 `189a5db` 提交](https://github.com/nova-ime/nova-macos/tree/189a5dba2676e959496fc9e4c7659256d2ff5049)。Linux 的模型线程和静态 ggml 适配保存在 `nova-lm/nova_lm.cc`。自然码键表的上游来源与授权见 [插件清单](../plugins/zrm/manifest.yaml)。

`scripts/sources.sh` 根据 Git 子模块的版本准备 `.deps/librime`，并在这份构建副本中应用 Nova 补丁和接入插件。`scripts/prepare-data.sh` 下载并校验模型和万象词库，再把编译后的词库、模型和主题组装到 `.build/nova-data`。
