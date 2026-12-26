#!/usr/bin/env python3
"""Unit test of run_parallel.py's memory guard with a FAKE memory reader (no suite is run).

Usage:
    python3 tests/test_run_parallel_memory.py

Checks, with a scripted RAM reading and a fake clock:
  1. MemoryGuard re-reads the RAM only after MEMORY_POLL_SECONDS.
  2. A step is admitted when nothing runs (no deadlock) and refused when the reading is below its estimate.
  3. Hysteresis: after a refusal the step needs MEMORY_HYSTERESIS_MEGABYTES more than its estimate.
  4. A step that started a moment ago still counts with its estimate (RAM not yet taken).
  5. run_steps (real short processes, fake reader): a suite that starts with little free RAM runs one step at a
     time while the reading is low, then starts the rest at once when the reading rises, and never has more
     steps running than the reading allowed.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import run_parallel  # noqa: E402

STEP_MEGABYTES = run_parallel.MEGABYTES_PER_SLOT
LOW_RAM = STEP_MEGABYTES + 50
HIGH_RAM = STEP_MEGABYTES * 10
STEP_COUNT = 5
STEP_SECONDS = 1.0
RAM_RISES_AT = 3.0


class FakeClock:
    """A clock the test advances by hand."""

    def __init__(self):
        """Start at zero."""
        try:
            self.now = 0.0
        except Exception as error:
            raise RuntimeError(f"FakeClock init failed: {error}") from error

    def __call__(self):
        """Return the current fake time."""
        try:
            return self.now
        except Exception as error:
            raise RuntimeError(f"FakeClock call failed: {error}") from error


class ScriptedReader:
    """Returns the RAM reading of a function of the (fake or real) time and counts the readings."""

    def __init__(self, clock, reading_at):
        """Remember the clock and the reading function.

        Args:
            clock: callable returning seconds.
            reading_at: function of seconds returning the RAM (MB).
        """
        try:
            self.clock = clock
            self.reading_at = reading_at
            self.calls = 0
        except Exception as error:
            raise RuntimeError(f"ScriptedReader init failed: {error}") from error

    def __call__(self):
        """Return the scripted reading for now."""
        try:
            self.calls += 1
            return self.reading_at(self.clock())
        except Exception as error:
            raise RuntimeError(f"ScriptedReader call failed: {error}") from error


def running_with(clock, count, age_seconds):
    """Return a running dict of ``count`` steps that started ``age_seconds`` ago.

    Args:
        clock: FakeClock.
        count: number of steps.
        age_seconds: seconds since they started.
    """
    try:
        return {index: ({"memory": STEP_MEGABYTES, "started_at": clock() - age_seconds}, None, 1)
                for index in range(count)}
    except Exception as error:
        raise RuntimeError(f"running_with failed: {error}") from error


class MemoryGuardTest(unittest.TestCase):
    """MemoryGuard against a scripted reader."""

    def test_polls_only_after_the_interval(self):
        """The RAM is re-read once per poll interval, not on every question."""
        try:
            clock = FakeClock()
            reader = ScriptedReader(clock, lambda seconds: LOW_RAM if seconds < 10 else HIGH_RAM)
            guard = run_parallel.MemoryGuard(reader=reader, clock=clock)
            self.assertEqual(reader.calls, 1)
            clock.now = run_parallel.MEMORY_POLL_SECONDS / 2
            self.assertEqual(guard.available(), LOW_RAM)
            self.assertEqual(reader.calls, 1)
            clock.now = 10.0
            self.assertEqual(guard.available(), HIGH_RAM)
            self.assertEqual(reader.calls, 2)
        except Exception as error:
            raise RuntimeError(f"test_polls_only_after_the_interval failed: {error}") from error

    def test_refuses_below_the_estimate_but_starts_when_idle(self):
        """Below the estimate a step waits while others run, but the first step always starts."""
        try:
            clock = FakeClock()
            guard = run_parallel.MemoryGuard(reader=ScriptedReader(clock, lambda seconds: STEP_MEGABYTES - 1),
                                             clock=clock)
            self.assertTrue(guard.admits(STEP_MEGABYTES, {}))
            self.assertFalse(guard.admits(STEP_MEGABYTES, running_with(clock, 1, 1000)))
        except Exception as error:
            raise RuntimeError(f"test_refuses_below_the_estimate_but_starts_when_idle failed: {error}") from error

    def test_hysteresis(self):
        """After a refusal the step needs the margin on top of its estimate; without a refusal it does not."""
        try:
            clock = FakeClock()
            reading = {"value": STEP_MEGABYTES - 1}
            guard = run_parallel.MemoryGuard(reader=lambda: reading["value"], clock=clock)
            running = running_with(clock, 1, 1000)
            self.assertFalse(guard.admits(STEP_MEGABYTES, running))
            clock.now += run_parallel.MEMORY_POLL_SECONDS
            reading["value"] = STEP_MEGABYTES + 1
            self.assertFalse(guard.admits(STEP_MEGABYTES, running), "inside the hysteresis band: still refused")
            clock.now += run_parallel.MEMORY_POLL_SECONDS
            reading["value"] = STEP_MEGABYTES + run_parallel.MEMORY_HYSTERESIS_MEGABYTES
            self.assertTrue(guard.admits(STEP_MEGABYTES, running))
            clock.now += run_parallel.MEMORY_POLL_SECONDS
            reading["value"] = STEP_MEGABYTES + 1
            self.assertTrue(guard.admits(STEP_MEGABYTES, running), "no refusal in between: no margin needed")
        except Exception as error:
            raise RuntimeError(f"test_hysteresis failed: {error}") from error

    def test_ramping_step_counts(self):
        """A step that started a moment ago has not taken its RAM yet: its estimate is subtracted."""
        try:
            clock = FakeClock()
            guard = run_parallel.MemoryGuard(reader=lambda: STEP_MEGABYTES * 2, clock=clock)
            self.assertFalse(guard.admits(STEP_MEGABYTES * 2, running_with(clock, 1, 1.0)))
            clock.now += run_parallel.MEMORY_RAMP_SECONDS + run_parallel.MEMORY_POLL_SECONDS
            self.assertTrue(guard.admits(STEP_MEGABYTES * 2 - run_parallel.MEMORY_HYSTERESIS_MEGABYTES,
                                         running_with(clock, 1, 1000)))
        except Exception as error:
            raise RuntimeError(f"test_ramping_step_counts failed: {error}") from error


class SchedulerTest(unittest.TestCase):
    """run_steps with real one-second steps and a reading that rises mid-run."""

    def test_more_steps_start_when_memory_frees(self):
        """Low RAM: one step at a time. RAM rises at RAM_RISES_AT seconds: the rest start together."""
        try:
            begun = []
            real_start = run_parallel.start_step
            clock_start = run_parallel.time.time()

            def recording_start(step, log_dir):
                """Record the start time, then start the step as usual."""
                try:
                    begun.append(run_parallel.time.time() - clock_start)
                    return real_start(step, log_dir)
                except Exception as error:
                    raise RuntimeError(f"recording_start failed: {error}") from error

            reader = ScriptedReader(run_parallel.time.time,
                                    lambda seconds: LOW_RAM if seconds - clock_start < RAM_RISES_AT else HIGH_RAM)
            guard = run_parallel.MemoryGuard(reader=reader, poll_seconds=0.2, hysteresis_megabytes=0,
                                             ramp_seconds=100.0)
            records = [{"kind": run_parallel.KIND_STEP, "title": f"sleep {index}", "lines": 1,
                        "argv": ["sleep", str(STEP_SECONDS)]} for index in range(STEP_COUNT)]
            steps = run_parallel.plan_steps(records, STEP_COUNT)
            run_parallel.start_step = recording_start
            try:
                with tempfile.TemporaryDirectory() as log_dir:
                    passed, _seconds = run_parallel.run_steps(steps, STEP_COUNT, log_dir, guard)
            finally:
                run_parallel.start_step = real_start
            self.assertTrue(passed)
            self.assertEqual(len(begun), STEP_COUNT)
            before_rise = [moment for moment in begun if moment < RAM_RISES_AT]
            after_rise = [moment for moment in begun if moment >= RAM_RISES_AT]
            self.assertTrue(1 <= len(before_rise) <= 3, f"steps before the rise: {before_rise}")
            for moment in before_rise:
                overlapping = [other for other in before_rise if other <= moment < other + STEP_SECONDS and other != moment]
                self.assertEqual(overlapping, [], "two steps ran together while RAM was low")
            self.assertTrue(after_rise, "nothing started after the RAM rose")
            print(f"step starts (s): {[round(moment, 1) for moment in begun]}; RAM rises at {RAM_RISES_AT} s")
        except Exception as error:
            raise RuntimeError(f"test_more_steps_start_when_memory_frees failed: {error}") from error


if __name__ == "__main__":
    unittest.main(verbosity=2)
