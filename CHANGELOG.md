### 原神 7.3.0 抽卡记录导出

下载并解压 `genshin-gacha-export_capture.zip`，将程序和 CaptureApp.exe 放在同一目录。支持 Windows 10、11，停止提供 Windows 7 构建。

- 支持云·原神 NativeSDK 日志和每日日志。
- 导出 [UIGF v4.2](https://uigf.org/zh/standards/uigf.html)，自动更新物品字典，离线可用。仅支持 UIGF v2/v3 的工具无法直接导入。
- 存档和报告改用短横线命名，自动合并原有 gachaData 存档并保留旧文件。
- 按抽卡 ID 合并历史记录，保留同一秒内重复抽到的物品。归档冲突时保留原文件。
- 源码开发环境升级至 Python 3.13，使用 uv 管理依赖。
