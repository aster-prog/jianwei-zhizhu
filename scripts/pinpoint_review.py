"""Local pinpoint candidates. No authority lookup or inference of legal effect.

Offsets are half-open in the supplied field. A printed reporter page, Bates
label and physical source page are different coordinates. Preserve exact case
captions, not a similarity-derived entity or an inferred litigation party.
"""
from collections import Counter, defaultdict
from bisect import bisect_right
import re

from canonical_json_stream import fingerprint
from machine_context_corpus import _byte_map, _span, sha_text

CONTRACT_ID = "JWZ_LOCAL_PINPOINT_REVIEW_V1"
# Bounded subset. An unfamiliar reporter or unusual form goes to review.
_REPORTER = r"(?:U\.S\.|S\. *Ct\.|L\. *Ed\.(?: *2d)?|F\. *Supp\.(?: *[23]d)?|F\. *(?:[23]d|4th)|F\.|Fed\. *App['’]x)"
_POS = r"[1-9][0-9]{0,5}"
_PIN = rf"(?P<pin>{_POS})(?:[-–](?P<last>[0-9]{{1,6}}))?"
_PARTY = r"[A-Z][A-Za-z0-9.&,'’() -]{0,90}?"
_FULL = re.compile(
    rf"(?<![\w.])(?P<left>{_PARTY}) +v\. +(?P<right>{_PARTY}), +"
    rf"(?P<volume>{_POS}) +(?P<reporter>{_REPORTER}) +(?P<first>{_POS})"
    rf"(?:, +{_PIN})? +\((?:(?P<court>[A-Za-z0-9. -]{{1,50}}) +)?(?P<year>(?:1[6-9]|20)[0-9]{{2}})\)(?!\w)")
_ID = re.compile(rf"(?<![\w.])[Ii]d\.(?: +at +{_PIN})?(?!\w| +at\b|[-–])")
_BAD_ID = re.compile(r"(?<![\w.])[Ii]d\. +at\b[^;\r\n]{0,20}")
# Unsupported forms are reported as such; no claim of invalid law.
_UNPARSED = re.compile(r"(?<![A-Za-z])v\. +[A-Za-z][^;\r\n]{0,104}?, +[0-9]{1,7} +[A-Za-z.][^;\r\n]{0,65}")
_SHORT = re.compile(rf"(?<!\w){_POS} +{_REPORTER} +(?:at +)?{_POS}(?!\w)")
_TAG = r"[A-Z]{2,16}(?:[-_][A-Z]{1,12})?[-_]?"
_BATES = re.compile(rf"(?<![A-Za-z0-9_-])(?P<prefix>{_TAG})(?P<number>[0-9]{{5,12}})"
                    rf"(?: *[-–] *(?P<second>{_TAG})?(?P<end>[0-9]{{1,12}}))?(?![A-Za-z0-9_-])")
_HEAD = re.compile(r"^(?:(?i:Bates)(?: +(?i:no\.?|number))? *[:#]? *)?$")
_SIGNAL = re.compile(r"^(?:See(?: also)?|Compare|Cf\.|But see|Accord) +")
_QUOTE = re.compile(r'(?:“([^”\r\n]{1,400})”|"([^"\r\n]{1,400})")'
                    r'[ \t,，.(（\[]*(?:(?i:see) +)?(?:(?i:bates)(?: +(?i:no\.?|number))? *[:#]? *)?$')
_LIMIT = 500


def _range(start, end):
    if not end:
        return int(start)
    # A short suffix only replaces the corresponding trailing digits.
    return int(start[:max(0, len(start) - len(end))] + end)


