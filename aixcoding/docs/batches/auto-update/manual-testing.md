# 自动更新：手动测试与排障手册

> 2026-11-19 整理自实际联调记录。设计文档见同目录 `design.md`；本文面向**动手测试**，
> 覆盖触发方法、接口清单、状态文件、手动复现命令与已知问题。

> ## ⚠ 2026-12-22 修订 40 补记（PR #195 第三轮评审 B4）
>
> 每次更新下载都使用同目录私有 `.part` 临时文件（`<包名>.<随机>.part`），失败只清本
> 任务的临时文件；替换正式安装包仅在同名目录阻塞时清理该目录重试，源临时文件消失或
> 一般替换异常时保留既有正式安装包与元数据，不误删另一实例已就绪的包。

> ## ⚠ 2026-12-22 修订 39 补记（PR #195 第二轮评审 B3）
>
> `Content-Length` 现按 HTTPX 原始传输字节（`num_bytes_downloaded`）核对，
> `package.json` 的 `size` 仍记录解码后的安装包实际字节数。网关即便无视
> `Accept-Encoding: identity` 返回 gzip 压缩的完整 200，安装包仍正常落盘、弹就绪框并
> 在同版本下次启动复用；206/`Content-Range`、非法长度、传输截短与缓存截短仍被拒绝。

> ## ⚠ 2026-12-22 修订 38 补记（PR #195 复审 N1/N2/N5）
>
> 安装包下载请求固定 `Accept-Encoding: identity`，不再因服务端协商 gzip 触发
> 「下载长度不符」误拒；`package.json` 的 `size` 核对仍只防传输截断/缓存损坏。
> （勘误：仅改请求头不能避免网关无视协商强制 gzip 的误拒，传输长度核对的真正修复
> 见修订 39 的 `num_bytes_downloaded` 原始传输字节核对。）
> 下载目标若存在同名目录会先清理再落盘。`.msi`/`.rpm` 与 `.exe`/`.deb` 共用启动路径
> （Windows `Start-Process`、Linux `xdg-open`，依赖 OS 文件关联），真实向导启动未实机
> 验证；mock 附件路由已支持 `.msi`/`.rpm` 假字节。

> ## ⚠ 2026-12-22 修订 37 补记（PR #195 评审 B1/B2）
>
> 下载只接受完整 HTTP 200 响应：HTTP 206/`Content-Range` 片段或正文短于
> `Content-Length` 的响应会被拒绝并清理临时文件（不写元数据、不弹就绪框）。
> 成功下载会在 `~/.chrys/updates/<版本>/package.json` 记录 `size`（实际落盘字节数）；
> 同版本复用前核对当前文件长度与 `size` 一致，缺失或不符（含旧修订 36 缓存与下载后
> 被截短的缓存）即删除缓存重下。安装包后缀按当前平台白名单限制：Windows
> `.exe`/`.msi`、macOS `.pkg`、Linux `.deb`/`.rpm`；跨平台包在下载校验与缓存复用两处
> 均被拒绝，服务器纠正 URL 后同一版本会清理错误平台缓存并重新下载。

