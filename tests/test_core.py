"""Tests of the pure logic. Need no data:  python3 -m unittest -v"""
import re, unittest
from svenska import common, extract, choose, finalize

CFG = dict(min_words=2, max_words=10, max_names=2, continuation_starts=["Men", "Och"], reporting_verbs=["säger"])
REP = re.compile(r"(,\s*(?:säger)\b)|(\b(?:säger)\s+(?:[A-ZÅÄÖ][\w-]*\s*)+[.!?]$)|(^Det (?:säger|visar)\b)")


def toks(*words):
    """(text, pos, msd, lemma) tuples; a final full stop is added."""
    return list(words) + [(".", "MAD", "MAD", "")]


class Keys(unittest.TestCase):
    def test_open_classes_keep_their_class(self):
        self.assertEqual(common.key("hund..nn.1"), "hund/nn")
        self.assertEqual(common.key("skola..vb.1"), "skola/vb")
        self.assertNotEqual(common.key("skola..nn.1"), common.key("skola..vb.1"))

    def test_function_words_share_one_class(self):
        self.assertEqual(common.key("på..pp.1"), common.key("på..ab.1"))

    def test_gate_is_the_latest_feature(self):
        self.assertEqual(common.gate_of(["def", "v1"], {"def": 6, "v1": 22}), 22)
        self.assertEqual(common.gate_of(["question"], {"def": 6}), 1)


class Features(unittest.TestCase):
    V = {"tala": 1, "köpa": 2, "bo": 3, "skriva": 4}

    def f(self, *words):
        return extract.features(list(words), self.V)

    def test_noun_forms(self):
        self.assertEqual(self.f(("bilen", "NN", "NN.UTR.SIN.DEF.NOM", "bil")), ["def"])
        self.assertEqual(self.f(("bilar", "NN", "NN.UTR.PLU.IND.NOM", "bil")), ["plur"])
        self.assertEqual(self.f(("bilarna", "NN", "NN.UTR.PLU.DEF.NOM", "bil")), ["defplur"])
        self.assertIn("gen", self.f(("Annas", "PM", "PM.GEN", "")))

    def test_past_and_supine_follow_the_conjugation(self):
        self.assertEqual(self.f(("talade", "VB", "VB.PRT.AKT", "tala")), ["v1"])
        self.assertEqual(self.f(("köpt", "VB", "VB.SUP.AKT", "köpa")), ["v2"])
        self.assertEqual(self.f(("skrev", "VB", "VB.PRT.AKT", "skriva")), ["v4"])
        self.assertEqual(self.f(("sprang", "VB", "VB.PRT.AKT", "springa")), ["v4"])     # unknown verb: latest class
        self.assertEqual(self.f(("talades", "VB", "VB.PRT.SFO", "talas")), ["v1"])       # s-verb follows its base

    def test_present_tense_is_free(self):
        self.assertEqual(self.f(("talar", "VB", "VB.PRS.AKT", "tala")), [])

    def test_deponent_is_not_passive(self):
        self.assertEqual(self.f(("finns", "VB", "VB.PRS.SFO", "finnas")), [])
        self.assertEqual(self.f(("stängs", "VB", "VB.PRS.SFO", "stänga")), ["pass"])

    def test_other_features(self):
        self.assertEqual(self.f(("mig", "PN", "PN.UTR.SIN.DEF.OBJ", "jag")), ["objpron"])
        self.assertEqual(self.f(("sig", "PN", "PN.UTR+NEU.SIN+PLU.DEF.OBJ", "sig")), ["refl"])
        self.assertEqual(self.f(("min", "PS", "PS.UTR.SIN.DEF", "min")), ["poss"])
        self.assertEqual(self.f(("större", "JJ", "JJ.KOM.UTR+NEU.SIN+PLU.IND+DEF.NOM", "stor")), ["cmp"])
        self.assertEqual(self.f(("vänta", "VB", "VB.IMP.AKT", "vänta")), ["imp"])
        self.assertEqual(self.f(("den", "DT", "DT.UTR.SIN.DEF", "den"), ("här", "AB", "AB", "här")), ["demo"])


