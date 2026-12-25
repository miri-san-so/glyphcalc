#!/usr/bin/env python3
"""Run the steps queued by ``run_all.sh --parallel`` concurrently, then print them in their original order.

Usage (run_all.sh does this after the build step):
    python3 tests/run_parallel.py MANIFEST LOG_DIR [--jobs N]

MANIFEST holds NUL-separated records written by run_all.sh's step() and note(): a step is
TITLE, LINES, ARGC, ARGV...; a note is TEXT, "-", "0". Each step runs with its output in its own
log under LOG_DIR. When every step has finished, the steps are printed in the original order
exactly as the sequential run prints them ("== TITLE", then the last LINES lines of the log), plus a
timing table. Fail-fast as in the sequential run: the first failing step stops the run (running steps
are terminated, no new one starts), its full log is printed with "FAILED: TITLE" and the exit status is 1.

Scheduling:
* N worker slots (default: CPU count - 2). A step holds its slots while it runs; the total held never
  exceeds N, so the machine is not oversubscribed.
* Sharded steps (test_harfbuzz, test_coverage, test_outline_decoder, test_abort_safety, test_hb_versions)
  take up to N/2 slots (at least 2) and run with GLYPHCALC_JOBS set to the slots they got;
  test_abort_engines keeps its own internal pool and holds as many slots as it has workers (--jobs,
  default 6). Every other step is light: one process, GLYPHCALC_JOBS=1. Two light steps may run beside
  the budget (on the two cores left out of the default N, so at most CPU count processes are busy);
  more take a free budget slot. The best waiting pooled step keeps its claim: no smaller step overtakes
  it on the budget.
* Steps that share state run in ONE lane, one after the other, in their original order: every step
  that launches Chrome (browsers, PDF text layer, live typing), the OTS steps (one output file),
  the CoreText users (canary and CoreText compile build/ctbatch on demand), and the structural
  invariants before the HarfBuzz version matrix (it reads hb-versions.json for context).
* Among the steps that can start, the one with the longest estimated remaining lane goes first.
* Memory guard: the default N is also capped by the available RAM (MEGABYTES_PER_SLOT per slot), and a
  step starts only if its estimated peak (MEMORY_MEGABYTES; per slot for pools) fits in the RAM that the
  running steps leave free. The RAM is NOT read once: MemoryGuard re-reads it every MEMORY_POLL_SECONDS while
  the scheduler runs, so a suite started beside heavy processes starts more steps as soon as they free memory
  (and a step that did not fit starts only once MEMORY_HYSTERESIS_MEGABYTES more than it needs are free, so
  the reading does not make it flap). A step started less than MEMORY_RAMP_SECONDS ago has not reached its
  peak, so its estimate still counts against the reading. measure_sanitizer_budget compiles fonts with up to 100 aliased lookup lists
  (about 1.5 GB at 50 copies, more at 100), so the two budget steps run together only when there is room.
  A step always starts when nothing else runs (no deadlock on a small machine).
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(TESTS_DIR)
JOBS_ENVIRONMENT_VARIABLE = "GLYPHCALC_JOBS"
RECORD_SEPARATOR = "\0"
NOTE_MARKER = "-"
FAILED_PREFIX = "FAILED: "
POLL_SECONDS = 0.2
TERMINATE_GRACE_SECONDS = 5
RESERVED_CORES = 2
TIMINGS_FILE = "timings.json"
STATUS_PASSED = "passed"
STATUS_FAILED = "failed"
STATUS_STOPPED = "stopped"
STATUS_NOT_RUN = "not run"
KIND_STEP = "step"
KIND_NOTE = "note"
LANE_CHROME = "chrome"
LANE_OTS = "ots"
LANE_CORETEXT = "coretext"
LANE_HB_VERSIONS_REPORT = "hb-versions-report"
SCRIPT_HARFBUZZ = "tests/test_harfbuzz.py"
SCRIPT_COVERAGE = "tests/test_coverage.py"
SCRIPT_OUTLINE = "tests/test_outline_decoder.py"
SCRIPT_ABORT_SAFETY = "tests/test_abort_safety.py"
SCRIPT_HB_VERSIONS = "tests/test_hb_versions.py"
SCRIPT_ABORT_ENGINES = "tests/test_abort_engines.py"
SCRIPT_INVARIANTS = "tests/test_invariants.py"
SCRIPT_CANARY = "tests/test_canary.py"
SCRIPT_CORETEXT = "tests/test_coretext.py"
SCRIPT_BROWSERS = "tests/browser/run_browsers.py"
SCRIPT_PDF_TEXT = "tests/test_pdf_text.py"
SCRIPT_LIVE_TYPING = "tests/browser/live_typing.py"
SCRIPT_SANITIZER = "tests/measure_sanitizer_budget.py"
MODULE_OTS = "ots"
SHARDED_SCRIPTS = (SCRIPT_HARFBUZZ, SCRIPT_COVERAGE, SCRIPT_OUTLINE, SCRIPT_ABORT_SAFETY, SCRIPT_HB_VERSIONS)
ABORT_ENGINES_DEFAULT_JOBS = 6
JOBS_FLAG = "--jobs"
LANES = {
    SCRIPT_BROWSERS: LANE_CHROME, SCRIPT_PDF_TEXT: LANE_CHROME, SCRIPT_LIVE_TYPING: LANE_CHROME,
    MODULE_OTS: LANE_OTS,
    SCRIPT_CANARY: LANE_CORETEXT, SCRIPT_CORETEXT: LANE_CORETEXT,
    SCRIPT_INVARIANTS: LANE_HB_VERSIONS_REPORT, SCRIPT_HB_VERSIONS: LANE_HB_VERSIONS_REPORT,
}
# Rough single-process seconds per step (sequential run of 2026-12-23, loaded machine): only used to
# decide which ready step starts first, never for correctness.
ESTIMATED_SECONDS = {
    SCRIPT_HARFBUZZ: 230, SCRIPT_COVERAGE: 290, SCRIPT_OUTLINE: 210, SCRIPT_ABORT_SAFETY: 290,
    SCRIPT_HB_VERSIONS: 313, SCRIPT_ABORT_ENGINES: 300, SCRIPT_INVARIANTS: 6, SCRIPT_CANARY: 41,
    SCRIPT_CORETEXT: 25, SCRIPT_BROWSERS: 50, SCRIPT_PDF_TEXT: 40, SCRIPT_LIVE_TYPING: 85,
    SCRIPT_SANITIZER: 250, MODULE_OTS: 1,
}
DEFAULT_ESTIMATED_SECONDS = 30
# Peak resident memory per step (MB), measured on 2026-12-23: a uharfbuzz/fontTools worker stays well below
# MEGABYTES_PER_SLOT; the sanitizer probe at 50 aliases peaked at 1.56 GB.
MEGABYTES_PER_SLOT = 400
MEMORY_MEGABYTES = {SCRIPT_SANITIZER: 3200, SCRIPT_BROWSERS: 1500, SCRIPT_PDF_TEXT: 1500, SCRIPT_LIVE_TYPING: 1500}
MEGABYTE = 1024 * 1024
VM_STAT_COMMAND = "vm_stat"
VM_STAT_AVAILABLE_FIELDS = ("Pages free", "Pages inactive", "Pages speculative", "Pages purgeable")
VM_STAT_PAGE_SIZE_PATTERN = r"page size of (\d+) bytes"
MEMINFO_PATH = "/proc/meminfo"
MEMINFO_AVAILABLE_FIELD = "MemAvailable:"
KILOBYTE = 1024
LIGHT_RESERVE = RESERVED_CORES
# Memory guard polling (the RAM is re-read while the scheduler runs): seconds between two readings, the extra MB
# a step that was refused must see free before it starts (hysteresis), and the seconds a started step is still
# assumed to be growing towards its estimated peak.
MEMORY_POLL_SECONDS = 2.0
MEMORY_HYSTERESIS_MEGABYTES = 400
MEMORY_RAMP_SECONDS = 30.0
MIN_SHARD_SLOTS = 2


def available_megabytes():
    """Return the RAM (MB) available to new processes now: free + inactive + speculative + purgeable pages on
    macOS (vm_stat), MemAvailable on Linux, else half of the physical memory.
    """
    try:
        try:
            completed = subprocess.run([VM_STAT_COMMAND], capture_output=True, text=True, check=True)
            page_size = int(re.search(VM_STAT_PAGE_SIZE_PATTERN, completed.stdout).group(1))
            pages = 0
            for line in completed.stdout.splitlines():
                field, _, value = line.partition(":")
                if field.strip() in VM_STAT_AVAILABLE_FIELDS:
                    pages += int(value.strip().rstrip("."))
            return pages * page_size // MEGABYTE
        except (OSError, subprocess.CalledProcessError, AttributeError):
            pass
        if os.path.exists(MEMINFO_PATH):
            with open(MEMINFO_PATH, encoding="utf-8") as meminfo_file:
                for line in meminfo_file:
                    if line.startswith(MEMINFO_AVAILABLE_FIELD):
                        return int(line.split()[1]) * KILOBYTE // MEGABYTE
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // MEGABYTE // 2
    except Exception as error:
        raise RuntimeError(f"available_megabytes failed: {error}") from error


def memory_of(step, granted):
    """Return the estimated peak memory (MB) of a step running with ``granted`` slots.

    Args:
        step: planned step record.
        granted: slots the step gets.
    """
    try:
        if step["script"] in MEMORY_MEGABYTES:
            return MEMORY_MEGABYTES[step["script"]]
        return MEGABYTES_PER_SLOT * max(1, granted)
    except Exception as error:
        raise RuntimeError(f"memory_of failed: {error}") from error


class MemoryGuard:
    """Decides whether a step fits in the RAM that is free now; the reading is refreshed while the suite runs.

    The reader is injectable (a fake one drives tests/test_run_parallel_memory.py).
    """

    def __init__(self, reader=None, clock=None, poll_seconds=MEMORY_POLL_SECONDS,
                 hysteresis_megabytes=MEMORY_HYSTERESIS_MEGABYTES, ramp_seconds=MEMORY_RAMP_SECONDS):
        """Create the guard and take the first reading.

        Args:
            reader: callable returning the available RAM in MB (default: available_megabytes).
            clock: callable returning seconds (default: time.time).
            poll_seconds: minimum seconds between two readings.
            hysteresis_megabytes: extra MB a previously refused step needs before it may start.
            ramp_seconds: seconds a started step's estimate still counts on top of the reading.
        """
        try:
            self.reader = reader or available_megabytes
            self.clock = clock or time.time
            self.poll_seconds = poll_seconds
            self.hysteresis_megabytes = hysteresis_megabytes
            self.ramp_seconds = ramp_seconds
            self.refused = False
            self.reading = self.reader()
            self.read_at = self.clock()
            self.initial = self.reading
        except Exception as error:
            raise RuntimeError(f"MemoryGuard init failed: {error}") from error

    def available(self):
        """Return the last reading, re-reading the RAM first if poll_seconds have passed."""
        try:
            now = self.clock()
            if now - self.read_at >= self.poll_seconds:
                self.reading = self.reader()
                self.read_at = now
            return self.reading
        except Exception as error:
            raise RuntimeError(f"MemoryGuard.available failed: {error}") from error

    def free(self, running):
        """Return the RAM (MB) left for a new step: the reading minus the estimates of steps still ramping up.

        Args:
            running: the scheduler's running dict (step, process, held); a step records "memory" and "started_at".
        """
        try:
            now = self.clock()
            ramping = sum(step["memory"] for step, _process, _held in running.values()
                          if now - step["started_at"] < self.ramp_seconds)
            return self.available() - ramping
        except Exception as error:
            raise RuntimeError(f"MemoryGuard.free failed: {error}") from error

    def admits(self, needed, running):
        """Return True if a step needing ``needed`` MB may start now. Nothing running: always (no deadlock).

        A refusal is remembered: the next start then needs hysteresis_megabytes more than the step needs.

        Args:
            needed: the step's estimated peak (MB).
            running: the scheduler's running dict.
        """
        try:
            if not running:
                self.refused = False
                return True
            margin = self.hysteresis_megabytes if self.refused else 0
            fits = self.free(running) >= needed + margin
            self.refused = not fits
            return fits
        except Exception as error:
            raise RuntimeError(f"MemoryGuard.admits failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("manifest", help="NUL-separated step records written by run_all.sh")
        parser.add_argument("log_dir", help="directory for one log per step")
        parser.add_argument(JOBS_FLAG, type=int, default=None,
                            help=f"worker slots for all steps together (default: CPU count - {RESERVED_CORES}; "
                                 f"the memory guard holds steps back while RAM / {MEGABYTES_PER_SLOT} MB is short)")
        arguments = parser.parse_args(argv)
        arguments.memory = available_megabytes()
        if arguments.jobs is None:
            by_cpu = max(1, (os.cpu_count() or 1) - RESERVED_CORES)
            by_memory = max(1, arguments.memory // MEGABYTES_PER_SLOT)
            # The RAM is re-read while scheduling (MemoryGuard), so it no longer shrinks the slot budget for good.
            arguments.jobs = by_cpu
            print(f"-- parallel: {arguments.jobs} worker slots (CPU allows {by_cpu}; {arguments.memory} MB available "
                  f"RAM now allows {by_memory}, re-read every {MEMORY_POLL_SECONDS:g} s by the memory guard)",
                  file=sys.stderr, flush=True)
        arguments.jobs = max(1, arguments.jobs)
        return arguments
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def read_manifest(manifest_path):
    """Return the queued records in order: dicts with kind KIND_NOTE (text) or KIND_STEP (title, lines, argv).

    Args:
        manifest_path: path of the NUL-separated manifest.
    """
    try:
        with open(manifest_path, encoding="utf-8") as manifest_file:
            fields = manifest_file.read().split(RECORD_SEPARATOR)
        if fields and fields[-1] == "":
            fields.pop()
        records, position = [], 0
        while position < len(fields):
            title, lines, argument_count = fields[position], fields[position + 1], int(fields[position + 2])
            command = fields[position + 3:position + 3 + argument_count]
            position += 3 + argument_count
            if lines == NOTE_MARKER and not command:
                records.append({"kind": KIND_NOTE, "text": title})
            else:
                records.append({"kind": KIND_STEP, "title": title, "lines": int(lines), "argv": command})
        return records
    except Exception as error:
        raise RuntimeError(f"read_manifest({manifest_path}) failed: {error}") from error


def script_of(command):
    """Return the script (relative to glyphcalc/) or module a step command runs, e.g. tests/test_harfbuzz.py or ots.

    Args:
        command: argv of the step.
    """
    try:
        for index, argument in enumerate(command):
            if argument == "-m" and index + 1 < len(command):
                return command[index + 1]
            if argument.endswith(".py"):
                return os.path.normpath(argument)
        return command[0] if command else ""
    except Exception as error:
        raise RuntimeError(f"script_of({command}) failed: {error}") from error


def slots_of(script, command, budget, shard_slots):
    """Return how many worker slots a step holds while it runs.

    Args:
        script: script_of(command).
        command: argv of the step.
        budget: total slots.
        shard_slots: slots of a sharded step.
    """
    try:
        if script in SHARDED_SCRIPTS:
            return shard_slots
        if script == SCRIPT_ABORT_ENGINES:
            jobs = ABORT_ENGINES_DEFAULT_JOBS
            for index, argument in enumerate(command):
                if argument == JOBS_FLAG and index + 1 < len(command):
                    jobs = int(command[index + 1])
                elif argument.startswith(JOBS_FLAG + "="):
                    jobs = int(argument.split("=", 1)[1])
            return max(1, min(budget, jobs))
        return 1
    except Exception as error:
        raise RuntimeError(f"slots_of({script}) failed: {error}") from error


def plan_steps(records, budget):
    """Annotate every step record with its script, lane, slots, log name and scheduling priority.

    Args:
        records: from read_manifest.
        budget: total worker slots.
    """
    try:
        shard_slots = max(1, budget // 2)
        steps = [record for record in records if record["kind"] == KIND_STEP]
        for index, step in enumerate(steps):
            step["index"] = index
            step["script"] = script_of(step["argv"])
            step["lane"] = LANES.get(step["script"], f"own-{index}")
            step["slots"] = slots_of(step["script"], step["argv"], budget, shard_slots)
            step["estimate"] = ESTIMATED_SECONDS.get(step["script"], DEFAULT_ESTIMATED_SECONDS)
            step["log"] = f"step-{index:02d}.log"
            step["status"] = STATUS_NOT_RUN
        # Priority: the step's own estimate plus everything queued after it in the same lane.
        for step in steps:
            step["priority"] = sum(other["estimate"] for other in steps
                                   if other["lane"] == step["lane"] and other["index"] >= step["index"])
        return steps
    except Exception as error:
        raise RuntimeError(f"plan_steps failed: {error}") from error


def start_step(step, log_dir):
    """Start one step in its own process group with its output going to its log; return the Popen.

    Args:
        step: planned step record.
        log_dir: log directory.
    """
    try:
        environment = dict(os.environ)
        environment[JOBS_ENVIRONMENT_VARIABLE] = str(step["granted"] if step["script"] in SHARDED_SCRIPTS else 1)
        log_file = open(os.path.join(log_dir, step["log"]), "w", encoding="utf-8")
        try:
            return subprocess.Popen(step["argv"], cwd=PROJECT_DIR, stdout=log_file, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, env=environment, start_new_session=True)
        finally:
            log_file.close()
    except Exception as error:
        raise RuntimeError(f"start_step({step['title']}) failed: {error}") from error


def stop_process(process):
    """Terminate a step's whole process group (browsers, pool workers), then kill it if it lingers.

    Args:
        process: Popen of the step.
    """
    try:
        if process.poll() is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=TERMINATE_GRACE_SECONDS)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
    except Exception as error:
        raise RuntimeError(f"stop_process({process.pid}) failed: {error}") from error


def is_light(step):
    """Return True for a one-slot step (no worker pool of its own).

    Args:
        step: planned step record.
    """
    try:
        return step["script"] not in SHARDED_SCRIPTS and step["slots"] == 1
    except Exception as error:
        raise RuntimeError(f"is_light failed: {error}") from error


def grant_slots(step, free_slots, budget, reserve_running, heavy_blocked):
    """Return (slots the step may use, slots it takes from the budget) for a ready step; (0, 0): it must wait.

    Light (one-slot) steps first use the reserve: LIGHT_RESERVE steps may run beside the budget (the cores
    left out of N), so the lanes of light steps keep moving while the pools hold the budget. Beyond that a
    light step takes a free budget slot, unless a higher-priority pooled step is waiting for slots.
    Sharded steps take up to their share, at least MIN_SHARD_SLOTS (GLYPHCALC_JOBS is set to the grant).
    Fixed pools (test_abort_engines) take exactly their worker count (capped at the budget).

    Args:
        step: planned step record.
        free_slots: budget slots not held by running steps.
        budget: total worker slots.
        reserve_running: light steps running on the reserve.
        heavy_blocked: True if a higher-priority pooled step is waiting for slots.
    """
    try:
        if is_light(step):
            if reserve_running < LIGHT_RESERVE:
                return 1, 0
            return (1, 1) if free_slots >= 1 and not heavy_blocked else (0, 0)
        if heavy_blocked:
            return 0, 0
        if step["script"] in SHARDED_SCRIPTS:
            minimum = min(step["slots"], MIN_SHARD_SLOTS)
            granted = min(step["slots"], free_slots) if free_slots >= minimum else 0
            return granted, granted
        needed = min(step["slots"], budget)
        return (needed, needed) if needed <= free_slots else (0, 0)
    except Exception as error:
        raise RuntimeError(f"grant_slots failed: {error}") from error


def run_steps(steps, budget, log_dir, guard):
    """Run the steps under the slot budget, memory guard and lane rules; return True if every step passed.

    Args:
        steps: from plan_steps.
        budget: total worker slots.
        log_dir: log directory.
        guard: MemoryGuard (re-reads the available RAM while the steps run).
    """
    try:
        started_at = time.time()
        running = {}
        busy_lanes = set()
        free_slots = budget
        failed = False
        pending = list(steps)
        while pending or running:
            if not failed:
                heavy_blocked = False
                for step in sorted(pending, key=lambda candidate: (-candidate["priority"], candidate["index"])):
                    lane_head = min(other["index"] for other in pending if other["lane"] == step["lane"])
                    if step["lane"] in busy_lanes or step["index"] != lane_head:
                        continue
                    reserve_running = sum(1 for _other, _process, held in running.values() if held == 0)
                    granted, held = grant_slots(step, free_slots, budget, reserve_running, heavy_blocked)
                    if granted and not guard.admits(memory_of(step, granted), running):
                        granted = 0
                    if not granted:
                        # The best waiting heavy step keeps its claim: nothing smaller overtakes it on the budget.
                        heavy_blocked = heavy_blocked or not is_light(step)
                        continue
                    step["granted"] = granted
                    step["start"] = time.time() - started_at
                    step["started_at"] = time.time()
                    step["memory"] = memory_of(step, granted)
                    running[step["index"]] = (step, start_step(step, log_dir), held)
                    busy_lanes.add(step["lane"])
                    free_slots -= held
                    pending.remove(step)
                    print(f"[{step['start']:6.0f}s] start {step['title']} ({granted} slot{'s' if granted > 1 else ''})",
                          file=sys.stderr, flush=True)
            elif pending:
                pending.clear()
            time.sleep(POLL_SECONDS)
            for index, (step, process, held) in list(running.items()):
                return_code = process.poll()
                if return_code is None:
                    continue
                step["seconds"] = round(time.time() - started_at - step["start"], 1)
                step["status"] = STATUS_PASSED if return_code == 0 else (STATUS_STOPPED if failed else STATUS_FAILED)
                del running[index]
                busy_lanes.discard(step["lane"])
                free_slots += held
                print(f"[{time.time() - started_at:6.0f}s] {step['status']:6s} {step['title']} ({step['seconds']} s)",
                      file=sys.stderr, flush=True)
                if step["status"] == STATUS_FAILED and not failed:
                    failed = True
                    for other_step, other_process, _held in running.values():
                        stop_process(other_process)
                        other_step["status"] = STATUS_STOPPED
        return not failed, round(time.time() - started_at, 1)
    except Exception as error:
        raise RuntimeError(f"run_steps failed: {error}") from error


def tail_lines(path, count):
    """Return the last ``count`` lines of a log file (like tail -n).

    Args:
        path: log path.
        count: number of lines.
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as log_file:
            lines = log_file.read().splitlines()
        return lines[-count:] if count > 0 else []
    except Exception as error:
        raise RuntimeError(f"tail_lines({path}) failed: {error}") from error


