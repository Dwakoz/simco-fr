#!/usr/bin/env python3
"""Prépare le dossier _site publié : page, données et une petite fiche d'historique par entreprise."""
import json, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import update as u


def fiches(suivi, r, today, ids):
    """{id: {d0, v, f, e, b, n}} : valeur, rang français, rang EVA, immobilier et niveaux, un point par jour depuis d0."""
    debut = u.jour(today, -365)
    jours = [u.jour(debut, i) for i in range(366)]
    rangs = {d: {c: i for i, c in enumerate(u.ordre(e), 1)} for d, e in u.etats(suivi, r, ids, today) if d >= debut}
    out = {}
    for cid in ids:
        pts = [suivi.day(d, r).get(str(cid)) for d in jours]
        k = next((i for i, a in enumerate(pts) if a), None)
        if k is None:
            continue
        g = lambda a, i: a[i] if a else None
        out[cid] = {"d0": jours[k], "v": [g(a, 0) for a in pts[k:]],
                    "f": [rangs.get(d, {}).get(str(cid)) for d in jours[k:]],
                    "e": [g(a, 1) for a in pts[k:]], "b": [g(a, 2) for a in pts[k:]],
                    "n": [a[3] / 100 if a and a[3] is not None else None for a in pts[k:]]}
    return out


def main():
    site = u.ROOT / "_site"
    shutil.rmtree(site, ignore_errors=True)
    site.mkdir()
    for f in ("index.html", "data.json"):
        shutil.copy(u.ROOT / f, site / f)
    if (u.ROOT / "assets").exists():
        shutil.copytree(u.ROOT / "assets", site / "assets")
    data, suivi, n = u.load("data.json", {}), u.Suivi(), 0
    for r in u.R01:
        ids = [x["companyId"] for x in u.unpack(data, r)]
        d = data["dates"].get(r)
        if not d or not ids:
            continue
        (site / "fiches" / r).mkdir(parents=True)
        for cid, f in fiches(suivi, r, d[:10], ids).items():
            (site / "fiches" / r / f"{cid}.json").write_text(json.dumps(f, separators=(",", ":")), "utf-8")
            n += 1
    print(f"_site prêt : {n} fiches")


if __name__ == "__main__":
    main()
