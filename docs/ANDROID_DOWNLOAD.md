# Android 轻量版

[返回首页](../README.md) · [完整离线版](ANDROID_SINGLE.md) · [下载本次发布](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)

**只安装一个应用。** 在能稳定访问 GitHub 的设备上，用轻量版可以省去手动合并大文件的步骤。如果手机首次打开时就需要断网，请选[完整离线版](ANDROID_SINGLE.md)。

| 选择 | 轻量版 | 完整离线版 |
| --- | --- | --- |
| 下载的应用 | `Wingless-Android-download.apk`，约 126 MB | `Wingless-Android-offline.apk`，约 3.78 GB |
| 游戏数据 | 首次确认后自动下载约 3.66 GB | 已在安装包内 |
| 安装前建议可用空间 | 至少 5 GB | 下载之前至少 13 GB，已保存 APK 后至少 9 GB |
| 首次进入标题后 | 可断网 | 可断网 |
| 权限 | 仅联网，使用应用私有目录 | 不申请联网或存储权限 |

两种包均包含 ARM64 和 x86_64 代码，需要 Android 7.0 及以上的 64 位系统和 OpenGL ES 3。安装包大小有别，最终使用相同的 7,436 份运行数据，图像尺寸、剧情、对白、配音、影片和演出一致。相对桌面原版，部分音画经过有损压缩。

## 手机上如何操作

1. 从[发布页](https://github.com/AlbireoSaya/ORETUBA_Remastered/releases/tag/beta1-preview2)下载轻量 APK，点开后按系统提示安装。只应临时允许来自可信来源的安装，完成后关掉这项临时权限。
2. 打开应用，建议使用稳定的 Wi-Fi。确认流量提示，点一次「下载并安装 3.66 GB」。应用会按顺序下载 14 段、校验并导入，最后自动进入标题。保持游戏在前台，无需选文件或安装另一个 APK。
3. 网络中断或切到后台后，回到游戏点「继续安装」「继续」或「重试」。已提交的部分会保留，当前一段支持从上次已写入的位置继续。若最后复核发现早先写入的文件损坏，可能需要从出错段起重新下载多个分段。下载前会检查剩余空间，空间不足时可移走其他文件后重试。请勿清除应用数据。
4. 新配置默认使用 R18 模式。本游戏仅供符合当地年龄要求的玩家使用。需要全年龄模式时，在开始游戏或读取存档前到「系统设置 → 存档与进度 → 内容分级」切换。

**两个 APK 选择一个即可。** 两者都是测试签名的预览版，包名 `org.wingless.remastered.offline.preview`，版本码 3。它们不能并排安装。已有版本码 2 的玩家可使用相同签名的版本直接覆盖更新。不同系统可能拒绝同版本号重复安装，建议一开始就选好版本。卸载或清除数据可能同时删除进度。

若一直连不上 GitHub 或提示数据异常，请保留存档，优先尝试完整离线包。请核对包名与签名。切换到离线包后，手机可能仍保留以前安装的数据，请勿为腾空间而直接清除应用数据。

## 电脑端合并完整 APK

当单文件下载不稳定时，电脑可以下载发布页的 `Wingless-Android-offline.apk.001` 至 `.015`，把它们放在同一个文件夹。轻量版玩家无需手动下载这些附件。第 1 段包含应用本体，其余 14 段包含运行数据。分段文件无法单独安装。

在 Android 源码分支根目录运行以下命令。安装前请在发布页独立核对整包 SHA-256。

```sh
python -B tools/android_delivery.py --join ./parts --output ./Wingless-Android-offline.apk --expected-sha256 4079818ff709a3d4b208155bd083721531f631328c62746e11d955cf64163b2f
```

工具验证完整文件后才会生成指定 APK，拒绝覆盖已有文件。只把合并完成的单个 APK 传到手机。

## 为后续发布重新构建

1. 按[离线包构建说明](ANDROID_SINGLE.md)生成签名 APK，核对证书、版本、资源和整包摘要。保管好签名密钥。正式更新需要递增版本码并沿用同一正式签名。
2. 使用同一源码、原始输入、Android 工具链、Godot 4.7.2 stable 和同一套原生库。将 Android Build Tools 中的 `aapt`、`apksigner` 和 `zipalign` 加入 PATH。以下示例复用上一步的预览签名。`PIN` 是已核对的完整 APK 摘要，`TAG` 指向将要发布的版本，采用字母、数字、点、短横线或下划线组成的标签。

```sh
OFFLINE=private/Wingless-preview.apk
TAG=beta1-preview2
PIN=$(sha256sum "$OFFLINE" | cut -d" " -f1)
python3.14 -B tools/android_delivery.py --split "$OFFLINE" --tag "$TAG" \
  --expected-sha256 "$PIN" --output ./parts
python3.14 -B tools/android_download.py --offline "$OFFLINE" --tag "$TAG" \
  --expected-sha256 "$PIN" --video-libs private/mp4 \
  --debug-keystore private/preview.jks --output Wingless-Android-download.apk
```

正式签名时应将预览参数替换为 `--keystore "$RELEASE_KEYSTORE" --alias "$RELEASE_ALIAS"`，与完整包使用同一证书。示例的摘要从本次自行签名的可信产物计算，第三方下载的安装包须与发布方独立提供的摘要核对。

3. 把轻量 APK、所有连续的分段和校验表放到同一个 GitHub Release。下载来源固定为本项目的公开 Release，重定向限 GitHub 资源服务器。分段一旦发布，请保持文件名与内容不变。改动时使用新标签并重建客户端。
4. 运行 `tools/test_android_delivery.py`、`tools/test_android_part_install.py`、`tools/test_android_fetch.py`、`tools/test_android_first_run.py`。设备上需要实测 Wi-Fi 中断、后台暂停、断网重开、存档及覆盖升级。Linux 上可另用 `tools/test_android_install_scale.py --help` 查看全量缓存导入测试用法。

发布端按 APK 内未压缩数据文件的边界切片。客户端从签名包内的固定清单取得每段 URL、长度、摘要和数据范围，先核对整段，再逐个核对文件。只写入清单指定的数据文件。下载内容中的 ZIP 目录、脚本、引擎和动态库不会作为代码载入。所有段安装完成后，还会重新检查整个目录，再提交到应用私有存储中。下载地址与安装内容分别识别，换地址不会令内容相同的安装失效。分段安装用于首次部署，后续 ZIP 内容更新的计划见[更新设计](UPDATES.md)。
