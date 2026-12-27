"""Le document du corpus : lecture stricte et écriture (docs/format.md).

C'est le seul lecteur du format. La CI s'en sert pour refuser un document (`lire` lève `ErreurFormat`), et
tout outil qui lit le corpus pour en tirer blocs et tableaux. Il ne dépend que de PyYAML.
"""

import re

import yaml

SEP = " › "  # sépare les niveaux d'un en-tête de colonne
NIVEAU = "›"  # en tête de libellé : un par niveau de rangée sous le premier
SUITE = "+"  # seul dans la première cellule : la ligne suivante d'une même rangée ; seul dans une cellule
# d'en-tête : la colonne continue celle de gauche (un libellé imprimé en deux colonnes sous un seul en-tête)

_PAGE = re.compile(r"^<!-- p\. (\d+) -->$")
_HORS_FLUX = re.compile(r"^<!-- (entete-page|pied-page): (.*) -->$")  # titre courant, pied de page
_OUVRE = re.compile(
    r"^<!-- (tableau|champs|sommaire)((?: [a-z_]+=(?:\"[^\"]*\"|\S+))*) -->$"
)
_ATTR = re.compile(r" ([a-z_]+)=(?:\"([^\"]*)\"|(\S+))")
_TITRE = re.compile(r"^(#{1,6}) (.+)$")
_NOTE = re.compile(r"^\[\^([^\]]+)\]: (.*)$")
_LISTE = re.compile(r"^- (.*)$")
_CHAMP = re.compile(r"^- \*\*(.+?)\*\*(?: (.*))?$")
_ENTREE = re.compile(r"^( *)- (.*?)(?: — p\. (\d+))?$")
ATTRIBUTS = {
    "tableau": {"id", "pages", "feuille", "plage", "unite", "titre", "lignes"},
    "champs": {"id"},
    "sommaire": set(),
}
# ce qui, en tête de ligne d'un paragraphe, serait lu comme autre chose : on l'échappe d'une barre oblique
_DEBUT_SPECIAL = re.compile(r"^(#{1,6} |- |\[\^|<!--|\||\\|\d+\. |> )")


class ErreurFormat(ValueError):
    def __init__(self, ligne, message):
        super().__init__(f"ligne {ligne} : {message}")
        self.ligne = ligne


# --- écriture -----------------------------------------------------------------------------------------


_CONTROLE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")  # caractères de contrôle, sauf tabulation et fin de ligne


def _propre(t):
    """Retire le bruit d'extraction : fins de ligne `\r` ramenées à `\n`, caractères de contrôle ôtés."""
    return _CONTROLE.sub("", (t or "").replace("\r\n", "\n").replace("\r", "\n"))


def _echapper_cellule(c):
    # le lecteur rogne les cellules : on rogne avant de voir si elle commence par › ou +
    c = _propre(c).strip().replace("\\", "\\\\").replace("|", "\\|").replace("\n", "<br>")
    return "\\" + c if c.startswith((NIVEAU, SUITE)) else c


def _echapper_segment(s):
    return _echapper_cellule(s).replace(NIVEAU, "\\" + NIVEAU)


def _texte(t):
    """Un paragraphe : ses lignes, la première échappée si elle commence comme un autre bloc."""
    lignes = [l.rstrip() for l in _propre(t).split("\n")]
    lignes = [("\\" + l if _DEBUT_SPECIAL.match(l) else l) for l in lignes if l.strip()]
    return "\n".join(lignes)


def _attrs(d):
    out = []
    for k, v in d.items():
        if v is None or v == "":
            continue
        v = str(v)
        out.append(
            f' {k}="{v.replace(chr(34), "&quot;")}"'
            if re.search(r'[\s"]', v) or not v
            else f" {k}={v}"
        )
    return "".join(out)


def _pages(pages):
    pages = sorted(set(pages or []))
    if not pages:
        return None
    return str(pages[0]) if len(pages) == 1 else f"{pages[0]}-{pages[-1]}"


