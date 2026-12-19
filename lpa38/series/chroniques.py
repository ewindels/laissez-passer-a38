"""Séries de chroniques : un montant annuel par entité nommée, lu dans les tableaux qu'un schéma de famille a
nommés (`famille` dans `tableaux.jsonl`), d'une édition à l'autre.

Un seul constructeur pour toutes ces séries ; chacune est la section `serie` d'un lecteur du schéma `montants`
(`referentiels/schemas/montants.json`, où sont aussi ses collections, son domaine et ses formes) : comment se forme
la clé d'une entité, l'unité de chaque grandeur, ses contrôles de somme, les colonnes de son résumé. Une cellule (i, j) vaut un point quand sa rangée et sa colonne sont nommées ; ses dimensions sont celles de sa
colonne, complétées par celles de sa rangée (`schemas.dimensions`), et ses codes sont ceux du catalogue
`referentiels/composants.json`.

**Clé.** `cle` est un modèle (`recette-sociale:{slug}`, `exoneration:{perimetre}:{slug}`) rempli par les
dimensions de la cellule et le slug du libellé de sa rangée ; `cles` la donne par grandeur et périmètre, avec
son intitulé ; `intitule` vaut `titre` (le titre de l'édition) ou un modèle (`{nom_beneficiaire} — {libelle}`),
le libellé de la rangée sinon. Les `renommages` du référentiel de la série relient deux clés.

**Contrôles** (`lpa38 series --anomalies`) :
- `sommes` : dans un tableau ou une édition, pour une même année, nature, référence et grandeur, les parties
  (valeurs d'une dimension) font le total, à la tolérance près (`min`, plus `par_partie` par ligne sommée) ;
- `aberrant` / `revision-forte` : écart d'un facteur ≥ 10 entre deux éditions pour une même année et une même grandeur ;
- `rupture-intitule` : changement brusque d'intitulé sur une même clé entre deux éditions.
"""

import os
import re
from collections import defaultdict

from .. import schemas, series
from ..parseur.texte import deux_montants_lus, parse_nombre, slug

ETATS = {
    None: "chiffre",
    "neant": "sans-objet",
    "nc": "non-chiffre",
    "nd": "non-disponible",
}
ECARTES = ("vide", "ignore", "autre")
TIRETS = ("-", "–", "—")
# Évolutions en %, montants collés ou décalés d'une colonne : la cellule ne porte pas un montant à elle seule.
SUSPECT = re.compile(r"%|\+\+|--|\d\s+-\s*\d|\d\s*,\s*\d+\s+\d")
# Quatre groupes de chiffres : plus d'un milliard, deux montants collés sauf dans un tableau en euros.
MILLIARD = re.compile(r"\d\s+\d{3}\s+\d{1,3}\s+\d{3}")
CONVERSIONS = {("Md€", "M€"): 1000, ("M€", "Md€"): 0.001, ("k€", "M€"): 0.001, ("M€", "k€"): 1000, ("€", "M€"): 1e-6,
               ("milliers", "foyers"): 1000, ("milliers", "salariés"): 1000}

SCHEMA = "montants"
RACINE = os.path.join(os.path.dirname(__file__), "..", "..")
def _recolle(t, i, j):
    """Le texte de la cellule (i, j) avec le millier coupé sur la colonne suivante d'en-tête vide, ou None."""
    row, cols = t["lignes"][i], t.get("colonnes") or []
    txt = row[j] if j < len(row) else ""
    nommees = {c for c, _ in (t.get("famille") or {}).get("colonnes") or ()}
    if (
        j + 1 < len(row)
        and j + 1 < len(cols)
        and (j + 1) not in nommees
        and not (cols[j + 1] or "").strip()
        and re.fullmatch(r"\d{1,3}", (txt or "").strip())
        and re.fullmatch(r"\d{3}", (row[j + 1] or "").strip())
    ):
        return f"{txt.strip()} {row[j + 1].strip()}"
    return None


