# 维护 Linux 移植目录

`ports.json` 是可供下载页读取的索引。`ports` 下每项对应一个发行版。无人维护时用 `unclaimed`，有人认领且正在准备安装包时用 `pending`，有可下载的安装包时用 `available`。

认领时填写 GitHub 维护者和已验证的架构。发布后在 `packages` 登记 `nova_version`、`architecture`、`download_url` 和 `sha256`。版本填写对应的星语正式版本号。下载地址为可公开访问的 HTTPS 直链。

预发布验收使用了 [Nova macOS 开发快照 `281a017`](https://github.com/nova-ime/nova-macos/tree/281a01722c4f273f15961357d7559ac1a36a1089)。发布前用正式 tag 重新同步方案、`nova_lm.cc` 和两份 librime 补丁，保留 Linux 的静态 ggml、加载线程回收和自然码键表覆盖，并复跑 Arch 验收。

## 更新 Arch 安装包

1. 从星语正式 tag 同步共享源码，更新 `upstream.json` 和 Nova 版本号。`upstream.json` 也记录用于同步校验器和测试插件的市场提交。
2. 在 GitHub Actions 手动运行 **Publish Arch Linux port** 并填写官方 tag。流程核对正式发布、源码提交和市场校验器，使用 Arch x86_64 构建。在独立容器以普通用户重验安装、输入、设置和市场插件后，发布安装包和 `SHA256SUMS`。
3. 从公开 Release 下载压缩包，比对校验文件，再运行 `python3 scripts/ports.py register-arch ARCHIVE DOWNLOAD_URL SHA256`。提交更新后的 `ports.json`。
4. 检查仓库默认分支上的索引和官网链接。
