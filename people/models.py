"""The person behind a printed name, and nothing more about that person.

A member of the Chamber acts in a public office and is named in public documents. These tables hold the name as the
sources print it, the Chamber's own keys, and for a legislature the seat and the political group with the dates the
Chamber's data service prints for them. They hold nothing else about a person, and must not come to hold it: no
date or place of birth, no address, telephone or e-mail, no photograph, no sex or form of address, no language group,
no profession, even where a source offers it. The parser of the register (people.register) reads none of those fields.
The service's answers are stored whole as snapshots (the evidence each line points to), so the archive does hold the
fields the parser leaves: a language code, a `prestationDate`, chair and rank numbers, end codes per line.

Everything here is derived by software from stored copies (`manage.py read_register`, `manage.py match_names`) and
can be made again at any time; no editor has checked a row.
"""
from django.db import models

from sources.models import SourceSnapshot

from .names import MATCHED, STATUSES

# The kind of the stored copies of the register's answers. It is not among SourceSnapshot.KINDS on purpose.
# shortcut: adding the choice needs a migration of `sources`, and another branch open at the same time adds one with
# the same number; the choice is only a label in the admin. Add it with the next migration of `sources`.
REGISTER_KIND = "member-register"


class Person(models.Model):
    """One person, known by a key the Chamber itself gives: the member key its dossier pages print in the link on an
    author's name, the number its data service gives the person, or both. The two numbers are different series (they
    are equal for most members who first sat after 2019 and differ for the others), so they are joined by name, never
    by number: a row holds both only when exactly one person on each side bears the same full name in one legislature."""

    jurisdiction = models.CharField(max_length=8, default="BE")
    chamber = models.CharField(max_length=8, default="K")
    key = models.CharField(max_length=20, unique=True, help_text=(
        "Address of the person's page: the member key the dossier pages print, or actr_<number in the register> for a person no stored page prints a key for"))
    member_key = models.CharField(max_length=20, blank=True, default="", help_text="Key in the profile link of the Chamber's dossier pages; empty when no stored page prints one")
    register_id = models.PositiveIntegerField(null=True, blank=True, unique=True, help_text="Number of the person in the Chamber's data service; empty when not found there")
    family_name = models.CharField(max_length=120)
    given_name = models.CharField(max_length=120, blank=True, default="")

    class Meta:
        ordering = ["family_name", "given_name", "key"]
        constraints = [models.UniqueConstraint(fields=["member_key"], condition=~models.Q(member_key=""), name="uniq_person_member_key")]

    @property
    def name(self) -> str:
        return f"{self.given_name} {self.family_name}".strip()

    def __str__(self) -> str:
        return f"{self.name} ({self.key})"


class RosterName(models.Model):
    """A name form a source prints for a person in one legislature. The rows of a legislature are its roster: a person
    is "of the legislature" when a row here says so. From the register: the name printed with a seat or a group.
    From dossier pages: the name printed on author lines that carry the person's member key."""

    SOURCES = [("register", "the Chamber's data service, which calls its data test data"), ("dossier-page", "author lines of the Chamber's dossier pages")]

    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="names")
    legislature = models.PositiveSmallIntegerField()
    source = models.CharField(max_length=12, choices=SOURCES)
    printed = models.CharField(max_length=250, help_text="The name as the source prints it: 'Family, Given (…)' in the register, 'Given, Family' on a dossier page")
    family_name = models.CharField(max_length=120)
    given_name = models.CharField(max_length=120, blank=True, default="")
    lines = models.PositiveIntegerField(help_text="How many stored lines print this form")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+", help_text="A stored copy that prints the form: the newest one")

    class Meta:
        ordering = ["legislature", "person_id", "source", "printed"]
        constraints = [models.UniqueConstraint(fields=["person", "legislature", "source", "printed"], name="uniq_roster_name")]


