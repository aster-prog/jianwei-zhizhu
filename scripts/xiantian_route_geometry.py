"""Actual low-first hierarchical projection of registered conditions.

In the supplied Zhouyi Benyi, 1st volume, Qian commentary, drawings grow
bottom to top by doubling, then each trigram receives eight upper trigrams.
AW-MONO-001 pp.2,4 explicitly distinguish the modern bottom-bit-0 encoding
and bit operations from the classical text. Here P_i=sum(b_k*2**k,k<i),
P_0=0, P_i=P_(i-1)+b_(i-1)*2**(i-1). The public projection omits P_0.
A provider obtains b_k=(P_(k+1)>>k)&1, checked against its registered
declared condition edge, not the higher/lower group's name or a divination.
Sibling at layer i toggles bit i-1; complement toggles all i bits. Both
are only mathematical relatives, not actual transitions or causal edges.
All counts use explored observations only; arbitrary n, no 2**n enumeration.
"""
from collections import defaultdict, Counter

CONTRACT_ID="XIANTIAN_REGISTERED_ROUTE_GEOMETRY_V1"

def children(parent_code, depth):
    """Yang then Yin; depth is the parent width (root has width zero)."""
    if type(depth) is not int or depth<0 or type(parent_code) is not int or not 0<=parent_code<(1<<depth):
        raise AssertionError("ROUTE_GEOMETRY_INVALID_PARENT")
    return [parent_code+(1<<depth),parent_code]

def parent(code,depth):
    """Remove the highest registered position; no parent of the root."""
    if type(depth) is not int or depth<1 or type(code) is not int or not 0<=code<(1<<depth):
        raise AssertionError("ROUTE_GEOMETRY_INVALID_CHILD")
    return code&((1<<(depth-1))-1)



def six_views(code):
    """Modern six-position relations from AW-MONO-001 pp.4,7."""
    if type(code) is not int or not 0<=code<64:
        raise AssertionError("ROUTE_GEOMETRY_BAD_SIX_PREFIX")
    reverse=sum(((code>>k)&1)<<(5-k) for k in range(6))
    return {"code":code,"lower_three":code&7,"upper_three":(code>>3)&7,
            "kernel":((code>>1)&7)|(((code>>2)&7)<<3),
            "reverse":reverse,"complement":code^63,
            "single_bit_flip_codes":[code^(1<<k) for k in range(6)],
            "reverse_is_equal":reverse==code,
            "kernel_loses_information":True,
            "mathematical_views_not_actual_paths_or_actor_identity":True}


