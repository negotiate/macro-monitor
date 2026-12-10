# Macro Monitor · 个人宏观与政策观察台

Vue 3 + Vite + TypeScript + ECharts；Python 从原始官方接口生成 JSON。GitHub Actions 每小时采集，并在同一工作流部署 GitHub Pages，无需常驻服务器。

项目仓库：[negotiate/macro-monitor](https://github.com/negotiate/macro-monitor)。网页部署地址：[Macro Monitor](https://negotiate.github.io/macro-monitor/)。

## 本地启动

需要 Node.js 22.12+（建议 22 LTS）、npm 10+、Python 3.12+。系统旧版 Node 14 不适用。所有命令在本项目根目录执行。

```sh
npm ci
python -m pip install -r requirements.txt
python scripts/collect.py
npm run dev
```

打开终端打印的地址，默认是 `http://127.0.0.1:5173/macro-monitor/`。仓库自带一次真实采集快照，离线也能展示；无需每次启动重新采集。网页“重新读取”只重新加载 JSON。

```sh
python -m unittest discover -s tests -v
npm test
npm run build
npm run preview
```

前端构建包含 TypeScript 检查。单元测试不访问外网，不使用示例值替代生产数据。

## 已实现

- 2 / 5 / 10 / 30 年美国国债收益率历史趋势，以及独立的 10 年 TIPS 实际利率趋势。
- SOFR − IORB 同一生效日期利差（基点）、ON RRP、SRF、TGA 各自的趋势图。
- H.4.1 周三 Fed 总资产与银行准备金；历史从成功采集逐步累积。
- Fed 货币政策 RSS（含 FOMC 决议、纪要）和 H.4.1 RSS；搜索、类别筛选、原文链接。
- BLS 官方 ICS 经济日历，转换为北京时间；受阻时展示缺失及官方入口。
- 响应式中文界面、来源记录、观测日期、成功/尝试时间、错误与超龄状态。
- 总览显示 SOX、NBI、COMEX 黄金期货连续合约和 TOPIX 的 TradingView 嵌入行情图。第三方行情可能延迟或受地区/授权限制；原始行情链接始终可用，无行情数据存入仓库。
- 湖南/长沙财政、国企整合、AI 企业 SEC 财报三个扩展入口，明确标记待接入。政策与公告及经济日历保留在独立页面。

## 数据、失败与权限

生产数据位于 `public/data/snapshot.json`，结构和口径详见 [docs/SOURCES.md](docs/SOURCES.md)。官方接口与使用条款核验日期：2026-12-10。

每个来源独立失败，不阻塞其他来源。网络请求设超时，临时错误最多重试三次。解析失败或空响应保留该来源上次成功载荷与时间；没有历史则显示“数据缺失”，绝不填 0。真实的零值仍保留。JSON 先写临时文件，再原子替换；本地缓存损坏时停止，避免覆盖。

`status=ok` 仅表示本次采集通过；前端还按观测日期检查超龄：日频 5 个自然日、H.4.1 数值与 RSS 10 日、货币政策 RSS 60 日、日历按采集时间 7 日。超龄是透明的简单规则，不是官方发布承诺，节假日可能触发提醒。

2026-12-10 本机采集：9 / 10 来源成功；BLS ICS 返回 HTTP 403，保留缺失状态。H.4.1 RSS 主要包含发布说明/技术公告，并不保证每周都有新条目；页面可能显示该 feed 超龄。这里没有 CPI/就业实际数值、FOMC 未来会议日历、BEA/PCE、QRA 或公司财报日程；这些需后续独立接入，不推算日期。

财政部 Fiscal Data 允许再分发；Fed Board 原创信息按其声明通常为公有领域；纽约联储数据受单独条款约束，快照与页面保留归属、免责声明，金额换算和汇总标明由本项目完成。财政部利率是联邦机构发布的数值事实；不使用图片、徽标、第三方作品。扩展模块须先核验来源授权，全球行情不默认允许再发布。原始数据不自动继承项目代码许可证。

## GitHub Pages 部署与维护

当前项目使用公开仓库的 `main` 分支部署。初次设置或迁移仓库时按下列步骤配置。

1. 仓库 Settings → Pages → Build and deployment → Source 选择 **GitHub Actions**。
2. 允许 Actions 运行与工作流写入快照；如分支保护禁止 bot 直接写入，需要先决定数据分支或 PR 策略。
3. `.github/workflows/pages.yml` 在 main 推送、手动触发、UTC 每小时第 17 分钟运行（北京时间每小时第 17 分钟）。测试 → 采集 → 保存 JSON → 构建 → Pages 部署在同一工作流，避免 bot 提交不触发后续 push 的问题。bot 提交使用 `[skip ci]`。
4. `VITE_BASE_PATH` 默认 `/macro-monitor/`；Actions 自动取 `/<仓库名>/`。用户主页仓库 `用户名.github.io` 或独立域名，在 Repository Variables 设置 `PAGES_BASE_PATH=/`。本地可在 `.env.local` 设置该公开配置；采集器不自动加载 env 文件。
5. 未来需要 key 的采集器，只从进程环境读取，Actions 用 Repository Secrets 注入 Python 步骤。禁止放入 `VITE_*`、前端代码、JSON 或 Git。MVP 官方源不需要任何 key。

Actions 定时任务可能延迟，长时间无活动也可能停用。全源失败时采集器返回非零，工作流发出警告后仍可部署保留数据。单源失败在 JSON 和界面中逐项显示。提交/构建/部署错误正常失败，不吞掉。部署状态请查看仓库 Actions。

## 扩展方式

在 `scripts/collect.py` 的 `SOURCES` 注册表增加来源：唯一 ID、中文名、机构、原文链接、单位、超龄阈值、口径、loader。loader 返回 `points` 或 `items`，必须非空且通过格式校验。新增来源必须补解析/失败测试和使用条款记录。

- 湖南/长沙：先核验政府网站服务规则、robots、栏目与附件链接；先保存元数据，不默认镜像公文附件。
- 国企整合：发文机构、文号、发布日期、原文链接与关键词去重。
- SEC：遵守 fair access，设置真实联系 User-Agent（仅后端）；财报 period、form、unit、amendment 与 XBRL tag 需明确。
- 全球市场：采用 TradingView 官方嵌入图表与原始行情链接；接入其他行情或存储数值前须核验供应商再发布授权。

## 目录

```text
src/                       中文界面、图表与数据状态逻辑
scripts/collect.py         官方采集与缓存回退
tests/                     Python 解析/失败测试
public/data/snapshot.json  真实静态快照，必须提交以保留历史
docs/SOURCES.md            接口、口径与再使用依据
.github/workflows/         PR 检查与定时采集/部署
```
