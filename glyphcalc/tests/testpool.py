"""Process-pool helpers shared by the GlyphCalc tests (``--jobs N`` / ``GLYPHCALC_JOBS``).

The heavy per-line loops (test_harfbuzz exhaustive, test_coverage observation, test_outline_decoder,
test_abort_safety, test_hb_versions per engine) can be sharded over worker processes. Rules:

* The default is ONE job: the loop runs in-process exactly as before. ``--jobs N`` on the command
  line wins over the ``GLYPHCALC_JOBS`` environment variable (run_all.sh --parallel sets it).
* Workers are started with the ``spawn`` method, so every worker imports the test module afresh and
  opens its own uharfbuzz font / shaper in its initializer: no HarfBuzz object crosses a process.
* Work is cut into CONTIGUOUS chunks and the results come back in chunk order (Pool.map), so a
  caller that concatenates them gets exactly the sequential order: same failures, same first-N
  examples, same report JSON (timing fields aside).
"""

import multiprocessing
import os

JOBS_ENVIRONMENT_VARIABLE = "GLYPHCALC_JOBS"
JOBS_OPTION = "--jobs"
JOBS_HELP = (f"worker processes for the per-line loop (default: ${JOBS_ENVIRONMENT_VARIABLE} or 1; "
             "results are merged in the sequential order)")
DEFAULT_JOBS = 1
START_METHOD = "spawn"
# More chunks than workers evens out lines of very different cost (a 2-digit sum vs a 169-digit product).
CHUNKS_PER_WORKER = 8


def add_jobs_argument(parser):
    """Add the ``--jobs N`` option to an argparse parser.

    Args:
        parser: argparse.ArgumentParser.
    """
    try:
        parser.add_argument(JOBS_OPTION, type=int, default=None, help=JOBS_HELP)
    except Exception as error:
        raise RuntimeError(f"add_jobs_argument failed: {error}") from error


def resolve_jobs(requested=None):
    """Return the worker count: ``requested`` if given, else $GLYPHCALC_JOBS, else 1 (never below 1).

    Args:
        requested: value of --jobs, or None.
    """
    try:
        if requested is None:
            requested = int(os.environ.get(JOBS_ENVIRONMENT_VARIABLE) or DEFAULT_JOBS)
        return max(1, int(requested))
    except Exception as error:
        raise RuntimeError(f"resolve_jobs({requested!r}) failed: {error}") from error


def split_chunks(items, jobs, chunks_per_worker=CHUNKS_PER_WORKER):
    """Cut a list into contiguous chunks (in order) for ``jobs`` workers; concatenating them gives ``items``.

    Args:
        items: list to cut.
        jobs: worker count.
        chunks_per_worker: chunks per worker (load balancing).
    """
    try:
        chunk_count = max(1, min(len(items), jobs * chunks_per_worker))
        bounds = [round(index * len(items) / chunk_count) for index in range(chunk_count + 1)]
        return [items[bounds[index]:bounds[index + 1]] for index in range(chunk_count)
                if bounds[index + 1] > bounds[index]]
    except Exception as error:
        raise RuntimeError(f"split_chunks failed: {error}") from error


def map_ordered(function, tasks, jobs, initializer=None, initializer_arguments=(), cost=None):
    """Return [function(task) for task in tasks], computed by ``jobs`` spawned workers, in task order.

    ``function`` and ``initializer`` must be module-level functions (picklable by reference). With one
    job (or one task) everything runs in this process, initializer first.

    Args:
        function: worker function of one task.
        tasks: list of picklable tasks.
        jobs: worker count.
        initializer: optional per-worker setup function (opens fonts, builds the oracle).
        initializer_arguments: tuple of picklable arguments for the initializer.
        cost: optional estimate of a task's cost; the costliest tasks are handed out first (so a
            long task does not start last and run alone), the results still come back in task order.
    """
    try:
        if jobs <= 1 or len(tasks) <= 1:
            if initializer is not None:
                initializer(*initializer_arguments)
            return [function(task) for task in tasks]
        order = list(range(len(tasks)))
        if cost is not None:
            order.sort(key=lambda task_index: -cost(tasks[task_index]))
        context = multiprocessing.get_context(START_METHOD)
        with context.Pool(processes=min(jobs, len(tasks)), initializer=initializer,
                          initargs=initializer_arguments) as pool:
            results_in_order = pool.map(function, [tasks[task_index] for task_index in order], chunksize=1)
        results = [None] * len(tasks)
        for task_index, result in zip(order, results_in_order):
            results[task_index] = result
        return results
    except Exception as error:
        raise RuntimeError(f"map_ordered({getattr(function, '__name__', function)}) failed: {error}") from error