def ecrire_tableau(t, legende=None, niveaux=None):
    """La région Markdown d'un tableau. `t` : `id`, `pages`, `unite`, `titre`, `en_tetes` (chemins de
    colonnes), `suites` (les colonnes qui continuent la première, section 5.4), `lignes`, `notes`, `termes`
    (la légende des lignes d'une rangée, section 5.5) ; `legende` : le
    texte imprimé juste au-dessus ; `niveaux` : pour chaque rangée, (niveau, suite) — niveau 1 au premier rang,
    suite vraie pour la 2e ligne d'une même rangée."""
    chemins, lignes = t.get("chemins") or [], t.get("lignes") or []
    largeur = max([len(chemins)] + [len(r) for r in lignes] + [1])
    tete = [
        SEP.join(_echapper_segment(s) for s in (chemins[j] if j < len(chemins) else []))
        for j in range(largeur)
    ]
    for j in t.get("suites") or ():
        tete[j] = SUITE
    out = [
        f"<!-- tableau{_attrs({'id': t['id'], 'pages': None if t.get('feuille') else _pages(t.get('pages')), 'feuille': t.get('feuille'), 'plage': t.get('plage'), 'unite': t.get('unite'), 'titre': t.get('titre'), 'lignes': '|'.join(t.get('termes') or [])})} -->"
    ]
    for lg in [legende] if isinstance(legende, str) else legende or ():
        out += [_texte(lg), ""]
    out.append("| " + " | ".join(tete) + " |")
    out.append("|" + "|".join(" --- " for _ in range(largeur)) + "|")
    for i, r in enumerate(lignes):
        cells = [_echapper_cellule(r[j] if j < len(r) else "") for j in range(largeur)]
        niveau, suite = niveaux[i] if niveaux else (1, False)
        if suite:
            cells[0] = (SUITE + " " + cells[0]).rstrip()
        elif niveau > 1:
            cells[0] = (NIVEAU * (niveau - 1) + " " + cells[0]).rstrip()
        out.append("| " + " | ".join(cells) + " |")
    for n in t.get("notes") or []:
        out += ["", _texte(n)]
    out.append("<!-- /tableau -->")
    return "\n".join(out)


def ecrire_document(meta, blocs):
    return _CONTROLE.sub("", _ecrire_document(meta, blocs))


def _ecrire_document(meta, blocs):
    """Le document entier. `meta` : l'en-tête (YAML plat) ; `blocs` : dans l'ordre, des dicts `type` parmi
    page, titre (niveau 1–6), paragraphe, liste, note (numero), champs, sommaire, tableau (le texte déjà
    écrit par `ecrire_tableau` sous `md`)."""
    entete = yaml.safe_dump(meta, allow_unicode=True, sort_keys=False, width=1000).rstrip("\n")
    out = ["---", entete, "---", ""]
    for b in blocs:
        ty = b["type"]
        if ty == "page":
            out.append(f"<!-- p. {b['page']} -->")
            for sorte, txt in b.get("hors_flux") or ():
                txt = " ".join(txt.split())
                if "--" in txt:
                    raise ValueError(f"« -- » dans un {sorte} : {txt[:60]}")
                out.append(f"<!-- {sorte}: {txt} -->")
        elif ty == "titre":
            out.append("#" * b["niveau"] + " " + " ".join(b["texte"].split()))
        elif ty == "paragraphe":
            txt = _texte(b["texte"])
            if not txt:
                continue
            out.append(txt)
        elif ty == "liste":
            out.append("- " + " ".join((b["texte"] or "").split()))
        elif ty == "note":
            out.append(f"[^{b['numero']}]: " + " ".join((b["texte"] or "").split()))
        elif ty == "champs":
            if not b.get("id"):
                raise ValueError("une région champs a un id")
            out.append(f"<!-- champs{_attrs({'id': b['id']})} -->")
            out += [
                f"- **{' '.join(c['libelle'].split())}**"
                + (f" {' '.join(str(c['valeur']).split())}" if c.get("valeur") else "")
                for c in b["champs"]
            ]
            out.append("<!-- /champs -->")
        elif ty == "sommaire":
            out.append("<!-- sommaire -->")
            out += [
                "  " * (max(1, e.get("niveau") or 1) - 1)
                + "- "
                + " ".join(e["texte"].split())
                + (f" — p. {e['page']}" if e.get("page") is not None else "")
                for e in b["entrees"]
            ]
            out.append("<!-- /sommaire -->")
        elif ty == "tableau":
            out.append(b["md"])
        else:
            raise ValueError(f"type de bloc inconnu : {ty}")
        out.append("")
    return "\n".join(out)


# --- lecture ------------------------------------------------------------------------------------------


def _cellules(ligne, n):
    """Les cellules d'une ligne de grille `| a | b |`, sans les échappements de séparateur."""
    if not (ligne.startswith("|") and ligne.endswith("|")) or len(ligne) < 2:
        raise ErreurFormat(n, "une ligne de tableau commence et finit par « | »")
    cells, cur, i, s = [], [], 0, ligne[1:-1]
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            cur.append(s[i : i + 2])
            i += 2
            continue
        if ch == "|":
            cells.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    cells.append("".join(cur))
    return [c.strip() for c in cells]