def valeur(t, i, j, recoller=False, unite=None):
    """(valeur, état, texte imprimé) de la cellule (i, j), en `unite` ; l'état vaut `vide`, `ignore` ou `autre`
    quand elle ne donne pas de point."""
    if recoller and (txt := _recolle(t, i, j)) is not None:
        v = parse_nombre(txt)
    else:
        v, est, brut = schemas.cellule(t, i, j)
        txt = " ".join(brut.split())
        if not txt:
            return None, "vide", ""
        if txt in TIRETS:
            return None, "sans-objet", txt
        if SUSPECT.search(txt) or (unite != "€" and MILLIARD.search(txt)) or deux_montants_lus(txt):
            return None, "ignore", txt
        if v is None:
            v = parse_nombre(re.sub(r"^-\s+(\d)", r"-\1", re.sub(r"\s*(?:Md€|M€|k€|€)$", "", txt.rstrip("*").strip())))
            if v is None:
                return None, ETATS.get(est, "autre"), txt
    if v is None:
        return None, "autre", txt
    r = round(v, 3)
    return (int(r) if r == int(r) else r), "chiffre", txt


class Flux:
    """Une série de chroniques : le protocole d'un module de série (`series.constructeurs`)."""

    def __init__(self, lecteur):
        nom = self.SERIE = lecteur["nom"]
        self.lecteur, self.spec = lecteur, lecteur["serie"]
        self.cles = {(c["grandeur"], c["perimetre"]): (c["cle"], c["intitule"]) for c in self.spec.get("cles", ())}
        self.formes = {f["nom"] for f in self.lecteur["formes"]}
        self.REFERENTIEL = os.path.join(
            "referentiels", "entites", f"correspondances-{nom}.json"
        )
        self.LISTES = ("renommages", "ecarts_reconnus")

    def charger(self, cat, doc_dir):
        """Les éditions dont au moins un tableau porte une forme du lecteur de la série dans le schéma `montants`."""

        def lire(entry, out):
            tabs = series.tableaux(out, lambda t: (t.get("famille") or {}).get("nom") == SCHEMA
                                   and t["famille"]["forme"] in self.formes)
            return {"tableaux": tabs, "collection": entry["collection"].split("/", 1)[-1],
                    "titre": entry.get("titre") or entry["id"]} if tabs else None

        eds = []
        for col in self.lecteur["collections"]:
            eds.extend(
                series.editions_collection(cat, doc_dir, col, "tableaux.jsonl", lire)
            )
        return sorted(eds, key=lambda x: (x["millesime"], x["id"]))

    def _cle(self, dims, resoudre, ed=None):
        """(clé, intitulé) de la cellule, ou None si la série ne la suit pas."""
        if "cles" in self.spec:
            return self.cles.get((dims["grandeur"], dims.get("perimetre")))
        s = slug(dims.get("libelle") or "")
        if not s and "{slug}" in self.spec["cle"]:
            return None
        col = (ed or {}).get("collection", "")
        modele = self.spec.get("intitule") or ""
        intitule = (ed or {}).get("titre") if modele == "titre" else \
            modele.format(**dims) if "{" in modele else dims["libelle"]
        return resoudre(self.spec["cle"].format(slug=s, collection=col, **dims)), intitule

    def _attributs(self, cle, dims):
        out = {}
        for nom, src in (self.spec.get("attributs") or {}).items():
            out[nom] = src["valeurs"].get(cle, src["defaut"]) if isinstance(src, dict) else dims.get(src)
        return out

    def _point(self, t, i, j, dims, cle, ed, vus):
        """Le point de la cellule (i, j), ou None (cellule sans montant, ou déjà lue dans l'édition)."""
        sp = self.spec
        val, etat, txt = valeur(t, i, j, sp.get("recoller_milliers"), dims.get("unite"))
        unique = (cle, dims["exercice"], dims["grandeur"], dims.get("nature"), dims.get("reference"))
        if etat in ECARTES or unique in vus:
            return None
        vus.add(unique)
        u = sp["unites"][dims["grandeur"]]
        if val is not None and dims.get("unite", u) != u:
            val = round(val * CONVERSIONS[(dims["unite"], u)], 3)
            val = int(val) if val == int(val) else val
        reference = dims.get("reference")
        if sp.get("appel_provisoire") and txt.endswith("*"):
            reference = "provisoire"
        return {"cle": cle, "annee": dims["exercice"], "grandeur": dims["grandeur"], "nature": dims.get("nature"),
                "reference": reference, "valeur": val, "etat": etat, "brut": txt, "unite": u,
                "edition": ed["id"], "millesime": ed["millesime"], "source": f"{ed['id']}#{t['id']}",
                "cellule": series.cellule(t, i, j)}

    def _lire_tableau(self, t, ed, resoudre, vus):
        """Les points du tableau `t`, par (rangée, clé) : {(i, clé): (intitulé, attributs, [(point, dims)…])}."""
        fam = t["famille"]
        idx = schemas.index(fam)
        groupes = {}
        for i, _ in fam["rangees"]:
            if i >= len(t.get("lignes") or []):
                continue
            for j, _ in fam["colonnes"]:
                dims = schemas.dimensions(idx, i, j)
                if not dims or not (ci := self._cle(dims, resoudre, ed)):
                    continue
                if p := self._point(t, i, j, dims, ci[0], ed, vus):
                    groupes.setdefault((i, ci[0]), (ci[1], self._attributs(ci[0], dims), []))[2].append((p, dims))
        return groupes

    def _sommer(self, sommes, cle, pts, src):
        """Range les points chiffrés d'une entité dans les contrôles `sommes` qui les lisent."""
        for c in self.spec.get("sommes") or ():
            portee = src.split("#")[0] if c["portee"] == "edition" else src
            for p, dims in pts:
                if p["etat"] != "chiffre":
                    continue
                v = cle if c["dimension"] == "cle" else dims.get(c["dimension"])
                reste = ":".join("*" if x == v else x for x in cle.split(":"))
                groupe = (p["annee"], p["nature"], p["reference"], p["grandeur"], reste if reste != cle else None)
                sommes[(c["type"], portee, groupe)][v].append(p)

    def construire(self, eds, ref):
        """`(entites, points, etats, anomalies, meta)` de la série."""
        resoudre = series.liens(ref.get("renommages") or ())
        points, etats, ents = [], [], {}
        sommes = defaultdict(lambda: defaultdict(list))  # (contrôle, portée, groupe) -> valeur de dimension -> points
        for ed in eds:
            vus, vus_etats = set(), set()
            for t in ed["tableaux"]:
                src = f"{ed['id']}#{t['id']}"
                for (_, cle), (intitule, attrs, pts) in self._lire_tableau(t, ed, resoudre, vus).items():
                    points.extend(p for p, _ in pts)
                    if (cle, src) not in vus_etats:
                        vus_etats.add((cle, src))
                        etats.append({"cle": cle, "edition": ed["id"], "millesime": ed["millesime"],
                                      "intitule": intitule, **attrs, "source": src})
                    e = ents.setdefault(cle, {"attrs": attrs, "intitules": defaultdict(set), "dernier": (-1, "")})
                    e["intitules"][intitule].add(ed["millesime"])
                    if ed["millesime"] >= e["dernier"][0]:
                        e["dernier"] = (ed["millesime"], intitule)
                    self._sommer(sommes, cle, pts, src)
        anomalies = self._controler_sommes(sommes)
        entites = self._entites(ents, anomalies)
        par_grandeur = defaultdict(list)  # un plafond et un rendement ne se comparent pas
        for p in points:
            par_grandeur[p["grandeur"]].append(p)
        plusieurs = len(par_grandeur) > 1
        for g, pts_g in sorted(par_grandeur.items()):
            for cle, annee, ps, isoles, rapport in series.ecarts_facteur(pts_g):
                vals_txt = ", ".join(f"{p['edition']}={p['valeur']}" for p in ps)
                anomalies.append(series.anomalie(
                    self.SERIE, "aberrant" if isoles else "revision-forte",
                    f"Valeurs en {annee}{f' ({g})' if plusieurs else ''} écartées d'un facteur {rapport} ({vals_txt}).",
                    cle=cle, annee=annee, rapport=rapport, **({"grandeur": g} if plusieurs else {})))
        meta = {"serie": self.SERIE, **self.spec["meta"], "schema": SCHEMA, "domaine": self.lecteur["domaine"],
                "collections": list(self.lecteur["collections"]),
                "unites": dict(self.spec["unites"]),
                "editions": [{"id": ed["id"], "millesime": ed["millesime"]} for ed in eds],
                "etats_points": series.etats_points(points)}
        return entites, points, etats, anomalies, meta

    def _entites(self, ents, anomalies):
        """Les entités triées par clé, avec leurs intitulés ; ajoute les ruptures d'intitulé à `anomalies`."""
        out = []
        for cle, e in sorted(ents.items()):
            mils = sorted({m for ms in e["intitules"].values() for m in ms})
            occs = sorted((m, lib) for lib, ms in e["intitules"].items() for m in ms)
            for a, b, sim in series.ruptures_intitule(occs):
                anomalies.append(series.anomalie(
                    self.SERIE, "rupture-intitule",
                    f"Intitulé changé entre {a[0]} (« {a[1]} ») et {b[0]} (« {b[1]} ») (similarité {sim:.2f}).",
                    cle=cle, de=a[0], a=b[0], similarite=round(sim, 2)))
            out.append({"cle": cle, "intitule_courant": e["dernier"][1], **e["attrs"],
                        "editions": {"premiere": mils[0], "derniere": mils[-1], "millesimes": mils},
                        "intitules": [{"intitule": k, "millesimes": sorted(v)}
                                      for k, v in sorted(e["intitules"].items(), key=lambda kv: min(kv[1]))]})
        return out

    def _controler_sommes(self, sommes):
        """Les anomalies des contrôles `sommes` : les parties ne font pas le total."""
        specs = {c["type"]: c for c in self.spec.get("sommes") or ()}
        out = []
        for (typ, portee, groupe), par_valeur in sorted(
            sommes.items(), key=lambda kv: str(kv[0])
        ):
            c = specs[typ]
            totaux = par_valeur.get(c["total"])
            parts = [
                p
                for v, ps in par_valeur.items()
                if v != c["total"] and (c["parties"] is None or v in c["parties"])
                for p in ps
            ]
            if not totaux or not parts:
                continue
            if c["parties"] is not None and not set(c["parties"]) <= set(par_valeur):
                continue
            tot = totaux[-1]
            somme = round(sum(p["valeur"] for p in parts), 3)
            ecart = round(somme - tot["valeur"], 3)
            if abs(ecart) > max(c.get("min", 0), c.get("par_partie", 0) * len(parts)):
                out.append(
                    series.anomalie(
                        self.SERIE,
                        typ,
                        f"En {tot['annee']} ({tot['edition']}), la somme des {len(parts)} partie(s) ({somme:g} {tot['unite']}) "
                        f"≠ total {tot['cle']} ({tot['valeur']:g} {tot['unite']}) (écart {ecart:+g}).",
                        edition=tot["edition"],
                        millesime=tot["millesime"],
                        annee=tot["annee"],
                        cle=tot["cle"],
                        source=tot["source"],
                        ecart=ecart,
                    )
                )
        return out

    def reconnaitre(self, anomalies, ref):
        """Reconnaît les écarts documentés dans le référentiel de la série."""
        return series.reconnaitre(
            anomalies,
            ref.get("ecarts_reconnus") or (),
            cles=lambda e: [
                (e.get("type"), e.get("edition"), e.get("annee"), e.get("cle"))
            ],
            candidates=lambda a: [
                (a.get("type"), a.get("edition"), a.get("annee"), a.get("cle")),
                (a.get("type"), a.get("edition"), a.get("annee"), None),
            ],
        )

    def ecrire(self, root, entites, points, etats, meta):
        return series.ecrire(
            os.path.join(root, "series", self.SERIE), meta, entites, points, etats=etats
        )


def flux():
    """Les séries de chroniques, par nom : les lecteurs du schéma `montants` qui déclarent leur `serie`."""
    return {lc["nom"]: Flux(lc) for lc in schemas.charger(SCHEMA, RACINE)["lecteurs"] if "serie" in lc}
