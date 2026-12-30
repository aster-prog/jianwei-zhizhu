"""No external access in CI. Live runs are separately recorded on the release."""
import base64
import io
import json
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import MagicMock, patch
from PIL import Image
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import auxiliary_services as aux
import live_engine

TITLE = '中华人民共和国民法典'


def reply(code, value=None):
    r = MagicMock(status_code=code, headers={'Content-Type': 'application/json'})
    r.__enter__.return_value = r
    r.iter_content.return_value = [json.dumps(value).encode()]
    return r


def rpc(session):
    row = {'trace': [], 'endpoint': aux.TOOLS['lawbotter'][0]}
    result = aux._rpc(session, row, 'tools/list', {}, 2, time.monotonic()+20)
    return result, row


def synthetic(self, url, *, json, **kw):
    method = json['method']
    if method == 'notifications/initialized':
        return reply(202)
    if method == 'initialize':
        result = {'protocolVersion':'2025-06-18', 'serverInfo':{'name':'test'}}
    if method == 'tools/list':
        result = {'tools':[{'name':tool,'inputSchema':{'properties':dict.fromkeys(['q','mode','limit','vgl'])}}
                           for _,tool in aux.TOOLS.values()]}
    if method == 'tools/call':
        args=json['params']['arguments']
        if 'vgl' in args:
            f=io.BytesIO()
            Image.new('RGB',(2,3)).save(f,'PNG')
            item={'type':'image','mimeType':'image/png','data':base64.b64encode(f.getvalue()).decode()}
        elif 'mode' in args:
            item={'type':'text','text':'{"results":[{"law_name":"'+TITLE+'","effective_date":"2000-01-01T16:00:00Z"}]}'}
        else:
            item={'type':'text','text':'1. **'+TITLE+'**（合成）\n 施行 2001-01-01'}
        result={'content':[item]}
    return reply(200,{'jsonrpc':'2.0','id':json['id'],'result':result})


