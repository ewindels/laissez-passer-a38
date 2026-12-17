"""Fichiers du dépôt : chemins des PDF (y compris depuis un worktree), empreintes, sync et publication R2."""

import filecmp
import hashlib
import json
import os
import shutil
import subprocess
import sys

R2_DEFAUT = os.environ.get("LPA38_R2") or "r2:lpa38"


def main_root(root):
    """Racine du dépôt principal, quand `root` est un worktree git (sinon `root` lui-même).

    `archive/`, `.cache/`, `.venv/` et `dist/` sont ignorés par git : un worktree neuf ne les a pas.
    """
    try:
        common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root,
                                capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return root
    common = os.path.abspath(os.path.join(root, common))
    return os.path.dirname(common) if os.path.basename(common) == ".git" else root


def source_path(root, rel):
    """Chemin d'un PDF de `archive/` : dans le dépôt, sinon dans le dépôt principal (worktree)."""
    p = os.path.join(root, rel)
    if os.path.exists(p):
        return p
    alt = os.path.join(main_root(root), rel)
    return alt if os.path.exists(alt) else p


def ref_root(root):
    """Miroir local du dernier état publié (`.cache/ref/`), partagé avec les worktrees."""
    return os.path.join(main_root(root), ".cache", "ref")


def accepte_root(root):
    """État accepté (`.cache/accepte/`) : la sortie relue et gardée depuis la dernière publication.
    Seuls les documents qui diffèrent de la référence publiée y ont un dossier."""
    return os.path.join(root, ".cache", "accepte")


# ce que `diff-corpus` compare
ACCEPTE_FICHIERS = ("blocs.jsonl", "tableaux.jsonl", "enregistrements.jsonl")


def base_doc(root, rel, publie=False):
    """Dossier contre lequel comparer le document `rel` (`corpus/…`) : son état accepté, sinon la
    référence publiée (seulement celle-ci avec `publie`)."""
    acc = os.path.join(accepte_root(root), rel)
    return acc if not publie and os.path.isdir(acc) else os.path.join(ref_root(root), rel)


def _meme(a, b):
    return os.path.exists(a) == os.path.exists(b) and (not os.path.exists(a) or filecmp.cmp(a, b, shallow=False))