> ## ⚠ 2026-12-22 修订 36 导览（先读，取代下方 2026-12-07 zip 导览）
>
> 后端 `artifact.url` 现在**直接返回本平台安装程序**（Windows `.exe`/`.msi`、
> macOS `.pkg`、Linux `.deb`/`.rpm`），不再包一层 zip。客户端下载到
> `~/.chrys/updates/<版本>/` 后校验：安装程序后缀、≥1024 字节、对应容器 magic
> （`.exe` `MZ` / `.msi` OLE / `.pkg` `xar!` / `.deb` `!<arch>` / `.rpm` `ED AB EE DB`）；
> 不符即删包并提示下载失败。就绪弹窗 → 退出并安装 → wrapper 按原平台方式启动安装程序
> （macOS `open` / Linux `xdg-open` / Windows `Start-Process`），不再解压、不再有
> `unpacked/`；同版本复用前每次启动重新校验，旧 zip 缓存会被清理。mock 默认 URL 为
> `release-installers-<platform>-v<version>.<ext>`，假字节直接带对应 magic。
>
> ## ⚠ 2026-12-07 修订 33/34 导览（历史记录；zip 步骤已被上方修订 36 取代）
>
> 现行更新流程（design 修订 33 原生安装器 + 修订 34 zip 包内安装程序）：
>
> 1. 每次启动真实检查（24h 闸、`update-failures`、`update-skip-today` 均已
>    退役，残留文件惰性；`aixcoding-update.json` 是唯一状态文件）；
> 2. manifest 的 `artifact.url` 是**所有平台统一返回的 zip**（例：
>    `release-installers-linux-aarch64-v0.35.4.zip`），客户端下载到
>    `~/.chrys/updates/<版本>/`；
> 3. 下载后校验：必须是 `.zip`、≥1024 字节、`PK\x03\x04` 头、且包内**至少含一个
>    安装程序**（`.exe`/`.msi`/`.pkg`/`.deb`/`.rpm`）；不符即删除该文件、通知
>    「下载失败」，下次启动重试；
> 4. 客户端在下载线程里解压到 `~/.chrys/updates/<版本>/unpacked/`（`..`、盘符、
>    symlink 成员一律拒绝），随后弹**就绪弹窗**（仅「退出并安装」）；
> 5. 用户确认 → 当前应用退出 → wrapper 等父进程退出后**模拟双击**启动解压出的
>    安装程序（macOS `open` / Linux `xdg-open` / Windows `Start-Process`）→ 向导、
>    管理员权限/未知发布者提示、覆盖升级全部交给 OS 与用户；**不重启、不恢复
>    会话**，安装完成后由用户自行重新打开。
>
> 取代点（其余条目见下文就地标注）：
>
> - 旧「wrapper 下载镜像 `install.sh`/`ps1`」「包内 `aixcoding-cli install`」
>   「新窗口重启 + `-s` 会话恢复」「`install.log` 回放」全部退役；
> - 摘要（`artifact.sha256`）仍不校验（修订 24 裁决），`artifact_sha256` 旋钮
>   已随 mock 同步删除；
> - 本地调试逃生门：`AIXCODING_UPDATE_FAKE_INSTALL=1` 时 wrapper **只写**
>   `~/.chrys/update-fake-install-ok`（时间戳 + 版本）并退出 0，不启动安装器；
> - mock：`GET /mock-attachments/release-installers-<platform>-v<version>.zip`
>   返回"内含本平台安装程序"的确定性 zip，可直接过第 3 步校验；
>   `download_url` 仍可指到 404 演练下载失败；
> - 复用：同版本的 zip 与解压产物会**每次启动重新校验**，坏缓存（含修订 32
>   遗留的 `.tar.gz`）连同 `package.json` 一起删除后重新下载。
>
> 本地全链路：mock 起服 → 启动 TUI（`AIXCODING_UPDATE_FORCE=1` +
> `AIXCODING_ENVIRONMENT=local`）→ 弹更新框 → 立即更新 → 下载通知 → 就绪弹窗
> → 退出并安装 → 安装器向导（或逃生门写标记）。后端联调确认点：`artifact.url`
> 是否指向 zip 且包内含本平台安装程序。

## 1. 版本号的两个来源（先分清，测降版本才不会困惑）

| 来源 | 用途 | 位置 |
|---|---|---|
| `PYAPP_PROJECT_VERSION`（编译期常量） | `chrys --version` / `aixcoding-cli --version` 的显示 | 打包时写入 PyApp 二进制（`scripts/build.sh:152`），运行时不可变 |
| `importlib.metadata.version("iCode-TUI")` | **升级检查的 `currentVersion`** | 安装目录内 dist-info 的 `METADATA` `Version:` 行 |

真实安装布局（PyApp，`PYAPP_PROJECT_NAME=chrys`）：

