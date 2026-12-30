#!/usr/bin/env python3
"""Tests des calculs. Lancés avant chaque mise à jour : s'ils échouent, le site en ligne reste tel quel."""
import json, os, pathlib, sys, tempfile, unittest
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
os.environ["SIMCO_ROOT"] = tempfile.mkdtemp()
import update as u


def suivi_de(jours):
    s = u.Suivi()
    s.m, s.dirty = {}, set()
    for d, vals in jours.items():
        for cid, v in vals.items():
            s.put(d, "0", cid, v if isinstance(v, list) else [v, None, None, None, None, None])
    return s


def ligne(cid, nom, **k):
    base = dict.fromkeys(u.COLS)
    base.update(companyId=cid, companyName=nom, companyValue=100, companyValueDiff=0, companyValuePctChange=0.0, rank=1, rankDiff=0, fetched=True)
    base.update(dict.fromkeys(u.DETAIL, 0))
    base.update(k)
    return base


class Rangs(unittest.TestCase):
    def test_depassement(self):
        s = suivi_de({"2026-12-01": {1: 100, 2: 90, 3: 50}, "2026-12-02": {1: 95, 2: 120, 3: 51}})
        rangs, ecarts, dep, chef, _ = u.classer(s, "0", [1, 2, 3], "2026-12-02")
        self.assertEqual(rangs, {"2": 1, "1": 2, "3": 3})
        self.assertEqual(ecarts, {"2": 1, "1": -1, "3": 0})
        self.assertEqual(dep, [("2", ["1"])])
        self.assertEqual(chef, "1")

    def test_ajout_ne_fait_reculer_personne(self):
        s = suivi_de({"2026-12-01": {1: 100, 2: 90}, "2026-12-02": {1: 101, 2: 91, 9: 999}})
        rangs, ecarts, dep, chef, _ = u.classer(s, "0", [1, 2, 9], "2026-12-02")
        self.assertEqual((rangs["9"], rangs["1"]), (1, 2))
        self.assertEqual(ecarts, {"1": 0, "2": 0})
        self.assertEqual((dep, chef), ([], None))

    def test_absent_garde_sa_place_puis_sort(self):
        s = suivi_de({"2026-11-01": {1: 100, 2: 90, 3: 80}, "2026-11-20": {1: 100, 3: 80}})
        self.assertEqual(u.classer(s, "0", [1, 2, 3], "2026-11-20")[0], {"1": 1, "2": 2, "3": 3})
        s = suivi_de({"2026-11-01": {1: 100, 2: 90, 3: 80}, "2026-12-02": {1: 100, 3: 80}})
        self.assertEqual(u.classer(s, "0", [1, 2, 3], "2026-12-02")[0], {"1": 1, "3": 2})


class Records(unittest.TestCase):
    def test_duree_reelle_et_sens_eva(self):
        s = suivi_de({"2026-12-01": {1: [2e6, 500, 10, 1000, 0, 0]}, "2026-12-08": {1: [3e6, 400, 30, 1500, 0, 0], 2: [9e6, 1, 1, 1, 0, 0]}})
        rec = u.records(s, "0", "2026-12-08", {"1": "A", "2": "B"})
        c = rec["semaine"]["cats"]
        self.assertEqual([(x["n"], x["v"], x["j"]) for x in c["valeur"]], [("A", 1e6, 7)])
        self.assertEqual((c["valeurPct"][0]["v"], c["eva"][0]["v"], c["niveaux"][0]["v"], c["immobilier"][0]["v"]), (0.5, 100, 5, 20))
        self.assertEqual(rec["annee"]["cats"]["valeur"], [])  # 7 jours d'ancienneté : trop court pour l'année


class Donnees(unittest.TestCase):
    def test_historique_d_un_autre_jour_refuse(self):
        raw = [{"companyId": 1, "fetched": False}]
        h = lambda d: {"history": [{"date": d, "fetched": True, "evaRank": 5}]}
        with mock.patch.object(u, "get", lambda *a, **k: h("2026-12-01T00:00:00Z")):
            self.assertEqual(u.fill_missing(0, raw, "2026-12-02T00:00:00Z", {}), 1)
        with mock.patch.object(u, "get", lambda *a, **k: h("2026-12-02T00:00:00Z")):
            self.assertEqual(u.fill_missing(0, raw, "2026-12-02T00:00:00Z", {}), 0)
        self.assertEqual(raw[0]["evaRank"], 5)

    def test_deux_journees_melangees(self):
        rep = iter(["2026-12-01", "2026-12-02"])
        with mock.patch.object(u, "get", lambda *a, **k: {"date": next(rep), "ranking": []}):
            self.assertRaises(u.PublicationEnCours, u.fetch_ranking, 0, list(range(60)))

    def test_pack_unpack(self):
        x = ligne(1, "A", companyValuePctChange=0.123456789)
        y = u.unpack({"cols": list(u.COLS), "realms": {"0": {"rows": [u.pack(x)]}}}, "0")[0]
        self.assertEqual((y["companyName"], y["companyValuePctChange"]), ("A", 0.12346))