def accepter(root, rels):
    """Garde la sortie actuelle de ces documents comme état accepté. Rend le nombre de ceux qui
    diffèrent de la référence publiée (les seuls copiés)."""
    n = 0
    for rel in rels:
        src, dst, pub = (os.path.join(b, rel) for b in (root, accepte_root(root), ref_root(root)))
        if os.path.exists(dst):
            shutil.rmtree(dst)
        if all(_meme(os.path.join(src, f), os.path.join(pub, f)) for f in ACCEPTE_FICHIERS):
            continue
        os.makedirs(dst)
        for f in ACCEPTE_FICHIERS:
            if os.path.exists(os.path.join(src, f)):
                shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
        n += 1
    return n


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dir_sha256(path):
    """Empreinte SHA-256 unique d'un dossier (noms triés et contenu de chaque fichier)."""
    h = hashlib.sha256()
    for base, dirs, files in os.walk(path):
        dirs.sort()
        for fn in sorted(files):
            p = os.path.join(base, fn)
            rel = os.path.relpath(p, path).replace(os.sep, "/")
            h.update(rel.encode("utf-8") + b"\0")
            with open(p, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            h.update(b"\0")
    return h.hexdigest()


def ecrire_etat(root, cat):
    """Écrit `etat-corpus.jsonl` : une ligne par document construit et par série (statut, avertissements, sha256)."""
    rows = []
    for doc_id in sorted(cat):
        e = cat[doc_id]
        d = os.path.join(root, "corpus", e["collection"], doc_id)
        mp = os.path.join(d, "document.json")
        if not os.path.exists(mp):
            continue
        v = json.load(open(mp))["verification"]
        av = {c["nom"]: c["resultat"] for c in v["controles"] if c["resultat"] not in ("ok", "non-lance")}
        rows.append({"id": doc_id, "statut": v["statut"], "avertissements": av, "sha256": dir_sha256(d)})
    sroot = os.path.join(root, "series")
    if os.path.isdir(sroot):
        for nom in sorted(os.listdir(sroot)):
            sd = os.path.join(sroot, nom)
            if os.path.isdir(sd) and os.path.exists(os.path.join(sd, "serie.json")):
                rows.append({"serie": nom, "sha256": dir_sha256(sd)})
    path = os.path.join(root, "etat-corpus.jsonl")
    with open(path, "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return path, len(rows)


# Des dizaines de milliers de petits fichiers sur R2 : c'est la latence par requête qui compte,
# pas le débit. Défauts rclone (4/8) : 66 s pour vérifier le site en --dry-run ; 32/64 + --fast-list : 11 s.
RCLONE_PARALLELE = ["--transfers", "32", "--checkers", "64", "--fast-list"]
# Journal JSON : une ligne de progression toutes les 30 s, terminal ou non, et un bilan chiffré à la fin.
RCLONE_JOURNAL = ["--use-json-log", "--stats", "30s", "--stats-log-level", "NOTICE"]


def bilan_rclone(lignes):
    """Lit le journal JSON de rclone, renvoie (messages à afficher, dernières statistiques)."""
    messages, stats = [], None
    for ligne in lignes:
        try:
            e = json.loads(ligne)
        except ValueError:
            messages.append(ligne.rstrip("\n"))
            continue
        if "stats" in e:
            stats = e["stats"]
            messages.append("  " + resume_stats(stats))
        elif "Config file" not in e.get("msg", ""):
            messages.append(f"  {e.get('level', '')} : {e.get('msg', '')}".rstrip())
    return messages, stats


def resume_stats(s):
    return (f"{s.get('transfers', 0)} envoyés, {s.get('deletes', 0)} supprimés, "
            f"{s.get('checks', 0)} vérifiés, {s.get('errors', 0)} erreurs, "
            f"{s.get('elapsedTime', 0):.0f} s")


def _remote(remote):
    return remote or R2_DEFAUT


def _rclone(root, args):
    """Lance rclone (parallèle, journal JSON) ; affiche la progression ; renvoie les dernières statistiques."""
    if not shutil.which("rclone"):
        sys.exit("rclone est introuvable (ex. `brew install rclone`).")
    cfg = os.path.join(main_root(root), ".rclone.conf")
    cmd = (["rclone"] + (["--config", cfg] if os.path.exists(cfg) else [])
           + args[:1] + RCLONE_PARALLELE + RCLONE_JOURNAL + args[1:])
    p = subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True)
    stats = None
    for ligne in p.stderr:
        messages, s = bilan_rclone([ligne])
        stats = s or stats
        for m in messages:
            print(m, flush=True)
    if p.wait() != 0:
        sys.exit(p.returncode)
    return stats


# `archive/` ne se régénère pas : rclone `copy` (jamais `sync`) n'y supprime rien, ni sur R2 ni en local.
# Un PDF déposé ici et pas encore envoyé survit à `lpa38 sync`.
ARCHIVE_EXCLUSIONS = ["--exclude", "**/.env", "--exclude", "**/.DS_Store"]


def copier_archive(root, remote, montee, dry_run=False):
    """Copie `archive/` vers R2 (`montee`) ou depuis R2, sans rien supprimer à la destination."""
    local, distant = os.path.join(main_root(root), "archive"), f"{_remote(remote)}/archive"
    src, dst = (local, distant) if montee else (distant, local)
    if not montee:
        os.makedirs(local, exist_ok=True)
    elif not os.path.isdir(local):
        return None
    print(f"archive : {src} -> {dst}")
    flags = ["--checksum"] + (["--dry-run"] if dry_run else [])
    return _rclone(root, ["copy"] + flags + ARCHIVE_EXCLUSIONS + [src, dst])


def sync(root, remote=None, dry_run=False, archive_seule=False):
    """Copie `archive/` depuis R2 ; sauf `archive_seule`, synchronise aussi `.cache/ref/` et aligne
    `corpus/` et `series/` locaux."""
    copier_archive(root, remote, montee=False, dry_run=dry_run)
    if archive_seule:
        return
    remote = _remote(remote)
    main = main_root(root)
    ref = ref_root(root)
    flags = ["--checksum"] + (["--dry-run"] if dry_run else [])
    for src, dst in [
        (f"{remote}/corpus", os.path.join(ref, "corpus")),
        (f"{remote}/series", os.path.join(ref, "series")),
    ]:
        os.makedirs(dst, exist_ok=True)
        print(f"sync : {src} -> {os.path.relpath(dst, main)}")
        _rclone(root, ["sync"] + flags + [src, dst])
    if not dry_run:
        _mirror_local(os.path.join(ref, "corpus"), os.path.join(root, "corpus"))
        _mirror_local(os.path.join(ref, "series"), os.path.join(root, "series"))
        shutil.rmtree(accepte_root(root), ignore_errors=True)
        empr = os.path.join(root, ".cache", "build-empreintes.json")
        if os.path.exists(empr):
            os.remove(empr)


def _mirror_local(src, dst):
    if not os.path.isdir(src):
        return
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def est_admis(root, entry, ref=None):
    """Vrai si le document passe la porte de publication (`admis`, ou notice `cite-seulement`)."""
    if (entry.get("reutilisation") or {}).get("regime") == "cite-seulement":
        return True
    rel = os.path.join("corpus", entry["collection"], entry["id"], "document.json")
    for base in (root, ref):
        if base and os.path.isfile(mp := os.path.join(base, rel)):
            st = json.load(open(mp)).get("verification", {}).get("statut")
            return bool(st) and st != "brut"
    return False


def exclusions_brut(root, cat):
    """Arguments `--exclude` pour `rclone sync` sur `corpus/` : écarte tout document non `admis`."""
    return [arg for e in sorted(cat.values(), key=lambda x: (x["collection"], x["id"]))
            if not est_admis(root, e) for arg in ("--exclude", f"{e['collection']}/{e['id']}/**")]


def catalogue_public(root, entries=None, ref=None):
    """Dictionnaire `catalogue.json` public : uniquement `admis` (et `cite-seulement`), sans `statut`."""
    src = os.path.join(root, "catalogue.json")
    cat = json.load(open(src)) if os.path.isfile(src) else {"documents": list(entries or ())}
    cat["documents"] = [{k: v for k, v in e.items() if k != "statut"}
                        for e in cat.get("documents", ()) if est_admis(root, e, ref=ref)]
    return cat


def ecrire_catalogue_public(root, dst, entries=None):
    """Écrit le `catalogue.json` public à `dst` : uniquement `admis`, sans champ `statut`."""
    from . import outils
    cat = catalogue_public(root, entries=entries)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, "w").write(outils.dump_catalogue(cat))
    return len(cat["documents"])


