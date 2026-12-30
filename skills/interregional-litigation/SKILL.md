---
name: interregional-litigation
description: Conditional Mainland/Hong Kong/Macao/Taiwan procedural rights adapter within the sole source-of-truth controller.
---
# Internal conditional adapter
**Canonical full-case entry:** `python scripts/live_engine.py --input case.json --full`. Activate only when the transregional facts below are relevant.
`scripts/foreign_litigation.py` is a provider called once via the internal litigation controller. Do not separately invoke it or `responsibility_contract.py` as an independent public route; do not recompute or discard the person's original act and right IDs.

Activate an interregional route only on actual Mainland/HK/MO/TW forum, domicile, service address, resident/party identity or otherwise relevant transregional facts. Nationality alone neither proves nor excludes its applicability. Preserve claimant goal, actual litigation role, occurrence dates, service source and actual participation; distinguish mere regional identification from applicable procedural relief.

Mainland forum: verify applicable CPL 2023 Arts.285–286 and 2022 judicial interpretation Art.549, plus HK/Macao/Taiwan specific service conditions, actual domicile and procedural stage. Hong Kong: check relevant Order 11 service, permission and jurisdiction/set-aside steps. Macao: CPC Art.193 candidate; Taiwan: verify applicable original local provision before asserting result. Do not export Mainland answer/appeal periods into HK proceedings, or treat a court's service account as independent proof.

Each actual human actor, right, source, claim, burden, legal version, procedural request, deadline and legal effect is transferred with its unmodified ID to claimant strategy and parallel personal-criminal, unit-civil, organizational routes. Unresolved facts retain review status, not automatic success or exclusion. No claimed government-system filings.
