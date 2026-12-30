import unittest
import live_engine as live
from test_source_jurisdiction_conduction import d,parse,ds,cc
from procedural_foundation_audit import normalize_case_family

LOW='（2025）甲0101民初41号'
APPEAL='（2026）甲01民终42号'
DECISION='（2025）甲01委赔43号'
REVIEW='（2026）甲委赔监44号'
ORIGIN='（2025）甲0101法赔45号'

def appellate(text):
    return d('SYN-A',APPEAL,'民事判决书',f'示范中级人民法院\n民事判决书\n{APPEAL}\n{text}\n判决如下：驳回上诉。')

def supervise(text):
    return d('SYN-B',REVIEW,'决定书',f'示范高级人民法院赔偿委员会\n决定书\n{REVIEW}\n{text}\n决定如下：驳回申诉。二〇二六年三月九日')

class Targets(unittest.TestCase):
    def test_mixed_spacing_normalized_anchors_not_modified(self):
        phrase='不服示范区人民法院( 2025) 甲0101 民初41 号民事判决，向本院提起上诉。'
        row=appellate('上诉人甲某'+phrase)
        a,corpus=parse(row)
        self.assertEqual(ds.appeal_parent(row,APPEAL),LOW)
        link,=a['links']
        self.assertEqual(link['from_case_id'],LOW)
        self.assertTrue(ds.checked_anchor(corpus,link['source_anchor']))
        self.assertEqual(link['source_anchor']['exact'],phrase)

    def test_target_not_other_cited_decision(self):
        row=supervise(f'申诉人乙某不服示范中级人民法院赔偿委员会{DECISION}决定，向本院提出申诉。另见{ORIGIN}决定。')
        a,_=parse(row)
        self.assertEqual(a['written_date'],'2026-03-09')
        self.assertEqual([r['from_case_id'] for r in a['links']],[DECISION])

    def test_no_secondary_route_for_denial_or_quotation(self):
        for lead in ['上诉人甲某陈述，','当事人甲某称，','证人称：','甲某来信称：','上诉状载明，甲某','若甲某','本院未收到甲某因',
                     '没有证据表明甲某因','甲某并非因','上诉人甲某称，','申诉书中写道：','甲某“','甲某不服（2025）甲0101民初46号决定，亦']:
            with self.subTest(lead=lead):
                doc=appellate(f'{lead}不服{LOW}民事判决，向本院提起上诉。')
                self.assertIsNone(live._verified_appeal_link({},[doc],LOW,APPEAL))
                case={'case_id':APPEAL,'claim':'核查关系','documents':[doc]}
                case,_=live._dossier_prepare(case)
                self.assertFalse(any(x.get('parent_case_id') for x in case['case_family']['cases']))
                self.assertFalse(normalize_case_family(case)[1]['proceeding_links'])
                w,_=parse(supervise(f'{lead}不服{DECISION}决定，向本院提出申诉。'))
                self.assertFalse([r for r in w['links'] if r['source_status']=='SOURCE_REPORTED_PROCEDURAL_SUCCESSION'])

    def test_only_current_request(self):
        for lead,current in [('请求事项一、',True),('请求事项：一、请求依法',True),('本次不再坚持以下请求事项一、',False),('本案并无该项请求事项一、',False),('曾提出以下请求事项一、',False)]:
            a,_=parse(d('SYN-R',DECISION,'代理意见',f'{lead}撤销{ORIGIN}决定。'))
            links=(a or {}).get('links',[])
            self.assertEqual(len(links),int(current))
            for item in links:self.assertEqual(item['source_status'],'PARTY_REPORTED_RELATION_PENDING_CORROBORATION')

    def test_exact_body_only(self):
        rel=dict(from_case_id=LOW,to_case_id=APPEAL,link_kind='CIVIL_APPEAL_TARGET_REPORTED',
                 source_anchor={'exact':'不服'+LOW+'民事判决，向本院提起上诉。','doc_id':'r'},jurisdiction_scope={'candidate':'CIVIL_APPEAL_TARGET'})
        f=dict(case_matrix=[{'case_id':LOW},{'case_id':APPEAL,'parent_case_id':LOW}],proceeding_links=[rel])
        for suffix in ('','之一','之二'):
            body='示范区人民法院民事判决书'+LOW+suffix+'判决如下：驳回诉请。'
            actions={'l':dict(case_id=LOW,action_id='l',evidence_refs=['l'],original_human_context=body,source_field='events'),
                     'r':dict(case_id=APPEAL,action_id='r',evidence_refs=['r'])}
            events={i:dict(exact_event_liability_links={domain:[] for domain in cc.DOMAINS}) for i in actions}
            for fields in ({},{'l':dict(exact_supplied_text=body,field_id='body',content_sha256=ds.sh(body))}):
                parent,=cc._project_case_links(f,actions,events,fields)
                self.assertEqual(parent['source_action_ids'],['l'] if not suffix and fields else [])
                self.assertFalse(parent['documentary_stage_link_verified'])

    def test_dates_remain_separate(self):
        row=d('SYN-F',LOW,'立案审批表',f'示范区人民法院\n立案审批表\n{LOW}\n收件日期\n2025年1月2日\n立案日期\n2025年1月3日\n')
        r,corpus=parse(row)
        self.assertTrue(all(ds.checked_anchor(corpus,i['source_anchor']) for i in r['reports']))
        self.assertEqual([(i['report_kind'],i['reported_date']) for i in r['reports']],[('FILING_MATERIAL_RECEIPT','2025-01-02'),('FILING_ACCEPTANCE','2025-01-03')])
        self.assertIsNone(parse(dict(row,case_id=APPEAL))[0])
        self.assertIsNone(parse(dict(row,body='据称'+row['body']))[0])

    def test_classification_does_not_remove_original_judgment(self):
        import machine_context_corpus as mc
        body=f'示范区人民法院\n民事判决书\n{LOW}\n本院认为，应予审查。判决如下：驳回全部诉请。'
        did='SYN-J'
        def accepted(text,record=None,context=None):
            c=mc.build([d(did,LOW,'民事判决书',text)])
            rec={'case_id':LOW,'source_root':did,'evidence_refs':[did],'source_record_digest':'demo',
                 'actor_ids':['court'],'original_human_context':context or text,'action_id':'event',
                 'record_id':record or 'DOCUMENTARY-SOURCE:'+ds.dig([LOW,[did]])[:32],
                 'documented_procedure_event_type':'JUDGMENT'}
            result={'machine_context_intake':c,'origin_master_action_ledger':{'actions':[rec]}}
            return bool(list(ds.verified_carriers(result,{did:c['sources'][0]})))
        self.assertTrue(accepted(body))
        self.assertFalse(accepted(body,record='DOCUMENTARY-SOURCE:other'))
        self.assertFalse(accepted(body,context='仅有摘要'))
        self.assertFalse(accepted(body.replace(LOW,LOW+'之一')))
        self.assertFalse(accepted(body.replace('判决如下：','当事人请求：')))
        self.assertFalse(accepted(body.replace('民事判决书','民事裁定书')))
        self.assertFalse(accepted(body+'另案判决如下：驳回诉请。'))