| 平台 | 项目目录 | dist-info 位置（offline/pip flavor，FULL_ISOLATION） |
|---|---|---|
| Linux | `~/.local/share/chrys` | `<distribution_id>/<version>/python/lib/python3.14/site-packages/icode_tui-<ver>.dist-info/METADATA` |
| macOS | `~/Library/Application Support/chrys` | 同上 |
| Windows | `%LOCALAPPDATA%\chrys` | 同上 |

- 安装目录里**没有 `.venv`**；只有 uv flavor 会建虚拟环境，名字是 `venv`（不带点）。
- 非 offline flavor（pip/uv）项目目录名是 `icode-tui`（按 wheel 元数据归一化，
  `src/chrys/app/installer.py:169-172`）。
- `~/.local/bin/aixcoding-cli` 是 `chrys` 二进制的别名（installer.py:36-37）。
- **降版本测更新**：只改 `METADATA` 的 `Version:` 行，不要动版本目录名（目录名参与
  `chrys install` 的旧版本清理排序）。

## 2. 触发链路与五道门

流程接线：主屏 push 后启动（`app/tui/app.py:1094`）→ `app/aixcoding/update/flow.py::_flow`。

门（`flow.py:101-117`），命中任意一条即静默跳过，**不发请求**：

1. pytest（`PYTEST_CURRENT_TEST`）
2. `CI` 环境变量非空且不是 `0/false/no`
3. textual web driver
4. **SOURCE flavor**（仓库 checkout，editable 安装）—— `AIXCODING_UPDATE_FORCE=1` 只豁免这一条
5. 设置 `update_check` 关闭

通过门之后没有失败闸（修订 32：`update-failures` / `update-skip-today` 已退役，
残留文件不读不删、完全惰性）。唯一的持久状态是 `~/.chrys/aixcoding-update.json`：

- `checked_at` 仅观测（每次启动都真实检查，不再有任何 24h 间隔闸）
- `skipped_version` 在弹框前比对：等于当前候选 → 不弹；服务器下发更新版本 → 恢复提示

环境与地址（`service/aixcoding/update/client.py:74-78`）：

| environment | 检查 base | mirror root（检查地址的 origin，去掉 `/csas`） |
|---|---|---|
| prod（默认） | `http://82.187.34.98/csas` | `http://82.187.34.98/aixcoding/file/aixcoding` |
| dev | `http://81.89.182.150/csas` | ⚠ 当前实际为 **prod 的 mirror**（见下） |
| local | `http://127.0.0.1:7778` | ⚠ 当前实际为 **prod 的 mirror**（见下） |

**⚠ pin 注记（2026-11-19，design 修订二十）**：mirror root 当前**临时写死为生产
origin**（`commands.py::_PINNED_MIRROR_ORIGIN`），不分环境——上表 dev/local 行的
mirror 地址是 D4 派生的**预期值**，仅在 dev 镜像发布、恢复推导后才生效。在此之前：

- dev/local 客户端的**检查**走各自环境的网关，**安装一律下载生产镜像**（跨环境
  混装，责任人已确认可接受）；
- `[update].base_url` 覆盖只迁移检查端点，**不迁移 mirror**；
- 上述 mirror pin 只影响已退役的安装脚本通道；现行安装下载地址来自检查应答的
  `artifact.url`，不经过 mirror pin（修订 21 起）。

恢复 D4 推导后本表自然恢复正确。

## 3. 接口清单（全部 GET，无鉴权头）

### 3.1 版本检查（弹窗来源）

```
GET {base}/api/v2/releases/check?clientType=cli_v2&platform=<win32|darwin|linux>&architecture=<x64|arm64>&currentVersion=<SemVer>
```

- `clientType=cli_v2` 标识原生安装包世代（修订 33/34）；旧 `cli`/`desktop` 仍被
  mock 与服务端接受，但客户端不会再发 `cli`
- 200：manifest（`version` / `artifact.url` / `forceUpgrade`）→ 弹窗
- 204：已是最新 / 平台无包 / 灰度未命中 → 静默，并清空缓存的候选版本与强更标记
  （修订三十五 / 评审 B1；`skipped_version` 保留）。304 同口径
