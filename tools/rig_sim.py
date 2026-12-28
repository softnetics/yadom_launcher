"""Run the real rig firmware (rig_fw) on an emulated ESP32-S3 on this PC, with simulated ESCs, motors and solenoid.

  python tools/rig_sim.py --build     compile rig_fw into rig_fw/build_sim (run in the ESP-IDF shell)
  python tools/rig_sim.py             console: type the firmware's own commands (help); lines with ! act on the hardware
  python tools/rig_sim.py --test      scripted check of every command and fault, exit code 1 on a failure

  !power on|off   24 V supply            !load        put a round on the rail
  !stuck a|b      hold a wheel           !mute a|b    this ESC stops answering     !ok   undo stuck and mute

What is real: the compiled rig_fw.bin, unchanged, boots in Espressif's QEMU; FreeRTOS, both cores, timers and all code in main/ run.
What is simulated: QEMU has no RMT, GPIO matrix or USB for the S3, so this script stands at those three driver calls
(rmt_receive/rmt_transmit, gpio_set_level, usb_serial_jtag_*). It reads the DShot pulses the firmware made, answers with GCR pulses
like a bidirectional ESC, and runs the firmware's own receive callback on them. Not covered: the RMT driver itself, signal quality,
wiring, and a real motor. The motor is the model of test/flywheel_test.c (XING-E 2207 1800KV); the solenoid delay is an assumption.
"""
import math
import os
import queue
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIM = ROOT / "rig_fw/build_sim"
TOOLS = Path(os.environ.get("IDF_TOOLS_PATH", "C:/Espressif/tools"))
PC, AR0, WB = 0, 1, 69
SCRATCH = 0x50001000                # RTC slow memory: the firmware does not use it
PIN_WHEEL, PIN_SOL = {1: 0, 2: 1}, 4


def build():
    fw = SIM.parent.as_posix()
    subprocess.run([sys.executable, os.environ["IDF_PATH"] + "/tools/idf.py", "-C", fw, "-B", f"{fw}/build_sim", "-D", f"SDKCONFIG={fw}/build_sim/sdkconfig", "build"], check=True)


def flash_image():
    """8 MB flash as esptool would write it."""
    img = bytearray(b"\xff" * (8 << 20))
    for line in (SIM / "flash_args").read_text().splitlines()[1:]:
        at, name = line.split()
        b = (SIM / name).read_bytes()
        img[int(at, 16):int(at, 16) + len(b)] = b
    f = SIM / "flash_sim.bin"
    f.write_bytes(img)
    return f


def symbols():
    nm = next(TOOLS.glob("xtensa-esp-elf/*/xtensa-esp-elf/bin/xtensa-esp32s3-elf-nm.exe"))
    out = subprocess.run([str(nm), str(SIM / "rig_fw.elf")], capture_output=True, text=True, check=True).stdout
    return {p[2]: int(p[0], 16) for p in map(str.split, out.splitlines()) if len(p) == 3}


