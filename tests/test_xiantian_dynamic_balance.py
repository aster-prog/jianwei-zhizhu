"""Public-main regression: lifecycle causes, cross-scope feedback and source locks.

All documents and actors are synthetic. No external fixture or case is required.
"""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict

from test_xiantian_dynamic_conduction import synthetic, dynamic
from test_dossier_responsibility_review import observation
import xiantian_conductor as xi
import xiantian_composition as comp

ROOT = Path(__file__).resolve().parents[1]
REPORTS = {
    "UNILATERAL_WITHDRAWAL": ("2026-12-28 party_a 书面表示单方不再继续本轮核查；未表示放弃法定权利。", ["party_a"]),
    "BILATERAL_AGREEMENT": ("2026-12-28 party_a 与 party_b 签字记录，双方经协商同意不再追究本轮核查事项。", ["party_a", "party_b"]),
    "OBJECTIVE_PAUSE": ("2026-12-28 party_a 说明因客观材料尚未取得暂缓下一步申请，取得材料后重新提出。", ["party_a"]),
    "ADJUDICATION_PERFORMANCE": ("2026-12-28 trial_court 记录合成裁判已生效，本轮程序终结、有关义务已经履行；法律效果仍按实际法源复核。", ["trial_court"]),
}
SCOPED = ("2026-12-28 正卷 SYN-V1 批次 SYN-B1 材料 SYN-HR 庭审笔录 party_a "
          "说明本轮该项核查因客观材料尚未取得暂缓下一步申请，收到材料后可重新提出。")
SCOPED_AGREEMENT = ("2026-12-28 正卷 SYN-V1 批次 SYN-B1 材料 SYN-HR 庭审笔录 "
                    "party_a 与 party_b 签字记录，双方经协商同意不再追究本轮核查事项；该项核查。")
MATERIAL = "2026-12-29 clerk_a 正卷 SYN-V1 批次 SYN-B1 材料 SYN-HR 庭审笔录 已补交本项材料 给 party_a。"
SCOPE = dict(volume_id="SYN-V1", batch_id="SYN-B1", item_code="CIVIL_HEARING_RECORD", document_id="SYN-HR")


def add_report(case, identifier, text, actors, scope=None, day="2026-12-28"):
    cid = case["case_id"]
    case["documents"].append(dict(doc_id=identifier, source_root=identifier,
        case_id=cid, title="合成本轮核查情况记录", body=text, body_complete=True,
        page_count=1, read_page_count=1))
    for i, actor in enumerate(actors):
        row = dict(id=f"{identifier}-ACT{i+1}", case_id=cid, time=day,
                   actor_id=actor, description=text, source_ref=identifier,
                   evidence_refs=[identifier],
                   source_anchor=dict(doc_id=identifier,start=0,end=len(text),exact=text))
        row.update(scope or {})
        case["events"].append(row)


def base_with_request():
    c=synthetic()
    observation(c,"PRIOR_KNOWLEDGE","2026-12-26","已签收更正回证",actor="clerk_a")
    observation(c,"CORRECTION_REQUEST","2026-12-27","申请更正并要求补齐",actor="party_a")
    return c


def public(case):
    with tempfile.TemporaryDirectory() as tmp:
        inp,out=Path(tmp)/"input.json",Path(tmp)/"output.json"
        inp.write_text(json.dumps(case,ensure_ascii=False),encoding="utf-8")
        r=subprocess.run([sys.executable,str(ROOT/"scripts/live_engine.py"),
                          "--input",str(inp),"--output",str(out),"--full"],cwd=ROOT,
                         env=dict(os.environ,JWZ_OFFICIAL_FETCH_MODE="OFFLINE_EXPLICIT"),
                         capture_output=True,text=True)
        if r.returncode:raise AssertionError(r.stderr[-7000:])
        # Full CLI output can exceed 300 MiB. Release the temporary file
        # before decoding, and avoid a second whole-document Unicode copy
        # when the optional byte decoder is already installed on the runner.
        # The CLI itself, the full response and all assertions stay the same.
        payload = out.read_bytes()
        out.unlink()
        try:
            from pydantic_core import from_json
        except ImportError:
            return json.loads(payload)
        return from_json(payload)


