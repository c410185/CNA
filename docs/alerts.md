# 4. 换仓信号邮件提醒设置

[← 返回项目首页](../README.md)

## 一、默认开启的提醒方式：GitHub Issue + 邮件通知

`notify.py` 在每次工作流**部署完成之后**运行（且设置了 `continue-on-error: true`，提醒失败不影响网页更新）。

### 触发条件（防骚扰设计）
脚本从 `data.js` 读取上一次已提交的 `pos`（仓位）和 `signalDate`（信号日期），与本次新算出的结果比较：
- **只有**新持仓方向变了（例如从红利低波变成创业板），或者出现了新的信号日期时，`is_new_signal` 才为 `True`。
- 同一个信号在 17:30 触发一次后，21:30 补抓不会重复发第二次（因为上一次提交已记录了新状态）。
- 部署新版代码后的**第一次运行**（如果旧 `data.js` 里还没有 `pos` 字段）只记录状态、不发提醒，避免误报历史旧信号。

### 触发后做什么
自动在你的仓库 `endongxu555-beep/CNA` 创建一条 Issue：
- 标题格式：`【轮动换仓信号】换入创业板 ETF（159915）` 或 `【轮动换仓信号】换入红利低波 ETF（512890）`
- 自动 **assign（指派）给你本人 `endongxu555-beep`**，并在正文第一行 **`@endongxu555-beep`**。
- 正文包含信号日期、最新收盘比值、原持仓与新持仓、执行参考（次日收盘换仓、可分批）和网页链接。
- 权限来自工作流中配置的 `issues: write` 和 `GITHUB_TOKEN`。

### 如何保证邮件一定能收到
1. 打开仓库主页 https://github.com/endongxu555-beep/CNA
2. 点右上角 Star 左边的 **Watch**（若已关注显示为 Watching）下拉框：
   - 选 **All Activity**（会收到 Issue、提交、工作流失败等多种邮件），或
   - 选 **Custom** → 只勾选 **Issues** → 点 **Apply**（只收 Issue 相关邮件，更清净）。
   - 由于脚本已经把 Issue **指派并 @ 你本人**，即使保持 GitHub 默认的“Participating and @mentions”，通常也会触发邮件通知；选 Custom → Issues 是最稳妥的双保险。
3. 邮件发往你的 **GitHub 注册邮箱**，发件人为 `notifications@github.com`。建议把该发件人加为邮箱联系人/白名单，避免第一封信进垃圾箱或“订阅邮件”文件夹。
4. 你也可以在手机上下载 **GitHub 官方 App** 并登录同一账号，Issue 指派与 @ 会推送手机通知，比邮件更快。

## 二、可选增强：QQ / 163 / Gmail 邮箱直接发信（SMTP）

如果你不想依赖 GitHub Issue 通知，也可以让脚本在出现新信号时直接往指定邮箱发一封邮件。

原理：仓库 Secrets 里配置了 `SMTP_USER` 和 `SMTP_PASS` 后，`notify.py` 会自动在创建 Issue 之外**额外发送一封 SMTP 邮件**（两个渠道互不影响，一个失败另一个仍会尝试）。

### 配置步骤（在 GitHub 网页操作）
1. 先在自己的邮箱里获取 **SMTP 授权码**（注意不是邮箱登录密码）：
   - QQ 邮箱：网页版 → 设置 → 账户 → 往下找“POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV服务” → 开启服务并按提示用手机短信验证 → 生成 **16 位授权码**。
   - 163 邮箱：设置 → POP3/SMTP/IMAP → 开启 SMTP 服务 → 设置授权密码。
2. 回到 GitHub 仓库 `CNA` → 顶部 **Settings** → 左侧 **Secrets and variables** → **Actions**。
3. 点绿色 **New repository secret**，逐个添加以下 Secret（名字必须完全一致，全大写）：

| Secret 名称 | 是否必填 | 说明与示例 |
|---|---|---|
| `SMTP_USER` | 必填（用 SMTP 时） | 发件邮箱完整地址，如 `xxx@qq.com` |
| `SMTP_PASS` | 必填（用 SMTP 时） | 上一步拿到的**邮箱 SMTP 授权码** |
| `MAIL_TO` | 选填 | 收信号邮件的地址；不填默认发到 `SMTP_USER` 本身（适合自己发给自己） |
| `SMTP_HOST` | 选填 | 一般不填会自动识别：qq.com → `smtp.qq.com`；163.com → `smtp.163.com`；126.com → `smtp.126.com`；gmail.com → `smtp.gmail.com`；outlook.com → `smtp.office365.com`。其他企业邮箱需手动填对应 SMTP 服务器地址 |

4. 配置保存后，在下一次出现新换仓信号时自动生效。脚本使用标准库 `smtplib` 通过 **465 端口 SSL** 发送，无第三方依赖。

> 安全提示：Secrets 一旦保存，值会被 GitHub 加密隐藏，连你自己也不能在网页上回看明文（只能更新或删除）。不要把授权码直接写在代码或提交信息里。脚本从不打印密码内容，日志里只显示发件服务器与收件地址。

## 三、工作流本身失败时的提醒（GitHub 自带）

除了换仓提醒，GitHub 原生还有一个很有用的兜底：**Actions 工作流运行失败时 GitHub 会自动发邮件**（标题含 `[endongxu555-beep/CNA] Run failed: update`）。
- 定时任务失败通知默认发给最近修改该工作流的人或按 GitHub 通知设置走。如果你想确保收到，可在 GitHub 右上角头像 → **Settings → Notifications** → 找到 **Actions** 部分，勾选邮件通知（或选“仅通知我关注的仓库”并保持 Watch 开启）。
