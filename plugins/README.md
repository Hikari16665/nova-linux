# Nova 插件

随包分发的双拼、形码、键位和拼写规则来自 [Nova macOS](https://github.com/nova-ime/nova-macos/tree/189a5dba2676e959496fc9e4c7659256d2ff5049/plugins)。另有的辅助码表来自 [Nova 插件仓库](https://github.com/nova-ime/nova-plugins/tree/7287823eb4582c388a5303e2c0b2f47e19514775/plugins)。各插件的作者、数据来源、许可及文件校验值见各自的 `manifest.yaml`。

Linux 使用上游的 `manifest.yaml` 和数据文件格式。可在「Nova 星语设置 → 插件」导入 `.novaplugin`、ZIP 文件或已解压的目录。双拼、形码、辅助码、词库、主题、键位、短语和拼写规则均可导入。校验器 `settings/novaplugin.py` 来自同一版本的 [Nova macOS](https://github.com/nova-ime/nova-macos/blob/189a5dba2676e959496fc9e4c7659256d2ff5049/scripts/novaplugin.py)。

同 ID、同类型的已导入插件优先于内置插件。正在使用的打法、辅助码和主题需要先切换才能停用或移除。Lua 钩子与第三方模型当前未接入 Linux 插件加载器。

升级时，已安装的旧版辅助码表会迁移到 `codes.tsv`，正在使用的辅助码会重新编译。已选用或手动启用的旧内置插件退出随包清单后，会保留为用户插件。新版随包只提供核心插件，其余可从 [Nova 插件市场](https://github.com/nova-ime/nova-plugins) 获取。