def reduced(result, adapters):
    d=dynamic(result);t=result["claimant_terminal_delivery"]
    ledger=result["origin_master_action_ledger"]
    return dict(
        models=[m for m in d["models"] if m["adapter"] in adapters],
        balance=d["same_conductor_balance_and_cross_scope"],lock=d["source_lock"],
        branch_ids={b["branch_id"] for b in d["branch_inventory"]},
        terminal_branch_ids={b["branch_id"] for b in t["user_decision_delivery"]["branches"]},
        action_ids=[a["action_id"] for a in ledger["actions"]],
        path_ids=ledger["shared_liability_path_ids"],
        actors={a["actor_id"] for a in result["all_participant_actor_root"]["participants"]},
        corpus_sha256=result["machine_context_intake"]["corpus_sha256"],
        open=result["machine_context_intake"]["search_open"],
        coverage=d["coverage"],
    )


def options(s):
    return set(xi._options(s["provider_outputs"]))


def states(m):
    return {s["state_id"]:s for s in m["states"]}


def trail(m,prefixes):
    by=defaultdict(list)
    for e in m["transitions"]:by[e["from_state_id"]].append(e)
    def walk(sid, prefixes):
        if not prefixes:return []
        for e in by[sid]:
            if e["option_id"].startswith(prefixes[0]):
                tail=walk(e["to_state_id"],prefixes[1:])
                if tail is not None:return [e]+tail
        return None
    for sid in m["initial_state_ids"]:
        path=walk(sid,prefixes)
        if path is not None:return path
    return None


def actual_material_projection(result):
    d=dynamic(result)
    joints=[m for m in d["models"] if m["adapter"]=="COMPOSITE"]
    if len(joints)!=1:raise AssertionError("Expected one exact-scope component composition")
    m=joints[0]; ss=states(m)
    observations=[]
    for e in m["transitions"]:
        if not e["option_id"].startswith("CROSS::APPLY_MATERIAL_REPORT:"):continue
        a,b=ss[e["from_state_id"]],ss[e["to_state_id"]]
        task=m["definition"]["linked_task_window"]; restart=m["definition"]["linked_restart_condition"]
        if a["condition_values"][task]==0 and a["condition_values"][restart]==0:
            observations.append((e,a["condition_values"],b["condition_values"],options(b)))
    unrelated={m["model_id"]:{s["code"]:options(s) for s in m["states"]}
               for m in d["models"] if m["adapter"]=="DOSSIER" and m["scope"].get("document_id")!="SYN-HR"}
    return {"definition":m["definition"],"observations":observations,"unrelated":unrelated,
            "corpus_sha256":d["source_lock"]["corpus_sha256"],
            "verify_edges":[e["option_id"] for e in m["transitions"] if e["option_id"].startswith("CROSS::VERIFY_RESTART")],
            "all_options":set().union(*(options(s) for s in m["states"]))}


