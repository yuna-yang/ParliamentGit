"""Source handler for plenary reports, the editor's links from the manifest, and vote expectations."""
from __future__ import annotations

import re

from sources import checks
from sources.importer import Context, Handler, ImportErrorReport, register, register_post_apply
from sources.manifest import ManifestError, register_expect_keys, register_top_keys
from sources.review import raise_item

from .models import Ballot, Decision, Intervention, ListedSitting, Member, Passage, RollCall, Sitting
from .report import PARSER_VERSION, ReportParseError, parse_report

_URL_NUMBER = re.compile(r"/ip(\d+)x\.html$")


def _parse(raw, spec, snapshot, manifest):
    try:
        rec = parse_report(raw, encoding=snapshot.encoding or "windows-1252")
    except ReportParseError as exc:
        raise ImportErrorReport(f"{spec.url} (snapshot {snapshot.sha256[:12]} kept as evidence): {exc}") from exc
    m = _URL_NUMBER.search(spec.url)
    url_number = int(m.group(1)) if m else None
    if rec.sitting_number is None:
        rec.sitting_number = url_number
    if rec.sitting_number is None:
        raise ImportErrorReport(f"{spec.url}: the sitting number is neither printed in the report nor part of the address")
    if url_number is not None and url_number != rec.sitting_number:
        raise ImportErrorReport(f"{spec.url}: the report says it is sitting {rec.sitting_number}, the address says {url_number}")
    if rec.legislature is not None and rec.legislature != manifest.legislature:
        raise ImportErrorReport(f"{spec.url}: report of legislature {rec.legislature}, the case is in legislature {manifest.legislature}")
    return rec


# In the two reports measured (sittings 272 and 304) the question stands at most 6 paragraphs before its vote marker.
SUBJECT_MAX_DISTANCE = 8


