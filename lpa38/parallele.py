"""Construction de plusieurs documents en parallèle, bornée par la mémoire disponible."""

import concurrent.futures
import multiprocessing
import os
import signal
import sys
import time

from . import depot, rapprochements, sortie, verification
from .parseur import source

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Durée maximale d'un document : au-delà, il est en échec, reçoit un signalement `build-rate` et les autres
# continuent (un PDF de 7 pages a tourné sans fin dans la détection des tableaux). Tableaux en cache : un document
# sain se construit en quelques secondes (75 s pour 566 pages au plus, mesuré) ; tableaux à calculer : ~2 min par
# PDF neuf. `LPA38_DUREE_MAX` impose une durée fixe, en secondes.
DUREE_MIN, DUREE_PAR_PAGE = 900, 10
DUREE_MIN_EN_CACHE, DUREE_PAR_PAGE_EN_CACHE = 120, 0.2
# Les documents en échec faute de ressources pendant le dernier `construire` (durée dépassée, processus tué seul
# en mémoire) : {doc-id: cause}. Un document qui lève une exception n'y est pas : c'est un bogue, pas lui.
ECHECS_RESSOURCES = {}


# Mesuré : un document dont les tableaux PyMuPDF sont à calculer occupe, avec ses aides, jusqu'à ~1,9 Go ; une
# aide, ~300 Mo à elle (le reste est partagé avec le document, qui attend pendant ce temps, encore léger). Un
# document dont les tableaux sont en cache (`source.tableaux_en_cache`) n'a pas d'aide : 371 Mo au plus pour un
# PDF de 800 pages, extraction comprise, et autant après plusieurs documents dans le même processus.
MO_DOCUMENT, MO_AIDE, MO_DOCUMENT_EN_CACHE = 2000, 400, 600


