"""Run the tyre_nl.py cases in parallel at below-normal priority, starting a job only while RAM allows.

Usage: python -u tools/tyre_nl_batch.py <out_dir> <d_max> <case> [<case> ...]   case = tyre:offset:fric:h, e.g. A:end:+1:0.2
One output file per case: <out_dir>/<tyre>_<offset>_<fric>[_h<h>].jsonl (+ .log); the h tag is added when h != 0.1.
"""
import ctypes
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_JOBS, KEEP_FREE_MB = 12, 2200
JOB_MB = {0.1: 350, 0.2: 120}
BELOW_NORMAL = 0x00004000


def free_mb():
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tot", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong),
                    ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
    m = M()
    m.l = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2 ** 20


def main():
    out, dmax = sys.argv[1], sys.argv[2]
    todo = [c.split(":") for c in sys.argv[3:]]
    running = []
    os.makedirs(out, exist_ok=True)
    while todo or running:
        running = [(c, p) for c, p in running if p.poll() is None]
        if todo and len(running) < MAX_JOBS and free_mb() > KEEP_FREE_MB + JOB_MB.get(float(todo[0][3]), 350):
            t, o, f, h = todo.pop(0)
            name = "%s_%s_%s" % (t, o, f.replace("+", "p").replace("-", "m")) + ("" if float(h) == 0.1 else "_h" + h)
            log = open(os.path.join(out, name + ".log"), "w")
            p = subprocess.Popen([sys.executable, "-u", os.path.join(HERE, "tyre_nl.py"), t, o, f,
                                  os.path.join(out, name + ".jsonl"), h, dmax],
                                 stdout=log, stderr=subprocess.STDOUT, creationflags=BELOW_NORMAL,
                                 env=dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1"))
            running.append((name, p))
            print("start %s (free %.0f MB, running %d)" % (name, free_mb(), len(running)), flush=True)
            time.sleep(8)           # let it allocate before judging RAM again
            continue
        time.sleep(5)
    print("all done", flush=True)


if __name__ == "__main__":
    main()
