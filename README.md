# 原神抽卡记录导出
 - NGA原帖：https://bbs.nga.cn/read.php?&tid=25004616

## 运行环境

支持 Windows 10 和 Windows 11。已停止提供 Windows 7 构建，参见[原神官方公告](https://ys.mihoyo.com/main/news/detail/165177)。

## 下载
 - Github releases：https://github.com/sunfkny/genshin-gacha-export/releases
 - Coding artifacts(推荐)：https://sunfkny.coding.net/public-artifacts/genshin-gacha-export/releases/packages

## Wiki
 - [使用方法](https://github.com/sunfkny/genshin-gacha-export/wiki/%E4%BD%BF%E7%94%A8%E6%96%B9%E6%B3%95)
 - [常见问题](https://github.com/sunfkny/genshin-gacha-export/wiki/%E5%B8%B8%E8%A7%81%E9%97%AE%E9%A2%98)
 - [配置文件](https://github.com/sunfkny/genshin-gacha-export/wiki/%E9%85%8D%E7%BD%AE%E6%96%87%E4%BB%B6)

## 功能
 - 读取客户端缓存文件中的 url
 - 使用插件 [CaptureApp](https://github.com/sunfkny/CaptureApp) 抓包本机 api 请求
 - 将游戏接口返回的祈愿历史与本地记录合并
 - 导出抽卡记录为 json 和 excel (已适配 UIGF 格式)
 - 展示抽卡报告 [抽卡报告预览](抽卡报告.md) ，鼠标悬停在数量上即可查看对应星级详情
 - 记录历史 url，如果可用无需重新抓包

## 源码运行

安装 uv 后，在项目根目录执行以下命令。项目使用 Python 3.13，依赖版本由 uv.lock 锁定。

```powershell
uv sync --locked
uv run main.py
```

程序在入口文件旁读取 config.json 和 `gacha-data-{UID}.json`。旧版配置键名和存档格式继续可用。配置或存档校验失败时会保留原文件并停止导出。配置中的链接包含账号授权信息，请勿公开。多账号使用时将 FLAG_USE_CONFIG_URL 设为 false。

### 文件命名和兼容性

程序合并同一 UID 的 `gachaData-{UID}.json` 和 `gacha-data-{UID}.json`，只写入短横线命名的存档，保留旧文件。本地 JSON 写入 `gacha-log` 和 `gacha-type`，仍可读取旧版 `gachaLog` 和 `gachaType`。自动归档同时识别两种命名的带时间戳文件。

- `uigf-gacha-data-{UID}-{时间戳}.json` 使用 [UIGF v4.2](https://uigf.org/zh/standards/uigf.html)，原神记录位于 `hk4e[0].list`。仅支持 v2/v3 的工具无法直接读取。
- `gacha-export-{UID}-{时间戳}.xlsx` 包含分卡池数据和原始记录。
- `gacha-report.html` 为本地统计报告。

接口缺少物品 ID 时，使用随程序分发的 [UIGF 简体中文物品字典](https://api.uigf.org/dict/genshin/chs.json) 按名称补全。仍无法识别的物品保留空字符串并输出警告。优先采用接口返回的时区，缺失时按 UID 推断（美服 UTC−5，欧服 UTC+1，其余 UTC+8）。

### 物品字典更新

打包和发布工作流会在测试前下载官方简体中文物品字典。校验通过后，CI 将字典写入构建工作区并打包，不回写仓库。下载失败、缺少已有物品或数据格式异常时，保留仓库中的内置字典。

启用 UIGF 或 Excel 导出时，程序首次导出会下载字典，之后每隔 24 小时在下次导出时检查一次。缓存文件 `uigf-items-cache.json` 位于程序旁。更新失败时沿用当前版本已验证的缓存，无有效缓存时使用内置字典，1 小时后可重试。缓存写入失败不会中断导出。

在 `config.json` 中设置 `"FLAG_UPDATE_ITEMS": false` 可关闭字典联网更新，仍可读取有效缓存。这个开关独立于程序版本检查 `FLAG_CHECK_UPDATE`。本地打包前可以运行 `uv run --locked -m genshin_gacha_export.exports.items` 刷新内置字典。

## 开发和打包

```powershell
uv run ruff format --check
uv run ruff check
uv run ty check --error-on-warning
uv run pytest
uv run pyinstaller main_capture.spec
```

main_capture.spec 构建支持抓包的版本，需将 CaptureApp.exe 放在程序旁。main.spec 构建不含抓包模块的版本。

## 版本与发布

版本只在 `pyproject.toml` 的 `[project].version` 中维护。通过 `uv version` 修改版本并同步锁文件。运行 `uv run main.py --version` 或 `genshin-gacha-export.exe --version` 查看发布标签。PyInstaller 在打包时嵌入项目元数据，发布时只需分发程序及所需插件。

`./release.ps1` 默认从[米游社](https://bbs-api.miyoushe.com/reception/wapi/gameDetail?id=3)获取原神版本，附加当前时间，确认后更新项目版本并发布。使用 `-PrepareOnly` 仅更新版本和锁文件，使用 `-GameVersion 7.3.0` 可手动指定游戏版本。发布标签使用 v 前缀，时间部分保留八位 MMddHHmm。CI 会校验标签和 EXE 版本。

业务代码位于 genshin_gacha_export 包。app 负责流程调度，sources 和 capture 获取链接，api 请求祈愿记录，models 定义数据模型，storage 合并和归档记录，exports 生成 UIGF、Excel 和 HTML，updater 检查程序更新。