- 400：参数缺失或非法（严格模式）
- 版本比较**完全在服务端**；客户端只做三轮本地判定（`flow.py::_should_ask`）：
  ① `latest` 非空且 ≠ 运行版本（相等即服务端脏数据，不弹）；② `force_upgrade`
  为真则直接弹强更（**force 优先于 skip**，正文 §4 同口径）；③ 否则
  `latest != skipped_version` 才弹

**`artifact.url` 是下载地址**（修订 21 起；修订 36 起直接返回平台安装程序）：
flow 下载该 URL 指向的原生安装程序到 `<config_dir>/updates/<版本>/` 并校验后缀与
容器 magic，wrapper 等待父进程退出后按平台启动该安装程序；不再有 zip 解压与
`unpacked/`。`artifact.platform` / `architecture` 若与本机**已知**取值不符，
客户端静默跳过本次更新。

### 3.2 〔已作废〕安装脚本下载

> 旧通道 `GET {mirror_root}/install.sh` / `install.ps1` 已于修订 21 退役，
> 不再有 wrapper 下载脚本的步骤。安装失败只回显错误、不重启（修订 32 起也不再
> 写 `~/.chrys/update-failures`）；现行实现见 §3.4 / design §3.4。

### 3.3 〔已作废〕安装脚本内部再取的镜像文件

> 探测已随脚本一同退役。包格式现行契约（design 修订 36）：**后端直接下发平台原生
> 安装程序**（Windows `.exe`/`.msi`、macOS `.pkg`、Linux `.deb`/`.rpm`，无外层 zip）；
> 修订 34 的 zip 包内安装与修订 28-30 的 Windows=zip/POSIX=tar.gz 口径均已作废。

### 3.4 mock 调试接口（仅测试）

```
POST /debug/config   # mode/version/force_update/force_upgrade/slow_ms/raw_body/drop_fields
GET  /debug/requests # 逐条请求日志（参数、时间、返回码）
POST /debug/reset
```

## 4. 测试方法

### 4.1 开发 checkout 里演练（Mac）

```bash
uv run python aixcoding/mock/update/server.py        # :7778，默认 update 模式，候选 999.0.0
export AIXCODING_ENVIRONMENT=local
export AIXCODING_UPDATE_FORCE=1                      # 只豁免 SOURCE 门（必须显式加，源码运行才自动升级）
unset CI
rm -f ~/.chrys/aixcoding-update.json          # update-failures / update-skip-today 已退役，删不删都无影响
uv run aixcoding-cli
```

场景热切换（不用重启 mock）：

```bash
curl -X POST http://127.0.0.1:7778/debug/config -d '{"mode":"no_update"}'      # 204
curl -X POST http://127.0.0.1:7778/debug/config -d '{"mode":"error"}'          # 500 静默
curl -X POST http://127.0.0.1:7778/debug/config -d '{"mode":"garbage"}'        # 解析失败静默
curl -X POST http://127.0.0.1:7778/debug/config -d '{"force_upgrade":true}'    # 强更弹窗（仅一个按钮）
curl -X POST http://127.0.0.1:7778/debug/config -d '{"slow_ms":20000}'         # 客户端 15s 超时
curl -X POST http://127.0.0.1:7778/debug/config -d '{"force_update":true,"version":"0.0.1"}'  # 脏数据
```

弹窗要重新触发就删 `~/.chrys/aixcoding-update.json`。只验 client 层可跳过 TUI：

```bash
uv run python -c "import asyncio; from chrys.service.aixcoding.update.client import check_for_update; print(asyncio.run(check_for_update()))"
```

### 4.2 真实安装的客户端在线上测（Linux 测试机）

**10 秒自证请求发没发**：

```bash
cat ~/.chrys/aixcoding-update.json
# checked_at 为今天 → 已发过；latest 有值 → 服务端回过 200；两者皆无 → 被门挡了或还没到点
```

