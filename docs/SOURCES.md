# 官方来源与使用依据

原有来源核验日期：2026-12-10；第一、二期扩展核验：2026-12-11。以下记录是实施依据；条款变更、商业化、增加第三方内容时需重新核验。公开可访问不自动代表允许再分发。

| 模块 | 官方接口 / 文档 | 口径、单位、频率 | 本机实测 |
| --- | --- | --- | --- |
| 国债名义收益率 | [Treasury XML 文档](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed)；`https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value=2026` | `NEW_DATE`，`BC_2YEAR/5YEAR/10YEAR/30YEAR`，百分数，工作日 | 通过 |
| TIPS 实际利率 | 同接口 `data=daily_treasury_real_yield_curve` | `TC_5YEAR/10YEAR/30YEAR`，百分数；TIPS 无 2Y，不补造 | 通过 |
| SOFR − IORB | [NY Fed API 文档](https://markets.newyorkfed.org/static/docs/markets-api.html)；`/api/rates/secured/sofr/last/90.json`；[Fed Board IORB](https://www.federalreserve.gov/monetarypolicy/reserve-balances.htm)；[官方 XML](https://www.federalreserve.gov/releases/prates/data/FRB_PRATES_xml.zip) | SOFR `effectiveDate` / `percentRate`，IORB XML `RESBM_N.D` / `TIME_PERIOD` / `OBS_VALUE`；同一日期两项百分数相减乘 100 得基点；缺失日期跳过 | 实测 90 个匹配日期 |
| ON RRP | NY Fed `/api/rp/reverserepo/all/results/last/200.json` | `Results`、`Overnight`、`Fixed Rate`；按 operationId 去重后按 operationDate 合计 totalAmtAccepted，美元除 1e9 | 通过 |
| SRF | NY Fed `/api/rp/repo/all/results/last/200.json` | `Results`、`Repo`、`Overnight`、`Full Allotment`；排除 note 标记测试/小额演练，同日合计。当天可能仅含已公布场次 | 通过 |
| TGA | [Fiscal Data API 文档](https://fiscaldata.treasury.gov/api-documentation/)；`https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/operating_cash_balance?sort=-record_date&page[size]=500` | 精确匹配 `Treasury General Account (TGA) Closing Balance` 行；当前 schema 的当日值在 `open_today_bal`，`close_today_bal` 为 null；百万美元除 1000 | 通过 |
| H.4.1 | [当前官方发布](https://www.federalreserve.gov/releases/h41/current/) | 解析 consolidated Table 5 Total assets 与 Table 1 continued Reserve balances 的 Wednesday 列；百万美元除 1000。验证行名、表标识和日期标题；变化即失败，不猜测列位 | 通过 |
| FOMC/货币政策公告 | [官方 RSS](https://www.federalreserve.gov/feeds/press_monetary.xml) | 原始标题、发布时间、链接；不仅有 FOMC，不翻译或转载正文 | 通过 |
| H.4.1 RSS | [官方 RSS](https://www.federalreserve.gov/feeds/h41.xml) | RSS 1.0/RDF，dc:date；技术/发布公告，非每周新增承诺 | 通过，最新条目较旧 |
| 经济日历 | [BLS 计划](https://www.bls.gov/schedule/)；`https://www.bls.gov/schedule/news_release/bls.ics` | 官方 ICS，TZID / UTC 时间，界面转 Asia/Shanghai；不推算未来日程 | 已接入；修复 BLS 自定义 TZID `US-Eastern` 为 `America/New_York`（兼容夏令时） |

金额归一为十亿美元，利率保留官方百分数。SRF 与 ON RRP 是操作流量/接受金额，TGA 与 H.4.1 是账户/资产余额，不混用。扩展期增加净流动性代理，严格限定日期匹配及单位，定义见下。

## 再使用依据

- [Fiscal Data Licensing](https://fiscaldata.treasury.gov/about-us/#licensing)：允许复制、适配、再分发，适用于商业和非商业用途。页面/JSON 保留原始来源。
- [Fed Board Copyright/trademark](https://www.federalreserve.gov/disclaimer.htm)：除另行注明，理事会原创信息可复制分发并注明来源；第三方材料、徽标不在此范围内。本项目仅提取数值和 RSS 元数据。
- [NY Fed Terms of Use](https://www.newyorkfed.org/privacy/termsofuse)：许可有条件；保留归属、基准利率声明及转换说明。完整声明随 JSON 和页面提供；数据按原条款使用，不施加额外限制。
- [BLS Copyright Information](https://www.bls.gov/opub/copyright-information.htm)：BLS 发布材料通常可再使用并建议注明来源；只采集官方日程元数据，不使用徽标。
- [Treasury XML](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) 与 [Treasury 网站政策](https://home.treasury.gov/subfooter/site-policies-and-notices)：提供官方机器可读利率。采用联邦职务作品/数值事实的再使用依据，不声称网站所有内容均可自由使用；无图像、品牌或第三方内容。

扩展期使用 FRED 官方 API/CSV，逐序列校验身份、单位、频率、季调和许可标签；不绕过限流、证书校验、验证码或访问控制。请求失败显示缺失或保留历史。

## 时效与维护

H.4.1 官方 DDP 已公告将在 2027 年退出部分下载功能。项目直接解析当前发布页，未依赖即将退役的 CSV 预设包；HTML 格式仍可能变化，届时保留历史并报解析失败。可迁移到同页官方 XML，但需重新核验 series/单位。不能直接切换到未核验再分发条款的数据聚合商。

年度利率请求当前及上一年，保留最近约 400 个名义收益率交易日；NY Fed 最新 200 场操作为滚动窗口，FiscalData 最新 500 行涵盖约 125 个工作日。H.4.1 首次仅一个周三观测，此后积累，不伪造回填历史。对 source 失败的缓存不更新 lastSuccessAt；JSON generatedAt 只表示整个采集流程运行时间。


## 第一、二期扩展来源与口径

完整逐项实测结果见 [SERIES_AUDIT.csv](SERIES_AUDIT.csv)。注册表是 `scripts/catalog.py`；采集时从每个 FRED 原始页面核对 `citation_short_title`、原始单位、频率、季调、更新时间及**本序列的许可标签**。未知身份、缺字段、未知许可、预先许可标签均不发布新数值。页面格式变化视为失败，保留最后成功缓存。

| 来源 | 机器接口 / 验证 | 注意事项 |
| --- | --- | --- |
| FRED | `fred/series/observations`（可选 `FRED_API_KEY`）；无 key 使用官方 `graph/fredgraph.csv?id=...&cosd=2004-01-01` | [API 文档](https://fred.stlouisfed.org/docs/api/fred/)、[许可](https://fred.stlouisfed.org/legal/)。仅允许 Public Domain: Citation Requested / Copyrighted: Citation Required 标签，并展示原始机构 via FRED 归属；四组 ICE OAS 为预先许可，未发布数值。 |
| NY Fed SOFR | `/api/rates/secured/sofr/search.json?startDate=2018-04-02` | volumeInBillions 为十亿美元；分位百分数；历史 `NA` 是缺失，不是零。各分位共享请求缓存。 |
| ACM | 官方 `ACMTermPremium.csv` 链接当前实际返回 OLE Excel；按签名/工作表结构解析 `ACM Daily` 的 `ACMTP10` | 日频、百分数；这是 Adrian–Crump–Moench 模型估计，不是官方预测。NY Fed 声明及模型归属保留。 |
| 财政部拍卖 | `v1/accounting/od/auctions_query` + `v1/accounting/od/treasury_securities_auctions_v2` | [官方字段](https://fiscaldata.treasury.gov/datasets/treasury-securities-auctions-data/)。旧接口已停更，按 CUSIP+拍卖日去重，新接口优先；新字段 `comp_auction_close_date`、`indir_bid_comp_par_awarded`、`prim_deal_comp_par_awarded`；竞争性获配分母为 inside+outside 竞争获配合计。未公布结果为空，不推算。 |
| DTS 融资 | `v1/accounting/dts/public_debt_transactions` | 按 Marketable 细项汇总日发行/偿还，排除非现金 TIPS 通胀增量、FFB；百万美元转十亿美元。发行减偿还为本项目现金净融资口径。 |
| MSPD 结构 | `v1/debt/mspd/mspd_table_1`、`mspd_table_3_market` | Bill 占比用 `total_mil_amt` / Total Marketable；到期表仅取最新月末，每个 CUSIP 只计非空 outstanding_amt 一次，避免重开券重复。未来到期表鲜度按 asOf 而非未来到期日。 |
| 回购 | `v1/accounting/od/buybacks_operations` | total_par_amt_accepted 美元转十亿美元，按操作日汇总；非市值。 |
| 税收 | `v1/accounting/mts/mts_table_4` | 精确选 Total -- Individual Income Taxes / Corporation Income Taxes 的 current_month_net_rcpt_amt；美元转十亿美元；不把小计和明细叠加。 |
| 利息 | `v2/accounting/od/interest_expense` | 月度费用分项汇总，包含政府账户和摊销，不等同预算净利息。 |
| TIC | [官方表 5](https://ticdata.treasury.gov/Publish/slt_table5.html) | 十亿美元、月末、滚动 13 个月；总计、日本、中国大陆分别采集。托管所在地不等于最终受益人国籍；notes/bonds 估值口径与国债面值不同，不能直接相减估算资金流。 |
| QRA | [最近一期文件页](https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents) | 限定正文内明确日期的公告组，采集标题、日期、原文链接及显式 next release 日期。原页未单列时区，不赋予未经证实的发布时间。 |
| 日历 | BLS ICS、BEA `news/schedule/ics/online-calendar-subscription.ics`、Fed `monetarypolicy/fomccalendars.htm` | UTC/TZID 正确解析；BLS 的 US-Eastern 映射 America/New_York。FOMC 仅结束日，不推断 14:00；跨月的特殊会议当前跳过并保留官方链接。拍卖收盘时刻来自新官方字段的 ET。 |

### 计算规则

- CPI/PPI/PCE 价格指数：环比 `(P/P[-1月]-1)*100`，同比使用 12 个月；3/6 个月折年率 `(P/P[-n月])**(12/n)-1` 再乘 100。缺月不拿上一条数据代替。CPI 季调同比另标，官方同比另用 CPIAUCNS/CPILFENS。Median CPI、Trimmed PCE、Sticky CPI 自身已是变化率。
- 非农及互斥行业：相邻月份存量差。3 月均值只使用完整连续月份的新增值，不混入私人部门与行业总量的重叠汇总。行业图单位千人；ADP 单独用人。
- 利差：同一生效日 SOFR/EFFR 减 IORB，乘 100 得 bp。5/20 均线为完整交易观测窗口。4/13 周为确切 28/91 天差值。
- 净流动性代理：WALCL/1000 − WDTGAL/1000 − RRPONTSYD，统一十亿美元，以总资产周三为锚，依赖只允许向后最多 3 天，保留 componentDates。WRESBAL 为周平均，原有 H.4.1 准备金卡为周三时点，两者不冒充同口径。
- FRED 更新时间是数据库更新时间，**不是** BLS/BEA 实际发布日期；仅对 BLS/BEA 主要发布族，官方日历中的计划日期与 FRED 更新同日才关联 releaseDate，并记录 releaseBasis/URL；该日期为官方计划，不当作发布实际时刻。其余无证据时 releaseDate=null。观测日期也不表示当时已可得；未开展第三期历史回测或 vintage 追踪。
- 图表使用各自的观测日历；跨序列缺失为 null，不插值、不补零，也不把日频依赖插进周频结果。不同单位不会合并为一条折线。

### 尚未自动化的部分

ICE OAS 需要预先许可；NY Fed 全部市场操作日程提供官方入口；QRA 金额/文件内容、TIC 完整国家及流量历史尚未结构化。BEA/BLS 数值主要通过 FRED 官方镜像，当前未实现独立 BEA API/BLS API 回退，不要求用户提供这些 key。


### 补齐官方 Nowcast 与发布日历

- [Cleveland Fed Inflation Nowcasting](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting)：按三个明确表题与六列数据解析 CPI、核心 CPI、PCE、核心 PCE 的环比、同比及季折年率。预测所属期间与网站显示更新时间分别保存，空白表示实际已公布或暂无预测，不使用零填。最新官方表不包含完整历史预测版本；此处不积累历史版本。按 [Cleveland Fed 使用条款](https://www.clevelandfed.org/privacy) 限非商业个人研究并注明来源，不代表官方数据或政策预测。
- [Fed 官方统计日历](https://www.federalreserve.gov/data/releaseschedule.htm) 页面公开 JSON `https://www.federalreserve.gov/data/statcalendar.json`：按月份及逗号分隔日期展开，时刻采用 America/New_York；无月份记录跳过。
- [NY Fed Economic Indicators Calendar](https://www.newyorkfed.org/research/calendars/nationalecon_cal)：解析官方表头年月、日期编号、明确 HH:MM 时刻及原始来源链接；仅跟随官方明确下一月链接，UTC 换算遵循美国东部夏令时。
