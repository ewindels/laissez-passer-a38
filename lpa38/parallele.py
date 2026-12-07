"""Construction de plusieurs documents en parallèle, bornée par la mémoire disponible."""

import concurrent.futures
import multiprocessing
import sys
import time

from .parseur import source


def _un(fn, job, *args):
    """Un document, puis ce qu'il gardait par page quitte la mémoire du processus, qui en construira d'autres."""
    try:
        return fn(job, *args)
    finally:
        source.oublier()


def construire(fn, jobs, *args, t0=None):
    """`fn(job, *args)` pour chaque job, dans `source.processus_max()` processus au plus ; résultats dans
    l'ordre des jobs. Si le noyau tue un processus (mémoire épuisée), ce qui est fini est gardé et le reste
    repasse un document à la fois. La progression ne s'affiche que sur un terminal."""
    t0, results = t0 or time.time(), [None] * len(jobs)
    n = max(1, min(len(jobs), budget := source.processus_max()))
    source.WORKERS = max(1, budget // n)  # pages hors cache : les processus restants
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
            n, source.WORKERS = 1, 1
    return results