# ---------------------------------------------------------------- hardware outside the chip
class Wheel:
    """ESC with bidirectional DShot300 + motor + flywheel."""
    KE, R, J = 60 / (2 * math.pi * 1800), 0.10, 9.56e-6          # V s/rad, ohm, kg m2 (test/flywheel_test.c)
    TICK = 40e6                                                  # Hz, resolution the driver asks for
    GCR = [0x19, 0x1B, 0x12, 0x13, 0x1D, 0x15, 0x16, 0x17, 0x1A, 0x09, 0x0A, 0x0B, 0x1E, 0x0D, 0x0E, 0x0F]

    def __init__(self, name):
        self.name, self.w, self.u, self.volt = name, 0.0, 0.0, 0.0
        self.stuck = self.mute = self.reverse = False
        self.cmd, self.cmd_n, self.quiet, self.zero_ms, self.bad = 0, 0, 0.0, 0.0, 0
        self.peak_v = 0.0

    def power(self, volt):
        self.volt = volt
        self.u, self.zero_ms, self.cmd_n, self.reverse = 0.0, 0.0, 0, False       # a direction is lost with the power

    def frame(self, words):
        """The 16 pulses on the wire (RMT symbols). Returns False when an ESC would reject them."""
        v = 0
        for s in words:
            low, high = s & 0x7FFF, s >> 16 & 0x7FFF
            if s >> 15 & 1 or not s >> 31 & 1 or not 128 <= low + high <= 138:      # inverted DShot300: 3.33 us, low first
                self.bad += 1
                return False
            v = v << 1 | (low > (low + high) * 0.56)
        d = v >> 4
        if (~(d ^ d >> 4 ^ d >> 8) & 15) != v & 15:
            self.bad += 1
            return False
        self.quiet = 0.0
        if not self.volt:
            return True
        val, tele = d >> 1, d & 1
        if val >= 48:
            self.u, self.cmd_n = (val - 47) / 2000 if self.zero_ms >= 300 else 0.0, 0    # arms after 0.3 s of zero throttle
        else:
            self.u = 0.0
            self.cmd_n = self.cmd_n + 1 if tele and val and val == self.cmd else int(bool(tele and val))
            self.cmd = val
            if self.cmd_n == 6 and self.w < 20 and val in (20, 21):
                self.reverse = val == 21
        return True

    def answer(self):
        """RMT symbols of our own echo gap and the 21-bit eRPM reply; None = silent."""
        if not self.volt or self.mute:
            return None
        rpm, w = self.w * 60 / (2 * math.pi), 0xFFF
        if rpm >= 200:
            us, e = round(60e6 / (rpm * 7)), 0
            while us >> e > 511:
                e += 1
            w = e << 9 | us >> e
        w = w << 4 | (~(w ^ w >> 4 ^ w >> 8) & 15)
        gcr = 0
        for s in (12, 8, 4, 0):
            gcr = gcr << 5 | self.GCR[w >> s & 15]
        lev, bits = 0, [0]
        for b in range(19, -1, -1):
            lev ^= gcr >> b & 1
            bits.append(lev)
        runs = []
        for b in bits:
            if runs and runs[-1][0] == b:
                runs[-1][1] += 1
            else:
                runs.append([b, 1])
        if runs[-1][0]:
            runs.pop()                                                       # a last high is the idle line
        return [(b, round(n * self.TICK / 375e3)) for b, n in runs]

    def run(self, ms):
        self.quiet += ms
        self.zero_ms = self.zero_ms + ms if self.volt and self.u == 0 else self.zero_ms if self.volt else 0.0
        if self.quiet > 100:                                                 # no frames: the ESC stops by itself
            self.u = 0.0
        for _ in range(int(ms * 10)):
            i = max(-35.0, min(35.0, (self.u * self.volt - self.KE * self.w) / self.R)) if self.u > 0 else 0.0
            t = self.KE * i - (self.KE * (1.2 + 2.0 * (self.w / 1111) ** 2) if self.w > 1 else 0)
            self.w = 0.0 if self.stuck else max(0.0, self.w + t / self.J * 1e-4)
        self.peak_v = max(self.peak_v, self.u * self.volt)

    @property
    def rpm(self):
        return self.w * 60 / (2 * math.pi)


class Rig:
    TRAVEL_MS, PASS_MS = 30, 6                                               # push to nip, time in the nip (assumed, as in the host test)

    def __init__(self, say):
        self.a, self.b, self.say = Wheel("A"), Wheel("B"), say
        self.now = self.on_at = 0.0
        self.sol, self.loaded, self.moving, self.pulses, self.shots = False, False, None, [], []

    def wheels(self):
        return self.a, self.b

    def solenoid(self, on):
        if on == self.sol:
            return
        self.sol = on
        if on:
            self.on_at = self.now
        else:
            self.pulses.append(self.now - self.on_at)
        self.say(f"solenoid {'ON' if on else 'OFF after %.0f ms' % self.pulses[-1]}{'' if self.a.volt or not on else ' (no 24 V: does not move)'}")

    def run_to(self, ms):
        while self.now < ms:
            self.now += 1
            for w in self.wheels():
                w.run(1)
            if self.sol and self.a.volt and self.loaded and self.moving is None and self.now - self.on_at >= 20:
                self.moving, self.loaded = self.on_at + self.TRAVEL_MS, False
            if self.moving and self.moving <= self.now < self.moving + self.PASS_MS:
                if self.now == self.moving:
                    v = min(w.w for w in self.wheels()) * 0.0225
                    self.exit = v
                for w in self.wheels():                                      # each wheel gives half the round's energy (12 g at surface speed)
                    e = 0.5 * w.J * w.w ** 2 - 0.25 * 0.012 * self.exit ** 2 / self.PASS_MS
                    w.w = math.sqrt(max(0.0, 2 * e / w.J))
            elif self.moving and self.now >= self.moving + self.PASS_MS:
                self.shots.append(self.exit)
                self.say(f"round left at up to {self.exit:.1f} m/s, {0.5 * 0.012 * self.exit ** 2:.2f} J")
                self.moving = None