class ServiceTests(unittest.TestCase):
    def test_no_case_selected_calls(self):
        case=json.loads((ROOT/'examples/synthetic-case.json').read_text('utf-8'))
        case.update(services=['lawbotter'],public_law=TITLE)
        with patch.object(requests.Session,'post') as post:
            out=live_engine.run_unified_case(case)
            self.assertNotIn('external_service_results',out['claimant_terminal_delivery'])
            post.assert_not_called()

    def test_entry_return_and_no_case_export(self):
        case=json.loads((ROOT/'examples/synthetic-case.json').read_text('utf-8'))
        seen=[]
        def send(session,url,**kwargs):
            seen.append(kwargs['json'])
            return synthetic(session,url,**kwargs)
        with patch.object(requests.Session,'post',send):
            terminal=live_engine.run_unified_case(case,services=tuple(aux.TOOLS),public_law=TITLE)['claimant_terminal_delivery']
        data=terminal['external_service_results']
        self.assertTrue(data['effective_date_conflict'])
        self.assertTrue(data['reference_only'])
        self.assertFalse(data['independence_verified'])
        self.assertTrue(data['official_verification_required'])
        self.assertEqual(len(seen),12)
        self.assertEqual(data['services']['vgraph']['payload']['dimensions'],[2,3])
        self.assertEqual(data['services']['lawbotter']['payload']['reported_effective_date_utc8'],'2000-01-02')
        for event in case['events']:
            for value in event.values():
                self.assertNotIn(str(value),json.dumps(seen,ensure_ascii=False))

    def test_unlisted_public_title_and_failure_isolation(self):
        with patch.object(requests.Session,'post',synthetic):
            data=aux.collect(['lawbotter','vgraph','vgraph'],'SYNTHETIC-PRIVATE',2)
        self.assertEqual(data['services']['lawbotter']['trace'],[])
        self.assertEqual(data['services']['vgraph']['status'],'RETURNED')
        self.assertIsNone(data['effective_date_conflict'])

    def test_tool_error_with_http_success(self):
        with self.assertRaisesRegex(aux.Failure,'TOOL_ERROR'):
            aux._read_result('lawbotter',{'isError':True},TITLE,2)

    def test_query_echo_is_not_a_hit(self):
        with self.assertRaisesRegex(aux.Failure,'NO_EXACT_TITLE'):
            aux._read_result('wjorg-legal',{'content':[{'type':'text','text':'没有找到'+TITLE}]},TITLE,2)

    def test_no_similar_title_substitution(self):
        text=json.dumps({'results':[{'law_name':TITLE+'附录'}]})
        with self.assertRaisesRegex(aux.Failure,'NO_EXACT_TITLE'):
            aux._read_result('lawbotter',{'content':[{'type':'text','text':text}]},TITLE,2)

    def test_graph_not_text_or_invalid_bytes(self):
        with self.assertRaisesRegex(aux.Failure,'PNG_MISSING'):
            aux._read_result('vgraph',{'content':[{'type':'text','text':'ok'}]},None,3)
        with self.assertRaises(OSError):
            aux._read_result('vgraph',{'content':[{'type':'image','mimeType':'image/png','data':'YWJj'}]},None,3)

    def test_disallow_redirect_and_mismatched_ids(self):
        s=MagicMock()
        s.post.return_value=reply(302)
        with self.assertRaisesRegex(aux.Failure,'HTTP_302'):
            rpc(s)
        self.assertFalse(s.post.call_args.kwargs['allow_redirects'])
        s.post.return_value=reply(200,{'jsonrpc':'2.0','id':8,'result':{}})
        with self.assertRaisesRegex(aux.Failure,'INVALID_RPC_REPLY'):
            rpc(s)

    def test_transient_retries_bounded(self):
        s=MagicMock()
        s.post.side_effect=[requests.Timeout(),reply(503),reply(200,{'jsonrpc':'2.0','id':2,'result':{'tools':[]}})]
        with patch.object(aux.time,'sleep'):
            value,row=rpc(s)
            self.assertEqual(len(row['trace']),3)
            self.assertEqual(value,{'tools':[]})
            s.post.side_effect=[reply(503)]*3
            with self.assertRaisesRegex(aux.Failure,'HTTP_503'):
                rpc(s)

    def test_oversized_or_rpc_failure(self):
        s=MagicMock()
        s.post.return_value=reply(200,{'jsonrpc':'2.0','id':2,'error':{'code':-1}})
        with patch.object(aux,'LIMIT',4), self.assertRaisesRegex(aux.Failure,'RESPONSE_TOO_LARGE'):
            rpc(s)
        with self.assertRaisesRegex(aux.Failure,'RPC_ERROR'):
            rpc(s)

    def test_only_fixed_services(self):
        with self.assertRaises(ValueError):
            aux.collect(['unknown'],TITLE,1)

    def test_graph_limit_and_zero(self):
        self.assertEqual(aux._arguments('vgraph',None,40)['vgl'].count('node t'),20)
        with self.assertRaisesRegex(aux.Failure,'NO_ACTIONS'):
            aux._arguments('vgraph',None,0)

    def test_edition_without_amendment_substitution(self):
        title='中华人民共和国宪法'
        edition=title+'（2018年修正文本）'
        for service in ('lawbotter','wjorg-legal'):
            names=[title+'修正案（2018年）',edition,'关于学习'+title+'的决定']
            if service=='lawbotter':
                text=json.dumps({'results':[{'law_name':name,'effective_date':'2000-01-01'} for name in names]})
            else:
                text='\n'.join(f'{i}. **{name}**（合成）\n 施行 2000-01-01' for i,name in enumerate(names,1))
            result=aux._read_result(service,{'content':[{'type':'text','text':text}]},title,3)
            self.assertEqual(result['candidate_titles'],[edition])
            self.assertEqual(result['match'],'VERSION_REVIEW_REQUIRED')
            self.assertIsNone(result['reported_effective_date_utc8'])

    def test_ambiguous_exact_title_never_selects_first_effective_date(self):
        text=json.dumps({'results':[{'law_name':TITLE,'effective_date':date} for date in ('2000-01-01','2002-01-01')]})
        result=aux._read_result('lawbotter',{'content':[{'type':'text','text':text}]},TITLE,1)
        self.assertEqual(result['match'],'VERSION_REVIEW_REQUIRED')
        self.assertIsNone(result['reported_effective_date_utc8'])