class StandAlone(unittest.TestCase):
    VERB = ("är", "VB", "VB.PRS.AKT", "vara")

    def why(self, text, tokens):
        return extract.reject_reason(text, tokens, CFG, REP)

    def test_good_sentence_passes(self):
        self.assertIsNone(self.why("Hon är här.", toks(("Hon", "PN", "", ""), self.VERB, ("här", "AB", "", ""))))

    def test_verb_not_needed_for_a_fixed_phrase(self):
        phrase = toks(("God", "JJ", "", ""), ("morgon", "NN", "", ""))
        self.assertEqual(self.why("God morgon.", phrase), "no finite verb")
        self.assertIsNone(extract.reject_reason("God morgon.", phrase, CFG, REP, need_verb=False))

    def test_fragment_without_verb(self):
        self.assertEqual(self.why("Till exempel en park.", toks(("Till", "PP", "", ""), ("exempel", "NN", "", ""), ("park", "NN", "", ""))),
                         "no finite verb")

    def test_continuation(self):
        self.assertEqual(self.why("Men hon är här.", toks(("Men", "KN", "", ""), ("hon", "PN", "", ""), self.VERB)),
                         "continues a previous sentence")

    def test_reporting_clause(self):
        self.assertEqual(self.why("Det är bra, säger Anna.", toks(("Det", "PN", "", ""), self.VERB, ("bra", "JJ", "", ""),
                         (",", "MID", "MID", ""), ("säger", "VB", "VB.PRS.AKT", ""), ("Anna", "PM", "PM.NOM", ""))), "reporting clause")

    def test_too_long_and_lowercase(self):
        self.assertEqual(self.why("är här.", toks(self.VERB, ("här", "AB", "", ""))), "does not start with a capital letter")
        self.assertEqual(self.why("Hon.", toks(("Hon", "PN", "", ""))), "length")


class Choosing(unittest.TestCase):
    CFG = dict(candidates_per_unit=3, min_per_word=1, min_per_grammar=1, max_same_opening=4)

    def s(self, i, src, keys, feats=(), pat=None):
        return dict(id=f"{src}:{i}", src=src, sv=f"S{i}", nw=3, keys=list(keys), feats=list(feats),
                    pat=pat or f"p{i}", targets=list(keys) + list(feats))

    def test_new_words_are_covered_first_and_duplicates_skipped(self):
        unit = dict(unit=1, words=[dict(key="hund/nn")], opens=[], practise=[])
        pool = [self.s(1, "lb", ["vara/vb"]), self.s(2, "lb", ["vara/vb"], pat="p1"), self.s(3, "8s", ["hund/nn"]),
                self.s(4, "8s", ["katt/nn"])]
        got = [c["id"] for c in choose.pick(unit, pool, [], self.CFG)]
        self.assertEqual(got[0], "8s:3")
        self.assertNotIn("lb:2", got)
        self.assertEqual(len(got), 3)

    def test_order_is_deterministic(self):
        pool = [self.s(i, "lb" if i % 2 else "8s", ["x/nn"]) for i in range(9)]
        unit = dict(unit=1, words=[], opens=[], practise=[])
        self.assertEqual(choose.pick(unit, pool, [], self.CFG), choose.pick(unit, list(reversed(pool)), [], self.CFG))

    def test_practice_draws_on_earlier_unused_sentences(self):
        unit = dict(unit=5, words=[dict(key="hund/nn")], opens=[], practise=["ligga/vb"])
        own = [self.s(1, "lb", ["hund/nn"])]
        spare = [self.s(2, "lb", ["ligga/vb"]), self.s(3, "8s", ["katt/nn"])]
        got = choose.pick(unit, own, spare, self.CFG)
        self.assertEqual([c["id"] for c in got], ["lb:1", "lb:2"])
        self.assertEqual(got[1]["targets"], ["ligga/vb"])


class Verdicts(unittest.TestCase):
    def test_first_verdict_counts_when_a_sentence_was_judged_twice(self):
        import pathlib, tempfile
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "u01.jsonl"
            p.write_text('{"id": "a", "verdict": "ok", "en": ["One."]}\n{"id": "a", "verdict": "reject", "reason": "x"}\n', encoding="utf-8")
            out, errors, repeats = {}, [], []
            finalize.read_file(p, out, errors, repeats)
            self.assertEqual((out["a"]["verdict"], errors, len(repeats), repeats[0][2]), ("ok", [], 1, False))


