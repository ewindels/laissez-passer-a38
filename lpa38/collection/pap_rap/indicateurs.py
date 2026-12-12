"""Lecteur Python du contexte des indicateurs de performance (`indicateurs-performance`, PAP / RAP).

Lit les tableaux avec le moteur générique (`schemas.appliquer`), puis parcourt les blocs du document pour
rattacher chaque tableau à son contexte : niveau (mission ou programme), programme, objectif, indicateur,
point de vue, blocs de méthodologie et d'analyse.
"""

import re

from ... import schemas

TEXTES = ("titre", "paragraphe", "liste", "note", "sommaire")

_RE_MISSION_PERF = re.compile(
    r"(?:objectifs\s+et\s+)?indicateurs\s+(?:les\s+plus\s+repr[ée]sentatifs\s+)?de\s+la\s+mission", re.I,
)
_RE_PROGRAMME = re.compile(r"^\s*programme\s+(?:n°\s*)?(\d{3})\b\s*(?:[:–\-]\s*)?(.*)$", re.I)
_RE_PARTIE_PERF = re.compile(r"^\s*objectifs\s+et\s+indicateurs(?:\s+de\s+performance)?\s*$", re.I)
_RE_FIN_PERF = re.compile(
    r"^\s*(?:justification\s+au\s+premier\s+euro|pr[ée]sentation\s+des\s+cr[ée]dits|op[ée]rateurs\b|"
    r"analyse\s+des\s+co[ûu]ts|r[ée]capitulation\s+des\s+cr[ée]dits|pr[ée]sentation\s+(?:du\s+programme|strat[ée]gique)|"
    r"bilan\s+strat[ée]gique|rappel\s+de\s+la\s+pr[ée]sentation|d[ée]penses\s+fiscales|emplois\s+r[ée]mun[ée]r[ée]s)",
    re.I,
)
_RE_OBJ_SEUL = re.compile(r"^\s*objectif\s*$", re.I)
_RE_OBJ_NUM_SEUL = re.compile(r"^\s*objectif\s+(?:n°\s*)?([A-Z0-9._-]+(?:\s*\([^)]+\))?)\s*[:–\-]?\s*$", re.I)
_RE_OBJ_DEBUT = re.compile(r"^\s*objectif\s*(?:n°\s*)?(?:([A-Z0-9._-]+(?:\s*\([^)]+\))?)\s*)?(?:[:–\-]\s*|\s+)(.*)$", re.I)
_RE_OBJ_FIN = re.compile(r"\bOBJECTIF\s+(?:[Nn]°\s*)?(\d+(?:\.\d+)?)\s*(?:[:–\-]\s*|\s+)(.+)$")
_RE_NUM_INTITULE = re.compile(r"^\s*([A-Z0-9._-]+)\s*[–\-:]\s*(.+)$")
_RE_IND_SEUL = re.compile(r"^\s*indicateur\s*$", re.I)
_RE_IND_DEBUT = re.compile(r"^\s*indicateur\s*(?:mission\s+)?(?:n°\s*)?(?:([A-Z0-9._-]+)\s*)?(?:[:–\-]\s*|\s+)(.*)$", re.I)
_RE_IND_INLINE = re.compile(
    r"\b(?:INDICATEUR\s+(?:mission\s+)?(?:n°\s*)?([A-Z0-9._-]+)\s*(?:[:–\-]\s*|\s+)|"
    r"Indicateur\s+(?:mission\s+)?(?:([A-Z0-9._-]+)\s*)?:\s*)(.+)$"
)
_RE_PDV = re.compile(r"\(\s*du\s+point\s+de\s+vue\s+(?:du|de\s+l['’])\s*(citoyen|usager|contribuable)\s*\)", re.I)
_RE_METHODOLOGIE = re.compile(
    r"^\s*(?:pr[ée]cisions\s+m[ée]thodologiques|commentaires\s+techniques|source\s+des\s+donn[ée]es)\b", re.I,
)
_RE_ANALYSE = re.compile(r"^\s*analyse\s+des\s+r[ée]sultats\b", re.I)