class DynamicBalancePublic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=reduced(public(synthetic()),{"DOSSIER"})
        cls.four={}
        for kind,(text,actors) in REPORTS.items():
            c=synthetic()
            if "party_b" in actors:c["actors"]["party_b"]={"name":"合成当事人乙","role":"被告"}
            add_report(c,"SYN-"+kind,text,actors)
            cls.four[kind]=reduced(public(c),{"LIFECYCLE"})
        cls.corrected=reduced(public(base_with_request()),{"DOSSIER"})
        c=base_with_request();add_report(c,"SYN-SCOPED-PAUSE",SCOPED,["party_a"],SCOPE)
        cls.cross=reduced(public(c),{"COMPOSITE","LIFECYCLE"})
        c=base_with_request()
        add_report(c,"SYN-UNSCOPED-PAUSE",REPORTS["OBJECTIVE_PAUSE"][0],["party_a"])
        quoted="原告转述旧文书“"+SCOPED+"”\n被告辩称：party_a 没有表示暂缓该项核查；以上引语并非本轮本人表示。"
        add_report(c,"SYN-QUOTE-CONFLICT",quoted,["party_a"],SCOPE)
        cls.negative=reduced(public(c),{"COMPOSITE","LIFECYCLE"})
        cls.material={}
        for kind,text,actors in [
            ("OBJECTIVE_PAUSE",SCOPED,["party_a"]),
            ("BILATERAL_AGREEMENT",SCOPED_AGREEMENT,["party_a","party_b"])]:
            c=base_with_request()
            if "party_b" in actors:c["actors"]["party_b"]={"name":"合成当事人乙","role":"被告"}
            add_report(c,"SYN-SCOPED-PRIOR",text,actors,SCOPE)
            add_report(c,"SYN-ACTUAL-MATERIAL-REPORT",MATERIAL,["clerk_a"],SCOPE,day="2026-12-29")
            cls.material[kind]=actual_material_projection(public(c))

    def life(self,kind):
        return next(m for m in self.four[kind]["models"] if m["definition"]["source_report_kind"]==kind)

    def apply(self,kind):
        m=self.life(kind);ss=states(m)
        return m,[(ss[e["from_state_id"]],ss[e["to_state_id"]],e)
                   for e in m["transitions"] if e["option_id"].startswith("LIFE_APPLY_REPORT:")]

    def joint(self):
        matches=[m for m in self.cross["models"] if m["adapter"]=="COMPOSITE"]
        self.assertEqual(len(matches),1)
        return matches[0]

    def test_unilateral_only_affected_actor_task_closes_not_legal_right(self):
        m,rows=self.apply("UNILATERAL_WITHDRAWAL")
        self.assertTrue(rows);d=m["definition"];affected=d["affected_task_dimensions"]
        self.assertEqual(len(affected),1);self.assertEqual(len(d["task_windows"]),2)
        for a,b,e in rows:
            self.assertEqual(b["condition_values"][affected[0]],0)
            self.assertTrue(all(b["condition_values"][w["dimension"]]==1
                for w in d["task_windows"] if w["dimension"] not in affected))
            self.assertTrue(e["hypothetical_not_observed"]);self.assertTrue(e["no_external_action"])
        self.assertTrue(d["no_actual_legal_effect_established"])

    def test_bilateral_same_source_count_once_and_two_original_actors(self):
        m,rows=self.apply("BILATERAL_AGREEMENT");self.assertTrue(rows)
        d=m["definition"]
        self.assertEqual(d["source_report_count"],1)
        self.assertEqual(len(d["original_action_ids"]),2)
        self.assertEqual(len(d["source_roots"]),1)
        self.assertEqual(len({w["actor_ref"] for w in d["task_windows"]}),2)
        for _,b,_ in rows:self.assertTrue(all(b["condition_values"][k]==0 for k in d["affected_task_dimensions"]))

    def test_objective_pause_retains_conditional_restart(self):
        m,rows=self.apply("OBJECTIVE_PAUSE");self.assertTrue(rows)
        self.assertTrue(trail(m,["LIFE_APPLY_REPORT:","LIFE_RESTART:"]))
        for a,b,e in rows:
            self.assertEqual(b["condition_values"]["TASK_WINDOW:0"],0)
            if b["condition_values"]["RESTART_CONDITION"]==0:
                self.assertFalse(any(x.startswith("LIFE_RESTART:") for x in options(b)))
        self.assertTrue(m["definition"]["no_actual_legal_effect_established"])

    def test_procedural_end_requires_independent_hypothetical_legal_gate(self):
        m,rows=self.apply("ADJUDICATION_PERFORMANCE");self.assertTrue(rows)
        for a,b,e in rows:self.assertEqual(a["condition_values"]["LEGAL_EFFECT_VERIFIED"],1)
        denied=[s for s in m["states"] if s["condition_values"]["LEGAL_EFFECT_VERIFIED"]==0]
        self.assertTrue(denied)
        self.assertTrue(all(not any(x.startswith("LIFE_APPLY_REPORT:") for x in options(s)) for s in denied))
        for s in m["states"]:
            for e in s["provider_outputs"]["LIFE_REPORT"]["effects"]:
                self.assertIs(e["actual_legal_effect_established"],False)

    def test_previous_nine_bit_61_collision_is_typed_distinct_reason(self):
        m=next(m for m in self.base["models"] if m["scope"]["batch_id"]=="SYN-B1")
        ss=states(m);by=defaultdict(dict)
        for e in m["transitions"]:
            by[e["from_state_id"]][e["option_id"]]=e
        pairs=[(ss[ee["HANDLER_EXPLAIN"]["to_state_id"]],ss[ee["HANDLER_RESTRICT"]["to_state_id"]])
               for ee in by.values() if {"HANDLER_EXPLAIN","HANDLER_RESTRICT"}<=ee.keys()]
        self.assertTrue(pairs)
        for normal,restricted in pairs:
            self.assertEqual(normal["code"]&511,restricted["code"]&511)
            self.assertNotEqual(normal["state_id"],restricted["state_id"])
            self.assertEqual(normal["condition_values"]["REASON_RESTRICTION"],0)
            self.assertEqual(restricted["condition_values"]["REASON_RESTRICTION"],1)
            self.assertIn("REQUESTER_REQUEST_REASON",options(normal))
            self.assertIn("REQUESTER_REQUEST_RESTRICTION_BASIS",options(restricted))
            self.assertNotEqual(normal["active_causal_provenance_sha256"],restricted["active_causal_provenance_sha256"])

    def test_real_composition_request_pause_reply_restart_feedback(self):
        m=self.joint();d=m["definition"];ss=states(m)
        self.assertEqual({x["adapter"] for x in d["component_models"]},{"DOSSIER","LIFECYCLE"})
        seq=["DOSSIER::REQUEST_CLARIFICATION","LIFECYCLE::LIFE_APPLY_REPORT:",
             "DOSSIER::HANDLER_SUPPLEMENT","CROSS::VERIFY_RESTART_CONDITION_AFTER_MATERIAL",
             "LIFECYCLE::LIFE_RESTART:"]
        path=trail(m,seq);self.assertIsNotNone(path,"required actual public-main cross-domain trail missing")
        _,pause,reply,verify,restart=path
        paused=ss[pause["to_state_id"]]; supplied=ss[reply["to_state_id"]];reopened=ss[restart["to_state_id"]]
        self.assertEqual(paused["condition_values"][d["linked_task_window"]],0)
        self.assertIn("DOSSIER::HANDLER_SUPPLEMENT",options(paused))
        self.assertNotIn("DOSSIER::REQUESTER_INSPECT",options(supplied))
        self.assertNotIn("DOSSIER::BOTH_INSPECT",options(supplied))
        self.assertIn("CROSS::VERIFY_RESTART_CONDITION_AFTER_MATERIAL",options(supplied))
        self.assertEqual(ss[verify["to_state_id"]]["condition_values"][d["linked_restart_condition"]],1)
        self.assertEqual(reopened["condition_values"][d["linked_task_window"]],1)
        self.assertIn("DOSSIER::REQUESTER_INSPECT",options(reopened))
        self.assertIn("DOSSIER::BOTH_INSPECT",options(reopened))
        deltas={r["target"]["procedural_role"]:r["signed_weight_measurement"] for r in restart["influence_weight_trace"]["subject_relation_allocations"]}
        self.assertGreater(deltas["DOSSIER::REQUESTER"]["signed_delta"],0)
        self.assertGreater(deltas["DOSSIER::BOTH_PARTIES"]["signed_delta"],0)
        for e in path:
            self.assertEqual(e["target_active_causal_provenance_sha256"],ss[e["to_state_id"]]["active_causal_provenance_sha256"])

    def test_no_scope_and_quoted_conflict_do_not_connect_or_borrow_actor(self):
        self.assertFalse(self.negative["balance"]["joint_model_ids"])
        self.assertFalse(self.negative["balance"]["connection_audit"]["composed_model_ids"])
        lives=[m["definition"] for m in self.negative["models"] if m["adapter"]=="LIFECYCLE"]
        self.assertTrue(any("SYN-UNSCOPED-PAUSE" in m["evidence_refs"] for m in lives))
        self.assertFalse(any("SYN-QUOTE-CONFLICT" in m["evidence_refs"] for m in lives))

    def test_source_epoch_reopens_machine_intake_and_cache(self):
        old,new=self.base,self.corrected
        self.assertNotEqual(old["corpus_sha256"],new["corpus_sha256"])
        self.assertTrue(new["open"])
        a=next(m for m in old["models"] if m["scope"]["batch_id"]=="SYN-B1")
        b=next(m for m in new["models"] if m["model_id"]==a["model_id"])
        self.assertNotEqual(a["dependency_weight_graph"]["source_epoch_sha256"],b["dependency_weight_graph"]["source_epoch_sha256"])
        self.assertFalse({r["input_sha256"] for s in a["states"] for r in s["provider_trace"]}&
                         {r["input_sha256"] for s in b["states"] for r in s["provider_trace"]})
        self.assertNotEqual(a["definition"]["actors"]["REQUESTER"],b["definition"]["actors"]["REQUESTER"])

    def test_forced_full_recompute_preserves_composite_weights_history(self):
        m=self.joint();new=xi._explore(m["definition"],comp.dynamic_calculate,self.cross["lock"],
            self.cross["actors"],m["related_existing_branch_ids"],m["budget"],force_full_provider_recompute=True)
        self.assertEqual(new["dependency_weight_graph"],m["dependency_weight_graph"])
        for field in ("state_id","active_causal_provenance_sha256","provider_outputs","dependency_weight_indicators"):
            self.assertEqual([s[field] for s in new["states"]],[s[field] for s in m["states"]])
        self.assertEqual([e["influence_weight_trace"] for e in new["transitions"]],
                         [e["influence_weight_trace"] for e in m["transitions"]])
        self.assertEqual(new["metrics"]["cached_provider_reuses"],0)
        self.assertGreater(new["metrics"]["actual_fine_calculation_calls"],m["metrics"]["actual_fine_calculation_calls"])
        by_code=defaultdict(list)
        for s in m["states"]:by_code[s["code"]].append(s)
        distinct=[g for g in by_code.values() if len({s["active_causal_provenance_sha256"] for s in g})>1]
        self.assertTrue(distinct,"real composite output must retain same visible bits with different active causes")
        self.assertTrue(any(len({r["causal_dependency_sha256"] for s in g
                                 for r in s["provider_trace"] if r["provider"]=="LIFECYCLE::REVIEW_CONTINUATION"})>1
                            for g in distinct))

    def test_equal_numeric_state_different_active_cause_is_not_cached_as_identical(self):
        # Minimal deterministic cause-isolation control through the actual common
        # scheduler. The end-to-end case above separately exercises real adapters.
        lock=self.cross["lock"];doc="SYN-SCOPED-PAUSE"
        model={"model_id":"synthetic-cause-isolation","adapter":"TEST",
            "scope":{"case_id":"isolated-synthetic-control"},"evidence_refs":[doc],
            "source_roots":[lock["source_root_by_occurrence"][doc]],
            "original_action_ids":[],"original_path_ids":[],
            "dimensions":[{"id":"HYPOTHETICAL_CAUSE","label":"同位不同来源条件",
                "actor_ref":None,"initial":[0],"source_refs":[doc],
                "epistemic_state":"HYPOTHETICAL_NOT_FACT"}],
            "history_sensitive_dimension_ids":["HYPOTHETICAL_CAUSE"],
            "providers":{"SOURCE":{"reads":["HYPOTHETICAL_CAUSE"],"depends_on":[]}}}
        def calculator(model,name,values,upstream):
            b=values["HYPOTHETICAL_CAUSE"]
            ids=["CAUSE_A","CAUSE_B"] if b==0 else ["REVIEW_CAUSE"]
            return {"options":[{"option_id":x,"actor_ref":None,"procedural_role":"TEST_CAUSE",
                "conditions":{"HYPOTHETICAL_CAUSE":b},"changes":{"HYPOTHETICAL_CAUSE":1},
                "no_external_action":True,"source_refs":[doc]} for x in ids],"effects":[]}
        budget=dict(xi.BUDGET,initial_states_per_model=1,states_per_model=8,transitions_per_model=16,action_depth=4)
        m=xi._explore(model,calculator,lock,self.cross["actors"],[],budget)
        ones=[s for s in m["states"] if s["code"]==1]
        self.assertGreaterEqual(len(ones),3)
        self.assertEqual(len({s["state_id"] for s in ones}),len(ones))
        self.assertEqual(len({s["active_causal_provenance_sha256"] for s in ones}),len(ones))
        traces=[next(r for r in s["provider_trace"] if r["provider"]=="SOURCE") for s in ones]
        self.assertEqual(len({r["input_sha256"] for r in traces}),len(ones))
        self.assertEqual(len({r["output_sha256"] for r in traces}),1)
        self.assertTrue(any(w["causal_source_changed"] and w["before_operand"]==w["after_operand"]
                            and w["effective_dependency_weight"]==1
            for e in m["transitions"] for w in e["influence_weight_trace"]["declared_edge_weights"]))

    def test_identical_later_material_report_objective_pause_vs_bilateral_agreement(self):
        obj=self.material["OBJECTIVE_PAUSE"]; agr=self.material["BILATERAL_AGREEMENT"]
        self.assertNotEqual(obj["corpus_sha256"],agr["corpus_sha256"])
        for kind,m in self.material.items():
            d=m["definition"];task=d["linked_task_window"];restart=d["linked_restart_condition"]
            rows=d["later_same_scope_material_reports"]
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["source_anchor_refs"][0]["exact"],MATERIAL)
            self.assertEqual(rows[0]["source_doc_ids"],["SYN-ACTUAL-MATERIAL-REPORT"])
            self.assertEqual(rows[0]["event_date"],"2026-12-29")
            self.assertTrue(rows[0]["report_only_actual_receipt_not_independently_verified"])
            self.assertEqual(d["lifecycle_report_kind"],kind)
            self.assertTrue(m["observations"],"same material report not simulated after paused task with restart=0")
            for edge,a,b,opts in m["observations"]:
                self.assertEqual(a[task],0);self.assertEqual(b[task],0)
                self.assertEqual(a[restart],0);self.assertEqual(b[restart],0)
                self.assertEqual(a["DOSSIER::MATERIAL_RESPONSE"],0)
                self.assertEqual(b["DOSSIER::MATERIAL_RESPONSE"],1)
                self.assertIn("SYN-ACTUAL-MATERIAL-REPORT",edge["source_refs"])
                self.assertEqual("CROSS::VERIFY_RESTART_CONDITION_AFTER_MATERIAL" in opts,
                                 kind=="OBJECTIVE_PAUSE")
        self.assertTrue(obj["verify_edges"])
        self.assertFalse(agr["verify_edges"])
        self.assertNotIn("CROSS::VERIFY_RESTART_CONDITION_AFTER_MATERIAL",agr["all_options"])
        self.assertTrue(any(x.startswith("LIFECYCLE::LIFE_RESTART:") for x in agr["all_options"]))
        self.assertEqual(obj["unrelated"],agr["unrelated"])
        self.assertTrue(obj["unrelated"])

    def test_every_main_path_preserves_one_root_original_branches_user_decision(self):
        for r in [self.base,*self.four.values(),self.corrected,self.cross,self.negative]:
            self.assertEqual(r["branch_ids"],r["terminal_branch_ids"])
            self.assertEqual(r["lock"]["original_action_ids"],r["action_ids"])
            self.assertEqual(r["lock"]["original_responsibility_path_ids"],r["path_ids"])
            self.assertEqual(r["lock"]["corpus_sha256"],r["corpus_sha256"])
            self.assertTrue(r["balance"]["same_original_ledger_and_state_scheduler"])
            self.assertTrue(r["balance"]["global_equilibrium_or_legal_termination_not_inferred_from_zero"])
            self.assertEqual(r["balance"]["decision_owner"],"USER")
            self.assertIsNone(r["balance"]["selected_branch_id"]);self.assertIsNone(r["balance"]["user_judgment"])
            for m in r["models"]:
                self.assertTrue(set(m["definition"]["original_action_ids"])<=set(r["action_ids"]))
                for e in m["transitions"]:
                    self.assertTrue(e["no_external_action"]);self.assertIsNone(e["selected_branch_id"])
                    self.assertTrue(all(w["real_world_impact_magnitude"] is None for w in
                        e["influence_weight_trace"]["declared_edge_weights"]))


if __name__=="__main__":
    unittest.main()
