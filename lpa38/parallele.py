"""Construction de plusieurs documents en parallèle, bornée par la mémoire disponible."""

import concurrent.futures
import multiprocessing
import os
import sys
import time

from .parseur import source


# Mesuré : un document construit occupe jusqu'à ~1,6 Go ; une aide qui calcule ses pages hors cache,
# ~300 Mo à elle (le reste est partagé avec le document, qui attend pendant ce temps, encore léger).
MO_DOCUMENT, MO_AIDE = 2000, 400


def processus_max():
    """Documents construits à la fois : les cœurs, bornés par la mémoire disponible (au-delà, le noyau
    tue un processus). `LPA38_PROCESSUS` impose le nombre."""
    if os.environ.get("LPA38_PROCESSUS"):
        return max(1, int(os.environ["LPA38_PROCESSUS"]))
    try:
        with open("/proc/meminfo") as f:
            ko = int(next(l for l in f if l.startswith("MemAvailable:")).split()[1])
    except (OSError, ValueError, StopIteration):
        return os.cpu_count() or 1
    return max(1, min(os.cpu_count() or 1, ko // 1024 // MO_DOCUMENT))


def aides(n):
    """Aides par document pour ses pages hors cache : les cœurs restants, dans la mémoire réservée au document."""
    return max(1, min((os.cpu_count() or 1) // n, MO_DOCUMENT // MO_AIDE))


def _un(fn, job, *args):
    """Un document, puis ce qu'il gardait par page quitte la mémoire du processus, qui en construira d'autres."""
    try:
        return fn(job, *args)
    finally:
        source.oublier()


def construire(fn, jobs, *args, t0=None):
    """`fn(job, *args)` pour chaque job, dans `processus_max()` processus au plus ; résultats dans
    l'ordre des jobs. Si le noyau tue un processus (mémoire épuisée), ce qui est fini est gardé et le reste
    repasse un document à la fois. La progression ne s'affiche que sur un terminal."""
    t0, results = t0 or time.time(), [None] * len(jobs)
    n = max(1, min(len(jobs), processus_max()))
    source.WORKERS = aides(n)
    while reste := [k for k, r in enumerate(results) if r is None]:
        casse = None
        with concurrent.futures.ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("fork")) as ex:
            futs = {ex.submit(_un, fn, jobs[k], *args): k for k in reste}
            for fut in concurrent.futures.as_completed(futs):
                k = futs[fut]
                if isinstance(fut.exception(), concurrent.futures.process.BrokenProcessPool):
                    casse = casse or jobs[k]["id"]
                    continue
                results[k] = fut.result()
                fait = sum(r is not None for r in results)
                sys.stderr.isatty() and print(f"\r[{fait}/{len(jobs)}] {jobs[k]['id']} ({time.time() - t0:.0f}s)\033[K",
                                              end="" if fait < len(jobs) else "\n", file=sys.stderr, flush=True)
        if casse and n == 1:
            sys.exit(f"build : processus tué pendant {casse}, seul en mémoire (dmesg) ; mémoire insuffisante")
        if casse:
            print(f"mémoire épuisée pendant {casse} : {sum(r is None for r in results)} document(s) "
                  "repassent un à la fois")
            n, source.WORKERS = 1, aides(1)
    return results