def _segments(source, field, text):
    pages = source.get("page_spans") if field["field"] == "body" else None
    if not pages:
        yield None, 0, text
        return
    cursor = 0
    for i, page in enumerate(pages, 1):
        lo, hi = page["start"], page["end"]
        if (lo != cursor or not lo <= hi <= len(text) or page["page_number"] != i
                or sha_text(text[lo:hi]) != page["sha256"]):
            raise ValueError("PINPOINT_PAGE_MAP_DRIFT")
        yield i, lo, text[lo:hi]
        cursor = hi
    if cursor != len(text):
        raise ValueError("PINPOINT_PAGE_COVERAGE_DRIFT")


def _scan(source, field, citations, bates, warnings):
    text = field["exact_supplied_text"]
    if sha_text(text) != field["content_sha256"]:
        raise ValueError("PINPOINT_SOURCE_TEXT_DRIFT")
    if not re.search(r"v\.|[Ii]d\.|[A-Za-z]\.|[A-Z]{2}[-_]?[0-9]", text):
        return
    offsets = _byte_map(text)
    sections = field.get("structure", {}).get("sections", [])
    starts_of_sections = [s["start"] for s in sections]
    for number, base, page in _segments(source, field, text):
        def anchor(start, end):
            start += base
            end += base
            i = bisect_right(starts_of_sections, start) - 1
            section = sections[i] if i >= 0 and end <= sections[i]["end"] else {}
            return {"doc_id": source["doc_id"], "source_root": source["source_root"],
                    "case_id": source.get("case_id"), "field_id": field["field_id"],
                    "reported_section": section.get("section"), "speaker_marker": section.get("speaker_marker"),
                    "field_sha256": field["content_sha256"], "page_number": number,
                    "page_scope": source.get("page_scope") if field["field"] == "body" else None,
                    "exact_hit": text[start:end], **_span(text, offsets, start, end)}

        spans = []
        for m in (_FULL.finditer(page) if "v." in page else ()):
            signal = _SIGNAL.match(m["left"])
            start = m.start() + (signal.end() if signal else 0)
            ref = anchor(start, m.end())
            spans.append((start, m.end()))
            if m["pin"] and (int(m["pin"]) < int(m["first"]) or _range(m["pin"], m["last"]) < int(m["pin"])):
                warnings.append({"reason": "INCONSISTENT_REPORTER_PAGES", "source": ref})
                continue
            citations.append({"kind": "NAMED_REPORTER", "source": ref,
                              "left": page[start:m.end("left")], "right": m["right"],
                              "volume": m["volume"], "reporter": m["reporter"],
                              "first_page": m["first"], "pin": m["pin"], "last": m["last"],
                              "court": m["court"], "year": m["year"]})
        for m in _ID.finditer(page):
            citations.append({"kind": "ID", "source": anchor(*m.span()),
                              "pin": m["pin"], "last": m["last"]})
            spans.append(m.span())
        starts = sorted(spans)
        for pattern, reason in ((_BAD_ID, "UNPARSED_ID"), (_UNPARSED, "UNSUPPORTED_NAMED_FORM"),
                                (_SHORT, "UNBOUND_REPORTER_OR_SHORT_FORM")):
            for m in pattern.finditer(page):
                i = bisect_right(starts, (m.start(), len(page))) - 1
                if i < 0 or starts[i][1] <= m.start():
                    warnings.append({"reason": reason, "source": anchor(*m.span())})
        for m in _BATES.finditer(page):
            a = page.rfind("\n", 0, m.start()) + 1
            b = page.find("\n", m.end())
            if b < 0:
                b = len(page)
            margin = not page[:a].strip() or not page[b:].strip()
            isolated = _HEAD.fullmatch(page[a:m.start()].strip()) and not page[m.end():b].strip()
            label = bool(number and margin and isolated and not m["end"])
            bates.append({"kind": "PAGE_LABEL_CANDIDATE" if label else "REFERENCE",
                          "source": anchor(*m.span()), "prefix": m["prefix"], "digits": m["number"],
                          "end_prefix": m["second"], "end_digits": m["end"]})
            quote = _QUOTE.search(page, max(a, m.start() - 480), m.start())
            if quote and not label:
                bates[-1]["quoted_text"] = anchor(*quote.span(1 if quote[1] else 2))


