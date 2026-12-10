# 官方来源与使用依据

核验日期：2026-12-10。以下记录是实施依据；条款变更、商业化、增加第三方内容时需重新核验。公开可访问不自动代表允许再分发。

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
| 经济日历 | [BLS 计划](https://www.bls.gov/schedule/)；`https://www.bls.gov/schedule/news_release/bls.ics` | 官方 ICS，TZID / UTC 时间，界面转 Asia/Shanghai；不推算未来日程 | HTTP 403，缺失 |

金额归一为十亿美元，利率保留官方百分数。SRF 与 ON RRP 是操作流量/接受金额，TGA 与 H.4.1 是账户/资产余额，不混用。没有计算“净流动性”代理指标，以免把不同日期、口径混为同一时点。

## 全球市场行情

使用 [TradingView 官方 Mini Chart](https://www.tradingview.com/widget-docs/widgets/charts/mini-chart/) 组件直接展示 `NASDAQ:SOX`、`NASDAQ:NBI`、`COMEX:GC1!` 和 `TSE:TOPIX`，保留归属与跳转原始行情链接。四个符号均已核验原始行情页存在。交易所授权及网络条件可能导致延迟、行情不可嵌入或组件加载失败，详见 [TradingView 数据 FAQ](https://www.tradingview.com/widget-docs/faq/data/)。黄金为 COMEX 近月连续合约，并非固定月份合约。本项目不抓取、缓存或再发布这些第三方行情数值。

## 再使用依据

- [Fiscal Data Licensing](https://fiscaldata.treasury.gov/about-us/#licensing)：允许复制、适配、再分发，适用于商业和非商业用途。页面/JSON 保留原始来源。
- [Fed Board Copyright/trademark](https://www.federalreserve.gov/disclaimer.htm)：除另行注明，理事会原创信息可复制分发并注明来源；第三方材料、徽标不在此范围内。本项目仅提取数值和 RSS 元数据。
- [NY Fed Terms of Use](https://www.newyorkfed.org/privacy/termsofuse)：许可有条件；保留归属、基准利率声明及转换说明。完整声明随 JSON 和页面提供；数据按原条款使用，不施加额外限制。
- [BLS Copyright Information](https://www.bls.gov/opub/copyright-information.htm)：BLS 发布材料通常可再使用并建议注明来源；只采集官方日程元数据，不使用徽标。
- [Treasury XML](https://home.treasury.gov/treasury-daily-interest-rate-xml-feed) 与 [Treasury 网站政策](https://home.treasury.gov/subfooter/site-policies-and-notices)：提供官方机器可读利率。采用联邦职务作品/数值事实的再使用依据，不声称网站所有内容均可自由使用；无图像、品牌或第三方内容。

未使用 FRED 镜像作为失败回退，不绕过限流、证书校验、验证码或访问控制。请求失败显示缺失或保留历史。

## 时效与维护

H.4.1 官方 DDP 已公告将在 2027 年退出部分下载功能。项目直接解析当前发布页，未依赖即将退役的 CSV 预设包；HTML 格式仍可能变化，届时保留历史并报解析失败。可迁移到同页官方 XML，但需重新核验 series/单位。不能直接切换到未核验再分发条款的数据聚合商。

年度利率请求当前及上一年，保留最近约 400 个名义收益率交易日；NY Fed 最新 200 场操作为滚动窗口，FiscalData 最新 500 行涵盖约 125 个工作日。H.4.1 首次仅一个周三观测，此后积累，不伪造回填历史。对 source 失败的缓存不更新 lastSuccessAt；JSON generatedAt 只表示整个采集流程运行时间。
