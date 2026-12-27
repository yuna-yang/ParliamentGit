from django.db import models

from sources.models import Dossier, SourceSnapshot


class Sitting(models.Model):
    """One plenary sitting, as reported in one integral report."""

    jurisdiction = models.CharField(max_length=8)
    chamber = models.CharField(max_length=8)
    legislature = models.PositiveSmallIntegerField()
    number = models.PositiveIntegerField(help_text="Number of the report, e.g. 304 for CRIV 55 PLEN 304")
    held_on = models.DateField(help_text="Date of the sitting: printed at the top of the report of a case file; for a sitting read in bulk, the "
                                         "date the Chamber's list gives, which the report prints at its top or in its closing line")
    report_dated = models.DateField(null=True, blank=True, help_text="Date printed at the top of the report when it is not the date of the sitting: "
                                                                     "the report's closing line prints the later day the Chamber lists the sitting under")
    part_printed = models.CharField(max_length=40, blank=True, default="", help_text="e.g. Avond, Namiddag")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["held_on", "number"]
        constraints = [models.UniqueConstraint(fields=["jurisdiction", "chamber", "legislature", "number"], name="uniq_sitting")]

    def __str__(self) -> str:
        return f"plenary sitting {self.number} of {self.held_on}"


class Passage(models.Model):
    """A paragraph of a report, kept so that statements can quote it. index = its position in the report."""

    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="passages")
    index = models.PositiveIntegerField()
    kind = models.CharField(max_length=8, choices=[("heading", "agenda heading"), ("para", "paragraph"), ("annex", "vote annex")])
    language = models.CharField(max_length=3, blank=True, default="")
    item_number = models.CharField(max_length=8, blank=True, default="")
    text = models.TextField()

    class Meta:
        ordering = ["sitting_id", "index"]
        constraints = [models.UniqueConstraint(fields=["sitting", "index"], name="uniq_passage_index")]


class Member(models.Model):
    """A name as printed in vote annexes of one legislature. Not a biography: only the printed string."""

    jurisdiction = models.CharField(max_length=8)
    chamber = models.CharField(max_length=8)
    legislature = models.PositiveSmallIntegerField()
    name_printed = models.CharField(max_length=200, help_text="As printed in the annex: family name first")

    class Meta:
        ordering = ["name_printed"]
        constraints = [models.UniqueConstraint(fields=["jurisdiction", "chamber", "legislature", "name_printed"], name="uniq_member_name")]

    def __str__(self) -> str:
        return self.name_printed


class RollCall(models.Model):
    """One electronic vote. Counts and names come from the annex; the body's own count block is kept beside them.

    origin "editor": read for a case file, where an editor follows up (every such vote has its counts and names).
    origin "software": read in bulk by proceedings.votereader and checked by nobody. Such a vote can be an electronic
    count (form "count": one figure, no names printed), and can be stored as not read: `not_read` then gives the
    reason, the row has no ballots, and the counts hold only what the report prints. A vote the report states annulled
    ("(Stemming nr. 43 is geannuleerd.)", or "(geannuleerd/annulé)" after its heading in the annex) has the status
    "annulled": no counts, no ballots, whatever names the annex prints under it. A vote after which the report states
    that the quorum was not reached has the status "no-quorum": it settled nothing, body_total holds the members who
    took part when the report prints that number, and its counts and names are kept as printed. A vote whose names the report does not print keeps its
    counts with the reason in `names_not_printed` and no ballot; what the report prints twice differently is kept in
    `conflicts` with both values, and nothing is corrected. A vote is read when `not_read` is empty and it is not
    annulled."""

    ORIGINS = [("editor", "read for a case file"), ("software", "read by software, not checked by an editor")]
    FORMS = [("named", "vote by name"), ("count", "electronic count: supporters counted, no names printed")]
    STATUSES = [("", "taken"), ("annulled", "annulled, as the report states"), ("no-quorum", "quorum not reached, as the report states")]

    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="roll_calls")
    number = models.PositiveIntegerField()
    yes = models.PositiveIntegerField(null=True, blank=True)
    no = models.PositiveIntegerField(null=True, blank=True)
    abstain = models.PositiveIntegerField(null=True, blank=True)
    body_yes = models.PositiveIntegerField(null=True, blank=True)
    body_no = models.PositiveIntegerField(null=True, blank=True)
    body_abstain = models.PositiveIntegerField(null=True, blank=True)
    body_total = models.PositiveIntegerField(null=True, blank=True)
    totals_agree = models.BooleanField(help_text="Body counts, annex counts and number of names all agree")
    body_index = models.PositiveIntegerField(null=True, blank=True)
    annex_index = models.PositiveIntegerField(null=True, blank=True)
    origin = models.CharField(max_length=8, choices=ORIGINS, default="editor")
    reader_version = models.CharField(max_length=40, blank=True, default="")
    form = models.CharField(max_length=6, choices=FORMS, default="named")
    not_read = models.TextField(blank=True, default="", help_text="Why the vote was not read; empty when it was")
    status = models.CharField(max_length=12, choices=STATUSES, blank=True, default="", help_text=(
        "“annulled” when the report states the vote annulled; body_index is then the sentence of the body that says so, if any. "
        "“no-quorum” when it states that the quorum was not reached; body_total is then the members who took part, when the report prints that number"))
    names_not_printed = models.TextField(blank=True, default="", help_text=(
        "Why the report prints no names for this vote, whose counts are read (no annex, technical reasons, the file ends); empty when it prints them"))
    conflicts = models.JSONField(default=list, blank=True, help_text=(
        "[{unit, words, values: [{source, place, what, value}]}]: what the report prints twice differently for this vote "
        "(unit counts, total, took-part or references), both values as printed. Nothing is corrected."))
    remarks = models.JSONField(default=list, blank=True, help_text=(
        "[{index, language, text}]: notes the report prints after the vote about how a member voted, as printed. Never applied to a ballot."))
    group_totals = models.JSONField(default=dict, blank=True, help_text=(
        "Counts per language group, only where the report prints them: {columns: [N, Tot., F], yes: [..], no: [..], abstain: [..], total: [..]}"))

    class Meta:
        ordering = ["sitting_id", "number"]
        constraints = [models.UniqueConstraint(fields=["sitting", "number"], name="uniq_roll_call")]

    @property
    def total(self) -> int | None:
        """Votes cast, from the counts printed with the names; None when one of them is not printed."""
        if None in (self.yes, self.no, self.abstain):
            return None
        return self.yes + self.no + self.abstain

    @property
    def figures_differ(self) -> bool:
        """The report prints a figure of this vote twice, differently (counts, a total, who took part). A difference in
        the document numbers of its two languages (unit references) is no difference in its figures."""
        return any(c["unit"] != "references" for c in self.conflicts)

    def __str__(self) -> str:
        return f"vote {self.number} of {self.sitting}"


