"""Local export, explicit comparison and no HTML injection."""
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import review_packet as packet
import docx_views
from test_professional_skill_graph import example
from test_source_forensic_units import doc
import source_forensic_units as forensic
import machine_context_corpus as mc


class Packet(unittest.TestCase):
    def test_local_render_with_restored_action(self):
        result,t,f=example()
        g=packet.graph.build(result,t,f)
        t['downstream_branch_basis']={'source_forensic_units':f,'professional_skill_graph':g,
            'skill_conduction':{'by_action':{'A':{'unbound_professional_options':[],
                                                  'task_window':g['by_action']['A']['task_window']}}}}
        result['claimant_terminal_delivery']=t
        dst=BytesIO()
        packet.write_packet(result,dst)
        with zipfile.ZipFile(dst) as z:
            data=json.loads(z.read('review.json'))
            self.assertEqual(data['timeline'][0]['original_source_ids'],['SERVICE'])
            self.assertNotIn('changes.docx',z.namelist())
            data['timeline'][0]['statement']='<script>unsafe()</script>'
            html=packet.report_html(data)
            self.assertNotIn('<script>',html)
            self.assertIn('&lt;script&gt;',html)

    def test_only_explicit_same_family_pairs_have_word_output(self):
        corpus=mc.build([doc('B','甲未到庭'),doc('C','甲已到庭'),doc('D','甲已到庭',case_id='OTHER')])
        t={'machine_context_intake':corpus,'source_forensic_inventory':forensic.inventory(corpus)}
        result={'claimant_terminal_delivery':t}
        dst=BytesIO()
        packet.write_packet(result,dst,('B','C'))
        with zipfile.ZipFile(dst) as z:
            views=docx_views.read_views(z.read('changes.docx'))
            self.assertEqual(views['accept_view'],['甲已到庭'])
            self.assertEqual(views['reject_view'],['甲未到庭'])
        for pair in [('B','D'), ('C','C'), ('B','UNKNOWN')]:
            with self.assertRaises(ValueError):
                packet.write_packet(result,BytesIO(),pair)

    def test_same_name_role_changes_and_source_epoch(self):
        rows=[dict(case='A',actors=['X'],role_bindings={role:'X'},event=None,action=role,
                   evidence_handles=[]) for role in ('acting_actor','recipient')]
        people=[{'actor_id':key,'name':'同名'} for key in ['X','Y']]
        out=packet.identity_review(rows,people)
        self.assertEqual(out['same_name_review'],[['X','Y']])
        self.assertTrue(out['roles_by_case'][0]['multiple_role_sets'])
        self.assertFalse(out['identity_inferred'])
        with self.assertRaises(AssertionError):
            packet.write_packet({'claimant_terminal_delivery':{'machine_context_intake':{'corpus_sha256':'X'},
                   'source_forensic_inventory':{'source_epoch_sha256':'Y'}}},BytesIO())
