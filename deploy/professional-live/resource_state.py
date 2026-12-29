"""How much room this computer still has, in three steps that do not flicker (MASTER-18).

``normal``    everything that is permitted may be used.
``saving``    the pages draw less often and leave decoration out. Nothing else changes.
``critical``  no new heavy analysis; the experimental models are ended in order. Monitoring, the
              eight rules, the alerts and the records go on.

Three things are looked at together: free physical memory, what Windows can still commit (memory
and page file), and how full the memory limit of this application's own processes is. The last one
matters because all of them share it: when it is full, the server and the web server fail together,
however much memory the computer has.

A worse step is taken after two readings in a row, a better one only after a quiet half minute with
a margin on top. ``over`` says that the application has to close safely: the room that Windows can
commit is nearly gone, or physical memory has stayed very low although the models are off. Closing
earlier would not help the computer: monitoring itself holds less than 200 MiB (measured in rc.15).
"""

import ctypes as c
import threading
import time
from dataclasses import dataclass

from windows_budget import COMMIT_RESERVE, DISK_RESERVE, GIB, HOST_RESERVE, MIB

NORMAL, SAVING, CRITICAL = "normal", "saving", "critical"
STEPS = (NORMAL, SAVING, CRITICAL)
RAM = {SAVING: HOST_RESERVE + 512 * MIB, CRITICAL: HOST_RESERVE}
COMMIT = {SAVING: 3 * GIB, CRITICAL: COMMIT_RESERVE + 512 * MIB}
OWN = {SAVING: 0.65, CRITICAL: 0.85}  # of the limit that the application's processes share
RAM_FLOOR = GIB
CPU_FULL = 95
MARGIN, OWN_MARGIN = 256 * MIB, 0.05
WORSE_AFTER, BETTER_AFTER, CPU_AFTER = 2, 15, 3  # readings, one every two seconds
COMMIT_OVER_AFTER, RAM_OVER_AFTER = 2, 5
HEAVY_MIB = 128  # an analysis of this size or more; starting a capture asks for 96


@dataclass(frozen=True)
class Reading:
    ram: int
    commit: int
    disk: int
    own: float = 0.0  # part of the shared limit in use
    cpu: float = 0.0


class Governor:
    """Fed by the launcher every two seconds, read by the server and, through it, by the pages."""

    def __init__(self, clock=time.monotonic):
        self.clock, self.lock = clock, threading.Lock()
        self.state, self.reason, self.since = NORMAL, None, clock()
        self.failures = 0  # times that memory could not be had for an answer
        self._worse = self._better = self._cpu = self._low_ram = self._low_commit = 0

    def feed(self, reading):
        """The step after this reading, and whether it changed."""
        with self.lock:
            self._cpu = self._cpu + 1 if reading.cpu > CPU_FULL else 0
            self._low_ram = self._low_ram + 1 if reading.ram < RAM_FLOOR else 0
            self._low_commit = self._low_commit + 1 if reading.commit < COMMIT_RESERVE else 0
            step, why = self._step(reading)
            now, seen = STEPS.index(self.state), STEPS.index(step)
            if seen > now:
                self._worse, self._better = self._worse + 1, 0
                if self._worse >= WORSE_AFTER:
                    return self._go(step, why)
                return self.state, False
            self._worse = 0
            # Better only with a margin on top, so that a value at the edge does not swing.
            calm, why = self._step(reading, MARGIN, OWN_MARGIN)
            if STEPS.index(calm) < now:
                self._better += 1
                if self._better >= BETTER_AFTER:
                    return self._go(calm, why)
            else:
                self._better = 0
            return self.state, False

    def _step(self, r, margin=0, own=0.0):
        for step in (CRITICAL, SAVING):
            if r.commit < COMMIT[step] + margin:
                return step, "commit"
            if r.ram < RAM[step] + margin:
                return step, "memory"
            if r.own > OWN[step] - own:
                return step, "own_limit"
            if step == CRITICAL and self._cpu >= CPU_AFTER:
                return step, "cpu"
        return NORMAL, None

    def _go(self, step, why):
        self.state, self.reason, self.since = step, why, self.clock()
        self._worse = self._better = 0
        return step, True

    def alarm(self):
        """Memory could not be had for something just now: no reading says it better."""
        with self.lock:
            self.failures += 1
            self._better = 0
            if self.state != CRITICAL:
                self._go(CRITICAL, "allocation")

    def over(self, reading):
        """Why the application has to close safely, or None."""
        with self.lock:
            if self._low_commit >= COMMIT_OVER_AFTER:
                return f"commit {reading.commit // MIB} MiB < {COMMIT_RESERVE // MIB} MiB"
            if self._low_ram >= RAM_OVER_AFTER:
                return f"RAM {reading.ram // MIB} MiB < {RAM_FLOOR // MIB} MiB"
        if reading.disk < DISK_RESERVE:
            return f"disk {reading.disk // MIB} MiB < {DISK_RESERVE // MIB} MiB"
        return None

    def refuses(self, memory_mib):
        return self.state == CRITICAL and memory_mib >= HEAVY_MIB

    def public(self):
        """For the pages: a step and a reason, no numbers of the computer."""
        with self.lock:
            return {"state": self.state, "reason": self.reason}


class _Use(c.Structure):  # JOBOBJECT_MEMORY_USAGE_INFORMATION
    _fields_ = [("now", c.c_ulonglong), ("peak", c.c_ulonglong)]


def own_use(job, limit_mib):
    """Part of the shared memory limit that the application's processes hold now; 0.0 if unknown."""
    from windows_job import API  # Windows only

    told = _Use()
    if not job or not API.QueryInformationJobObject(job, 28, c.byref(told), c.sizeof(told), None):
        return 0.0
    return told.now / (limit_mib * MIB)
