# 森马 / 巴拉巴拉 活动报名工作台

> 面向天猫 / 淘宝电商品类运营的 **Windows 本地自动化工具**：从业务货表批量生成聚划算（普通 / 超级立减 / 类目）一口价与阶梯价报名表，并打通掌柜中间表、千牛活动团链采集、钉钉复核送审与生意参谋渗透率看板。

## 当前版本

**V6.6（开发预览版）** —— 未完成全量测试，Windows 实机及真实平台联调未完全验证。完整变更历史见 [CHANGELOG.md](CHANGELOG.md)。

## 能力一览

| 模块 | 说明 |
| --- | --- |
| 报名表生成 | 普通 / 超级立减 / 类目活动的一口价、阶梯价报名表；支持备注 2 排除、店内渠道、S 价调平、价格与重复 ID 校验 |
| 掌柜中间表 | 经掌柜软件批量导出商品 ID / SKU ID / 商家编码，自动填表、二次确认、下载记录跟踪与文件校验 |
| 千牛活动同步 | 只读采集千牛营销中心的类目 / 百亿补贴活动团链（卡片识别 + 详情页解析） |
| 钉钉复核 | 企业应用机器人 Stream 模式，报名表发群复核，@机器人 回复「通过 / 驳回」 |
| 生意参谋 | 导入全店 / 聚划算支付金额，计算聚划算渗透率 |
| 网页采集诊断 | 记录千牛页面可见元素与接口字段结构，用于维护采集规则 |

## 技术架构

- **后端**：Python 标准库 HTTP 服务（`127.0.0.1:18763`）+ SQLite 本地库，无外部 Web 框架
- **前端**：单文件 `index.html`（内联 CSS/JS），通过本地一次性 token 校验请求
- **浏览器**：Playwright 驱动桌面 Chrome，支持「工作台托管」与「外部 CDP」两种连接
- **钉钉**：DingTalk Stream 长连接 + 备用 Webhook
- **表格**：openpyxl / xlrd 读写 Excel

## 快速开始

1. 环境：Windows 10/11 + 桌面版 Google Chrome + 64 位 Python 3.11/3.12
2. 解压后运行 `00-Launch.cmd`（团队版一键安装并启动）；或依次运行 `01-Install.cmd` → `03-Start.cmd`
3. （可选）`02-DingTalk.cmd` 配置钉钉企业应用机器人凭据
4. 浏览器访问 `http://127.0.0.1:18763` 进入工作台

> 详细使用说明见 `先读我.txt`。

## 目录结构

```
ActivityWorkbench/
├── app.py                 # HTTP 服务、SQLite、请求路由
├── index.html             # 单文件前端
├── browser_tasks.py       # 浏览器任务调度
├── chrome_manager.py      # Chrome 生命周期（managed / external CDP）
├── maij.py                # 掌柜批量导出自动化
├── qn_sync.py             # 千牛活动采集
├── web_diagnostics.py     # 网页采集诊断
├── bot.py                 # 钉钉机器人（Stream + Webhook）
├── reports.py             # 报表解析 / 渗透率计算
├── excel_export.py        # Excel 报名表生成
├── configure.py           # 凭据写入 Windows 凭据管理器
├── selftest.py            # 离线自检
├── test_cdp.py            # CDP 连接单测
├── 00-Launch.cmd          # 一键安装并启动
├── 01-Install.cmd         # 安装依赖
├── 02-DingTalk.cmd        # 钉钉凭据配置
├── 03-Start.cmd           # 启动服务
├── 04-Start-Business-Chrome.cmd  # 启动外部 CDP 专用 Chrome
├── 先读我.txt             # 完整使用手册
└── examples/              # 示例数据（占位）
```

## 数据与凭据

- 运行数据位于 `%LOCALAPPDATA%\ActivityWorkbench`（`local.db`、导出文件、复核文件、Chrome 专用配置）
- 钉钉凭据保存在 Windows 凭据管理器（keyring，服务名 `ActivityWorkbench.Local.V3`），**不落盘、不随本仓库提交**

## 安全与合规

- 仅监听本地 `127.0.0.1`；凭据不入库、不上传
- 自动化仅覆盖「筛选 / 导出 / 只读采集」等操作，不含下单、付款、提交报名、授权等高风险动作
- 仅供内部使用；请遵守淘宝 / 千牛 / 钉钉等平台规则，勿用于平台禁止的自动化

## 许可证

内部使用，未授权分发。