def _captions(citations, fields, warnings):
    groups = defaultdict(list)
    for i, c in enumerate(citations):
        ref = c["source"]
        c["status"] = "FORMAT_ONLY"
        if c["kind"] == "NAMED_REPORTER":
            if ref["case_id"]:
                groups[ref["case_id"], c["volume"], c["reporter"].replace(" ", ""), c["first_page"]].append(i)
            continue
        c["status"] = "ORPHAN_ID"
        if not i:
            continue
        prev = citations[i - 1]
        before = prev["source"]
        if (prev["kind"] != "NAMED_REPORTER" or not ref["case_id"] or ref["page_number"] is None
                or any(before[k] != ref[k] for k in ("doc_id", "field_id", "case_id", "page_number"))):
            continue
        text = fields[ref["doc_id"], ref["field_id"]]
        gap = text[before["end"]:ref["start"]]
        if not re.fullmatch(r"[.。]?[ \t]+", gap):
            continue
        if c["pin"] and (int(c["pin"]) < int(prev["first_page"]) or _range(c["pin"], c["last"]) < int(c["pin"])):
            c["status"] = "INCONSISTENT_REPORTER_PAGES"
            continue
        c.update(status="ADJACENT_NAMED_CANDIDATE", antecedent_index=i-1)
    for indexes in groups.values():
        identities = {(citations[i]["left"], citations[i]["right"], citations[i]["year"], citations[i]["court"])
                      for i in indexes}
        if len(identities) > 1:
            warnings.append({"reason": "SAME_REPORTER_DIFFERENT_CAPTION_COURT_OR_YEAR",
                             "citation_indices": indexes})
            for i in indexes:
                citations[i]["status"] = "CONFLICTING_IDENTITY"
    for c in citations:
        if "antecedent_index" in c and citations[c["antecedent_index"]]["status"] == "CONFLICTING_IDENTITY":
            del c["antecedent_index"]
            c["status"] = "CONFLICTING_ANTECEDENT"


def _link_labels(rows):
    by_label = defaultdict(list)
    for i, r in enumerate(rows):
        if r["kind"] == "PAGE_LABEL_CANDIDATE":
            case = r["source"]["case_id"]
            if case:
                by_label[case, r["prefix"], r["digits"]].append(i)
    for r in rows:
        case = r["source"]["case_id"]
        digits, suffix = r["digits"], r["end_digits"]
        first, last = int(digits), _range(digits, suffix)
        if not case:
            r["status"] = "CASE_SCOPE_UNKNOWN"
        elif r["kind"] == "PAGE_LABEL_CANDIDATE":
            r["status"] = "DUPLICATE_LABEL" if len(by_label[case, r["prefix"], digits]) > 1 else "LABEL_ONLY"
        elif (r["end_prefix"] and (r["end_prefix"] != r["prefix"] or len(suffix) != len(digits))
              or suffix and len(suffix) > len(digits) or last < first):
            r["status"] = "INCONSISTENT_RANGE"
        elif last - first >= _LIMIT:
            r["status"] = "RANGE_REQUIRES_MANUAL_REVIEW"
        else:
            matches = [by_label.get((case, r["prefix"], str(n).zfill(len(digits))), [])
                       for n in range(first, last + 1)]
            if any(len(ids) > 1 for ids in matches):
                r["status"] = "AMBIGUOUS_LABEL"
            elif not all(matches):
                r["status"] = "MISSING_EXACT_PAGE_LABEL"
            else:
                ids = [m[0] for m in matches]
                docs = {rows[i]["source"]["doc_id"] for i in ids}
                pages = [rows[i]["source"]["page_number"] for i in ids]
                if len(docs) != 1 or any(b != a + 1 for a, b in zip(pages, pages[1:])):
                    r["status"] = "PAGE_SEQUENCE_REQUIRES_REVIEW"
                else:
                    r.update(status="SAME_CASE_PAGE_CANDIDATE", label_indices=ids)


