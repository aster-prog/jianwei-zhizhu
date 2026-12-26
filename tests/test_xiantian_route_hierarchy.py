"""New route geometry and balance: independent arithmetic and synthetic public-main regressions."""
import copy
import unittest
from unittest.mock import patch
from collections import defaultdict, Counter

from test_xiantian_dynamic_balance import (base_with_request, add_report, public, reduced,
    options, states, trail, SCOPE, SCOPED, SCOPED_AGREEMENT, MATERIAL, REPORTS)
from test_dossier_responsibility_review import live
from test_xiantian_dynamic_conduction import dynamic
import xiantian_conductor as xi
import xiantian_route_geometry as geo
import xiantian_route_balance as balance
import xiantian_composition as comp

class Arithmetic(unittest.TestCase):
    def test_explicit_parent_child_complement_and_six_views(self):
        codes=[0]
        for depth in range(1,8):
            prior=codes
            codes=[c for p in prior for c in geo.children(p,depth-1)]
            self.assertEqual(len(codes),1<<depth)
            self.assertEqual(set(codes),set(range(1<<depth)))
            for p in prior:
                self.assertEqual(geo.children(p,depth-1),[p+(1<<(depth-1)),p])
            for c in codes:
                self.assertIn(c,geo.children(geo.parent(c,depth),depth-1))
                mask=(1<<depth)-1
                self.assertEqual((c^mask)^mask,c)
                self.assertEqual(geo.parent(c^mask,depth),geo.parent(c,depth)^((1<<(depth-1))-1))
        self.assertEqual(xi.generation()['levels'][-1]['order'],codes)
        for c in range(64):
            v=geo.six_views(c)
            self.assertEqual(v['lower_three']|(v['upper_three']<<3),c)
            self.assertEqual(geo.six_views(v['reverse'])['reverse'],c)
            self.assertEqual(v['complement'],c^63)
            self.assertEqual(v['single_bit_flip_codes'],[c^(1<<i) for i in range(6)])
        self.assertEqual(geo.six_views(15)['kernel'],31)
        self.assertEqual(geo.six_views(15)['reverse'],60)
        with self.assertRaises(AssertionError):geo.parent(0,0)
        with self.assertRaises(AssertionError):geo.children(2,1)

class PublicRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        def fixture(text, actors, material=True):
            c=base_with_request()
            if 'party_b' in actors:c['actors']['party_b']={'name':'合成当事人乙','role':'被告'}
            add_report(c,'SYN-SCOPED-PRIOR',text,actors,SCOPE)
            if material:add_report(c,'SYN-ACTUAL-MATERIAL-REPORT',MATERIAL,['clerk_a'],SCOPE,day='2026-12-29')
            return c
        cls.case=fixture(SCOPED,['party_a'])
        cls.res=public(cls.case);cls.d=dynamic(cls.res)
        cls.joint=next(m for m in cls.d['models'] if m['adapter']=='COMPOSITE')
        cls.actor_ids={a['actor_id'] for a in cls.res['all_participant_actor_root']['participants']}
        agr=public(fixture(SCOPED_AGREEMENT,['party_a','party_b']))
        cls.agr={m['model_id']:m for m in dynamic(agr)['models'] if m['adapter'] in ('COMPOSITE','DOSSIER')}
        del agr
        bad=base_with_request()
        add_report(bad,'SYN-UNSCOPED-PAUSE',REPORTS['OBJECTIVE_PAUSE'][0],['party_a'])
        invalid=public(bad);cls.negative=dynamic(invalid)['route_system_detection']
        cls.negative_balance=dynamic(invalid)['same_conductor_balance_and_cross_scope']
        del invalid

    def geometry(self,m):
        specs=copy.deepcopy(m['definition']['providers'])
        specs['EXISTING_PATH_REVIEW']={'reads':[],'depends_on':list(specs)}
        return geo.RouteGeometry(m['definition'],specs,m['dependency_weight_graph'])

    def test_real_state_prefix_and_provider_read_contract(self):
        for m in self.d['models']:
            g=self.geometry(m); h=m['route_hierarchy']; dims=h['ordered_dimension_ids']
            self.assertEqual(h['contract_id'],geo.CONTRACT_ID)
            self.assertEqual(dims,list(g.ids));self.assertEqual(h['depth'],len(dims))
            self.assertEqual(h['observed_state_count'],len(m['states']))
            self.assertEqual(h['same_code_extra_causal_states'],len(m['states'])-len({s['code'] for s in m['states']}))
            counts=[Counter() for _ in range(len(dims)+1)]
            for s in m['states']:
                p=s['prefix_state_codes']; vals=s['condition_values']
                expected=[sum(vals[d]<<i for i,d in enumerate(dims[:n])) for n in range(1,len(dims)+1)]
                self.assertEqual(p,expected);self.assertEqual(g.project(vals),p);self.assertEqual(s['code'],p[-1])
                for i,c in enumerate([0]+p):counts[i][c]+=1
                for row in h['provider_declared_read_positions']:
                    name=row['provider']; vals2=g.provider_values(name,p)
                    self.assertEqual(vals2,{d:vals[d] for d in g.specs[name]['reads']})
                    for read in row['read_positions']:
                        idx=read['bit_index'];self.assertEqual(read['prefix_layer'],idx+1)
                        self.assertEqual(dims[idx],read['dimension_id'])
                        self.assertEqual((p[idx]>>idx)&1,vals2[read['dimension_id']])
            for layer in h['observed_prefix_layers']:
                n=layer['depth'];self.assertEqual(layer['mathematical_capacity'],1<<n)
                self.assertEqual({r['code']:r['observed_state_count'] for r in layer['nodes']},dict(counts[n]))
                for r in layer['nodes']:
                    self.assertEqual(r['parent_code'],geo.parent(r['code'],n) if n else None)
                    self.assertEqual(r['observed_child_codes'],[c for c in geo.children(r['code'],n) if n<len(dims) and c in counts[n+1]])
            bad=list(m['states'][0]['prefix_state_codes']);bad[1]^=1
            with self.assertRaises(AssertionError):g.provider_values(next(iter(g.specs)),bad)
            vals=dict(m['states'][0]['condition_values']);vals[dims[0]]=2
            with self.assertRaises(AssertionError):g.project(vals)

    def test_exact_transition_projection_and_changed_provider_relationships(self):
        for m in self.d['models']:
            ss=states(m);g=self.geometry(m)
            edges={e['transition_id']:e for e in m['transitions']}
            all_ids=[]
            for row in m['route_hierarchy']['route_links_by_first_divergent_layer']:
                all_ids+=row['transition_ids']
                self.assertEqual(row['route_count'],len(row['transition_ids']))
                self.assertTrue(all(edges[e]['route_hierarchy_change']['first_divergent_layer']==row['layer'] for e in row['transition_ids']))
            self.assertEqual(Counter(all_ids),Counter(edges.keys()))
            for e in m['transitions']:
                a,b=ss[e['from_state_id']],ss[e['to_state_id']]
                r=e['route_hierarchy_change'];p,q=a['prefix_state_codes'],b['prefix_state_codes']
                first=next((i+1 for i,(u,v) in enumerate(zip(p,q)) if u!=v),None)
                self.assertEqual(r['first_divergent_layer'],first)
                self.assertEqual(r['shared_parent_layer'],first-1 if first else len(p))
                self.assertEqual(r['same_numeric_projection_distinct_active_cause'],p==q and a['active_causal_provenance_sha256']!=b['active_causal_provenance_sha256'])
                actual={x['provider'] for x in e['provider_propagation'] if x['inputs_changed'] or x['outputs_changed']}
                self.assertEqual(actual,{x['provider'] for x in r['provider_route_impacts']})
                self.assertEqual(set(r['unchanged_provider_names']),set(g.specs)-actual)
                for impact in r['provider_route_impacts']:
                    n=impact['provider'];old={o['option_id'] for o in a['provider_outputs'][n]['options']}
                    new={o['option_id'] for o in b['provider_outputs'][n]['options']}
                    self.assertEqual(set(impact['gained_option_ids']),new-old)
                    self.assertEqual(set(impact['lost_option_ids']),old-new)
                    self.assertEqual(set(impact['retained_option_ids']),old&new)
                    self.assertTrue(set(impact['changed_dependency_edge_ids'])<=set(g.graph['provider_edge_ids'][n]))
        self.assertTrue(any(e['route_hierarchy_change']['unchanged_provider_names'] and e['route_hierarchy_change']['provider_route_impacts'] for e in self.joint['transitions']))

    def test_local_zero_not_global_balance_equal_replacement_and_frontier(self):
        all_trans=[]
        for m in self.d['models']:
            b=m['dynamic_balance_detection'];c=b['conditional_graph_classification']; it={r['transition_id']:r for r in b['transition_classifications']}
            all_trans+=list(it.values())
            self.assertEqual(b['contract_id'],balance.CONTRACT_ID)
            self.assertEqual(set(it),{e['transition_id'] for e in m['transitions']})
            self.assertEqual(b['coverage']['frontier_count'],len(m['frontier']))
            self.assertFalse(c['global_or_real_world_balance_proven'])
            self.assertFalse(c['all_paths_converge_proved'])
            ss=states(m)
            for row in b['state_classifications']:
                expected={k:[] for k in ('known_zero_role_window_subject_keys','known_nonzero_role_window_subject_keys','unknown_role_window_subject_keys')}
                for rr in ss[row['state_id']]['dependency_weight_indicators']['role_indicator_rows']:
                    mm=rr['measurement'];v=mm['value']
                    category='unknown_role_window_subject_keys' if v is None else 'known_zero_role_window_subject_keys' if v==0 else 'known_nonzero_role_window_subject_keys'
                    expected[category].append(mm['subject_key'])
                self.assertEqual(row['role_window_measurement_refs'],{k:sorted(v) for k,v in expected.items()})
                self.assertTrue(row['zero_available_conditional_windows_not_zero_delta_or_legal_extinction'])
                self.assertFalse(row['actual_legal_option_exhaustion_or_right_loss_proved'])
            partition=[sid for scc in b['strongly_connected_components'] for sid in scc['state_ids']]
            self.assertEqual(Counter(partition),Counter(ss.keys()))
            for scc in b['strongly_connected_components']:
                self.assertFalse(scc['conditional_closure_proves_actual_equilibrium'])
                if scc['outgoing_frontier_refs']:
                    self.assertEqual(scc['conditional_closure_status'],'OUTGOING_OR_PROVIDER_FRONTIER_UNKNOWN_NOT_CLOSED')
                witness=scc['closed_walk_witness']
                if witness:
                    self.assertEqual(witness['state_ids'][0],witness['state_ids'][-1])
                    self.assertTrue(all(x['closed_walk_net_delta']==0 for x in witness['known_same_metric_net_deltas']))
                    self.assertTrue(witness['activity_persists_despite_known_metric_telescoping'])
                    self.assertEqual(witness['structural_evolution_present'],bool(witness['structurally_active_transition_ids']))
            if m['frontier']:self.assertFalse(c['conditional_coverage_complete'])
        self.assertTrue(any(t['local_metric_classification']=='ALL_KNOWN_LOCAL_METRIC_DELTAS_ZERO_WITHOUT_STRUCTURAL_CHANGE' and t['action_exists_even_if_measured_local_change_zero'] for t in all_trans))
        self.assertTrue(any(t['equal_count_replacement_metric_keys'] and t['structural_change'] for t in all_trans))
        self.assertTrue(any(t['local_metric_classification']=='NONZERO_LOCAL_METRIC_CHANGE' for t in all_trans))
        self.assertTrue(any(m['dynamic_balance_detection']['conditional_graph_classification']['has_cyclic_activity'] for m in self.d['models']))

    def test_source_condition_same_material_different_reactivation_and_unrelated(self):
        joint_other=next(m for m in self.agr.values() if m['adapter']=='COMPOSITE')
        for m,desired in ((self.joint,True),(joint_other,False)):
            ss=states(m);d=m['definition'];task=d['linked_task_window'];restart=d['linked_restart_condition']
            chosen=[]
            for e in m['transitions']:
                a,b=ss[e['from_state_id']],ss[e['to_state_id']]
                if not e['option_id'].startswith('CROSS::APPLY_MATERIAL_REPORT:'):continue
                if a['condition_values'][task]==0 and a['condition_values'][restart]==0:
                    chosen.append(e)
                    self.assertEqual(b['condition_values'][restart],0)
                    self.assertEqual(b['condition_values'][task],0)
                    self.assertEqual('CROSS::VERIFY_RESTART_CONDITION_AFTER_MATERIAL' in options(b),desired)
                    self.assertIn('SYN-ACTUAL-MATERIAL-REPORT',e['source_refs'])
                    self.assertTrue(e['route_hierarchy_change']['provider_route_impacts'])
            self.assertTrue(chosen)
            b=m['dynamic_balance_detection']['conditional_graph_classification']
            self.assertFalse(b['global_or_real_world_balance_proven'])
            self.assertTrue(b['conditional_restart_or_reopen_transition_ids'])
        def outside(ms):
            return {m['model_id']:{s['code']:options(s) for s in m['states']} for m in ms
                    if m['adapter']=='DOSSIER' and m['scope'].get('document_id')!='SYN-HR'}
        self.assertTrue(outside(self.d['models']))
        self.assertEqual(outside(self.d['models']),outside(self.agr.values()))
        self.assertFalse(self.negative_balance['joint_model_ids'])
        self.assertTrue(self.negative['unlinked_lifecycle_model_ids'])
        self.assertFalse(self.negative['global_real_world_balance_proven'])

    def test_full_recompute_identical_geometry_and_balance_with_real_prefix_reads(self):
        orig=geo.RouteGeometry.provider_values; calls=[]
        def record(obj,name,projection):
            v=orig(obj,name,projection)
            calls.append((name,tuple(projection)))
            return v
        m=self.joint
        with patch.object(geo.RouteGeometry,'provider_values',record):
            fresh=xi._explore(m['definition'],comp.dynamic_calculate,self.d['source_lock'],
                              self.actor_ids,m['related_existing_branch_ids'],m['budget'],
                              force_full_provider_recompute=True)
        self.assertTrue(calls)
        self.assertEqual(len(calls),len(m['states'])*len(self.geometry(m).specs))
        self.assertEqual(fresh['route_hierarchy'],m['route_hierarchy'])
        self.assertEqual(fresh['dynamic_balance_detection'],m['dynamic_balance_detection'])
        self.assertEqual([e['route_hierarchy_change'] for e in fresh['transitions']],
                         [e['route_hierarchy_change'] for e in m['transitions']])
        self.assertEqual(fresh['metrics']['cached_provider_reuses'],0)
        groups=defaultdict(list)
        for s in m['states']:groups[s['code']].append(s)
        distinct=[v for v in groups.values() if len(v)>1]
        self.assertTrue(distinct)
        for group in distinct:
            self.assertEqual(len({s['active_causal_provenance_sha256'] for s in group}),len(group))
            self.assertEqual(len({s['state_id'] for s in group}),len(group))
            self.assertEqual(len({tuple(s['prefix_state_codes']) for s in group}),1)

    def test_global_scope_unknown_and_public_gate_tamper(self):
        r=self.d['route_system_detection']
        self.assertFalse(r['global_real_world_balance_proven']);self.assertTrue(r['same_xiantian_state_exploration_no_second_system'])
        self.assertTrue(r['no_unproved_cross_scope_product_or_influence'])
        self.assertEqual(set(r['remaining_untyped_original_branch_ids']),
                         {b['branch_id'] for b in self.d['branch_inventory'] if not b['dynamic_dependency_bindings'] and not b.get('projected_dependency')})
        self.assertEqual({s['model_id'] for s in r['scope_detection']},{m['model_id'] for m in self.d['models']})
        t=self.res['claimant_terminal_delivery']
        live.validate_claimant_terminal_delivery(self.case,self.res,t)
        m=self.joint;e=m['transitions'][0]
        mutations=[(r,'global_real_world_balance_proven',True),
                   (r,'remaining_untyped_original_branch_ids',[]),
                   (m['route_hierarchy'],'ordered_dimension_ids',[]),
                   (m['dynamic_balance_detection']['conditional_graph_classification'],'global_or_real_world_balance_proven',True),
                   (e['route_hierarchy_change'],'first_divergent_layer',999)]
        for obj,key,bad in mutations:
            old=obj[key];obj[key]=bad
            try:
                with self.assertRaises(AssertionError):live.validate_claimant_terminal_delivery(self.case,self.res,t)
            finally:obj[key]=old

if __name__=='__main__':unittest.main()