def _desechapper(c):
    out, i = [], 0
    while i < len(c):
        if c[i] == "\\" and i + 1 < len(c):
            out.append(c[i + 1])
            i += 2
        else:
            out.append(c[i])
            i += 1
    return "".join(out).replace("<br>", "\n")


def _segments(entete):
    """« A › B » -> ["A", "B"], un « › » échappé restant dans le texte."""
    parts, cur, i = [], [], 0
    while i < len(entete):
        if entete[i] == "\\" and i + 1 < len(entete):
            cur.append(entete[i : i + 2])
            i += 2
        elif entete.startswith(SEP, i):
            parts.append("".join(cur))
            cur = []
            i += len(SEP)
        else:
            cur.append(entete[i])
            i += 1
    parts.append("".join(cur))
    return [_desechapper(p).strip() for p in parts if p.strip()]


def _paragraphe(lignes):
    return "\n".join(l[1:] if l.startswith("\\") else l for l in lignes)


def _termes(attrs, chemins, lignes, rangees, grille):
    """Avec `lignes` : les termes, la colonne qui les porte, et le terme de chaque rangée (section 5.5)."""
    if "lignes" not in attrs:
        return None, None
    n0 = grille[0][0] - 2 if grille else 0
    termes = attrs["lignes"].split("|")
    if len(termes) < 2 or len(set(termes)) != len(termes) or not all(termes):
        raise ErreurFormat(n0, f"lignes={attrs['lignes']} : deux termes au moins, chacun une fois")
    rang = {t: k for k, t in enumerate(termes)}
    colonne = next(
        (
            j
            for j in range(1, len(chemins))
            if not chemins[j]
            and any(r[j] for r in lignes)
            and all(not r[j] or r[j] in rang for r in lignes)
        ),
        None,
    )
    if colonne is None:
        raise ErreurFormat(
            n0, f"lignes={attrs['lignes']} : aucune colonne à en-tête vide ne porte ces termes"
        )
    vus = None
    for (n, _), r, rg in zip(grille, lignes, rangees):
        terme = r[colonne] or None
        if terme is None and any(r[colonne + 1 :]) and ("tete" in rg or "ligne" in rg):
            raise ErreurFormat(
                n, "une ligne qui a des montants a son terme, dans une rangée de plusieurs lignes (attribut lignes)"
            )
        if "tete" not in rg:
            vus = -1
        if terme is not None:
            if rang[terme] <= vus:
                raise ErreurFormat(n, f"terme « {terme} » hors d'ordre ou répété dans la rangée")
            vus = rang[terme]
        rg["terme"] = terme
    return termes, colonne


