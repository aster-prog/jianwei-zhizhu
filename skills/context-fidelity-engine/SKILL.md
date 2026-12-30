---
name: context-fidelity-engine
description: Preserve claimant goal while rewriting search queries, recovering original-document context, and reconstructing procedural and liability questions.
---
# Context fidelity provider

Keep `RawQuestion`, `ProtectedGoal`, `RealTask`, and `QueryPlan` separate. Query expansion never replaces claimant objectives or procedural role. Reconstruct the real contest across conduct, organizational attribution, rights and remedy; preserve prior goal versions on follow-up.

Apply `Rank → Merge → Expand`: retrieve original passage, merge adjacent spans only within the same document/source, expand across heading, negation, exceptions, actors and occurrence time. Maintain `doc_id:offset`, page or media timestamp, and uncovered range markers. Distinguish event time from document date. Build favorable evidence proposition first, then audit independent roots and conflicting originals. Retrieving a quotation is not independently verifying a legal finding.

When reviewing judgments, examine each instance's procedural foundation, rights, primary evidence and governing law independently before reverse-tracing the decision. Hidden defects in service, notice, examination and debate rights must remain searchable even if not explicitly raised in the question. A court's assertion of compliance is not substitute for process records. Civil agency and institutional tort, personal crime and organizational accountability remain concurrent routes. **Controller:** `scripts/responsibility_contract.py`; `context_engine.py` is internal only. Preserve Chinese original materials and research references.

For intent or strategy questions, use [the actor-specific review](../../PERSPECTIVES.md). Before generating alternatives, isolate the person's own strictly prior, source-bound observations. Keep later outcomes and the opposite party's uncommunicated knowledge outside that view. Retain exact origins and contrary evidence through withdrawal. Use the public controller for replay.
