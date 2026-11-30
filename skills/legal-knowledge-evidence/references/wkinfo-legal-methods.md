# 威科公开方法与见薇知著独立实现边界
- 威科 MCP 官方入口：https://mcp.wkinfo.com.cn/ ；快速开始：https://mcp.wkinfo.com.cn/docs 。法律问题走 `search_law`；法名条号走 `search_law_article`；案情与争议走 `search_case`；案号走 `search_case_keyword`；引证校验 `legal_citation`。官方 FAQ：https://mcp.wkinfo.com.cn/docs/faq 明确不同套餐与授权要求。
- 官方类案接口说明：https://mcp.wkinfo.com.cn/docs/tools/search_case ，强调自然语言案情/争点/裁判观点；关键词接口 https://mcp.wkinfo.com.cn/docs/tools/search_case_keyword 。
- 威科检索服务可发现材料，但不直接产生已核原文。平台法条页面及授权数据需在有权限时取得，未经权限不能声称连接成功。
- 最高法法〔2024〕92号《人民法院案例库建设运行工作规程》官方全文：https://www.court.gov.cn/zixun/xiangqing/431662.html ，第19、21条要求检索入库案例，参考案例可用于说理不作为裁判依据；当事人将入库案例作为控辩理由提交，裁判文书须回应。
- 本插件独立实现：案件命题语义扩展（以规则/事实图为初版）、按类型分轨、原文内逐字比对、行为时效初步校验、类案变量差异、策略动作；不声称实现威科专有算法、自动接通付费MCP、基于真实案例数据库训练的预测功能。误引、法源版本、冲突与用户诉求覆盖分别定位。
