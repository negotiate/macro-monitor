# 本地验证记录

验证日期：2026-12-10（北京时间）。独立项目目录 `macro-monitor`，使用 Node 24.24.0、Python 3.12.16；项目与 Actions 目标为 Node 22.12+ / Python 3.12。

| 检查 | 结果 |
| --- | --- |
| `npm test` | 7 项前端数据状态与安全测试通过 |
| `python -m unittest discover -s tests -v` | 9 项解析、单位换算、去重、时区、失败回退、原子写入测试通过 |
| `npm run build` | TypeScript 检查和 Vite 生产构建通过 |
| 生产子路径 | `/macro-monitor/` HTML 资产路径正确；打包含 `data/snapshot.json`；浏览器实际读取成功 |
| 公开接口采集 | 10 个来源中 9 个成功，BLS ICS HTTP 403；没有替代为示例或虚构日程 |
| 浏览器交互 | 总览、名义/实际收益率切换、曲线/趋势切换、公告搜索与缺失日历可见 |
| 手机布局 | 390×844 视口检查；页面宽度与内容宽度均 375 CSS px，无整页横向溢出；导航可单独横向滚动 |
| 浏览器错误 | 检查时未捕获到 console error |
| 凭据模式检查 | 源码与快照未发现常见 GitHub/OpenAI 凭据模式；无实际 API key，未新增远程地址 |

构建提示：ECharts 与应用当前打包约 604 kB（gzip 约 211 kB），产生大于 500 kB 的体积提示，不影响构建或运行；后续可按需分包。

GitHub Actions / Pages 尚未在远程实际执行。README 包含授权、可见性确认、Pages 配置、分支保护和 key 管理说明。不能把本地构建通过当成已经完成部署。