class RouteGeometry:
    def __init__(self,model,specs,weight_graph):
        self.model=model
        self.ids=tuple(d["id"] for d in model["dimensions"])
        self.index={d:i for i,d in enumerate(self.ids)}
        if not self.ids or len(self.index)!=len(self.ids):
            raise AssertionError("ROUTE_GEOMETRY_BAD_DIMENSIONS")
        self.specs=specs
        self.graph=weight_graph
        self.graph_edges={e["edge_id"]:e for e in weight_graph["edges"]}
        if len(self.graph_edges)!=len(weight_graph["edges"]):
            raise AssertionError("ROUTE_GEOMETRY_DUPLICATE_DEPENDENCY_EDGE")
        self.read_positions={}
        for name,spec in specs.items():
            read_ids=list(dict.fromkeys(spec["reads"]))
            declared={self.graph_edges[i]["source"]["id"] for i in weight_graph["provider_edge_ids"][name]
                      if self.graph_edges[i]["kind"]=="CONDITION_TO_PROVIDER"}
            if set(read_ids)!=declared:
                raise AssertionError("ROUTE_GEOMETRY_DECLARED_DEPENDENCY_DRIFT")
            self.read_positions[name]=tuple((d,self.index[d]) for d in read_ids)

    def project(self,values):
        if set(values)!=set(self.ids) or any(type(values[d]) is not int or values[d] not in (0,1) for d in self.ids):
            raise AssertionError("ROUTE_GEOMETRY_INVALID_COMPLETE_BINARY_STATE")
        code=0
        out=[]
        for i,d in enumerate(self.ids):
            code=children(code,i)[1-values[d]]
            out.append(code)
        return out

    def _verify_projection(self,p):
        if len(p)!=len(self.ids):
            raise AssertionError("ROUTE_GEOMETRY_WRONG_PROJECTION_DEPTH")
        prior=0
        for i,child in enumerate(p):
            if type(child) is not int or child not in children(prior,i) or parent(child,i+1)!=prior:
                raise AssertionError("ROUTE_GEOMETRY_INVALID_PARENT_CHILD")
            prior=child

    def provider_values(self,name,projection):
        self._verify_projection(projection)
        return {d:(projection[i]>>i)&1 for d,i in self.read_positions[name]}

    def transition(self,before,after,edge):
        p=self.project(before["condition_values"]);q=self.project(after["condition_values"])
        changed=[d for d,i in self.index.items() if ((p[-1]^q[-1])>>i)&1]
        if changed!=edge["changed_dimension_ids"] or p[-1]^q[-1]!=edge["xor_change_mask"]:
            raise AssertionError("ROUTE_GEOMETRY_TRANSITION_BIT_DRIFT")
        first=next((i+1 for i,(a,b) in enumerate(zip(p,q)) if a!=b),None)
        cause_changed=before["active_causal_provenance_sha256"]!=after["active_causal_provenance_sha256"]
        influence=edge["influence_weight_trace"]
        changed_eids={w["edge_id"] for w in influence["declared_edge_weights"] if w["effective_dependency_weight"]}
        if not changed_eids<=self.graph_edges.keys():
            raise AssertionError("ROUTE_GEOMETRY_UNKNOWN_DEPENDENCY_EDGE")
        providers=[]
        for trace in edge["provider_propagation"]:
            name=trace["provider"]
            deps=sorted(changed_eids.intersection(self.graph["provider_edge_ids"][name]))
            if bool(deps)!=trace["inputs_changed"]:
                raise AssertionError("ROUTE_GEOMETRY_DEPENDENCY_TRACE_DRIFT")
            if not (trace["inputs_changed"] or trace["outputs_changed"]):continue
            a={o["option_id"]:o for o in before["provider_outputs"][name]["options"]}
            b={o["option_id"]:o for o in after["provider_outputs"][name]["options"]}
            gained=sorted(b.keys()-a.keys());lost=sorted(a.keys()-b.keys());retained=sorted(a.keys()&b.keys())
            # Group references by identical effective source IDs instead of
            # duplicating document IDs per related option. Exact option records
            # and their actor/role, law and conditions remain at the state ref.
            source_groups=defaultdict(list)
            for phase,options in (("before",a),("after",b)):
                for oid,opt in options.items():
                    refs=tuple(sorted(set(opt.get("source_refs") or self.model.get("evidence_refs",[]))))
                    source_groups[(phase,refs)].append(oid)
            providers.append({"provider":name,"changed_dependency_edge_ids":deps,
                "inputs_changed":trace["inputs_changed"],"outputs_changed":trace["outputs_changed"],
                "before_output_sha256":trace["before_output_sha256"],"after_output_sha256":trace["after_output_sha256"],
                "gained_option_ids":gained,"lost_option_ids":lost,"retained_option_ids":retained,
                "option_source_groups":[{"state_side":phase,"source_doc_ids":list(refs),"option_ids":sorted(ids)}
                    for (phase,refs),ids in sorted(source_groups.items())],
                "source_binding_lookup":"model.dependency_weight_graph.edges[edge_id]",
                "option_record_lookup":"model.states[state_id].provider_outputs[provider].options"})
        return {"contract_id":CONTRACT_ID,"from_state_id":before["state_id"],"to_state_id":after["state_id"],
            "before_prefix_codes":p,"after_prefix_codes":q,"first_divergent_layer":first,
            "shared_parent_layer":(first-1 if first is not None else len(p)),
            "changed_dimension_ids":changed,
            "first_divergent_sibling_codes":None if first is None else [p[first-1],p[first-1]^(1<<(first-1))],
            "full_depth_complement_codes":[p[-1]^((1<<len(p))-1),q[-1]^((1<<len(q))-1)],
            "mathematical_relation_is_not_causal_or_legal":True,
            "same_numeric_projection_distinct_active_cause":p==q and cause_changed,
            "before_active_causal_provenance_sha256":before["active_causal_provenance_sha256"],
            "after_active_causal_provenance_sha256":after["active_causal_provenance_sha256"],
            "source_epoch_sha256":self.graph["source_epoch_sha256"],
            "changed_registered_dependency_edge_ids":sorted(changed_eids),
            "provider_route_impacts":providers,
            "unchanged_provider_names":[r["provider"] for r in edge["provider_propagation"] if not (r["inputs_changed"] or r["outputs_changed"])],
            "no_unregistered_coupling_or_path_weight_sum":True,
            "decision_owner":"USER"}

    def summary(self,states,edges,frontier):
        n=len(self.ids)
        layers=[Counter() for _ in range(n+1)]
        observed_children=[defaultdict(set) for _ in range(n)]
        ids=set();state_codes=set()
        by_state={}
        for row in states:
            p=self.project(row["condition_values"])
            sid=row["state_id"]
            if sid in ids:raise AssertionError("ROUTE_GEOMETRY_DUPLICATE_STATE_ID")
            ids.add(sid)
            state_codes.add(p[-1]);by_state[sid]=p
            prior=0;layers[0][0]+=1
            for i,code in enumerate(p,1):
                layers[i][code]+=1
                observed_children[i-1][prior].add(code)
                prior=code
        node_layers=[]
        for i in range(n+1):
            nodes=[]
            for code,count in sorted(layers[i].items(),key=lambda z:tuple(1-((z[0]>>k)&1) for k in range(i))):
                parent_code=parent(code,i) if i else None
                cs=observed_children[i].get(code,set()) if i<n else set()
                # Order by new upper bit, yang 1 then yin 0.
                ordered=sorted(cs,reverse=True)
                nodes.append({"code":code,"parent_code":parent_code,"observed_child_codes":ordered,
                              "observed_child_count":len(ordered),"observed_state_count":count})
            node_layers.append({"depth":i,"unique_observed_prefix_count":len(nodes),
                "mathematical_capacity":1<<i,"observed_parent_child_link_count":sum(x["observed_child_count"] for x in nodes),"nodes":nodes})
        divergence=defaultdict(list)
        for e in edges:
            a,b=by_state[e["from_state_id"]],by_state[e["to_state_id"]]
            first=next((i+1 for i,(x,y) in enumerate(zip(a,b)) if x!=y),None)
            divergence[first].append(e["transition_id"])
        return {"contract_id":CONTRACT_ID,"projection_contract":"LOW_FIRST_PREFIX_LIST_P1_THROUGH_PN_ROOT_P0_ZERO",
            "source_epoch_sha256":self.graph["source_epoch_sha256"],"ordered_dimension_ids":list(self.ids),
            "depth":n,"observed_state_count":len(ids),"distinct_full_depth_codes":len(state_codes),
            "same_code_extra_causal_states":len(ids)-len(state_codes),
            "observed_prefix_layers":node_layers,
            "six_bit_views_of_observed_prefixes":[six_views(c) for c in sorted(layers[6])] if n>=6 else [],
            "six_bit_view_state":"FIRST_SIX_REGISTERED_POSITIONS_ONLY" if n>=6 else "LESS_THAN_SIX_NO_PADDING",
            "observed_parent_child_link_total":sum(l["observed_parent_child_link_count"] for l in node_layers),
            "route_links_by_first_divergent_layer":[{"layer":k,"transition_ids":v,"route_count":len(v)}
                for k,v in sorted(divergence.items(),key=lambda x:-1 if x[0] is None else x[0])],
            "registered_dependency_edge_ids":sorted(self.graph_edges),
            "provider_declared_read_positions":[{"provider":name,"read_positions":[
                {"dimension_id":d,"bit_index":pos,"prefix_layer":pos+1,
                 "condition_dependency_edge_ids":[eid for eid in self.graph["provider_edge_ids"][name]
                     if self.graph_edges[eid]["kind"]=="CONDITION_TO_PROVIDER" and self.graph_edges[eid]["source"]["id"]==d]}
                for d,pos in positions],"upstream_provider_dependency_edge_ids":[eid for eid in self.graph["provider_edge_ids"][name]
                     if self.graph_edges[eid]["kind"]=="PROVIDER_TO_PROVIDER"]}
                for name,positions in self.read_positions.items()],
            "route_link_provenance_lookup":"model.transitions[transition_id] and model.states[state_id], source lock and active cause retained",
            "frontier_reason_counts":dict(sorted(Counter(f.get("reason","UNSPECIFIED") for f in frontier).items())),
            "all_unexpanded_possibilities_preserved_in_existing_frontier":True,
            "mathematical_sibling_or_complement_not_registered_action":True,
            "no_houtian_orientation_or_interpretation":True,
            "not_a_global_equilibrium_or_legal_finding":True}
