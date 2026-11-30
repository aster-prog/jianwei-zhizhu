---
name: case-evidence-model
description: Anchor events, actors, evidence, propositions, and civil-criminal-organizational effects in one chronological provenance graph.
---
# Evidence graph provider

Model `Evidence(id, carrier, author, created_at, source_root, authenticity)`, `Actor(id, institution, role, tenure, authority)`, `Event(id, occurrence_time, action, asset, actor_id)`, `Claim(goal, relief)`, `Issue(elements, prerequisites)`, `Norm(article, version, source)`. Link evidence to supported or rebutted propositions, people to official position and institutional conduct, facts to statutory elements, and events to alternative relief. Preserve exact source offsets and disambiguate identically named actors.

Before risk review, construct `source → favorable proposition → linked events/evidence → legal effect → requested action`. Recover source independence and conflicts without mechanically counting duplicate retellings as corroboration. Civil employment/agency/apparent agency/ratification/tort, individual criminal and organizational accountability all branch from the same event graph. Criminal intent is an evidence-backed hypothesis, not an inference from job title alone. Each output states decisive fact, evidence, original source, applicable version, action and unresolved point. Never reduce delivery to a missing-evidence checklist.