class RegisterLine(models.Model):
    """One dated line of the Chamber's data service about a person in a legislature: a seat in the plenary assembly, or
    the membership of a political group. Labels and dates are as the service prints them; the service says of all its
    data that they are test data, not necessarily complete or up to date. Remade from the newest stored answer at
    every reading; the answers themselves are kept."""

    KINDS = [("seat", "seat in the plenary assembly"), ("group", "membership of a political group")]

    legislature = models.PositiveSmallIntegerField()
    register_id = models.PositiveIntegerField(db_index=True, help_text="Number of the person in the register")
    role_id = models.PositiveIntegerField(help_text="Number of this line in the register")
    kind = models.CharField(max_length=5, choices=KINDS)
    name_printed = models.CharField(max_length=250)
    family_name = models.CharField(max_length=120)
    given_name = models.CharField(max_length=120, blank=True, default="")
    label_nl = models.CharField(max_length=120, help_text="Name of the body as printed in Dutch: the group ('PS', 'Anders.'), or the plenary assembly")
    label_fr = models.CharField(max_length=120)
    body_path = models.CharField(max_length=300, help_text="Full name of the body as printed in Dutch")
    function = models.CharField(max_length=200, blank=True, default="", help_text="Function as printed in Dutch, e.g. 'Lid-Kamer/Fractie lid'")
    begin = models.DateField()
    end = models.DateField(null=True, blank=True, help_text="Empty when the register prints no end")
    status_printed = models.CharField(max_length=20, blank=True, default="", help_text="'active' or 'passive', as printed")
    snapshot = models.ForeignKey(SourceSnapshot, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering = ["legislature", "register_id", "begin", "role_id"]
        constraints = [models.UniqueConstraint(fields=["legislature", "role_id"], name="uniq_register_line")]


class PrintedName(models.Model):
    """A name as a document of one legislature prints it, and the person software joined it to, if any. One row per
    distinct printed text: the outcome depends on the text and the roster only. `uses` counts where it was printed when
    the row was made."""

    legislature = models.PositiveSmallIntegerField()
    printed = models.TextField(help_text="The text exactly as stored: a signature line, or a name read from a heading")
    digest = models.CharField(max_length=64, help_text="SHA-256 of the printed text: its identity within the legislature")
    status = models.CharField(max_length=12, choices=STATUSES)
    person = models.ForeignKey(Person, null=True, blank=True, on_delete=models.SET_NULL, related_name="printed_names")
    how = models.CharField(max_length=12, blank=True, default="", help_text="For a match: full-name, family-name or initial")
    reason = models.TextField(help_text="In words: why matched, or why not")
    candidates = models.JSONField(default=list, help_text="[{key, name}] of the persons that fit (several) or come near (none)")
    name = models.TextField(blank=True, default="", help_text="The name within the printed text, without title, group and 'c.s.'")
    label_printed = models.CharField(max_length=120, blank=True, default="", help_text="What a signature line prints in brackets after the name")
    uses = models.JSONField(default=dict, help_text="{place: times printed}; places: signature (line under an amendment), heading (name in an amendment's heading), ballot (name under a plenary vote)")
    method_version = models.CharField(max_length=40)
    origin = models.CharField(max_length=8, default="software", editable=False, help_text="Always software: matched by software, not checked by an editor")
    computed_at = models.DateTimeField()

    class Meta:
        ordering = ["legislature", "printed"]
        constraints = [models.UniqueConstraint(fields=["legislature", "digest"], name="uniq_printed_name")]

    @property
    def matched(self) -> bool:
        return self.status == MATCHED and self.person_id is not None


class NameUse(models.Model):
    """One place an amendment prints a name: so that the amendments a person signed can be listed without reading every
    amendment. Remade by `match_names`; an amendment read again loses its rows until then."""

    PLACES = [("signature", "signature line under the amendment"), ("heading", "name in the amendment's heading")]

    printed_name = models.ForeignKey(PrintedName, on_delete=models.CASCADE, related_name="places")
    amendment = models.ForeignKey("legislation.Amendment", on_delete=models.CASCADE, related_name="name_uses")
    place = models.CharField(max_length=9, choices=PLACES)
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["amendment_id", "place", "position"]
        constraints = [models.UniqueConstraint(fields=["amendment", "place", "position"], name="uniq_name_use")]
