"""Run with python tests/test_context_engine.py from plugin root.
Only validates lossless reconstruction, source separation and goal locking.
Does not claim to validate model accuracy, authenticity or legal conclusions.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from context_engine import Document, query_plan, restore_context, audit_sources, verify_exact

RUN=[]
def check(label,cond):
    assert cond,label
    RUN.append(label)
    print('PASS',label)

orig=' 4，把它的“语境还原”纳入我们自己的插件 ';
goal='我方主张医院承担民事责任，同时追究个人违法犯罪责任'
p=query_plan(orig,goal,prior_subject='案件争点与民刑交叉分析引擎',expansion_terms=['文书上下文恢复'])
check('原话逐字锁定',p.original==orig)
check('诉讼目标逐字锁定',p.locked_goal==goal and all(q.retrieval_only for q in p.queries))
check('多轮指代只补检索词',any('案件争点与民刑交叉分析引擎' in x.text for x in p.queries) and p.original==orig)
p2=query_plan('把它继续完善',goal)
check('歧义指代不能凭空补造',len(p2.unresolved_references)==1 and len(p2.queries)==1)

D1=Document('判决书-1',
 '原告称双方订立合同，已有收货录像。\n'
 '医院主张副院长无权代表医院。\n'
 '但录像显示医院工作人员组织接收标的物。\n'
 '是否构成表见代理仍需审查相对人的信赖及权利外观。\n'
 '不能仅凭个人涉刑线索排除单位民事责任。',
 'root-hospital-2024','判决书','2024-05-01')
D2=Document('证言-1','证人甲转述乙称医院曾授权副院长。','root-actor-B','笔录','2024-05-03')
D3=Document('证言-2','证人丙复述乙关于授权的说法。','root-actor-B','笔录','2024-05-04')
blocks=restore_context('医院工作人员组织接收标的物',[D1,D2,D3],top_k=2,neighbor_lines=1)
check('相关命中合并并恢复相邻段落',any('医院主张副院长无权代表医院' in b.exact_context and '但录像显示' in b.exact_context for b in blocks))
check('精确原文及字节位置回溯',all(verify_exact(b,[D1,D2,D3]) for b in blocks))
check('限定和否定语保留',any('医院主张副院长无权代表医院' in b.exact_context for b in blocks))
check('文书区隔不跨文书拼接',all(b.doc_id in ('判决书-1','证言-1','证言-2') and not ('证人甲' in b.exact_context and '证人丙' in b.exact_context) for b in blocks))
check('同源证言不双重计算',audit_sources([D2,D3])['registered_root_groups']==1)
check('原始文书内顺序始终不倒置',all(b.start<=b.end and b.exact_context==D1.body[b.start:b.end] for b in blocks if b.doc_id=='判决书-1'))

c1=Document('法条甲','对某二审生效判决可依法律规定向上一级法院申请再审。\n但存在法定例外。','root-A')
c2=Document('法条乙','不存在所有案件先向原审法院申请，被驳回才向上一级法院申请的法定前置顺序。','root-B')
rr=restore_context('二审再审申请 法定前置顺序',[c1,c2],top_k=4)
check('有争议条款原始限定语可回查',all(verify_exact(b,[c1,c2]) for b in rr))
check('不能把两个不同来源原文合成一份',all(b.doc_id in {'法条甲','法条乙'} for b in rr))

big=Document('长段','权限。\n'+'原始补充内容'*30+'。\n但仍有例外。','root-C')
b=restore_context('原始补充内容',[big],top_k=1,neighbor_lines=1,max_context_chars=40)
check('长度超预算明确报警而不静默剪裁',b[0].over_budget and verify_exact(b[0],[big]))

try:
    restore_context('权限',[D1,D1])
    raise AssertionError('重复文书编号未被拒绝')
except ValueError:
    check('重复doc_id被拒绝',True)

print('通过',len(RUN),'项上下文保真结构测试')