**抓包看真实请求**（明文 HTTP，最直观）：

```bash
sudo tcpdump -i any -nn -A -s0 'tcp port 80 and (host 81.89.182.150 or host 82.187.34.98)'
rm -f ~/.chrys/aixcoding-update.json && aixcoding-cli
# 期待: GET /csas/api/v2/releases/check?clientType=cli&platform=linux&architecture=x64&currentVersion=<版本>
```

**mock 当外挂请求日志服务器**（server.py 纯标准库单文件，拷到测试机即可）：

```bash
python3 server.py &
mkdir -p ~/.chrys && printf '[update]\nbase_url = "http://127.0.0.1:7778"\n' >> ~/.chrys/aixcoding.toml
rm -f ~/.chrys/aixcoding-update.json && aixcoding-cli
curl http://127.0.0.1:7778/debug/requests | python3 -m json.tool
```

### 4.3 〔已作废〕dev 环境手动复现整条链路

> **本节已作废（design 修订二十一 / 终审建议 2）**：原文复现的是
> "wrapper 下载镜像 `install.sh` → `bash install.sh` → `exec aixcoding-cli`"
> 旧通道，已于修订二十一退役；其中 `Update failed - see the output above.`
> 也是旧失败文案（现为 `更新失败——输出见下方。`）。不要按本节操作。
>
> 现行链路（2026-12-22 修订 36）：检查端点照 §4.1/§4.2（tier 表维持现状）；
> 点"立即更新"后由 flow 直接下载 `artifact.url` 的原生安装程序并校验后缀/魔数，
> wrapper 等父进程退出后按平台启动安装程序，由 OS 向导完成安装；**没有 `install.log`、
> 不重启、无 zip 解压**。排障按 §6，`aixcoding.detail.log` 记录校验失败原因。

### 4.4 状态文件参考

| 文件 | 内容/规则 |
|---|---|
| `aixcoding-update.json` | `checked_at`（仅观测）/ `latest` / `force_upgrade` / `skipped_version`；原子写；损坏降级为默认 |
| ~~`update-failures`~~ | 修订 32 退役：wrapper 不再写，flow 不再读，残留文件惰性 |
| ~~`update-skip-today`~~ | 修订 32 退役：不再有"当日不检查"的整日关闸 |

`latest` 非空、且不等于运行版本、且不等于 `skipped_version` 时才弹框；`checked_at` 不参与任何判定（每次启动都检查）。

被"跳过此版本"过的版本，**一旦服务端把它标为 `forceUpgrade` 就会重新弹强更框**
（force 优先于 skip，2026-12-07 更正裁决）：强更框仅"立即更新"、Esc/点击外部不可关，
`skipped_version` 记录保留但不生效。运行版本等于候选版本时（服务端脏数据）仍不弹。

## 5. 已知问题（2026-11-19 审查结论，历史记录）

> 以下为当时基线的审查结论，**多数已随修订 21-34 修复或退役**，仅作历史留痕；
> 当前状态以 design 修订记录与 §6 排障表为准。已闭环项：② Windows 路径转义
> （`_ps_quote` 与 POSIX `shlex.quote` 对称）、④ 代理通道（旧 `curl|bash` 退役）、
> ⑥ `artifact.url` 死字段（现为下载地址）。

1. **纯 HTTP + 包无摘要校验**（高）：检查与下载均为明文 HTTP，无 `artifact.sha256`；
   风险形态已两次变化——不再 `curl|bash`（修订 21），且修订 33/34 起不再执行包内
   CLI，而是解压 zip 后启动 OS 安装程序；真实性依赖平台签名（Authenticode /
   Developer ID / dpkg），设计修订 24/31/34 已登记，**未闭环**（责任人明示接受）。
