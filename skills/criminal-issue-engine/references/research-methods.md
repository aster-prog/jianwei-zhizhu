# 刑事推理方法来源及吸收边界（2026-10-23 核对）

1. LegalOne：LEAD结构化代理流程、四阶段轨迹生成、从记忆到理解到推理的课程训练。https://github.com/CSHaitao/LegalOne 。吸收流程分层，不表示安装模型权重。
2. DISC-LawLLM：法律三段论、司法要素提取、检索增强与法律推理微调。https://github.com/FudanDISC/DISC-LawLLM 。不引用历史排行榜宣称2026年最优。
3. CrimeKgAssitant：罪名知识图谱、分类器和罪名咨询。https://github.com/liuhuanyong/CrimeKgAssitant 。分类输出只能生成候选，原仓库样例中公开无罪事实也会被配罪，不能直接当作刑事结论。
4. CAIL：罪名、法条、刑期分任务评测。https://github.com/china-ai-law-challenge/CAIL 。罪名预测与诉讼实证推理不同，补充证据闭环/程序身份评估。
5. 最高检2025-08-18：证据摘录→事实认定→法律分析。https://www.spp.gov.cn/spp/ztk/dfld/202508/t20250818_704846.shtml 。
6. 最高检2026-05-31：人员、行为、时间、地点、结果的关联与主观要件精细化。https://www.spp.gov.cn/spp/llyj/202605/t20260531_728580.shtml 。
7. 最高检2026-04-10：全案证据、客观证据、亲历审查与无罪/罪轻证据并审。https://www.spp.gov.cn/spp/llyj/202604/t20260410_725649.shtml 。
8. 《结构分析(2).pdf》用户提供的工作原则：重构问题、时序恢复、材料语境与来源独立性、Clink条文及案例链接、行为→单位→个人交叉责任；没有把 PDF 变成法条或证据。

这些来源只提供可复用方法。模型权重、训练集、外部API和实际推理次数均不因将方法写入本插件而自动产生。
