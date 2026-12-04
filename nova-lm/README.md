# nova-lm

`nova_lm_filter` 用 GPT-2 对候选句进行重排并标记可能有歧义的词块。方案开关和参数位于 [nova.schema.yaml](../nova-schema/nova.schema.yaml)。

Linux 构建将插件和 ggml CPU 后端链接进 Nova 输入引擎。构建脚本从 [nova-model v1](https://github.com/nova-ime/nova-model/releases/tag/v1) 下载并校验 `gpt2.gguf` 和 `charmap.tsv`，将两者放在共享方案目录的 `nova_lm/` 下。用户也可以在 Rime 用户目录的 `nova_lm/` 下放置模型文件。
