---
name: precision-case-elements
description: Bind actor identity, action, date, asset, original source offsets and liability routes without accidental entity conflation.
---
# Precision extraction provider

Extract `Actor`, `Event`, `Evidence`, `Amount`, `Asset`, official role and institution relations in objective occurrence order. Do not infer identity or liability from adjacent words. One person/multiple acts yields multiple events; multiple people/one act yields distinct actor-role edges. Keep uncertainty for missing time/role. Existing structured actors and events are reused rather than duplicated.

Each suggested original-text extraction must match `doc_id:start:end:exact`, preserving document-specific identity and event connections. A model-suggested candidate without verified original span is rejected locally, not generalized to all routes. Human corrections update only the specified document alias; retain raw text, other documents and the feedback trace. Amounts and knowledge hypotheses stay tied to the particular actor/action/time. No claims of changing proprietary model weights.

When position or organization involvement appears, open position/apparent agency, unit tort, personal criminal and competent organizational review in parallel. Link verified elements to original Chinese statute version and comparable case decisive facts. Use existing `governance_linker.py` extraction functions internally under the sole controller; do not spawn a second global process or fabricate case-distribution statistics.