def publier(root, cat, remote=None, build_site_fn=None, local_only=False, dry_run=False,
            archive_seule=False):
    """Publie sur R2 (deltas par empreinte, uniquement les documents `admis`), met à jour `.cache/ref/`
    et `etat-corpus.jsonl`. Avec `archive_seule`, envoie seulement `archive/` et ne touche à rien d'autre."""
    if archive_seule:
        stats = copier_archive(root, remote, montee=True, dry_run=dry_run)
        print("bilan archive" + (" (dry-run)" if dry_run else "") + " : "
              + (resume_stats(stats) if stats else "pas de statistiques"))
        return 0
    ref = ref_root(root)
    if build_site_fn and not local_only:
        build_site_fn()
    if not local_only:
        remote = _remote(remote)
        flags = ["--checksum"] + (["--dry-run"] if dry_run else [])
        excl_corpus = exclusions_brut(root, cat)
        bilans = [("archive", copier_archive(root, remote, montee=True, dry_run=dry_run))]
        uploads = [
            (os.path.join(root, "corpus"), f"{remote}/corpus", excl_corpus),
            (os.path.join(root, "series"), f"{remote}/series", []),
            (os.path.join(root, "dist", "site"), remote,
             ["--exclude", "archive/**", "--exclude", "corpus/**", "--exclude", "series/**"]),
        ]
        for src, dst, extra in uploads:
            if not os.path.isdir(src):
                continue
            print(f"publier : {os.path.relpath(src, root)} -> {dst}")
            stats = _rclone(root, ["sync"] + flags + extra + [src, dst])
            bilans.append((os.path.relpath(src, root), stats))
        print("bilan" + (" (dry-run)" if dry_run else "") + " :")
        for nom, stats in bilans:
            print(f"  {nom} : " + (resume_stats(stats) if stats else "pas de statistiques"))
    if dry_run:
        return 0
    _mirror_local(os.path.join(root, "corpus"), os.path.join(ref, "corpus"))
    _mirror_local(os.path.join(root, "series"), os.path.join(ref, "series"))
    shutil.rmtree(accepte_root(root), ignore_errors=True)  # la référence est désormais l'état accepté
    path, n = ecrire_etat(root, cat)
    print(f"état : {os.path.relpath(path, root)} ({n} entrées) ; référence locale mise à jour dans .cache/ref/")
    return 0