2. ~~Windows wrapper 路径未转义~~（已修复：`_ps_quote`）。
3. ~~skip-today 连强更一起压掉~~（已闭环：修订 32 退役 D2 门，强更不再被挡）。
4. ~~代理策略不一致~~（旧 `curl|IRM` 通道退役，已闭环）。
5. ~~失败与成功同罚~~（已闭环：修订 21 每次启动都检查、修订 32 退役失败闸）。
6. 其余：wrapper 等 PID 的复用竞态、`read_state` 的 bool 穿透、`_should_ask` 不比较
   semver（信任服务端）；~~`artifact.url` 死字段~~（已闭环，现为下载地址）。

## 6. 排障速查

| 症状 | 排查 |
|---|---|
| 看不到 `releases/check` 请求 | 五道门逐个查（`AIXCODING_UPDATE_FORCE` / `$CI` / 设置 / flavor / web driver）；源码 checkout 必须带 `AIXCODING_UPDATE_FORCE=1` 才自动检查。修订 32 起主通道 INFO 分两类：**请求行每次必有**（`更新检查请求：GET …/releases/check?…`）；**结果行只覆盖 200/204/304**（`更新检查响应：HTTP …`），网络异常/400/500/garbage 只有请求行 + WARNING、没有结果行。文件卷 `~/.chrys/aixcoding-logs/aixcoding.log` 一定记录；F6 面板的 `aixcoding` 标签需 `[logging] panel = true`，`httpx` 标签一直有 |
| 弹窗出现但检查请求返回 400 | 检查端点（tier 表）路径未在网关发布——服务端部署问题，非客户端 bug；直接 `curl -sS '<检查 URL>'` 看响应体（不再有 mirror `install.sh` 通道，§4.3 已作废） |
| 客户端 F6 Log Viewer 看不到更新日志 | 分两种：`aixcoding.*` 记录需要 `[logging] panel = true`（默认 false，只在文件卷），`httpx` 记录一直可见；DETAIL 级追踪（URL 全量/headers/body）只在 `aixcoding.detail.log` |
| 点「退出并安装」后没有安装器弹出 | wrapper 已退出应用但启动安装器失败时，旧终端会打印三行：`无法启动安装程序…` / `安装包：<路径>` / 条件式提示行。按该路径手动双击即可（路径在 `~/.chrys/updates/<版本>/<安装包文件名>`）；没有三行说明 wrapper 尚未等到父进程退出 |
| 界面提示「下载失败」但没有就绪弹框 | 下载后校验未过（修订 36）：安装程序后缀（`.exe`/`.msi`/`.pkg`/`.deb`/`.rpm`）/ ≥1024 字节 / 对应容器 magic（`.exe` `MZ`、`.msi` OLE、`.pkg` `xar!`、`.deb` `!<arch>`、`.rpm` `ED AB EE DB`），任一不符即删包。看 `aixcoding.detail.log` 的「新版本安装包校验失败」行；`curl -sS -o pkg <artifact.url>` 手动核对包体 |
| Windows 报「安装包校验失败」 | 后端下发的不再是"zip 包安装程序"契约（修订 36）：核对 `artifact.url` 是否直链本平台 `.exe`/`.msi` 且文件带 `MZ`/OLE 头（修订 37 起跨平台 `.deb`/`.pkg` 也会被拒）；旧 `.zip`/`.tar.gz` 或仅含 `aixcoding-cli.exe` 的包会被拒 |
| 下载后提示失败或复用后安装失败 | 检查 `aixcoding.detail.log` 是否有「部分响应」「下载长度不符」或「缓存的更新包校验失败」（含「文件大小 … 与登记长度 … 不符」「元数据缺少有效的文件长度记录」「扩展名不是本平台安装程序」）；坏缓存会被自动删除，下次启动重下 |
| 旧版安装日志在哪 | 修订 33 起**不再有** `install.log`（wrapper 不运行 install、不回放输出）；安装阶段的一切由 OS 向导负责，客户端只在**启动失败**时打印三行错误 |
| 想立即重试 | 直接重启即可（每次启动都检查）。想清掉缓存/跳过版本再测：删 `~/.chrys/aixcoding-update.json`；`update-skip-today` / `update-failures` 已退役，残留文件可随手删掉 |