def _apply(rec, spec, snapshot, ctx: Context) -> None:
    dossier, manifest = ctx.dossier, ctx.manifest
    prefix = f"{dossier.number}/"
    items = [it for it in rec.items if any(r.startswith(prefix) for r in it.refs)]
    if not items:
        raise ImportErrorReport(f"{spec.url}: no agenda item of this report cites dossier {dossier.number}")
    sitting, created = Sitting.objects.get_or_create(
        jurisdiction=manifest.jurisdiction, chamber=manifest.chamber, legislature=manifest.legislature, number=rec.sitting_number,
        defaults=dict(held_on=rec.held_on, part_printed=rec.part_printed, snapshot=snapshot),
    )
    bulk = ListedSitting.objects.filter(sitting=sitting).exclude(reader_version="")
    if not created and bulk.exists():
        # The sitting was read in bulk (proceedings.bulkvotes): its votes are software's and nobody checked them. A case
        # file makes the sitting an editor's, so those votes go and only what this import reads is stored; the bulk step
        # then leaves the sitting alone. Mixing the two would put unchecked rows under an editor's name.
        removed = sitting.roll_calls.filter(origin="software").delete()[0]
        bulk.update(sitting=None, reader_version="", read_status_printed="", refused="", notes=[], markers=0, read_at=None)
        # The date of a case file's sitting is the date line of its report; the list's date and the second date the bulk
        # step kept beside it (a report closed on the later, listed day) go with the bulk reading.
        sitting.held_on, sitting.report_dated = rec.held_on, None
        sitting.save(update_fields=["held_on", "report_dated"])
        ctx.result.messages.append(f"sitting {sitting.number} had been read in bulk: its {removed} software record(s) were removed; "
                                   "the sitting now holds only the votes of case files")
    if not created and sitting.snapshot_id != snapshot.id:
        # The report was republished: paragraph positions may have moved, so everything read from the old copy goes.
        from sources.models import Dossier as _Dossier

        affected = list(_Dossier.objects.filter(decisions__sitting=sitting).exclude(pk=dossier.pk).distinct())
        others = {d.number for d in affected}
        for other in affected:
            raise_item(ctx, "report-changed", f"s{sitting.number}",
                       f"The report of plenary sitting {sitting.number} changed at the source while dossier {dossier.code} was imported. "
                       f"The votes and statements of this dossier were read from the earlier copy and have been removed; import this case again.",
                       on_dossier=other)
        sitting.passages.all().delete()
        sitting.roll_calls.all().delete()
        sitting.decisions.all().delete()
        sitting.interventions.all().delete()
        sitting.held_on, sitting.part_printed, sitting.snapshot, sitting.report_dated = rec.held_on, rec.part_printed, snapshot, None
        sitting.save()
        if others:
            ctx.result.messages.append(f"sitting {sitting.number} changed at the source; re-import dossier(s) {sorted(others)} too")

    def keep(index: int, kind: str, item_number: str = "") -> None:
        p = rec.paras[index]
        Passage.objects.get_or_create(sitting=sitting, index=index, defaults=dict(
            kind="heading" if p.tag != "p" and kind == "para" else kind, language=p.language, item_number=item_number, text=p.text))

    for it in items:
        for i in range(it.start, it.end):
            keep(i, "para", it.number)

    sitting.decisions.filter(dossier=dossier).delete()
    sitting.interventions.filter(dossier=dossier).delete()
    for v in rec.body_votes:
        if v.item not in items:
            continue
        annex = rec.annex_votes.get(v.number)
        if annex is None:
            raise ImportErrorReport(f"{spec.url}: vote {v.number} is announced in the body but the annex has no names for it")
        roll, new = RollCall.objects.get_or_create(sitting=sitting, number=v.number, defaults=dict(
            yes=annex.counts["yes"], no=annex.counts["no"], abstain=annex.counts["abstain"], totals_agree=True, annex_index=annex.index))
        if new:
            for i in range(annex.index, annex.end):
                keep(i, "annex")
            members = {}
            for choice, names in annex.names.items():
                for name in names:
                    members[name] = Member.objects.get_or_create(
                        jurisdiction=manifest.jurisdiction, chamber=manifest.chamber, legislature=manifest.legislature, name_printed=name)[0]
            Ballot.objects.bulk_create(
                Ballot(roll_call=roll, member=members[name], choice=choice) for choice, names in annex.names.items() for name in names)
        if not v.carried_over:
            roll.body_yes, roll.body_no, roll.body_abstain, roll.body_total, roll.body_index = v.yes, v.no, v.abstain, v.total, v.index
            roll.totals_agree = (v.yes, v.no, v.abstain) == (roll.yes, roll.no, roll.abstain) and v.total == roll.total
            roll.save()
            if not roll.totals_agree:
                raise_item(ctx, "vote-totals", f"s{sitting.number}-v{v.number}",
                           f"sitting {sitting.number} vote {v.number}: the body prints {v.yes}/{v.no}/{v.abstain} (total {v.total}), "
                           f"the annex {roll.yes}/{roll.no}/{roll.abstain}")
        Decision.objects.create(
            dossier=dossier, sitting=sitting, index=v.index, kind="carried-over" if v.carried_over else "roll-call", roll_call=roll,
            subject_fr=v.subject_fr, subject_nl=v.subject_nl, subject_index=v.subject_index, subject_from_heading=v.subject_from_heading,
            outcome_fr=v.outcome_fr, outcome_nl=v.outcome_nl, outcome_index=v.outcome_index, cited_refs=v.refs)
        if v.subject_index is not None and not v.subject_from_heading and v.index - v.subject_index > SUBJECT_MAX_DISTANCE:
            raise_item(ctx, "vote-subject", f"s{sitting.number}-p{v.index}",
                       f"sitting {sitting.number} vote {v.number}: the question printed for this vote stands {v.index - v.subject_index} paragraphs "
                       f"before the vote (¶{v.subject_index}); check that it is the question of this vote and not of an earlier one")
        if not (v.outcome_fr or v.outcome_nl):
            raise_item(ctx, "vote-outcome", f"s{sitting.number}-p{v.index}",
                       f"sitting {sitting.number} vote {v.number}: no sentence stating the result was found after the vote")
    Intervention.objects.bulk_create(
        Intervention(dossier=dossier, sitting=sitting, index=s.index, ref=s.ref, speaker_printed=s.speaker, party_printed=s.party, language=s.language)
        for s in rec.speeches if any(it.start <= s.index < it.end for it in items))