# ---------------------------------------------------------------- the chip
class Chip:
    """QEMU held by its debug port. Breakpoints at driver calls; each is answered as the hardware would."""

    def __init__(self, rig, out):
        self.rig, self.out, self.keys = rig, out, bytearray()
        self.sym = symbols()
        self.pending = {}
        self.dead = None
        self.lvl = {}
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        qemu = max(TOOLS.glob("tools/qemu-xtensa/*/qemu/bin/qemu-system-xtensa.exe"), default=None) or shutil.which("qemu-system-xtensa")
        if not qemu:
            sys.exit("QEMU is missing: python %IDF_PATH%/tools/idf_tools.py install qemu-xtensa")
        # icount: time inside the chip follows the instructions, so results do not depend on how busy this PC is. sleep=on is needed:
        # with sleep=off the clock jumps at every stop and the 1 ms control loop runs only every 3 ms (measured).
        self.p = subprocess.Popen([str(qemu), "-M", "esp32s3", "-m", "4M", "-drive", f"file={flash_image().as_posix()},if=mtd,format=raw", "-display", "none",
                                   "-monitor", "none", "-serial", "null", "-icount", "shift=3,sleep=on", "-gdb", f"tcp:127.0.0.1:{port}", "-S"],
                                  creationflags=0x4000 if os.name == "nt" else 0, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                self.s = socket.create_connection(("127.0.0.1", port), 5)
                break
            except OSError:
                time.sleep(0.1)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.s.settimeout(60)
        self.buf, self.queue = b"", []
        self.ask("qSupported:multiprocess+")
        self.ask("?")
        self.on = {self.sym[n]: f for n, f in (("rmt_receive", self.rmt_receive), ("rmt_transmit", self.rmt_transmit), ("gpio_set_level", self.gpio),
                   ("usb_serial_jtag_read_bytes", self.usb_read), ("usb_serial_jtag_write_bytes", self.usb_write),
                   ("usb_serial_jtag_get_read_bytes_available", self.usb_avail), ("usb_serial_jtag_wait_tx_done", lambda: self.ret(0)),
                   ("usb_serial_jtag_is_connected", lambda: self.ret(1)),
                   ("panic_abort", self.crash), ("esp_panic_handler", self.crash))}
        for a in self.on:
            if self.ask(f"Z1,{a:x},1") != "OK":
                raise RuntimeError("no breakpoint")

    # remote serial protocol
    def ask(self, text):
        self.post(text)
        self.s.sendall(b"".join(self.queue))
        n, self.queue = len(self.queue), []
        r = [self.reply() for _ in range(n)]
        if any(x != "OK" for x in r[:-1]):
            raise RuntimeError(f"QEMU refused a write: {r[:-1]}")
        return r[-1]

    def post(self, text):
        """Send with the next ask(): one trip for many writes. No acks: QEMU does not need them, and would stop at one while running."""
        b = text.encode()
        self.queue.append(b"$" + b + b"#%02x" % (sum(b) & 255))

    def reply(self):
        while True:
            m = re.search(rb"\$([^#]*)#..", self.buf, re.S)
            if m:
                self.buf = self.buf[m.end():]
                return m[1].decode("latin1")
            d = self.s.recv(65536)
            if not d:
                raise ConnectionError("QEMU closed")
            self.buf += d

    def read(self, at, n):
        r = self.ask(f"m{at:x},{n:x}")
        if len(r) != 2 * n:
            raise RuntimeError(f"cannot read {at:#x}: {r}")
        return bytes.fromhex(r)

    def write(self, at, b):
        self.post(f"M{at:x},{len(b):x}:{b.hex()}")

    def word(self, at):
        return struct.unpack("<I", self.read(at, 4))[0]

    def set(self, reg, v):
        self.post(f"P{reg:x}={struct.pack('<I', v & 0xFFFFFFFF).hex()}")

    # a stop at the first instruction of a function: the caller's window is still there, arguments sit at a[4n+2] on
    def look(self):
        g = bytes.fromhex(self.ask("g").replace("x", "0"))
        self.r = struct.unpack(f"<{len(g) // 4}I", g)
        self.pc, self.wb = self.r[PC], self.r[WB]
        self.ps = self.r[PS]
        self.n = self.ps >> 16 & 3
        self.args = [self.r[self.a(4 * self.n + 2 + i)] for i in range(4)]
        self.back = self.r[self.a(4 * self.n)]

    def a(self, i):
        return AR0 + (self.wb * 4 + i) % 64

    def ret(self, v):
        """Return v to the caller without running the function."""
        self.set(self.a(4 * self.n + 2), v)
        self.set(PC, self.back & 0x3FFFFFFF | self.pc & 0xC0000000)

    def call(self, name, args, back=None):
        """Run a firmware function in place of this one; then go to `back` (default: the caller)."""
        for i, v in enumerate(args):
            self.set(self.a(4 * self.n + 2 + i), v)
        self.set(self.a(4 * self.n), self.back if back is None else self.n << 30 | back & 0x3FFFFFFF)
        self.set(PS, self.ps & ~(3 << 16) | self.n << 16)
        self.set(PC, self.sym[name])

    def again(self, key, name, args):
        """Run a function first and come back to this same stop with the arguments kept."""
        self.pending[key] = (self.n, self.args, self.back, self.ps)
        self.call(name, args, back=self.pc)

    def resume(self, key):
        if key not in self.pending:
            return False
        self.n, self.args, self.back, self.ps = self.pending.pop(key)
        return True

    # drivers
    def rmt_receive(self):
        self.rx = self.args[1:3]                                             # buffer, bytes
        self.ret(0)

    def rmt_transmit(self):
        if not self.resume("tx"):
            return self.again("tx", "on_sent", [self.args[0], SCRATCH, self.args[2] - 16])
        payload = self.args[2]
        esc, words = payload - 16, struct.unpack("<16I", self.read(payload, 64))   # struct dshot_esc: pin, tx, rx, copy, frame[16]
        pin, tx, rx = struct.unpack("<3I", self.read(esc, 12))
        if tx != self.args[0] or self.args[3] != 64 or pin not in PIN_WHEEL:
            raise RuntimeError("struct dshot_esc changed: update rmt_transmit in rig_sim.py")
        self.rig.run_to(self.ticks())
        w = self.rig.wheels()[PIN_WHEEL[pin]]
        runs = [s >> 16 * k & 0x7FFF for s in words for k in (0, 1)]
        ans = w.answer() if w.frame(words) else None
        seq = [(i & 1, d) for i, d in enumerate(runs)]
        if ans:
            seq[-1] = (1, seq[-1][1] + 1200)                                 # 30 us of quiet before the answer
            seq += ans
        else:
            seq[-1] = (1, 0)                                                 # idle until the receiver gives up
        if ans:
            seq.append((1, 0))
        if len(seq) & 1:
            seq.append((0, 0))
        sym = [a[1] | a[0] << 15 | b[1] << 16 | b[0] << 31 for a, b in zip(seq[::2], seq[1::2])]
        if len(sym) * 4 > self.rx[1]:
            raise RuntimeError("answer longer than the receive buffer")
        self.write(self.rx[0], struct.pack(f"<{len(sym)}I", *sym))
        self.write(SCRATCH, struct.pack("<3I", self.rx[0], len(sym), 1))
        self.call("on_received", [rx, SCRATCH, esc])                         # returns false = ESP_OK to dshot_send

    def gpio(self):
        pin, v = self.args[:2]
        self.rig.run_to(self.ticks())
        if pin == PIN_SOL:
            self.rig.solenoid(bool(v))
        self.ret(0)

    def usb_read(self):
        self.resume("rx")
        if not self.keys:
            return self.again("rx", "vTaskDelay", [5])                       # the task sleeps, as in the driver
        n = min(len(self.keys), self.args[1])
        self.write(self.args[0], bytes(self.keys[:n]))
        del self.keys[:n]
        self.ret(n)

    def usb_avail(self):
        self.ret(len(self.keys))

    def usb_write(self):
        self.out(self.read(self.args[0], self.args[1]))
        self.ret(self.args[1])

    def crash(self):
        self.dead = "firmware crashed (panic)"

    def ticks(self):
        return self.word(self.sym["xTickCount"])

    def step(self):
        r = self.ask("c")
        m = re.search(r"thread:([\w.]+);", r)
        if m:
            self.post("Hg" + m[1])
        self.look()
        f = self.on.get(self.pc)
        if not f:
            raise RuntimeError(f"stopped at {self.pc:#x}: {r}")
        f()

    def close(self):
        self.p.kill()
        self.p.wait()


PS = 73


class Session:
    def __init__(self, echo=True):
        self.text, self.echo = "", echo
        self.rig = Rig(lambda t: self.show(f"[{self.rig.now / 1000:.3f} s] {t}\n"))
        self.chip = Chip(self.rig, lambda b: self.show(b.decode("utf-8", "replace")))

    def show(self, t):
        self.text += t
        if self.echo:
            sys.stdout.write(t)
            sys.stdout.flush()

    def hardware(self, line):
        c = line.split()
        w = {"a": [self.rig.a], "b": [self.rig.b]}.get(c[1] if len(c) > 1 else "", [])
        if c[0] == "power" and len(c) > 1:
            for x in self.rig.wheels():
                x.power(24.0 if c[1] == "on" else 0.0)
        elif c[0] == "load":
            self.rig.loaded = True
        elif c[0] in ("stuck", "mute") and w:
            setattr(w[0], c[0], True)
        elif c[0] == "ok":
            for x in self.rig.wheels():
                x.stuck = x.mute = False
        else:
            return self.show("? !power on|off, !load, !stuck a|b, !mute a|b, !ok\n")
        self.show(f"[{self.rig.now / 1000:.3f} s] {line}\n")

    def send(self, line):
        if line.startswith("!"):
            self.hardware(line[1:])
        else:
            self.chip.keys += line.encode() + b"\r"

    def go(self, until, limit_ms):
        """Run until the text appears or the time is over. Returns the text since the call."""
        at, end = len(self.text), self.rig.now + limit_ms
        while self.rig.now < end and not self.chip.dead:
            if until and re.search(until, self.text[at:]):
                break
            self.chip.step()
        return self.text[at:]


def test():
    s, bad, t0 = Session(), [], time.time()
    a, b = s.rig.wheels()

    def check(ok, what):
        print(f"\n   {'PASS' if ok else 'FAIL'}  {what}")
        if not ok:
            bad.append(what)

    def do(line, until, ms=6000):
        s.send(line)
        return s.go(until, ms)
    try:
        check("Yadom rig" in s.go(r"last shot as CSV.*\n", 3000), "boots and prints the help")
        s.go(None, 1500)
        check(len(re.findall("NO ANSWER", do("status", r"state: .*\n"))) == 2, "24 V off: status says NO ANSWER on both")
        check("refused, ESC not ready" in do("spin", r"  B: .*\n"), "24 V off: spin is refused")
        s.send("!power on")
        s.go(None, 2500)
        check(len(re.findall("ESC ok", do("status", r"state: .*\n"))) == 2, "24 V on: status says ESC ok on both")
        do("kick", r"kick \d+ ms")
        s.go(None, 200)
        check(s.rig.pulses and abs(s.rig.pulses[-1] - 60) <= 2, f"kick: solenoid on for 60 ms (seen {s.rig.pulses[-1:]} ms)")
        check("set: 5000" in do("rpm 9000", r"set: .*\n"), "speed above the energy cap is refused")
        do("rpm 3000", r"set: .*\n")
        do("spin a", r"ready: .*\n")
        check(abs(a.rpm - 3000) < 60 and b.rpm == 0, f"spin a turns wheel A only (A {a.rpm:.0f}, B {b.rpm:.0f} rpm)")
        check(not a.reverse and b.reverse, "directions reached the ESCs: A normal, B reversed")
        do("", "stopped")
        s.go(None, 200)
        check(a.u == 0 and b.u == 0, "Enter cuts both throttles")
        s.go(None, 4000)
        do("rpm 5000", r"set: .*\n")
        s.send("!load")
        r = do("fire", r"SHOT: .*\n", 9000)
        check(re.search(r"(?<!NO )SHOT: ", r) and len(s.rig.shots) == 1, "fire: waits for speed, pushes once, sees the round")
        check(all(abs(w.rpm / 5000 - 1) < 0.05 for w in (a, b)), f"speed recovers (A {a.rpm:.0f}, B {b.rpm:.0f} rpm)")
        s.go(None, 1200)
        check("NO SHOT: " in do("fire", r"SHOT: .*\n", 5000), "fire with nothing loaded reports NO SHOT")
        check("idle for 10 s" in s.go(r"idle for .*\n", 12000), "wheels stop after 10 s idle")
        s.go(None, 5000)
        do("spin", r"ready: .*\n")
        s.send("!mute b")
        r = s.go(r"FAULT.*\n", 1000)
        s.go(None, 20)
        check("FAULT wheel B: no speed reading" in r and a.u == 0 and b.u == 0, "ESC B goes silent: fault, both throttles off")
        s.send("!ok")
        s.go(None, 6000)
        s.send("!stuck a")
        check("FAULT wheel A: wheel does not turn" in do("spin", r"FAULT.*\n", 4000), "wheel A held: stall fault")
        s.send("!ok")
        s.go(None, 4000)
        n = len(s.rig.pulses)
        s.send("!load")
        s.send("fire")
        s.go(None, 800)
        r = do("", "stopped")
        s.go(None, 3000)
        check("shot cancelled" in r and len(s.rig.pulses) == n and len(s.rig.shots) == 1, "Enter during spin-up cancels the shot")
        check(max(a.peak_v, b.peak_v) <= 12.1, f"motor voltage stays under 12 V on 24 V (peak {max(a.peak_v, b.peak_v):.1f} V)")
        check(a.bad + b.bad == 0, "no DShot frame was rejected")
        check(not s.chip.dead, "no crash")
    finally:
        s.chip.close()
    print(f"\nrig_sim: {'OK' if not bad else '%d FAILED' % len(bad)}, {s.rig.now / 1000:.1f} s simulated in {time.time() - t0:.0f} s")
    return bool(bad)


def console():
    s, lines = Session(), queue.Queue()
    threading.Thread(target=lambda: [lines.put(x.rstrip("\r\n")) for x in sys.stdin] + [lines.put(None)], daemon=True).start()
    print("starting; !power on switches the 24 V on, Ctrl+C ends")
    t0 = time.time()
    try:
        while not s.chip.dead:
            s.chip.step()
            time.sleep(max(0.0, s.rig.now / 1000 - (time.time() - t0)) if s.rig.now else 0)      # not faster than real time
            while not lines.empty():
                x = lines.get()
                if x is None:
                    return
                s.send(x)
        print(s.chip.dead)
    except KeyboardInterrupt:
        pass
    finally:
        s.chip.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--build" in sys.argv:
        build()
    elif not (SIM / "rig_fw.elf").is_file():
        sys.exit("build first: python tools/rig_sim.py --build")
    elif "--test" in sys.argv:
        sys.exit(test())
    else:
        console()