def _source_bloc(schema, b):
    """(source, texte compacté) d'un bloc pour le suivi du contexte d'indicateur."""
    if b["type"] != "tableau":
        return b["type"], " ".join((b.get("texte") or "").split())
    t = b["tableau"]
    f = t.get("famille") or {}
    if f.get("nom") != schema["famille"]:
        parts = [c.strip() for c in t.get("colonnes") or [] if c.strip()]
        parts += [c.strip() for r in t.get("lignes") or [] for c in r if c.strip()]
        return "cadre", " ".join(" ".join(parts).split())
    forme = next(x for x in schema["formes"] if x["nom"] == f["forme"])
    c0 = (t.get("colonnes") or [""])[0] or ""
    return "en-tete", "" if "dimension" in (schemas.colonne(forme, c0) or {}) else " ".join(c0.split())


def _attendre_indicateur(numero, intitule):
    """Prépare un indicateur en attente de son tableau, en extrayant un éventuel point de vue."""
    d = {"indicateur": (intitule or "").strip()}
    if numero:
        d["indicateur_numero"] = numero.strip()
    mm = _RE_PDV.search(d["indicateur"])
    if mm:
        d["point_de_vue"] = mm.group(1).lower()
        v = d["indicateur"]
        d["indicateur"] = " ".join((v[:mm.start()] + " " + v[mm.end():]).split())
    else:
        d["point_de_vue"] = None
    return d


def _poser_objectif(ctx, numero, intitule):
    if numero:
        ctx["objectif_numero"] = numero.strip()
    else:
        ctx.pop("objectif_numero", None)
    ctx["objectif"] = (intitule or "").strip()