register("plenary-report", Handler(parser_version=PARSER_VERSION, parse=_parse, apply=_apply, order=30))
register_top_keys("decision_link", "statement")

# ---------------------------------------------------------------- the editor's links


def _need(table, keys, where):
    if not isinstance(table, dict):
        raise ImportErrorReport(f"{where}: expected a table")
    missing = [k for k in keys if k not in table]
    if missing:
        raise ImportErrorReport(f"{where}: missing {missing}")


def _sitting(ctx, number, where) -> Sitting:
    s = Sitting.objects.filter(jurisdiction=ctx.manifest.jurisdiction, chamber=ctx.manifest.chamber,
                               legislature=ctx.manifest.legislature, number=number).first()
    if s is None:
        raise ImportErrorReport(f"{where}: sitting {number} is not among the reports of this case")
    return s


def _amendment(ctx, table, where):
    from legislation.models import Amendment

    am = Amendment.objects.filter(document__dossier=ctx.dossier, document__body=ctx.dossier.chamber,
                                  document__number=str(table["document"]), number=table["amendment"]).first()
    if am is None:
        raise ImportErrorReport(f"{where}: document {table['document']} amendment {table['amendment']} was not read from the sheets of this case")
    return am


def apply_links(ctx: Context) -> None:
    """[[decision_link]] and [[statement]] tables of the manifest. A link that does not fit exactly one record stops the import."""
    data = ctx.manifest.data
    for i, link in enumerate(data.get("decision_link", [])):
        where = f"decision_link[{i}]"
        _need(link, ("sitting", "vote", "subject_contains", "note"), where)
        unknown = set(link) - {"sitting", "vote", "subject_contains", "note", "document", "amendment", "whole_text"}
        if unknown:
            raise ImportErrorReport(f"{where}: unknown key(s) {sorted(unknown)}")
        if ("amendment" in link) == bool(link.get("whole_text")):
            raise ImportErrorReport(f"{where}: give either 'document' + 'amendment', or whole_text = true")
        sitting = _sitting(ctx, link["sitting"], where)
        wanted = " ".join(str(link["subject_contains"]).split())
        found = [d for d in Decision.objects.filter(dossier=ctx.dossier, sitting=sitting, roll_call__number=link["vote"])
                 if wanted in d.subject_nl or wanted in d.subject_fr]
        if len(found) != 1:
            raise ImportErrorReport(f"{where}: {len(found)} decisions of vote {link['vote']} carry the subject {wanted!r}; exactly one is needed")
        d = found[0]
        if "amendment" in link:
            _need(link, ("document",), where)
            d.amendment = _amendment(ctx, link, where)
        else:
            d.whole_text = True
        d.link_note = str(link["note"])
        d.save()
    for i, st in enumerate(data.get("statement", [])):
        where = f"statement[{i}]"
        _need(st, ("sitting", "kind", "quote", "document", "amendment", "note"), where)
        if st["kind"] != "withdrawal":
            raise ImportErrorReport(f"{where}: kind {st['kind']!r} is not supported; use 'withdrawal'")
        sitting = _sitting(ctx, st["sitting"], where)
        quote = " ".join(str(st["quote"]).split())
        hits = [p for p in sitting.passages.exclude(kind="annex") if quote in p.text]
        if len(hits) != 1:
            raise ImportErrorReport(f"{where}: the quoted words occur in {len(hits)} stored paragraphs of sitting {sitting.number}; exactly one is needed")
        Decision.objects.update_or_create(dossier=ctx.dossier, sitting=sitting, index=hits[0].index, defaults=dict(
            kind="statement", statement_kind="withdrawal", quote=quote, amendment=_amendment(ctx, st, where), link_note=str(st["note"]),
            subject_fr=hits[0].text if hits[0].language == "fr" else "", subject_nl=hits[0].text if hits[0].language == "nl" else ""))
    # Decisions on amendments the editor has not linked are shown as printed, and listed for review.
    for d in ctx.dossier.decisions.filter(amendment__isnull=True, whole_text=False).exclude(kind="statement").select_related("sitting", "roll_call"):
        raise_item(ctx, "decision-link", f"s{d.sitting.number}-p{d.index}",
                   f"sitting {d.sitting.number} vote {d.roll_call.number}: not linked by an editor to an amendment or to the whole text "
                   f"(subject as printed: {(d.subject_nl or d.subject_fr)[:140]})")