def _quoted_words(rows, fields, sources, structures):
    # A paraphrase, a different speaker or a missing negation cannot inherit
    # a literal citation. Never count the referring sentence as its own source.
    for r in rows:
        if "quoted_text" not in r:
            continue
        r["quotation_status"] = "UNRESOLVED_PAGE"
        if not r.get("label_indices"):
            continue
        quote = r["quoted_text"]
        needle = quote["exact_hit"]
        matches = []
        for i in r["label_indices"]:
            label = rows[i]["source"]
            page = sources[label["doc_id"]]["page_spans"][label["page_number"] - 1]
            text = fields[label["doc_id"], label["field_id"]]
            pos = page["start"]
            while len(matches) < 2:
                pos = text.find(needle, pos, page["end"])
                if pos < 0:
                    break
                end = pos + len(needle)
                if not (label["doc_id"] == quote["doc_id"] and label["field_id"] == quote["field_id"]
                        and pos < quote["end"] and quote["start"] < end):
                    matches.append({"label_index": i, "start": pos, "end": end,
                                    "sha256": sha_text(text[pos:end])})
                pos += 1
            if len(matches) >= 2:
                break
        r["quotation_status"] = ("NO_VERBATIM_MATCH" if not matches else
                                 "REPEATED_TEXT_REVIEW" if len(matches) > 1 else "LITERAL_ONLY")
        if len(matches) == 1:
            loc = r["quoted_location"] = matches[0]
            label = rows[loc["label_index"]]["source"]
            field = structures[label["doc_id"], label["field_id"]]
            section = next((s for s in field.get("sections", [])
                            if s["start"] <= loc["start"] and loc["end"] <= s["end"]), {})
            loc.update(reported_section=section.get("section"), speaker_marker=section.get("speaker_marker"),
                       inside_quotation=any(q["quoted_span"]["start"] <= loc["start"] and
                                            loc["end"] <= q["quoted_span"]["end"]
                                            for q in field.get("quote_ranges", [])))


def build(corpus):
    """Scan a complete machine corpus, with no retrieval or fuzzy attribution."""
    epoch = corpus["corpus_sha256"]
    if epoch != fingerprint({k: v for k, v in corpus.items() if k != "corpus_sha256"})[0]:
        raise ValueError("PINPOINT_CORPUS_DRIFT")
    citations, bates, warnings, fields, structures = [], [], [], {}, {}
    if corpus["search_open"]:
        for source in corpus["sources"]:
            for field in source["machine_fields"]:
                fields[source["doc_id"], field["field_id"]] = field["exact_supplied_text"]
                structures[source["doc_id"], field["field_id"]] = field.get("structure", {})
                _scan(source, field, citations, bates, warnings)
        order = {k: i for i, k in enumerate(fields)}
        citations.sort(key=lambda c: (order[c["source"]["doc_id"], c["source"]["field_id"]], c["source"]["start"]))
        _captions(citations, fields, warnings)
        _link_labels(bates)
        _quoted_words(bates, fields, {d["doc_id"]: d for d in corpus["sources"]}, structures)
    return {"contract_id": CONTRACT_ID, "source_epoch_sha256": epoch, "search_open": corpus["search_open"],
            "citations": citations, "bates": bates, "warnings": warnings,
            "coverage": {"fields_scanned": len(fields), "citation_status": dict(Counter(x["status"] for x in citations)),
                         "bates_status": dict(Counter(x["status"] for x in bates)), "warning_count": len(warnings)},
            "identity_from_similar_name_or_paraphrase": False, "legal_applicability": None,
            "speaker_or_party_identity_verified": None, "quotation_entails_claim": None,
            "authenticity": None, "external_lookup": False}