class Ballot(models.Model):
    CHOICES = [("yes", "yes"), ("no", "no"), ("abstain", "abstained")]

    roll_call = models.ForeignKey(RollCall, on_delete=models.CASCADE, related_name="ballots")
    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="ballots")
    choice = models.CharField(max_length=8, choices=CHOICES)

    class Meta:
        ordering = ["roll_call_id", "choice", "member__name_printed"]
        constraints = [models.UniqueConstraint(fields=["roll_call", "member"], name="uniq_ballot")]


class Decision(models.Model):
    """A question the house settled about a dossier: by a roll call, by reusing the previous roll call, or as
    announced by the chair (for example a withdrawal). Subject and outcome are the report's own sentences."""

    KINDS = [("roll-call", "roll-call vote"), ("carried-over", "result of the previous roll call applied"),
             ("statement", "announced by the chair")]

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="decisions")
    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="decisions")
    index = models.PositiveIntegerField(help_text="Paragraph of the vote marker or of the quoted statement")
    kind = models.CharField(max_length=14, choices=KINDS)
    roll_call = models.ForeignKey(RollCall, null=True, blank=True, on_delete=models.CASCADE, related_name="decisions")
    subject_fr = models.TextField(blank=True, default="")
    subject_nl = models.TextField(blank=True, default="")
    subject_index = models.PositiveIntegerField(null=True, blank=True)
    subject_from_heading = models.BooleanField(default=False)
    outcome_fr = models.TextField(blank=True, default="")
    outcome_nl = models.TextField(blank=True, default="")
    outcome_index = models.PositiveIntegerField(null=True, blank=True)
    cited_refs = models.JSONField(default=list, help_text="Document references as printed, e.g. 3719/2")
    statement_kind = models.CharField(max_length=20, blank=True, default="", help_text="For kind=statement: withdrawal")
    quote = models.TextField(blank=True, default="", help_text="For kind=statement: the quoted words")
    # Links made by an editor in the case manifest; the report does not state them in a machine-readable way.
    amendment = models.ForeignKey("legislation.Amendment", null=True, blank=True, on_delete=models.SET_NULL, related_name="decisions")
    whole_text = models.BooleanField(default=False, help_text="Editor: this decision is the vote on the whole text")
    link_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["sitting__held_on", "sitting__number", "index"]
        constraints = [models.UniqueConstraint(fields=["dossier", "sitting", "index"], name="uniq_decision")]


class Intervention(models.Model):
    """A numbered speech header in an agenda item about the dossier, e.g. '71.03 Katja Gabriëls (Open Vld):'."""

    dossier = models.ForeignKey(Dossier, on_delete=models.CASCADE, related_name="interventions")
    sitting = models.ForeignKey(Sitting, on_delete=models.CASCADE, related_name="interventions")
    index = models.PositiveIntegerField()
    ref = models.CharField(max_length=12)
    speaker_printed = models.TextField()
    party_printed = models.TextField(blank=True, default="")
    language = models.CharField(max_length=3, blank=True, default="")

    class Meta:
        ordering = ["sitting__held_on", "sitting__number", "index"]
        constraints = [models.UniqueConstraint(fields=["dossier", "sitting", "index"], name="uniq_intervention")]