# Une page d'entité de série, que rien ne stocke : le Worker y sert le modèle `s/entite.html` (worker/index.js).
MODELE_ENTITE = r"s/[^/]+/[^/]+/(?:index\.html)?|s/[^/]+/[^/.]+"


def _arreter_ancien_serveur(port):
    """Arrête un ancien processus `lpa38 servir` qui écoute sur `port` (jamais un autre programme)."""
    import signal
    import time

    try:
        pids = subprocess.check_output(
            ["lsof", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], text=True, stderr=subprocess.DEVNULL
        ).split()
    except (OSError, subprocess.CalledProcessError):
        return False
    arrete = False
    for pid_s in pids:
        pid = int(pid_s)
        if pid == os.getpid():
            continue
        try:
            cmd = subprocess.check_output(["ps", "-p", pid_s, "-o", "command="], text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            continue
        if "lpa38" in cmd and "servir" in cmd:
            print(f"Arrêt de l'ancien `lpa38 servir` sur le port {port} (PID {pid})", file=sys.stderr)
            try:
                os.kill(pid, signal.SIGTERM)
                arrete = True
            except OSError:
                pass
        else:
            sys.exit(f"Le port {port} est déjà utilisé par un autre programme (PID {pid} : {cmd}).")
    if arrete:
        for _ in range(20):
            try:
                out = subprocess.check_output(
                    ["lsof", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], text=True, stderr=subprocess.DEVNULL
                ).strip()
                if not out:
                    break
            except (OSError, subprocess.CalledProcessError):
                break
            time.sleep(0.1)
    return arrete


def servir(root, host="127.0.0.1", port=8787):
    """Sert le bucket public en local (avec HTTP Range 206, comme Cloudflare R2) pour tester l'interface agent."""
    import errno
    import http.server
    import mimetypes
    import re
    import urllib.parse

    main = main_root(root)
    ref = ref_root(root)
    site_dir = os.path.join(root, "dist", "site")

    def resolve_path(url_path):
        rel = urllib.parse.unquote(url_path.split("?", 1)[0]).lstrip("/")
        parts = [p for p in rel.split("/") if p]
        if any(p == ".." for p in parts):
            return None
        if parts and parts[0] == "archive":
            base, sub = main, rel
        elif parts and parts[0] in ("corpus", "series"):
            cand = os.path.join(root, rel)
            base, sub = (root, rel) if os.path.exists(cand) else (ref, rel)
        elif rel in ("catalogue.json", "etat-corpus.jsonl"):
            base, sub = root, rel
        else:
            base, sub = site_dir, rel or "index.html"
        p = os.path.join(base, sub)
        if os.path.isdir(p):
            p = os.path.join(p, "index.html")
        if not os.path.isfile(p) and base == site_dir and re.fullmatch(MODELE_ENTITE, sub):
            p = os.path.join(site_dir, "s", "entite.html")  # une entité de série : le modèle, comme le Worker
        return p if os.path.isfile(p) else None

    def resolve_vue_texte(url_path):
        """`<dossier>/texte/<id>.md[?complet=1]` : vue Markdown avec en-tête minimal (titre, page, fil
        d'Ariane) et taille bornée pour les sections parentes (> seuil), comme `worker/index.js`. Si `<id>`
        est un bloc feuille présent dans `blocs.jsonl`, résout vers sa section parente (ou l'introduction)."""
        from . import markdown as md_mod
        parsed = urllib.parse.urlsplit(url_path)
        m = re.match(r"^/*(.+/texte)/([^/]+)\.md$", parsed.path)
        vues_path = m and resolve_path(f"/{m.group(1)}.vues.json")
        if not vues_path:
            return None
        with open(vues_path) as f:
            vues = json.load(f)
        bid = urllib.parse.unquote(m.group(2))
        complet = urllib.parse.parse_qs(parsed.query).get("complet", [""])[0] in ("1", "true")
        md_path = vues_path[: -len(".vues.json")] + ".md"
        if not os.path.isfile(md_path):
            return None
        resolved_id, ancre = bid, None
        plage = md_mod.plage_vue_texte(vues, bid, complet=complet)
        if not plage:
            doc_rel = m.group(1)[: -len("/texte")]
            blocs_path = resolve_path(f"/{doc_rel}/blocs.jsonl")
            trouve = md_mod.trouver_bloc_parent(blocs_path, bid, vues.get("blocs"))
            if not trouve:
                return None
            bloc_feuille, parent_id = trouve
            ancre = {"id": bid, "type": bloc_feuille.get("type") or "bloc", "page": bloc_feuille.get("page") or 1}
            if parent_id is None:
                with open(md_path, "rb") as f:
                    md_bytes = f.read()
                debut, fin = md_mod.plage_intro_texte(md_bytes, vues)
                corps = md_bytes[debut:fin].decode("utf-8") if fin > debut else ""
                return md_mod.rendre_vue_intro(vues, corps, ancre).encode("utf-8")
            resolved_id = parent_id
            plage = md_mod.plage_vue_texte(vues, resolved_id, complet=complet)
            if not plage:
                return None
        debut, fin = plage
        corps = ""
        if fin > debut:
            with open(md_path, "rb") as f:
                f.seek(debut)
                corps = f.read(fin - debut).decode("utf-8")
        return md_mod.rendre_vue_texte(vues, resolved_id, corps, complet=complet, ancre=ancre).encode("utf-8")

    def resolve_vue_sommaire(url_path):
        """Repli de `<dossier>/sommaire/<id>.md` quand `<id>` n'a pas son propre morceau dans
        `sommaire.octets.json` (section feuille, tableau ou bloc feuille de `blocs.jsonl`) : résout vers le
        sommaire parent le plus proche, comme `worker/index.js`."""
        from . import markdown as md_mod
        parsed = urllib.parse.urlsplit(url_path)
        m = re.match(r"^/*(.+/sommaire)/([^/]+)\.md$", parsed.path)
        som_idx = m and resolve_path(f"/{m.group(1)}.octets.json")
        if not som_idx:
            return None
        som_md = som_idx[: -len(".octets.json")] + ".md"
        if not os.path.isfile(som_md):
            return None
        with open(som_idx) as f:
            som_octets = json.load(f)
        bid = urllib.parse.unquote(m.group(2))
        doc_rel = m.group(1)[: -len("/sommaire")]
        vues_path = resolve_path(f"/{doc_rel}/texte.vues.json")
        vues = None
        if vues_path:
            with open(vues_path) as f:
                vues = json.load(f)
        blocs_path = resolve_path(f"/{doc_rel}/blocs.jsonl")
        res = md_mod.resoudre_sommaire_parent(som_octets, bid, vues=vues, blocs_path=blocs_path)
        if not res:
            return None
        resolved_id, raison = res
        debut, fin = som_octets[resolved_id]
        with open(som_md, "rb") as f:
            f.seek(debut)
            corps = f.read(fin - debut).decode("utf-8")
        url_base = (vues or {}).get("base") or f"/{doc_rel}"
        return md_mod.inserer_note_sommaire(corps, bid, raison, resolved_id, url_base).encode("utf-8")

    def resolve_ligne(url_path):
        """`<dossier>/<nom>/<id>.json` (ou `.md`), que rien ne stocke : la plage de `<dossier>/<nom>.jsonl` (ou
        `.md`), lue par ses octets dans `<dossier>/<nom>.octets.json`, comme le fait le Worker
        (`worker/index.js`). Sert les tableaux (`tableaux/<id>.json`), les entités des séries
        (`entites/<clé>.json`, clé encodée), les sections et tableaux du texte (`texte/<id>.md`) et les morceaux
        du sommaire (`sommaire/<id>.md`). Rend (chemin, début, taille), ou None."""
        m = re.match(r"^/*(.+)/([^/]+)/([^/]+)\.(json|md)$", url_path.split("?", 1)[0])
        idx = m and resolve_path(f"/{m.group(1)}/{m.group(2)}.octets.json")
        if not idx:
            return None
        with open(idx) as f:
            plage = json.load(f).get(urllib.parse.unquote(m.group(3)))
        source = {"json": ".jsonl", "md": ".md"}[m.group(4)]
        return plage and (idx[: -len(".octets.json")] + source, plage[0], plage[1] - plage[0])

    class Handler(http.server.BaseHTTPRequestHandler):
        def _send(self, head_only=False):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path.rstrip("/") == "/recherche":
                from . import recherche
                status, ctype, body = recherche.executer_recherche(root, parsed.query, ref=ref)
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                if not head_only:
                    self.wfile.write(body)
                return
            if parsed.path.rstrip("/") == "/catalogue.json":
                p, data = None, json.dumps(catalogue_public(root, ref=ref), ensure_ascii=False).encode("utf-8")
                base, size, ctype = 0, len(data), "application/json; charset=utf-8"
            else:
                p = resolve_path(self.path)
                data = None
                base, size = 0, p and os.path.getsize(p)
                if not p:
                    data = resolve_vue_texte(self.path)
                    if data is not None:
                        size = len(data)
                        ctype = "text/plain; charset=utf-8"
                    elif (t := resolve_ligne(self.path)):
                        p, base, size = t
                    elif (data := resolve_vue_sommaire(self.path)) is not None:
                        size = len(data)
                        ctype = "text/plain; charset=utf-8"
            if not p and data is None:
                self.send_error(404)
                return
            if data is None:
                ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
                if p.endswith((".json", ".jsonl")):
                    ctype = "application/json; charset=utf-8"
                elif p.endswith((".md", ".txt")):
                    ctype = "text/plain; charset=utf-8"
            rng = self.headers.get("Range")
            m = re.match(r"^bytes=(\d*)-(\d*)$", rng.strip()) if rng else None
            if m and (m.group(1) or m.group(2)):
                start = int(m.group(1)) if m.group(1) else max(0, size - int(m.group(2)))
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            else:
                start, length = 0, size
                self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            if head_only:
                return
            if data is not None:
                self.wfile.write(data[start:start + length])
                return
            with open(p, "rb") as f:
                f.seek(base + start)
                rem = length
                while rem > 0:
                    chunk = f.read(min(65536, rem))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    rem -= len(chunk)

        def do_GET(self):
            self._send(False)

        def do_HEAD(self):
            self._send(True)

        def log_message(self, fmt, *args):
            pass

    try:
        srv = http.server.ThreadingHTTPServer((host, port), Handler)
    except OSError as e:
        if e.errno != errno.EADDRINUSE or not _arreter_ancien_serveur(port):
            raise
        srv = http.server.ThreadingHTTPServer((host, port), Handler)
    print(f"A38 servi sur http://{host}:{port}/ (/recherche, llms.txt, catalogue.json, corpus/, series/, archive/, site)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
