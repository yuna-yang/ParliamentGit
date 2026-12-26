"""The rules that join a printed name to a person of a legislature (people.names). Invented names only."""
from django.test import SimpleTestCase

from people.names import METHOD_VERSION, ORIGIN, Candidate, letters, match, split_listed, split_register

ROSTER = (
    Candidate("00972", (("Van Tester", "Cor"),)),
    Candidate("07108", (("Sample", "Bea"),)),
    Candidate("07109", (("Sample", "Dan"),)),
    Candidate("07110", (("D'Hondt", "Éloïse"),)),
    Candidate("07111", (("Van den Berg", "Jean-Luc"),)),
    Candidate("07112", (("Mock Dubois", "Fay"),)),
    Candidate("actr_7", (("Michel", "Mathieu"),)),
    Candidate("actr_8", (("Mathieu", "Michel"),)),
)


def got(printed, roster=ROSTER):
    outcome = match(printed, roster, 56)
    return outcome.status, outcome.person


class NameMatchingTests(SimpleTestCase):
    def test_full_name_in_either_order_is_one_person(self):
        self.assertEqual(got("Cor Van Tester"), ("matched", "00972"))
        self.assertEqual(got("Van Tester Cor"), ("matched", "00972"))  # the order the vote annexes print
        self.assertEqual(match("Van Tester Cor", ROSTER, 56).how, "full-name")

    def test_only_typography_is_normalised(self):
        for printed in ("COR VAN TESTER", "cor  van\u00a0tester", "Cor Vantester", "ELOISE D’HONDT", "Eloïse D'Hondt", "Jean Luc Vandenberg",
                        "Jean‑Luc Van Den Berg"):
            with self.subTest(printed=printed):
                self.assertEqual(got(printed)[0], "matched")
        self.assertEqual(got("Cor Van Testre"), ("none", ""))  # another spelling is another name
        self.assertEqual(got("Kor Van Tester"), ("none", ""))

    def test_signature_line_gives_the_name_and_the_group_as_printed(self):
        outcome = match("Cor Van Tester (Open Vld)", ROSTER, 56)
        self.assertEqual((outcome.status, outcome.person, outcome.name, outcome.label_printed), ("matched", "00972", "Cor Van Tester", "Open Vld"))
        self.assertEqual(match("Bea Sample (Ecolo‑Groen)#", ROSTER, 56).label_printed, "Ecolo‑Groen")  # a stray mark of the PDF after the bracket
        self.assertEqual(got("Bea Sample (Een Andere Groep)"), ("matched", "07108"))  # the group printed on the sheet decides nothing

    def test_family_name_alone_matches_only_when_one_person_has_it(self):
        outcome = match("Van Tester", ROSTER, 56)
        self.assertEqual((outcome.status, outcome.person, outcome.how), ("matched", "00972", "family-name"))
        outcome = match("Sample", ROSTER, 56)
        self.assertEqual((outcome.status, outcome.person, outcome.candidates), ("ambiguous", "", ("07108", "07109")))
        self.assertIn("fits 2 persons", outcome.reason)

    def test_initial_with_the_family_name(self):
        self.assertEqual(got("B. Sample"), ("matched", "07108"))
        self.assertEqual(got("Sample D."), ("matched", "07109"))
        self.assertEqual(got("J.-L. Van den Berg"), ("matched", "07111"))
        self.assertEqual(got("J. Van den Berg"), ("matched", "07111"))
        self.assertEqual(match("B. Sample", ROSTER, 56).how, "initial")
        outcome = match("X. Sample", ROSTER, 56)  # no person of that family name has that initial
        self.assertEqual((outcome.status, outcome.candidates), ("none", ("07108", "07109")))

    def test_two_persons_whose_names_are_each_other_reversed_stay_apart(self):
        self.assertEqual(got("Michel Mathieu")[0], "ambiguous")
        self.assertEqual(got("Mathieu Michel")[0], "ambiguous")
        self.assertEqual(got("Michel")[0], "matched")  # as a family name it is one person's; a given name alone is never a fit

    def test_member_of_the_government_is_never_joined_to_a_member(self):
        for printed in ("De minister van Justitie, Cor Van Tester", "La ministre de l’Asile et de la Migration, Bea Sample",
                        "De staatssecretaris voor Begroting, Dan Sample", "Le premier ministre, Cor Van Tester", "De eerste minister, Cor Van Tester",
                        "De vice-eersteminister en minister van Werk, Economie en Landbouw, Cor Van Tester",
                        "Le secrétaire d’État au Budget, Cor Van Tester"):
            with self.subTest(printed=printed):
                outcome = match(printed, ROSTER, 56)
                self.assertEqual((outcome.status, outcome.person, outcome.candidates), ("government", "", ()))
        self.assertEqual(match("De minister van Justitie, Cor Van Tester", ROSTER, 56).name, "Cor Van Tester")
        # A sentence that speaks of a minister is not a signature of one.
        self.assertEqual(got("De minister van Werk besliste daarnaast om het instrument te ontwikkelen, dat is uitsluitend gericht op vijf dagen")[0], "not-a-name")

    def test_text_that_is_not_a_name_is_said_to_be_none(self):
        for printed in ("", "   ", "het bedrag “16.130.000” vervangen door het bedrag “8.065.000”.", "eerste lid", "initio", "luidende:",
                        "Van Tester Punt 5 Dit punt weglaten.", "Sample Littera T Dotaties politieke partijen In de begrotingstabellen"):
            with self.subTest(printed=printed):
                self.assertEqual(got(printed), ("not-a-name", ""))

    def test_no_person_with_the_name_lists_who_comes_near_and_joins_nobody(self):
        outcome = match("Bae Sample", ROSTER, 56)  # the family name of two, another given name
        self.assertEqual((outcome.status, outcome.person, outcome.candidates), ("none", "", ("07108", "07109")))
        self.assertIn("another given name", outcome.reason)
        outcome = match("Fay Mock", ROSTER, 56)  # part of a double name: the sources print "Mock Dubois"
        self.assertEqual((outcome.status, outcome.person, outcome.candidates), ("none", "", ("07112",)))
        self.assertIn("part of a longer name", outcome.reason)
        outcome = match("Zed Nobody", ROSTER, 56)
        self.assertEqual((outcome.status, outcome.candidates), ("none", ()))

    def test_every_name_form_the_sources_print_for_a_person_counts(self):
        roster = ROSTER[:5] + (Candidate("07112", (("Mock Dubois", "Fay"), ("Mock", "Fay"))),)
        self.assertEqual(got("Fay Mock", roster), ("matched", "07112"))
        self.assertEqual(got("Mock Dubois", roster), ("matched", "07112"))

    def test_courtesy_titles_and_and_others_are_not_part_of_the_name(self):
        for printed in ("heer Van Tester", "de heer. Van Tester", "me- vrouw Van Tester", "Mme Van Tester", "Van Tester c.s.", "Van Tester c. s.",
                        "van mevrouw Van Tester", "dames Van Tester"):
            with self.subTest(printed=printed):
                self.assertEqual(got(printed), ("matched", "00972"))

    def test_empty_roster_matches_nobody(self):
        outcome = match("Cor Van Tester", (), 56)
        self.assertEqual((outcome.status, outcome.person), ("none", ""))

    def test_outcome_carries_method_and_origin(self):
        outcome = match("Cor Van Tester", ROSTER, 56)
        self.assertEqual((outcome.method, METHOD_VERSION, ORIGIN), (METHOD_VERSION, "namematch-0.1", "software"))
        self.assertEqual(match("Cor Van Tester", tuple(reversed(ROSTER)), 56), outcome)  # the order of the roster changes nothing

    def test_letters_and_the_two_printed_orders(self):
        self.assertEqual(letters("Éloïse D’Hondt-Van  der X"), "eloisedhondtvanderx")
        self.assertEqual(split_listed("Jean-Luc, Van den Berg"), ("Van den Berg", "Jean-Luc"))  # dossier page: given name first
        self.assertEqual(split_register("Van den Berg, Jean-Luc (J.I.J.)"), ("Van den Berg", "Jean-Luc"))  # register: family name first
        self.assertEqual(split_register("Sample, Bea ()"), ("Sample", "Bea"))
        self.assertEqual(split_register("Sample, Bea (null)"), ("Sample", "Bea"))
        for bad in ("Regering", "Sample,", ", Bea"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    split_listed(bad)
        with self.assertRaises(ValueError):
            split_register("Sample Bea")