def _lire_tableau(attrs, contenu, n0, suite_avec_texte=False):
    """La région d'un tableau : légende (paragraphes avant la grille), grille, notes (après).
    suite_avec_texte : admettre une ligne « + » qui porte encore du texte, dans un tableau que l'import n'a pas
    fini d'écrire (avant de joindre ses libellés) ; jamais pour un fichier du corpus."""
    avant, grille, apres, etat, para = [], [], [], 0, []
    for k, l in enumerate(contenu):
        n = n0 + k
        if l.startswith("|"):
            if etat == 2:
                raise ErreurFormat(n, "une seule grille par tableau")
            if para:
                avant.append(_paragraphe(para))
                para = []
            etat = 1
            grille.append((n, l))
            continue
        if etat == 1:
            etat = 2
        if not l.strip():
            if para:
                (avant if etat == 0 else apres).append(_paragraphe(para))
                para = []
            continue
        para.append(l)
    if para:
        (avant if etat == 0 else apres).append(_paragraphe(para))
    if len(grille) < 2:
        raise ErreurFormat(
            n0,
            f"tableau {attrs.get('id')} : une ligne d'en-tête et une ligne de séparation au moins",
        )
    (n_tete, tete), (n_sep, sep) = grille[0], grille[1]
    tete = _cellules(tete, n_tete)
    if not all(re.fullmatch(r":?-{3,}:?", c) for c in _cellules(sep, n_sep)) or len(
        _cellules(sep, n_sep)
    ) != len(tete):
        raise ErreurFormat(
            n_sep,
            "la deuxième ligne de la grille sépare l'en-tête : « | --- | --- | », une par colonne",
        )
    largeur = len(tete)
    chemins = [_segments(c) for c in tete]
    suites = [j for j, c in enumerate(tete) if c == SUITE]
    if suites and (suites != list(range(1, len(suites) + 1)) or not chemins[0]):
        raise ErreurFormat(
            n_tete,
            "« + » dans l'en-tête continue la première colonne, qui a un en-tête : seulement juste après elle",
        )
    for j in suites:
        chemins[j] = list(chemins[0])
    lignes, rangees, pile, rangs = [], [], [], []
    for n, l in grille[2:]:
        cells = _cellules(l, n)
        if len(cells) != largeur:
            raise ErreurFormat(n, f"{len(cells)} cellules au lieu de {largeur}")
        c0, niveau, suite = cells[0], 1, False
        if c0.startswith(SUITE) and (len(c0) == 1 or c0[1] == " "):
            suite, c0 = True, c0[1:].lstrip()
            if not rangees:
                raise ErreurFormat(
                    n, "« + » continue la rangée du dessus : il n'y en a pas"
                )
            if c0 and not suite_avec_texte:
                raise ErreurFormat(
                    n, "« + » est seul : le libellé s'écrit entier sur la première ligne de la rangée"
                )
        elif c0.startswith(NIVEAU):
            m = re.match(NIVEAU + "+", c0)
            niveau, c0 = len(m.group(0)) + 1, c0[m.end() :]
            if c0 and not c0.startswith(" "):
                raise ErreurFormat(n, "un espace suit les marques de niveau « › »")
            c0 = c0.lstrip()
        cells = [_desechapper(c) for c in [c0] + cells[1:]]
        if suite:
            prec = rangees[-1]
            rangees.append(
                {
                    "niveau": prec["niveau"],
                    "chemin": prec["chemin"],
                    "parent": prec["parent"],
                    "tete": prec.get("tete", len(rangees) - 1),
                    "ligne": prec.get("ligne", 1) + 1,
                }
            )
            if prec.get("ligne") is None:
                prec["ligne"] = 1
        else:
            if niveau > len(pile) + 1:
                raise ErreurFormat(
                    n, f"niveau {niveau} sous une rangée de niveau {len(pile)}"
                )
            libelle = " ".join(cells[0].split())
            pile = pile[: niveau - 1] + [libelle]
            rangs = rangs[: niveau - 1] + [len(rangees)]
            parent = rangs[-2] if len(rangs) > 1 else None
            rangees.append({"niveau": niveau, "chemin": list(pile), "parent": parent})
        lignes.append(cells)
    termes, colonne = _termes(attrs, chemins, lignes, rangees, grille[2:])
    if attrs.get("pages") and attrs.get("feuille"):
        raise ErreurFormat(n0 - 1, "pages ou feuille, pas les deux")
    if attrs.get("plage") and not attrs.get("feuille"):
        raise ErreurFormat(n0 - 1, "plage va avec feuille")
    pages = attrs.get("pages")
    if pages:
        if not re.fullmatch(r"\d+(-\d+)?", pages):
            raise ErreurFormat(n0, f"pages={pages} : un numéro ou un intervalle a-b")
        a, _, b = pages.partition("-")
        pages = list(range(int(a), int(b or a) + 1))
    return {
        "id": attrs["id"],
        "pages": pages or [],
        "unite": attrs.get("unite"),
        "titre": attrs.get("titre"),
        "feuille": attrs.get("feuille"),
        "plage": attrs.get("plage"),
        "chemins": chemins,
        "suites": suites,
        "lignes": lignes,
        "termes": termes,
        "colonne_termes": colonne,
        "rangees": rangees,
        "legende": avant,
        "notes": apres,
    }


CLES = {"id", "titre", "sous_titre", "emetteur", "millesime", "serie", "type", "date_publication", "langue",
        "identifiants", "relations", "source", "reutilisation", "errata"}
OBLIGATOIRES = ("id", "titre", "millesime", "source")
IDENTIFIANTS = {"eli", "ecli", "nor", "doi", "an", "senat"}
RELATIONS = {"partie-de", "remplace"}
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")  # un identifiant de document ou de série
CLES_ERRATUM = {"page", "feuille", "tableau", "cellule", "imprime", "correct", "motif"}


