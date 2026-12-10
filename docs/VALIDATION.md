# 第一、二期验证记录

本机验证日期：2026-12-11（北京时间）。原仓库 `negotiate/macro-monitor` 的独立 checkout。使用便携 Node 22.16.0 与 Python 3.12.10。

| 检查 | 结果 |
| --- | --- |
| Python 单元测试 | 22 项通过，覆盖原有解析及回退、确切月度差值/折年率、日期对齐、空值/零值、FRED 身份和许可、财政分页、BLS/BEA 时区、QRA 正文和发布计划关联 |
| 前端测试 | 10 项通过（数据状态、来源链接、缺失值、差值、日期对齐与期限结构） |
| TypeScript + Vite 生产构建 | 通过；`/macro-monitor/` 基础路径，ECharts chunk 约 635 kB（gzip 221 kB），存在体积提示但不影响构建 |
| 官方源实采及缓存 | 201 个数据集（包括原始和派生），197 项采集状态 ok，4 项因 ICE 预先再分发许可缺失；192,600 条真实数值观测。VIX 一次 HTTP 404 触发 stale 并保留缓存，单独重试成功。 |
| 发布日计划 | BLS/BEA 日历与源更新时间匹配后 93 项含明确发布计划日期，包含派生指标；其余不推算。 |
| 拍卖数据迁移 | 修复旧 Treasury auctions_query 已停止更新；新 v2 字段并入，2026-12-09 拍卖结果可获得，未来公告含发行金额且空结果保持 null。 |
| 日历 | BLS 官方 ICS 的 US-Eastern 自定义时区修复；BLS 313 项、BEA 169 项、FOMC 53 项；QRA 正文和下一期日程 19 项；Treasury 拍卖同步日历。 |
| 快照校验 | 通过；重复 ID、非有限数、无效日期和凭据标记检测；生成 `SERIES_AUDIT.csv`。 |
| 浏览器本地检查 | 总览、就业页的双趋势/当月与上月行业对比、通胀及财政页已打开检查，未捕获 console error。行业图检视后改为横向条形图。 |

运行 `python scripts/collect.py` 后随即执行 `python scripts/validate_snapshot.py`，每源最新状态和错误以 `SERIES_AUDIT.csv` 为准；界面还会按照观测日期检查超龄，因此 ok 计数不代表全部指标实时更新。

GitHub Actions 使用 `FRED_API_KEY` Repository Secret（可选）且未向前端传递。已核验的本地测试不等于远程部署；远程结果以 GitHub Actions 为准。第三期尚未实现；未接入与限制详见 README.md 和 SOURCES.md。

2026-12-11 补充：Fed 统计日历 JSON 实采 223 项、NY Fed 官方经济指标日历 117 项、Cleveland Fed Nowcast 12 个序列（16 条当前预测）均成功。最新本机快照共 215 数据集（211 ok / 4 许可限制）、192,616 个数值观测；加测三项解析与源站失败隔离测试后 Python 共 26 项通过。