class Listes(unittest.TestCase):
    def test_retrait_gagne_sur_ajout(self):
        (u.ROOT / "ajouts.txt").write_text("0;5\n0;6\n", "utf-8")
        (u.ROOT / "retraits.txt").write_text("# commentaire\n0;5\n1;Toto\n", "utf-8")
        j = {"0": [{"id": 5, "name": "Cinq"}], "1": [{"id": 7, "name": "toto"}]}
        exclus, retires = u.apply_retraits(j)
        u.apply_ajouts(j, exclus)
        self.assertEqual([c["id"] for c in j["0"]], [6])
        self.assertEqual(j["1"], [])
        self.assertEqual(len(retires), 2)


class Pays(unittest.TestCase):
    def test_import_une_seule_fois(self):
        j = {"0": [{"id": 1, "name": "A"}], "1": []}
        base = {"BE": [{"id": 2, "name": "B"}, {"id": 9, "name": "Exclue"}], "FR": [{"id": 1, "name": "A"}, {"id": 5, "name": "Nouvelle FR"}]}

        def faux(path, params=None):
            if path.endswith("/companies"):
                return {"companies": base.get(params["country"]) if path == "/realms/0/companies" else None, "metadata": {"lastPage": None}}
            return {"company": {"country": "fr"}}
        with mock.patch.object(u, "get", faux):
            u.importer(j, {"0": {9}, "1": set()})
            u.completer_pays(j)
            self.assertEqual([(c["id"], c["pays"]) for c in j["0"]], [(1, "FR"), (2, "BE")])
            self.assertEqual(j["pays"], list(u.PAYS))
            base["BE"].append({"id": 3, "name": "C"})
            u.importer(j, {"0": {9}, "1": set()})
        self.assertEqual(len(j["0"]), 2)  # liste figée

    def test_pays_en_panne_reessaye(self):
        j = {"0": [{"id": 1, "name": "A"}], "1": []}
        with mock.patch.object(u, "get", mock.Mock(side_effect=OSError())):
            u.importer(j, {"0": set(), "1": set()})
        self.assertEqual(j["pays"], ["FR"])


class Blagues(unittest.TestCase):
    def test_sans_repetition_et_remplacement(self):
        f = u.ROOT / "blagues.txt"
        f.write_text("# note\nun\ndeux\n\ntrois\n", "utf-8")
        vues, sorties = [], []
        for i in range(1, 7):
            sorties.append(u.blague_du_jour(f"2026-12-0{i}", None, vues))
        self.assertEqual(set(sorties[:3]), {"un", "deux", "trois"})
        self.assertEqual(sorties[:3], sorties[3:])
        self.assertEqual(u.blague_du_jour("2026-12-06", sorties[5], vues), sorties[5])
        f.write_text("un\ndeux\ntrois\n".replace(sorties[5] + "\n", ""), "utf-8")
        self.assertNotEqual(u.blague_du_jour("2026-12-06", sorties[5], vues), sorties[5])


