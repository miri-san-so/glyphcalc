# v4-infra: faster test_coverage, a memory guard that re-reads free RAM

Branch `v4-infra`, from `v4-merge80` 19596c7. Test infrastructure only: nothing in `glyphcalc/src/`, no checking logic changed.
Labels: MEASURED (run on this machine), ESTIMATE (argued). The machine was shared with other agents during every run
(load average 5 to 10 on 10 cores), so absolute times are noisy; each comparison below is old and new on the same machine, the same fonts and `--jobs 3`.

## 1. test_coverage.py

**Where the time went (MEASURED).** The old Regular run with `--jobs 3` took 5,091.8 s wall and 5,157.8 s of user CPU: almost nothing ran in parallel.
The pooled shaping of the 115,603 lines is a small part. The rest is `coverage_div.model_mappings`, the cell-level model of the division grid
(N = 20, K = 3, shared grid: 1,000 divisors, about 500,000 remainder windows, each phase computed for 10 digits and 2 phase kinds), run
**twice** in one process: once by `grid_lines` (the witness lines, inside `collect_lines`) and once by `div_claims` (the unreachable claims, after
the pool). Both calls build the identical result. B = 0 alone reaches 100,000 windows.

**Changes (`tests/coverage_div.py`, one line in `tests/test_coverage.py`).**
1. `model_mappings` caches its result per argument tuple (callers only read it): the second call is free (about 2x).
2. The per-divisor loop body moved unchanged into `record_divisor`. Divisors are independent (the slot-1 signature includes the divisor), so
   `model_mappings` cuts 0..999 into contiguous runs of about equal cost (weight = window count) and `testpool.map_ordered` runs them on `--jobs N` workers.
   The chunk results are merged in order: set unions, first witness wins. That is exactly the sequential result, witness order included.
3. `run_style` passes `--jobs` on with `coverage_div.set_model_jobs`. Without `--jobs` everything runs in-process as before.
4. The main process no longer holds the model's working set (window caches): peak memory footprint of the run 4.0 GB -> 144 MB (MEASURED, `/usr/bin/time -l`).

**Timings (`--jobs 3`, full run, MEASURED).**

| style | v3.4 recorded report | old code, merge80 fonts, rerun | new code | speedup vs rerun |
|---|---|---|---|---|
| Regular | 8,492.3 s (2 h 21 m) | 5,091.8 s | 1,175.3 s | 4.3x |
| Strict | 8,478.8 s | not rerun (time limit) | 953.1 s | 8.9x vs the v3.4 record (ESTIMATE of about 4x vs a rerun) |

The v3.4 figures were taken under heavier load, so the rerun is the fair baseline. Target (at least 2x): met.
Unit-level check on a small model (K = 2, N = 4..6, three flag combinations): 22 s -> 8 s with 3 workers (MEASURED).

**Identical output (MEASURED).**
- Regular: old code (base worktree at 19596c7) and new code, same fonts: `coverage-Regular.json` equal in every key but `seconds` (`json` load, `seconds` removed, `==` true and the re-dumped text byte-identical). `git diff` of the report against the tracked v3.4 report shows only the `seconds` line.
- Strict: the new report differs from the tracked report (written by the old code at v3.4; the Regular rerun shows that file is still what the old code writes on these fonts) only in the `seconds` line.
- `model_mappings` old vs new: `reachable` and `witnesses` equal, witnesses equal as ordered item lists, for (N, K, trim, shared, null_pass) = (5,2,T,F,F), (4,2,T,T,T), (6,2,F,F,F) with 3 workers (MEASURED).
- Both runs: 115,603 / 115,632 lines, 0 wrong, 0 aborted, 0 reachability failures.

## 2. run_parallel.py memory guard

**Problem.** `available_megabytes()` was read once, in `parse_arguments`; it capped the slot budget for the whole suite (RAM / 400 MB) and was the pool the
steps were charged against. A suite started beside heavy processes (v3.3 and v3.4 runs) got a budget of 1 and stayed there after memory freed.

**Change.** `MemoryGuard` (reader and clock injectable):
- re-reads the free RAM when `MEMORY_POLL_SECONDS` (2 s) have passed, so each scheduling pass sees a current number;
- a step starts only if the reading minus the estimates of steps started less than `MEMORY_RAMP_SECONDS` (30 s) ago (they are not at their peak yet) covers its estimate: the old safety is kept, and the first step still always starts;
- hysteresis: after a refusal, the step needs `MEMORY_HYSTERESIS_MEGABYTES` (400) more than its estimate, so a reading that wobbles around the threshold does not flap;
- the slot budget is now CPU count - 2 and no longer shrunk by the first reading; the guard holds steps back instead.

**Evidence (MEASURED).** `python3 tests/test_run_parallel_memory.py` (unittest, 5 tests, about 4 s): a fake reader and a fake clock check polling, refusal, idle start,
hysteresis band and ramp; one scheduler test runs five real 1-second steps with a reading that is low for 3 s and then high:
step starts at 0.0, 1.1, 2.1 s (one at a time while low), then two at 3.1 s when the reading rises. Under the old code all five would stay serial for the whole run.
`run_all.sh` was not run (not asked).