class VoteQuestion(models.Model):
    """One question put to a vote read in bulk: the vote itself, or a further question the house applied its result
    to. Whether the vote settled it is for the printed result to say (a vote without a quorum settles nothing). One row per "(Stemming/vote n)" marker of the report. Everything is the report's own print; the kind is set
    only when the printed line says it in so many words."""

    KINDS = [("amendment", "an amendment"), ("article", "an article"), ("point", "a point of a text"), ("whole", "a text as a whole"),
             ("motion", "a motion"), ("", "kind not stated")]

    roll_call = models.ForeignKey(RollCall, on_delete=models.CASCADE, related_name="questions")
    index = models.PositiveIntegerField(help_text="Paragraph of the vote marker in the report")
    carried_over = models.BooleanField(default=False, help_text="No vote was taken: the result of an earlier vote was applied")
    question_nl = models.TextField(blank=True, default="")
    question_fr = models.TextField(blank=True, default="")
    question_index = models.PositiveIntegerField(null=True, blank=True)
    heading = models.JSONField(default=list, help_text="[{text, language}]: the agenda heading above the vote, line by line as printed; "
                               "language only where the report marks it")
    heading_index = models.PositiveIntegerField(null=True, blank=True)
    anchor = models.CharField(max_length=80, blank=True, default="", help_text="Name of the anchor of that heading in the official file")
    outcome_nl = models.TextField(blank=True, default="")
    outcome_fr = models.TextField(blank=True, default="")
    outcome_index = models.PositiveIntegerField(null=True, blank=True)
    kind = models.CharField(max_length=10, choices=KINDS, blank=True, default="")
    kind_evidence = models.CharField(max_length=80, blank=True, default="", help_text="The printed words the kind was read from")
    not_read = models.TextField(blank=True, default="", help_text=(
        "What of this question is not read and why (which earlier result it took, its document numbers); empty when all of it is"))

    class Meta:
        ordering = ["roll_call_id", "index"]
        constraints = [models.UniqueConstraint(fields=["roll_call", "index"], name="uniq_vote_question")]


class VoteReference(models.Model):
    """A document number the report prints for a question, e.g. "(1550/8)": the only link from a vote read in bulk to
    a dossier. It is read as a dossier of the sitting's legislature and joined to the stored dossiers when asked
    (no foreign key: a dossier imported later is found, and nothing goes stale)."""

    SOURCES = [("question", "printed in the question"), ("heading", "printed in the agenda heading; no question is printed for this vote")]

    question = models.ForeignKey(VoteQuestion, on_delete=models.CASCADE, related_name="references")
    dossier_number = models.CharField(max_length=8, help_text="As printed, without leading zeros: 1550")
    documents_printed = models.CharField(max_length=60, help_text="The document numbers as printed after the stroke: 8, 1-8, 7+8")
    printed = models.CharField(max_length=80, help_text="The reference as printed: (1550/8)")
    source = models.CharField(max_length=8, choices=SOURCES)

    class Meta:
        ordering = ["question_id", "id"]
        constraints = [models.UniqueConstraint(fields=["question", "dossier_number", "documents_printed"], name="uniq_vote_reference")]
        indexes = [models.Index(fields=["dossier_number"], name="vote_reference_dossier")]


class ListedSitting(models.Model):
    """One row of the Chamber's list of plenary sittings of a legislature, and what the bulk step did with its report.

    sitting and reader_version are set when the report was read in bulk; `refused` when the file could not be taken
    for the report of this sitting. A sitting that is stored without a reading here was read for a case file."""

    jurisdiction = models.CharField(max_length=8)
    chamber = models.CharField(max_length=8)
    legislature = models.PositiveSmallIntegerField()
    number = models.PositiveIntegerField()
    held_on = models.DateField(help_text="Date the list prints for the sitting")
    day_printed = models.CharField(max_length=40, blank=True, default="", help_text="Day and part of the day as the list prints them: donderdag PM")
    status_printed = models.CharField(max_length=80, help_text="State of the report as the list prints it: definitieve versie")
    report_url = models.URLField(max_length=300)
    listed_in = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+", help_text="The copy of the list this row was last read from")
    sitting = models.OneToOneField(Sitting, null=True, blank=True, on_delete=models.SET_NULL, related_name="listing")
    reader_version = models.CharField(max_length=40, blank=True, default="")
    read_status_printed = models.CharField(max_length=80, blank=True, default="", help_text="The state the list printed when the report was read")
    refused = models.TextField(blank=True, default="", help_text="Why the file was not taken for the report of this sitting; empty when it was read")
    notes = models.JSONField(default=list, blank=True, help_text="What the reader met and could not place, in words")
    markers = models.PositiveIntegerField(default=0, help_text="Vote markers met in the body of the report")
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["legislature", "number"]
        constraints = [models.UniqueConstraint(fields=["jurisdiction", "chamber", "legislature", "number"], name="uniq_listed_sitting")]

    def __str__(self) -> str:
        return f"listed sitting {self.number} of legislature {self.legislature}"