class Actus(unittest.TestCase):
    def test_pas_de_faux_leader(self):
        rows = [ligne(1, "Un", frRank=1)]
        self.assertEqual(u.candidates(rows, [], None, {})[0]["type"], "leader")
        self.assertEqual(u.candidates(rows, [], "2", {"2": "Deux"})[0]["type"], "nouveau_leader")

    def test_ia_melange_les_royaumes(self):
        c = {"0": [{"entreprise": "Alpha", "texte": ""}] * 3, "1": [{"entreprise": "Bravo", "texte": ""}] * 3}
        bon = {"titre": "T", "items": ["Alpha monte", "Alpha descend", "Alpha encore"]}
        out = u.verifier_ia({"Magnats": bon, "Entrepreneurs": bon}, c)
        self.assertEqual(list(out), ["0"])

    def test_ia_change_un_nombre(self):
        c = {"0": [{"entreprise": "Alpha 2", "texte": "Alpha 2 gagne 4\u202f641 places, +6,53 millions $ (+3,01 %)."}] * 3, "1": []}
        items = ["Alpha 2 avale 4 641 places", "Alpha 2 : +6,53 millions $", "Alpha 2 sprinte (+3,01 %)", "Alpha 2 gagne 4 700 places"]
        out = u.verifier_ia({"Magnats": {"titre": "Alpha 2 prend 9 places", "items": items}}, c)
        self.assertEqual(out["0"]["items"], items[:3])
        self.assertEqual(out["0"]["titre"], "Les nouvelles du jour")

    def test_depassement_oublie(self):
        c = {"0": [{"type": "depassement", "entreprise": "Alpha", "battu": "Bravo", "emoji": "⚔️", "texte": "Alpha dépasse Bravo."}] * 3, "1": []}
        bloc = lambda *i: u.verifier_ia({"Magnats": {"titre": "T", "items": list(i)}}, c)["0"]["items"]
        self.assertIn("⚔️ Alpha dépasse Bravo.", bloc("Alpha monte", "Alpha brille", "Alpha fonce"))
        self.assertEqual(len(bloc("Alpha déborde Bravo", "Alpha brille", "Alpha fonce")), 3)

    def test_baisse_sans_signe(self):
        self.assertEqual(u.perte(-6530000, -0.0301), "6,53 millions $ de moins (3,01 %)")

    def test_faits_limites_si_incomplet(self):
        rows = [ligne(1, "Un", frRank=1, companyValueDiff=5, evaRank=3, evaRankDiff=9, buildingsValueDiff=7)]
        types = lambda ok: {c["type"] for c in u.candidates(rows, [], None, {}, ok)}
        self.assertIn("eva_hausse", types(True))
        self.assertEqual(types(False), {"leader", "valeur_hausse"})


class Semaine(unittest.TestCase):
    def test_cap_annonce_une_seule_fois(self):
        jours = {f"2026-12-0{i}": {1: 9.5e6, 2: 1e6} for i in (1, 2, 3)}
        noms = {"1": "A", "2": "B"}
        cap = lambda s, d: [x["t"] for x in u.paliers(s, "0", d, noms, {"1": 1, "2": 2}, {"1": 0, "2": 0})]
        jours["2026-12-04"] = {1: 10.1e6, 2: 1e6}
        self.assertEqual(cap(suivi_de(jours), "2026-12-04"), ["franchit le cap de 10 millions $"])
        jours.update({"2026-12-05": {1: 9.9e6, 2: 1e6}, "2026-12-06": {1: 10.2e6, 2: 1e6}})
        self.assertEqual(cap(suivi_de(jours), "2026-12-06"), [])

    def test_bilan(self):
        self.assertEqual((u.lundi("2026-12-28"), u.lundi("2027-01-03")), ("2026-12-28", "2026-12-28"))
        s = suivi_de({"2026-12-21": {1: 100e6, 2: 90e6}, "2026-12-28": {1: 95e6, 2: 120e6}})
        faits, t = u.faits_semaine(s, "0", "2026-12-28", {"1": "A", "2": "B"})
        d = {f["type"]: f["texte"] for f in faits}
        self.assertEqual((t["valeur"], t["ecart"], t["hausses"]), (215e6, 25e6, 1))
        self.assertIn("B prend la première place francophone à A", d["leader"])
        self.assertIn("5,00 millions $ de moins (5,00 %)", d["baisse"])


class Economie(unittest.TestCase):
    def lancer(self, publies):
        raw = [{"companyId": i, "rank": i + 1, "fetched": False} for i in range(100)]
        appels = []

        def faux(path, params=None):
            i = int(path.split("/")[4])
            appels.append(i)
            return {"history": [{"date": "2026-12-02", "fetched": i in publies, "evaRank": 1}]}
        with mock.patch.object(u, "get", faux):
            return u.fill_missing(0, raw, "2026-12-02", {}), len(appels)

    def test_s_arrete_apres_les_publies(self):
        self.assertEqual(self.lancer(set(range(30))), (70, 30 + u.SERIE_VIDE + 2))

    def test_continue_si_la_fin_est_publiee(self):
        self.assertEqual(self.lancer({5, 98, 99}), (97, 100))


if __name__ == "__main__":
    unittest.main()