def _entete(lignes):
    """L'en-tête YAML entre deux « --- » (format v1, section 3) : (meta, rang de la ligne qui le suit)."""
    if not lignes or lignes[0] != "---":
        raise ErreurFormat(1, "le fichier commence par un en-tête YAML entre deux lignes « --- »")
    fin = next((k for k in range(1, len(lignes)) if lignes[k] == "---"), None)
    if fin is None:
        raise ErreurFormat(1, "en-tête non fermé par « --- »")
    try:
        meta = yaml.safe_load("\n".join(lignes[1:fin])) or {}
    except yaml.YAMLError as e:
        ligne = getattr(getattr(e, "problem_mark", None), "line", 0) + 2
        raise ErreurFormat(ligne, f"en-tête YAML illisible : {getattr(e, 'problem', e)}")
    if not isinstance(meta, dict):
        raise ErreurFormat(2, "l'en-tête est une suite de « clé: valeur »")
    if inconnues := set(meta) - CLES:
        raise ErreurFormat(2, f"clé d'en-tête inconnue : {', '.join(sorted(map(str, inconnues)))}")
    if manquantes := [k for k in OBLIGATOIRES if not meta.get(k)]:
        raise ErreurFormat(2, f"clé d'en-tête obligatoire absente : {', '.join(manquantes)}")
    if not isinstance(meta["id"], str) or not SLUG.match(meta["id"]):
        raise ErreurFormat(2, "id : minuscules, chiffres et tirets (cour-des-comptes-2024-pinel)")
    if type(meta["millesime"]) is not int:
        raise ErreurFormat(2, "millesime : une année")
    annee = next((p for p in meta["id"].split("-") if len(p) == 4 and p.isdigit()), None)
    if annee != str(meta["millesime"]):
        raise ErreurFormat(2, f"id : son année ({annee or 'aucune'}) est le millésime ({meta['millesime']})")
    if "serie" in meta and not (isinstance(meta["serie"], str) and SLUG.match(meta["serie"])):
        raise ErreurFormat(2, "serie : minuscules, chiffres et tirets (plf-pap-defense)")
    ids = meta.get("identifiants") or {}
    if not isinstance(ids, dict) or set(ids) - IDENTIFIANTS or not all(isinstance(v, str) for v in ids.values()):
        raise ErreurFormat(2, f"identifiants : des textes, parmi {', '.join(sorted(IDENTIFIANTS))}")
    rel = meta.get("relations") or []
    if not isinstance(rel, list) or not all(
        isinstance(r, dict) and len(r) == 1 and set(r) <= RELATIONS
        and isinstance(next(iter(r.values())), str) and SLUG.match(next(iter(r.values())))
        and next(iter(r.values())) != meta["id"]
        for r in rel
    ):
        raise ErreurFormat(2, f"relations : une liste de « {' | '.join(sorted(RELATIONS))}: id d'un autre document »")
    src = meta["source"]
    if not isinstance(src, dict) or not src.get("sha256"):
        raise ErreurFormat(2, "source : sha256 au moins")
    errata = meta.get("errata") or []
    if not isinstance(errata, list):
        raise ErreurFormat(2, "errata : une liste")
    for k, er in enumerate(errata, 1):
        if not isinstance(er, dict):
            raise ErreurFormat(2, f"erratum {k} : une suite de « clé: valeur »")
        if inconnues := set(er) - CLES_ERRATUM:
            raise ErreurFormat(2, f"erratum {k} : clé inconnue {', '.join(sorted(map(str, inconnues)))}")
        if manquantes := [c for c in ("imprime", "correct", "motif") if er.get(c) in (None, "")] \
                + ([] if er.get("page") is not None or er.get("feuille") else ["page ou feuille"]):
            raise ErreurFormat(2, f"erratum {k} : {', '.join(manquantes)} manquant")
    return meta, fin + 1


def lire_entete(texte):
    """L'en-tête seul, vérifié comme par `lire` : de quoi indexer le corpus sans lire les corps."""
    lignes = texte.split("\n")
    return _entete(lignes)[0]


