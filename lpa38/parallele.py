"""Construction de plusieurs documents en parallèle, bornée par la mémoire disponible."""

import concurrent.futures
import multiprocessing
import os
import signal
import sys
import time

from . import depot
from .parseur import source

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Durée maximale d'un document : au-delà, il est en échec et les autres continuent (un PDF de 7 pages a tourné
# sans fin dans la détection des tableaux). `LPA38_DUREE_MAX` impose une durée fixe, en secondes.
DUREE_MIN, DUREE_PAR_PAGE = 900, 10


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


def duree_max(job):
    if os.environ.get("LPA38_DUREE_MAX"):
        return int(os.environ["LPA38_DUREE_MAX"])
    try:
        import pymupdf
        pages = pymupdf.open(depot.source_path(ROOT, job["fichier_local"])).page_count
    except Exception:
        pages = 0
    return max(DUREE_MIN, DUREE_PAR_PAGE * pages)


def _trop_long(signum, frame):
    for aide in multiprocessing.active_children():  # ses aides : sinon la sortie du pool les attendrait
        aide.kill()
    raise TimeoutError("construction trop longue (LPA38_DUREE_MAX)")


def _un(fn, job, *args):
    """Un document, dans sa durée maximale, puis ce qu'il gardait par page quitte la mémoire du processus, qui
    en construira d'autres."""
    signal.signal(signal.SIGALRM, _trop_long)
    signal.alarm(duree_max(job))
    try:
        return fn(job, *args)
    finally:
        signal.alarm(0)
        source.oublier()


def en_cache(jobs):
    """Les indices des jobs dont les tableaux PyMuPDF sont en cache (`source.tableaux_en_cache`)."""
    return [k for k, j in enumerate(jobs) if source.tableaux_en_cache(depot.source_path(ROOT, j["fichier_local"]))]


def construire(fn, jobs, *args, t0=None, legers=()):
    """`fn(job, *args)` pour chaque job ; résultats dans l'ordre des jobs, `False` pour un document qui plante.
    `legers` : les indices des jobs dont les tableaux PyMuPDF sont en cache. Les autres passent d'abord, dans
    `processus_max()` processus de 2 Go avec leurs aides ; puis les légers, à 600 Mo chacun : un document sans
    cache ne ralentit plus tout le lot. Si le noyau tue un processus (mémoire épuisée), ce qui est fini est
    gardé et le reste de la phase repasse un document à la fois. La progression ne s'affiche que sur un terminal."""
    t0, results = t0 or time.time(), [None] * len(jobs)
    legers = set(legers)
    for phase, mo in (([k for k in range(len(jobs)) if k not in legers], MO_DOCUMENT),
                      ([k for k in range(len(jobs)) if k in legers], MO_DOCUMENT_EN_CACHE)):
        if not phase:
            continue
        n = max(1, min(len(phase), processus_max(mo)))
        source.WORKERS = aides(n)
        while reste := [k for k in phase if results[k] is None]:
            casse = None
            with concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("fork")) as ex:
                futs = {ex.submit(_un, fn, jobs[k], *args): k for k in reste}
                for fut in concurrent.futures.as_completed(futs):
                    k = futs[fut]
                    exc = fut.exception()
                    if isinstance(exc, concurrent.futures.process.BrokenProcessPool):
                        casse = casse or jobs[k]["id"]
                        continue
                    if exc:  # un document qui plante n'arrête pas les autres
                        print(f"{jobs[k]['id']} : échec · {type(exc).__name__}: {exc}", file=sys.stderr)
                    results[k] = False if exc else fut.result()
                    fait = sum(r is not None for r in results)
                    sys.stderr.isatty() and print(f"\r[{fait}/{len(jobs)}] {jobs[k]['id']} ({time.time() - t0:.0f}s)\033[K",
                                                  end="" if fait < len(jobs) else "\n", file=sys.stderr, flush=True)
            if casse and n == 1:
                sys.exit(f"build : processus mort pendant {casse}, seul en mémoire : mémoire insuffisante ou plantage (dmesg)")
            if casse:
                print(f"processus mort pendant {casse} (mémoire épuisée ou plantage) : {sum(results[k] is None for k in phase)} "
                      "document(s) repassent un à la fois")
                n, source.WORKERS = 1, aides(1)
    return results
