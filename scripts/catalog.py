"""Requested series; actual units, frequency, seasonal adjustment and rights are verified at collection."""
GROUPS = {
 '美国流动性': '''
WALCL|Fed 总资产
WRESBAL|银行准备金
WPC|贴现窗口一级信贷
TREAST|Fed 国债持仓
WSHOMCB|Fed MBS 持仓
DPSACBW027SBOG|商业银行存款
TOTBKCR|商业银行信贷
M2SL|M2
EFFR|有效联邦基金利率
IORB|准备金利率
SOFR|SOFR
RRPONTSYD|ON RRP 历史
WTREGEN|TGA（周平均）
WDTGAL|TGA（周三时点）
GDP|名义 GDP
DGS2|2 年国债收益率历史
DGS5|5 年国债收益率历史
DGS10|10 年国债收益率历史
DGS30|30 年国债收益率历史
''',
 '通胀': '''
CPIAUCSL|CPI（季调）|price
CPIAUCNS|CPI（未季调，官方同比口径）|nsa_price
CPILFESL|核心 CPI（季调）|price
CPILFENS|核心 CPI（未季调，官方同比口径）|nsa_price
PPIFIS|最终需求 PPI|price
PPIFES|核心最终需求 PPI|price
PCEPI|PCE 价格指数|price
PCEPILFE|核心 PCE 价格指数|price
CUSR0000SAH1|住房 CPI|price
CPIENGSL|能源 CPI|price
T5YIE|5 年盈亏平衡通胀率
T10YIE|10 年盈亏平衡通胀率
T5YIFR|5 年后 5 年通胀预期
MEDCPIM158SFRBCLE|Median CPI（单月折年率）
PCETRIM12M159SFRBDAL|Trimmed Mean PCE（同比）
STICKCPIM159SFRBATL|Sticky CPI（同比）
''',
 '就业': '''
PAYEMS|非农就业总量|employment
USPRIV|私人部门就业|employment
USGOVT|政府就业|industry
ADPMNUSNERSA|ADP 私营就业|employment
ADPWNUSNERSA|ADP 周度就业
ICSA|初请失业金
IC4WSA|初请四周均值
CCSA|续请失业金
UNRATE|U3 失业率
U6RATE|U6 失业率
CIVPART|劳动参与率
EMRATIO|就业人口比
LNS11300060|25–54 岁参与率
LNS12300060|25–54 岁就业人口比
CES0500000003|平均时薪|wage
AWHAETP|平均每周工时
TEMPHELPS|临时工就业
LNS12500000|全职就业
LNS12600000|兼职就业
JTSJOL|JOLTS 职位空缺
JTSHIL|JOLTS 招聘
JTSQUL|JOLTS 主动离职
JTSLDL|JOLTS 裁员
SAHMREALTIME|萨姆规则（实时）
USMINE|采矿及伐木|industry
USCONS|建筑|industry
MANEMP|制造业|industry
USTPU|贸易运输及公用事业|industry
USINFO|信息业|industry
USFIRE|金融活动|industry
USPBS|专业及商业服务|industry
USEHS|教育及医疗服务|industry
USLAH|休闲及酒店|industry
USSERV|其他服务|industry
''',
 '金融风险': '''
BAMLH0A0HYM2|高收益债信用利差
BAMLC0A0CM|投资级信用利差
BAMLC0A4CBBB|BBB 信用利差
BAMLH0A3HYC|CCC 及以下信用利差
NFCI|芝加哥金融状况指数
STLFSI4|圣路易斯金融压力指数
DRTSCILM|大中型企业贷款标准净收紧比例
VIXCLS|VIX
DFII10|10 年实际利率
DTWEXBGS|广义美元指数
''',
 '经济增长': '''
GDPC1|实际 GDP
GDPNOW|GDPNow（模型估算）
PCEC96|实际个人消费
DSPIC96|实际可支配收入
RSAFS|零售销售
PSAVERT|个人储蓄率
INDPRO|工业生产
TCU|产能利用率
AMTMNO|制造业新增订单
DGORDER|耐用品订单
HOUST|新屋开工
PERMIT|建筑许可
HSN1F|新屋销售
UMCSENT|密歇根消费者信心
DRCCLACBS|信用卡贷款拖欠率
CP|企业税后利润（不含 IVA/CCAdj）
''',
 '财政与美债': '''
MTSDS133FMS|联邦财政盈余或赤字
MTSR133FMS|联邦财政收入
MTSO133FMS|联邦财政支出
'''
}
CATALOG = []
for group, rows in GROUPS.items():
 for line in rows.strip().splitlines():
  parts = line.split('|')
  CATALOG.append(dict(id=parts[0], name=parts[1], group=group, kind=parts[2] if len(parts)>2 else 'level'))

OFFICIAL_LINKS = [
 dict(name='QRA 季度再融资与融资估算', group='财政与美债', url='https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding', reason='QRA 指标抓取最近一期公告与下一期明确日期；融资金额见官方文件，不从惯例推算日程。'),
 dict(name='TIC 国际资本流动及海外美债持仓', group='财政与美债', url='https://home.treasury.gov/data/treasury-international-capital-tic-system', reason='已接入 TIC 表 5 总持仓及日本、中国大陆持仓；跨境净流量及全国家历史表尚未接入。'),
 dict(name='Inflation Nowcast', group='通胀', url='https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting', reason='已接入官方预测表，环比、同比、季度折年率；仅当前官方预测期，不伪造历史预测。'),
 dict(name='NY Fed 发布安排与市场操作', group='日历', url='https://www.newyorkfed.org/research/calendars/nationalecon_cal', reason='已接入官方经济指标日历；全部市场操作安排仍以纽约联储市场操作页为准。'),
 dict(name='Fed 统计发布安排', group='日历', url='https://www.federalreserve.gov/data/releaseschedule.htm', reason='已接入官方 JSON 统计发布日历；日期和时刻以原始安排为准。'),
 dict(name='Treasury 拍卖日程', group='日历', url='https://www.treasurydirect.gov/auctions/upcoming/', reason='以官方最新安排为准。'),
]