class GrammarNotes(unittest.TestCase):
    def test_examples_cover_each_item_shortest_first(self):
        by_id = {"a": dict(nw=5, grammar=["rel"], keys=[]), "b": dict(nw=3, grammar=["rel"], keys=[]),
                 "c": dict(nw=4, grammar=[], keys=["ligga/vb"]), "d": dict(nw=2, grammar=[], keys=[])}
        final = [dict(id=i, sv=f"{i} x y", en=[i.upper()]) for i in "abcd"]
        got = finalize.examples(["rel", "ligga/vb"], final, by_id)
        self.assertEqual([e["sv"][0] for e in got], ["b", "c", "a"])

    def test_every_note_belongs_to_a_unit_and_its_tables_are_regular(self):
        errors = []
        notes = finalize.grammar_notes({u["unit"] for u in common.outline()[0]}, errors)
        self.assertEqual(errors, [])
        self.assertGreater(len(notes), 40)


class Themes(unittest.TestCase):
    CFG = dict(candidates_per_unit=4, min_per_word=1, min_per_grammar=1, max_same_opening=9, theme_first=True, min_theme=2)

    def s(self, i, keys, nw=4):
        return dict(id=f"lb:{i}", src="lb", sv=str(i), nw=nw, keys=keys, feats=[], pat=str(i), targets=keys[:1])

    def test_only_nouns_of_the_theme_lists_count(self):
        theme = frozenset({"skola", "hatt"})
        self.assertTrue(choose.on_theme(self.s(1, ["hatt/nn"]), theme))
        self.assertFalse(choose.on_theme(self.s(2, ["skola/vb"]), theme))      # the auxiliary ska is not "school"

    def test_a_sentence_on_theme_goes_first_and_spare_ones_fill_up(self):
        unit = dict(unit=20, words=[dict(key="ren/av")], opens=[], practise=[])
        own = [self.s(1, ["ren/av"]), self.s(2, ["ren/av", "hatt/nn"]), self.s(3, ["ren/av"])]
        spare = [self.s(4, ["sko/nn"]), self.s(5, ["bil/nn"])]
        got = choose.pick(unit, own, spare, self.CFG, frozenset({"hatt", "sko"}))
        self.assertEqual([c["id"] for c in got], ["lb:2", "lb:4", "lb:1", "lb:3"])


class Extracting(unittest.TestCase):
    def test_relative_som_and_practised_features(self):
        toks = [("Mannen", "NN", "NN.UTR.SIN.DEF.NOM", "man"), ("som", "HP", "HP.-.-.-", "som"),
                ("inte", "AB", "AB", "inte"), ("kommer", "VB", "VB.PRS.AKT", "komma")]
        f = extract.features(toks, {})
        self.assertIn("rel", f); self.assertIn("subadv", f); self.assertNotIn("advpos", f)
        main = [("Han", "PN", "PN.UTR.SIN.DEF.SUB", "han"), ("kommer", "VB", "VB.PRS.AKT", "komma"), ("inte", "AB", "AB", "inte")]
        self.assertIn("advpos", extract.features(main, {}))


class PrincipalParts(unittest.TestCase):
    def test_slot(self):
        self.assertEqual(extract.slot("VB", "VB.PRS.AKT", "stanna/vb"), "1 present")
        self.assertEqual(extract.slot("VB", "VB.SUP.AKT", "stanna/vb"), "3 supine")
        self.assertIsNone(extract.slot("VB", "VB.PRS.SFO", "stanna/vb"))            # stannas: a passive
        self.assertEqual(extract.slot("VB", "VB.PRS.SFO", "finnas/vb"), "1 present")  # finns: the verb itself
        self.assertEqual(extract.slot("NN", "NN.UTR.SIN.DEF.NOM", "bil/nn"), "1 definite")
        self.assertEqual(extract.slot("NN", "NN.UTR.PLU.IND.NOM", "bil/nn"), "2 plural")
        self.assertIsNone(extract.slot("NN", "NN.UTR.SIN.DEF.GEN", "bil/nn"))
        self.assertEqual(extract.slot("JJ", "JJ.POS.NEU.SIN.IND.NOM", "hård/av"), "1 neuter")
        self.assertIsNone(extract.slot("JJ", "JJ.KOM.UTR+NEU.SIN+PLU.IND+DEF.NOM", "hård/av"))


class Outline(unittest.TestCase):
    def test_eighty_units_and_unique_gates(self):
        units, gates = common.outline()
        self.assertEqual(len(units), 80)
        self.assertEqual([u["unit"] for u in units], list(range(1, 81)))
        self.assertTrue(all(1 <= g <= 80 for g in gates.values()))
        self.assertLess(gates["def"], gates["defplur"])
        self.assertLess(gates["v1"], gates["v4"])


if __name__ == "__main__":
    unittest.main()