def print_results(records, log_dir):
    """Print notes and steps in the original order as the sequential run does; return the failed step or None.

    Args:
        records: from read_manifest, steps annotated by plan_steps / run_steps.
        log_dir: log directory.
    """
    try:
        for record in records:
            if record["kind"] == KIND_NOTE:
                print(record["text"])
                continue
            if record["status"] == STATUS_FAILED:
                print(f"== {record['title']}")
                with open(os.path.join(log_dir, record["log"]), encoding="utf-8", errors="replace") as log_file:
                    sys.stdout.write(log_file.read())
                print(f"{FAILED_PREFIX}{record['title']}")
                return record
            if record["status"] != STATUS_PASSED:
                continue
            print(f"== {record['title']}")
            for line in tail_lines(os.path.join(log_dir, record["log"]), record["lines"]):
                print(line)
            print(f"-- step seconds: {record['seconds']:.0f}")
        return None
    except Exception as error:
        raise RuntimeError(f"print_results failed: {error}") from error


def print_timings(steps, wall_seconds, budget, log_dir):
    """Print the per-step timing table and write it to LOG_DIR/timings.json.

    Args:
        steps: annotated steps.
        wall_seconds: wall time of all steps.
        budget: total worker slots.
        log_dir: log directory.
    """
    try:
        print(f"-- parallel: {len(steps)} steps in {wall_seconds:.0f} s wall with {budget} worker slots "
              f"(logs in {log_dir})")
        for step in sorted(steps, key=lambda item: item.get("start", float("inf"))):
            if "start" not in step:
                continue
            print(f"   {step['start']:6.0f}s +{step.get('seconds', 0):6.1f}s  {step['granted']} slot(s)  "
                  f"{step['status']:7s} {step['title']}")
        with open(os.path.join(log_dir, TIMINGS_FILE), "w", encoding="utf-8") as timings_file:
            json.dump({"wall_seconds": wall_seconds, "slots": budget,
                       "steps": [{key: step.get(key) for key in ("title", "argv", "lane", "granted", "start", "seconds",
                                                                  "status")} for step in steps]},
                      timings_file, indent=1)
    except Exception as error:
        raise RuntimeError(f"print_timings failed: {error}") from error


def main(argv=None):
    """Run the queued steps; return the exit status (0 all passed, 1 a step failed).

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        os.makedirs(arguments.log_dir, exist_ok=True)
        records = read_manifest(arguments.manifest)
        steps = plan_steps(records, arguments.jobs)
        all_passed, wall_seconds = run_steps(steps, arguments.jobs, arguments.log_dir, MemoryGuard())
        failed_step = print_results(records, arguments.log_dir)
        print_timings(steps, wall_seconds, arguments.jobs, arguments.log_dir)
        return 0 if all_passed and failed_step is None else 1
    except Exception as error:
        raise RuntimeError(f"run_parallel main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