def lire(texte):
    """Lit un document : (meta, blocs). Chaque bloc a `type`, `page` et, selon son type, `texte`, `niveau`,
    `numero`, `champs`, `entrees` ou `tableau`. Lève `ErreurFormat` à la première ligne qui n'est pas
    au format, avec son numéro."""
    if m := _CONTROLE.search(texte):
        ligne = texte.count("\n", 0, m.start()) + 1
        raise ErreurFormat(ligne, f"caractère de contrôle {m.group()!r} : du bruit d'extraction, à retirer")
    lignes = texte.split("\n")
    meta, i = _entete(lignes)
    blocs, page, para, ids = [], None, [], set()

    def fin_para():
        if para:
            blocs.append(
                {"type": "paragraphe", "page": page, "texte": _paragraphe(para)}
            )
            para.clear()

    while i < len(lignes):
        l, n = lignes[i], i + 1
        if not l.strip():
            fin_para()
            i += 1
            continue
        if l.startswith("<!--"):
            fin_para()
            if m := _PAGE.match(l):
                page = int(m.group(1))
                i += 1
                continue
            if m := _HORS_FLUX.match(l):
                blocs.append({"type": m.group(1), "page": page, "texte": m.group(2)})
                i += 1
                continue
            m = _OUVRE.match(l)
            if not m:
                raise ErreurFormat(n, f"commentaire inconnu : {l[:60]}")
            sorte = m.group(1)
            attrs = {
                a.group(1): (
                    a.group(2) if a.group(2) is not None else a.group(3)
                ).replace("&quot;", '"')
                for a in _ATTR.finditer(m.group(2))
            }
            if inconnus := set(attrs) - ATTRIBUTS[sorte]:
                raise ErreurFormat(
                    n, f"attribut inconnu : {', '.join(sorted(inconnus))}"
                )
            fin = next(
                (
                    k
                    for k in range(i + 1, len(lignes))
                    if lignes[k] == f"<!-- /{sorte} -->"
                ),
                None,
            )
            if fin is None:
                raise ErreurFormat(
                    n, f"région {sorte} non fermée par <!-- /{sorte} -->"
                )
            contenu = lignes[i + 1 : fin]
            if sorte == "tableau":
                if "id" not in attrs:
                    raise ErreurFormat(n, "un tableau a un id")
                if attrs["id"] in ids:
                    raise ErreurFormat(n, f"id déjà employé : {attrs['id']}")
                ids.add(attrs["id"])
                t = _lire_tableau(attrs, contenu, n + 1)
                for lg in t.pop("legende"):
                    blocs.append(
                        {
                            "type": "paragraphe",
                            "page": page,
                            "texte": lg,
                            "legende_de": t["id"],
                        }
                    )
                blocs.append(
                    {"type": "tableau", "page": (t["pages"] or [page])[0], "tableau": t}
                )
                for note in t["notes"]:
                    blocs.append(
                        {
                            "type": "paragraphe",
                            "page": page,
                            "texte": note,
                            "note_de": t["id"],
                        }
                    )
                if t["pages"]:
                    page = t["pages"][-1]
            elif sorte == "champs":
                if "id" not in attrs:
                    raise ErreurFormat(n, "une région champs a un id")
                if attrs["id"] in ids:
                    raise ErreurFormat(n, f"id déjà employé : {attrs['id']}")
                ids.add(attrs["id"])
                champs = []
                for k, cl in enumerate(contenu):
                    mc = _CHAMP.match(cl)
                    if not mc:
                        raise ErreurFormat(
                            n + 1 + k, "un champ : « - **Libellé** valeur »"
                        )
                    champs.append({"libelle": mc.group(1), "valeur": mc.group(2) or ""})
                blocs.append(
                    {"type": "champs", "id": attrs["id"], "page": page, "champs": champs}
                )
            else:
                entrees = []
                for k, cl in enumerate(contenu):
                    me = _ENTREE.match(cl)
                    if not me or len(me.group(1)) % 2:
                        raise ErreurFormat(
                            n + 1 + k,
                            "une entrée de sommaire : « - Titre — p. 12 », deux espaces par niveau",
                        )
                    entrees.append(
                        {
                            "texte": me.group(2),
                            "niveau": len(me.group(1)) // 2 + 1,
                            "page": int(me.group(3)) if me.group(3) else None,
                        }
                    )
                blocs.append({"type": "sommaire", "page": page, "entrees": entrees})
            i = fin + 1
            continue
        if para:  # la suite d'un paragraphe
            para.append(l)
            i += 1
            continue
        if l.startswith("|"):
            raise ErreurFormat(
                n, "une grille de tableau vit dans une région <!-- tableau … -->"
            )
        if m := _TITRE.match(l):
            blocs.append(
                {
                    "type": "titre",
                    "page": page,
                    "niveau": len(m.group(1)),
                    "texte": m.group(2),
                }
            )
        elif m := _NOTE.match(l):
            blocs.append(
                {
                    "type": "note",
                    "page": page,
                    "numero": m.group(1),
                    "texte": m.group(2),
                }
            )
        elif m := _LISTE.match(l):
            blocs.append({"type": "liste", "page": page, "texte": m.group(1)})
        else:
            para.append(l)
        i += 1
    fin_para()
    return meta, blocs