def processus_max(mo_document=MO_DOCUMENT):
    """Documents construits à la fois : les cœurs, bornés par la mémoire disponible (au-delà, le noyau
    tue un processus). `LPA38_PROCESSUS` impose le nombre."""
    if os.environ.get("LPA38_PROCESSUS"):
        return max(1, int(os.environ["LPA38_PROCESSUS"]))
    try:
        with open("/proc/meminfo") as f:
            ko = int(next(l for l in f if l.startswith("MemAvailable:")).split()[1])
    except (OSError, ValueError, StopIteration):
        return os.cpu_count() or 1
    return max(1, min(os.cpu_count() or 1, ko // 1024 // mo_document))


def aides(n):
    """Aides par document pour ses pages hors cache : les cœurs restants, dans la mémoire réservée au document."""
    return max(1, min((os.cpu_count() or 1) // n, MO_DOCUMENT // MO_AIDE))


def duree_max(job, en_cache=False):
    if os.environ.get("LPA38_DUREE_MAX"):
        return int(os.environ["LPA38_DUREE_MAX"])
    try:
        import pymupdf
        pages = pymupdf.open(depot.source_path(ROOT, job["fichier_local"])).page_count
    except Exception:
        pages = 0
    if en_cache:
        return max(DUREE_MIN_EN_CACHE, int(DUREE_PAR_PAGE_EN_CACHE * pages))
    return max(DUREE_MIN, DUREE_PAR_PAGE * pages)


def _trop_long(signum, frame):
    for aide in multiprocessing.active_children():  # ses aides : sinon la sortie du pool les attendrait
        aide.kill()
    raise TimeoutError("construction trop longue (LPA38_DUREE_MAX)")


# État de chaque job pendant `construire`, en mémoire partagée avec les processus (fork) : 1 commencé, 2 fini.
# Quand le noyau tue un processus, tout le pool casse ; seuls les jobs commencés et pas finis sont suspects.
_ETATS = None


def _un(fn, job, *args, k=None, en_cache=False):
    """Un document, dans sa durée maximale, puis ce qu'il gardait par page quitte la mémoire du processus, qui
    en construira d'autres."""
    if k is not None and _ETATS is not None:
        _ETATS[k] = 1
    signal.signal(signal.SIGALRM, _trop_long)
    signal.alarm(duree_max(job, en_cache))
    try:
        return fn(job, *args)
    finally:
        signal.alarm(0)
        source.oublier()
        if k is not None and _ETATS is not None:
            _ETATS[k] = 2


def en_cache(jobs):
    """Les indices des jobs dont les tableaux PyMuPDF sont en cache (`source.tableaux_en_cache`)."""
    return [k for k, j in enumerate(jobs) if source.tableaux_en_cache(depot.source_path(ROOT, j["fichier_local"]))]


def construire(fn, jobs, *args, t0=None, legers=()):
    """`fn(job, *args)` pour chaque job ; résultats dans l'ordre des jobs, `False` pour un document qui plante.
    `legers` : les indices des jobs dont les tableaux PyMuPDF sont en cache. Les autres passent d'abord, dans
    `processus_max()` processus de 2 Go avec leurs aides ; puis les légers, à 600 Mo chacun : un document sans
    cache ne ralentit plus tout le lot. Si le noyau tue un processus (mémoire épuisée, plantage), tout le pool
    casse : les documents qui étaient en cours sont mis de côté, les autres reprennent en parallèle, et les
    suspects repassent un à un à la fin ; celui qui tue encore son processus, seul, est en échec. La
    progression ne s'affiche que sur un terminal."""
    global _ETATS
    t0, results = t0 or time.time(), [None] * len(jobs)
    ECHECS_RESSOURCES.clear()
    if jobs:
        # Importé dans un processus forké après pymupdf et numpy, pyarrow y meurt sur macOS
        # (`objc_initializeAfterForkError` ou erreur de segmentation) : on le charge avant le fork
        # pour `build.ecrire_registre`.
        import pyarrow.parquet  # noqa: F401
    _ETATS = multiprocessing.get_context("fork").Array("b", len(jobs), lock=False)
    legers = set(legers)
    for phase, mo in (([k for k in range(len(jobs)) if k not in legers], MO_DOCUMENT),
                      ([k for k in range(len(jobs)) if k in legers], MO_DOCUMENT_EN_CACHE)):
        n_phase = max(1, min(len(phase), processus_max(mo))) if phase else 1
        suspects = set()
        while reste := [k for k in phase if results[k] is None]:
            seuls = bool(suspects) and set(reste) <= suspects  # ne restent que les suspects : un à la fois
            n = 1 if seuls else n_phase
            source.WORKERS = aides(n)
            lot = reste[:1] if seuls else [k for k in reste if k not in suspects]
            casse = False
            with concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("fork")) as ex:
                futs = {ex.submit(_un, fn, jobs[k], *args, k=k, en_cache=k in legers): k for k in lot}
                for fut in concurrent.futures.as_completed(futs):
                    k = futs[fut]
                    exc = fut.exception()
                    if isinstance(exc, concurrent.futures.process.BrokenProcessPool):
                        casse = True
                        continue
                    if exc:  # un document qui plante n'arrête pas les autres
                        print(f"{jobs[k]['id']} : échec · {type(exc).__name__}: {exc}", file=sys.stderr)
                    if isinstance(exc, TimeoutError):
                        ECHECS_RESSOURCES[jobs[k]["id"]] = f"construction plus longue que {duree_max(jobs[k], k in legers)} s"
                    results[k] = False if exc else fut.result()
                    fait = sum(r is not None for r in results)
                    sys.stderr.isatty() and print(f"\r[{fait}/{len(jobs)}] {jobs[k]['id']} ({time.time() - t0:.0f}s)\033[K",
                                                  end="" if fait < len(jobs) else "\n", file=sys.stderr, flush=True)
            if not casse:
                continue
            if seuls:
                print(f"{jobs[lot[0]]['id']} : échec · processus mort, seul en mémoire : mémoire insuffisante ou "
                      "plantage (dmesg)", file=sys.stderr)
                results[lot[0]] = False
                ECHECS_RESSOURCES[jobs[lot[0]]["id"]] = "processus tué, seul en mémoire (mémoire insuffisante ou plantage)"
                continue
            en_cours = {k for k in lot if results[k] is None and _ETATS[k] == 1} or {k for k in lot if results[k] is None}
            suspects |= en_cours
            print(f"processus mort pendant {', '.join(jobs[k]['id'] for k in sorted(en_cours))} (mémoire épuisée ou "
                  "plantage) : ils repasseront seuls à la fin, les autres reprennent")
    _ETATS = None
    return results


def _collection(tache):
    """La passe de collection (`rapprochements.passe`) et, si demandé, le paquet d'une collection."""
    root, col, entries, passe, paquet = tache
    lire = lambda e: verification.lire(os.path.join(root, "corpus", e["collection"], e["id"]))
    statuts = rapprochements.passe(entries, root, lire) if passe else {}
    if paquet:
        sortie.write_package(root, col, entries)
    return statuts


def collections(taches):
    """`_collection` pour chaque tâche, une collection par processus : elles ne dépendent pas les unes des
    autres. Résultats dans l'ordre des tâches."""
    if len(taches) <= 1:
        return [_collection(t) for t in taches]
    # Importé dans un processus forké après pymupdf et numpy, pyarrow y meurt (macOS, erreur de segmentation) :
    # on le charge avant le fork, les paquets (`sortie.write_package`) le trouvent déjà là.
    import pyarrow.parquet  # noqa: F401
    n = max(1, min(len(taches), processus_max(MO_DOCUMENT_EN_CACHE)))
    with concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("fork")) as ex:
        futs = [ex.submit(_collection, t) for t in taches]
        return [f.result() for f in futs]