def contexte_indicateurs(schema, blocks):
    """Suit le contexte autour de chaque tableau `indicateurs-performance` (`famille.contexte`) : niveau
    (mission ou programme), programme, objectif, indicateur, point de vue, méthodologie et analyse."""
    vus = [b for b in blocks if b["type"] not in ("entete-page", "pied-page")]
    ctx, attente, courant = {}, None, None

    for n, b in enumerate(vus):
        source, texte = _source_bloc(schema, b)
        prec = " ".join((vus[n - 1].get("texte") or "").split()) if n else None

        # 1. Sections structurantes (mission, programme, ouverture/fermeture de la partie performance)
        if source == "titre":
            if _RE_MISSION_PERF.search(texte):
                ctx = {"niveau": "mission", "section": "performance"}
                attente = courant = None
                continue
            m = _RE_PROGRAMME.match(texte) if len(texte) < 200 else None
            if m:
                ctx = {"niveau": "programme", "programme": f"P{m.group(1)}"}
                attente = courant = None
                continue
            if ctx.get("niveau") == "programme" and _RE_PARTIE_PERF.match(texte):
                ctx["section"] = "performance"
                ctx.pop("objectif_numero", None)
                ctx.pop("objectif", None)
                attente = courant = None
                continue
            if ctx.get("section") == "performance" and _RE_FIN_PERF.match(texte):
                for k in ("section", "objectif_numero", "objectif"):
                    ctx.pop(k, None)
                attente = courant = None
                continue

        if ctx.get("section") is None:
            continue

        # 2. Détection d'objectif
        if source == "titre":
            if _RE_OBJ_SEUL.match(texte):
                ctx.pop("objectif_numero", None)
                ctx["objectif"] = ""
                attente = courant = None
                if n + 1 < len(vus) and vus[n + 1]["type"] in TEXTES:
                    ntexte = " ".join((vus[n + 1].get("texte") or "").split())
                    m2 = _RE_NUM_INTITULE.match(ntexte)
                    if m2:
                        _poser_objectif(ctx, m2.group(1), m2.group(2))
                    else:
                        ctx["objectif"] = ntexte
                continue
            m = _RE_OBJ_NUM_SEUL.match(texte)
            if m:
                _poser_objectif(ctx, m.group(1), "")
                attente = courant = None
                if n + 1 < len(vus) and vus[n + 1]["type"] == "titre":
                    nbrut = vus[n + 1].get("texte") or ""
                    if not _RE_IND_DEBUT.match(nbrut):
                        ctx["objectif"] = " ".join(nbrut.split())
                continue
            m = _RE_OBJ_DEBUT.match(texte)
            if m and not _RE_PARTIE_PERF.search(texte) and not _RE_MISSION_PERF.search(texte):
                _poser_objectif(ctx, m.group(1), m.group(2))
                attente = courant = None
                mm = _RE_IND_INLINE.search(ctx["objectif"])
                if mm:
                    ctx["objectif"] = ctx["objectif"][:mm.start()].strip()
                    attente = _attendre_indicateur(mm.group(1) or mm.group(2), mm.group(3))
                continue
        elif source in ("paragraphe", "liste"):
            m = _RE_OBJ_DEBUT.match(texte) if len(texte) < 250 and texte.startswith("OBJECTIF") else None
            if m:
                _poser_objectif(ctx, m.group(1), m.group(2))
                attente = courant = None
            else:
                m = _RE_OBJ_FIN.search(texte)
                if m:
                    _poser_objectif(ctx, m.group(1), m.group(2))
                    attente = courant = None
        elif source == "cadre":
            m = _RE_OBJ_DEBUT.match(texte) or _RE_OBJ_FIN.search(texte)
            if m:
                _poser_objectif(ctx, m.group(1), m.group(2))
                courant = None
                mm = re.search(r"\bINDICATEUR\b", ctx["objectif"])
                if mm:
                    ctx["objectif"] = ctx["objectif"][:mm.start()].strip()

        # 3. Détection d'indicateur
        if source == "cadre":
            m = _RE_IND_DEBUT.match(texte)
            if m:
                attente, courant = _attendre_indicateur(m.group(1), m.group(2)), None
                continue
            m = _RE_IND_INLINE.search(texte)
            if m:
                attente, courant = _attendre_indicateur(m.group(1) or m.group(2), m.group(3)), None
                continue
            mm = re.search(r"\bINDICATEUR\b", texte)
            if mm and (m := _RE_IND_DEBUT.match(texte[mm.start():])):
                attente, courant = _attendre_indicateur(m.group(1), m.group(2)), None
                continue
        elif source in TEXTES:
            if prec is not None and _RE_IND_SEUL.match(prec) and texte:
                m = _RE_NUM_INTITULE.match(texte)
                attente = _attendre_indicateur(m.group(1), m.group(2)) if m else _attendre_indicateur(None, texte)
                courant = None
                continue
            if source == "titre":
                m = _RE_IND_DEBUT.match(texte)
                if m:
                    attente, courant = _attendre_indicateur(m.group(1), m.group(2)), None
                    continue
            else:
                m = _RE_IND_DEBUT.match(texte) if len(texte) < 300 else None
                if m:
                    if m.group(1) is not None or ":" in texte[:30]:
                        attente, courant = _attendre_indicateur(m.group(1), m.group(2)), None
                        continue
                    # Une phrase commençant par « Indicateur » sans numéro ni deux-points proche n'en est pas un
                    m = None
                else:
                    m = _RE_IND_INLINE.search(texte)
                    if m:
                        attente, courant = _attendre_indicateur(m.group(1) or m.group(2), m.group(3)), None
                        continue
            if source == "titre":
                m = _RE_IND_INLINE.search(texte)
                if m:
                    attente, courant = _attendre_indicateur(m.group(1) or m.group(2), m.group(3)), None
                    continue

        # 4. Point de vue, en-tête de tableau d'indicateur, méthodologie / analyse
        if source in TEXTES and attente is not None and len(texte) < 80:
            m = _RE_PDV.search(texte)
            if m:
                attente["point_de_vue"] = m.group(1).lower()
                continue
        if source == "en-tete":
            if attente is None:
                m = _RE_IND_DEBUT.match(texte)
                if m:
                    attente = _attendre_indicateur(m.group(1), m.group(2))
            if attente is not None and attente.get("point_de_vue") is None:
                m = _RE_PDV.search(texte)
                if m:
                    attente["point_de_vue"] = m.group(1).lower()
            f = b["tableau"]["famille"]
            if attente is not None:
                f["contexte"] = {
                    **{k: ctx[k] for k in ("niveau", "programme", "objectif_numero", "objectif") if ctx.get(k) is not None},
                    **{k: v for k, v in attente.items() if v is not None},
                }
                courant, attente = f, None
            else:
                f["contexte"] = {"suite": True} if courant is not None else {}
        elif source in TEXTES and courant is not None:
            if _RE_METHODOLOGIE.match(texte):
                courant["contexte"].setdefault("methodologie", b["id"])
            elif _RE_ANALYSE.match(texte):
                courant["contexte"].setdefault("analyse", b["id"])


def appliquer_indicateurs_performance(schema, blocks, doc_id):
    """Applique le schéma générique `indicateurs-performance`, puis attache le contexte des blocs."""
    lus = schemas.appliquer(schema, blocks, doc_id)
    contexte_indicateurs(schema, blocks)
    return lus
