# Macro Monitor · 个人宏观与政策观察台

在现有 [negotiate/macro-monitor](https://github.com/negotiate/macro-monitor) 内扩展第一、二期。Vue 3 + TypeScript + ECharts，Python 官方采集，GitHub Actions + Pages 静态部署。原有 H.4.1、美债收益率、SOFR−IORB、SRF、ON RRP、TGA、Fed RSS 及页面风格保留。

## 已实现

- **美元流动性**：准备金、贴现窗口、国债/MBS 持仓、银行存款/信贷、M2；SOFR 成交量及 1/25/75/99 分位；EFFR/SOFR−IORB 及 5/20 交易日均线；4/13 周变化；统一单位并限定向后匹配的净流动性代理。
- **通胀**：CPI/核心 CPI、最终需求 PPI/核心 PPI、PCE/核心 PCE、住房能源、盈亏平衡通胀率；同比、环比、3/6 月复合折年率；CPI 官方同比另用未季调指数。Median CPI、Trimmed Mean PCE、Sticky CPI 原序列本身为增长率，不重复计算。克利夫兰联储 Nowcast 公开表提供 CPI/PCE 及核心预测的环比、同比、季度折年率。
- **就业**：非农与 ADP 增量、非农 3 月均值、11 个互斥行业贡献本月/上月比较、初请/四周均值/续请、U3/U6、参与率/就业人口比及 25–54 岁、时薪/工时、临时工、全兼职、JOLTS、萨姆规则。ADP 原单位为人，BLS 非农为千人，分别展示。
- **金融风险**：NFCI、STLFSI4、贷款标准、VIX、实际利率、广义美元、NY Fed ACM 10 年期限溢价。四组 ICE 信用利差因预先许可要求仅显示来源和缺失原因。
- **增长**：GDP/GDPNow、实际消费/收入、零售、储蓄、工业生产/产能、订单、房地产、消费者信心、拖欠率、企业税后利润。
- **财政与供给**：QRA 公告/明确的下一期日期、拍卖分配/新旧接口合并、日发行/偿还/净融资、T-bill 占比、未来到期结构、回购、收支、税收、利息分项汇总、TIC 总持仓及中日持仓。
- **日历**：BLS/BEA ICS、FOMC 会议结束日、Fed 统计发布 JSON、NY Fed 经济指标日历、国债拍卖截止时间、QRA 官方后续日期。已知时刻转北京时间并保留原时区；无时刻显示全天/时间未提供。

趋势提供 6 月、1/3/5/10/20 年范围，受真实可用历史限制。展示最新、上期、差值、观测日期、单位、频率、季调、来源和状态；BLS/BEA 发布计划日期仅在与源更新时间一致时注明依据；未核验时明确标记，FRED 更新时间不冒充发布日期。到期结构按最新余额快照向前显示所选期限。

## 运行与验证

Node 22.12+、Python 3.12+；Node 14 不适用。

```sh
npm ci
python -m pip install -r requirements.txt
python scripts/collect.py
python scripts/validate_snapshot.py
npm run dev
```

默认 `http://127.0.0.1:5173/macro-monitor/`。仓库自带真实快照，离线可展示。

```sh
python -m unittest discover -s tests -v
npm test
npm run build
```

逐项来源、许可、原始单位、频率和季调见 [docs/SERIES_AUDIT.csv](docs/SERIES_AUDIT.csv)，计算及限制见 [docs/SOURCES.md](docs/SOURCES.md)，测试记录见 [docs/VALIDATION.md](docs/VALIDATION.md)。

## 采集、缓存与部署

- `FRED_API_KEY` 可选，只从 Python 进程环境读取；未配置时使用 FRED 官方 CSV。Python 不自动读取 `.env`。Actions 从 Repository Secrets 注入，禁止使用 `VITE_*` 存放 key。
- 每源独立超时/重试/校验；同一源站连续 3 次可重试连接失败则暂停本轮请求，其他源照常。失败保留最后成功值、元数据和成功时间并标 stale。无历史显示 missing，真实零值保留。许可不允许公开的序列不发布数值。
- `scripts/seed/` 存放 2026-12-11 本地核验的 94 项 FRED 原始序列备用历史（7,437 条观测）及来源审计；仅在无历史缓存时恢复。核心长周期序列可用更久，其他按初始可用范围展示。失败仍显示旧数据，云端重新获取成功后自动替换为完整历史；不覆盖已有成功缓存或授权受限序列。
- 月度计算按确切月份，周变化按 28/91 天，不以数组位置替代日期。跨频率只在明确公式内有界向后匹配并保留分量日期，不使用未来数据。
- 快照原子写入、紧凑存储。缓存损坏时停止，工作流独立校验快照。`vintage.capturedAt` 和依赖字段为第三期预留，不声称已实现首次发布/历史修订追踪。
- FRED 日频超龄 5 日、周频 16 日、月频 75 日、季频 200 日；操作/日历等另有阈值。它们是维护规则，并非官方更新承诺。TIC 按月末、未来到期表按余额快照日期检查超龄。
- 沿用 `.github/workflows/pages.yml`：main 推送、手动或 UTC 每小时第 17 分钟，测试→采集→校验→缓存提交→构建→部署。北京时间也是每小时第 17 分钟；Actions 可能延迟。
- Pages Source 使用 GitHub Actions。默认 `/macro-monitor/`；独立域名或用户主页用 Repository Variable `PAGES_BASE_PATH=/`。未改变现有环境权限或 Secrets。
- PR 独立测试和构建，不进行带 key 的采集。远程 CI/部署需以实际运行结果为准。
- 子分支 `codex/official-nowcast-calendars` 可独立运行 `.github/workflows/branch-preview.yml`，验证源站采集、更新本分支缓存并上传静态预览产物；不会向 Pages 发布或更新 `main`。

## 覆盖边界

ICE 高收益/投资级/BBB/CCC 信用利差需预先再分发许可；Nowcast 只显示官方当前预测期，不构造历史模型预测；NY Fed 全部市场操作日程另保留官方入口；QRA 融资金额在官方文件中，当前自动采集公告元数据；TIC 当前为表 5 滚动 13 个月，不是完整跨境流量库。未用模拟值或其他指标替代。

第三期修订追踪、综合评分、回测与利率概率模型未实施。湖南/长沙、国企整合、AI SEC 入口继续保留。