register_post_apply(apply_links, order=50)

# ---------------------------------------------------------------- expectations

register_expect_keys(vote=list, ballot=list, decision=list)


def _table(item, where, required, optional=()):
    if not isinstance(item, dict) or set(item) - set(required) - set(optional) or not set(required) <= set(item):
        raise ManifestError(f"{where}: needs {sorted(required)}; optional {sorted(optional)}")


def check_votes(manifest, dossier) -> tuple[int, list[str]]:
    problems, n = [], 0

    def roll(item):
        return RollCall.objects.filter(sitting__legislature=manifest.legislature, sitting__chamber=manifest.chamber,
                                       sitting__number=item["sitting"], number=item.get("number", item.get("vote")),
                                       decisions__dossier=dossier).distinct().first()

    for i, item in enumerate(manifest.expect.get("vote", [])):
        where = f"expect.vote[{i}]"
        _table(item, where, {"sitting", "number", "yes", "no", "abstain"})
        n += 1
        rc = roll(item)
        if rc is None:
            problems.append(f"{where}: sitting {item['sitting']} vote {item['number']} is not stored for this dossier")
        elif (rc.yes, rc.no, rc.abstain) != (item["yes"], item["no"], item["abstain"]):
            problems.append(f"{where}: vote {item['number']} is {rc.yes}/{rc.no}/{rc.abstain}, expected {item['yes']}/{item['no']}/{item['abstain']}")
        elif not rc.totals_agree:
            problems.append(f"{where}: vote {item['number']}: body and annex counts disagree")
    for i, item in enumerate(manifest.expect.get("ballot", [])):
        where = f"expect.ballot[{i}]"
        _table(item, where, {"sitting", "vote", "member", "choice"})
        n += 1
        rc = roll(item)
        ballot = rc and rc.ballots.filter(member__name_printed=item["member"]).first()
        if not ballot:
            problems.append(f"{where}: no ballot of {item['member']!r} in sitting {item['sitting']} vote {item['vote']}")
        elif ballot.choice != item["choice"]:
            problems.append(f"{where}: {item['member']} voted {ballot.choice} in vote {item['vote']}, expected {item['choice']}")
    for i, item in enumerate(manifest.expect.get("decision", [])):
        where = f"expect.decision[{i}]"
        _table(item, where, {"sitting", "kind"}, {"vote", "amendment", "whole_text", "outcome_nl_contains", "count"})
        n += 1
        qs = Decision.objects.filter(dossier=dossier, sitting__number=item["sitting"], kind=item["kind"])
        if "vote" in item:
            qs = qs.filter(roll_call__number=item["vote"])
        if "amendment" in item:
            qs = qs.filter(amendment__number=item["amendment"])
        if "whole_text" in item:
            qs = qs.filter(whole_text=item["whole_text"])
        found = list(qs)
        if len(found) != item.get("count", 1):
            problems.append(f"{where}: {len(found)} matching decision(s), expected {item.get('count', 1)}")
        elif "outcome_nl_contains" in item and not all(item["outcome_nl_contains"] in d.outcome_nl for d in found):
            problems.append(f"{where}: outcome {[d.outcome_nl for d in found]} does not contain {item['outcome_nl_contains']!r}")
    return n, problems


checks.CHECKS.append(check_votes)
