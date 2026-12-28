"""Flywheel launcher sim: XING-E Pro 2207 1800KV + Ø45 printed wheel + ESC speed loop + nip contact.

Block diagram (Simulink-style, one fixed-step loop):
  Mean Well 12 V --(R_ps)--> bus --> ESC (average model, duty d) --> motor (DC-equivalent BLDC)
  motor torque -> wheel inertia J <- contact torque from the round (Coulomb friction, slip vector)
  MCU speed loop (1 kHz, eRPM one sample late) -> current command -> duty via known Ke, R
  Round: axial speed v, spin about the long axis p (skew), pitch rate q (wheel speed difference)

Datasheet (iFlight XING-E Pro 2207 1800KV, reseller listings of the iFlight sheet):
  KV 1800 rpm/V, Rm 81.5 mOhm (phase-phase), Io 1.2 A @ 12.6 V, peak 35.22 A, 33.8 g.
Everything else is marked ASSUMED with its reason.

Usage: python tools/flywheel_sim.py <out_dir>
Writes <out_dir>/flywheel_sim.json and <out_dir>/flywheel_sim.html (charts as embedded PNG).
"""
import base64
import io
import json
import math
import os
import sys

# ---------------- motor (datasheet) ----------------
KV = 1800.0                       # rpm/V
RM = 0.0815                       # ohm, phase-phase = DC-equivalent for 2-phase-on commutation
I0, V0 = 1.2, 12.6                # no-load current at voltage
KE = 60.0 / (2 * math.pi * KV)    # V/(rad/s); Kt = Ke in N*m/A (SI)
R_ESC = 0.010                     # ASSUMED: two FETs on + PCB, typical 4-in-1 (2 x ~4 mOhm + traces)
R = RM + R_ESC
W_NL = (V0 - I0 * RM) / KE        # no-load speed at 12.6 V, rad/s
P_NL = V0 * I0 - I0 ** 2 * RM     # no-load loss (iron + bearings + windage), W
I_MAX_DS = 35.22                  # datasheet peak current


def t_loss(w):
    """Loss torque. ASSUMED split of the no-load loss: half ~ w (hysteresis), half ~ w^2 (eddy)."""
    if w <= 0:
        return 0.0
    x = w / W_NL
    return (0.5 * P_NL * x + 0.5 * P_NL * x * x) / w


# ---------------- wheel inertia (from cad/v2/wheel.py sizes) ----------------
def ring_J(m, ro, ri):
    return 0.5 * m * (ro * ro + ri * ri)


TYRE_RO, TYRE_RI, TYRE_W = 22.5e-3, 18.0e-3, 12e-3
m_tyre = math.pi * (TYRE_RO ** 2 - TYRE_RI ** 2) * TYRE_W * 1210    # TPU 95A 1.21 g/cc
BELL_R = 13.45e-3
m_hub_rim = math.pi * (TYRE_RI ** 2 - BELL_R ** 2) * 14e-3 * 1000    # ASSUMED PLA 1.24 at ~80 % fill, 14 mm tall cup
m_hub_plate = math.pi * TYRE_RI ** 2 * 5.5e-3 * 1000
m_rotor = 13e-3                                                      # ASSUMED bell + magnets + shaft of a 2207 (33.8 g motor)
J_WHEEL = (ring_J(m_tyre, TYRE_RO, TYRE_RI) + ring_J(m_hub_rim, TYRE_RI, BELL_R)
           + 0.5 * m_hub_plate * TYRE_RI ** 2 + ring_J(m_rotor, BELL_R, 11.3e-3))
RW = 22.5e-3 - 0.3e-3             # ASSUMED 0.3 mm tyre compression under 20-25 N

# ---------------- supply ----------------
V_PS = 12.0
R_PS = 0.04                       # ASSUMED Mean Well output + 20 AWG through the joints
I_OTHER = 1.5                     # A: logic 0.7 + steppers holding (BOM case C, without the wheels)

# ---------------- round ----------------
RR = 8.5e-3                       # Ø17
LR = 65e-3
K_IX = 0.6                        # ASSUMED Ix = k m r^2: thin plastic tube + wick (tube = 1.0, solid = 0.5)
L_CONTACT = 74e-3                 # 65 mm round + contact patch (design.md)
V_PUSH = 1.0                      # ASSUMED solenoid feed speed into the nip
EPS_SLIP = 0.05                   # m/s friction regularisation
RHO = 1.2

# ---------------- range slope dR/dv at 11 m, from the design.md trajectory table ----------------
DRDV = {("tumble", 8): 0.5 * (4 / 7.4 + 4 / 11.5), ("tumble", 12): 0.5 * (4 / 5.3 + 4 / 7.5),
        ("point", 8): 0.5 * (4 / 3.2 + 4 / 3.8), ("point", 12): 0.5 * (4 / 3.1 + 4 / 3.5)}
TARGET = {("tumble", 8): 18.3, ("tumble", 12): 15.2, ("point", 8): 11.7, ("point", 12): 11.5}

TS = 1e-3                         # MCU loop / bidirectional DShot telemetry period
WC = 2 * math.pi * 20             # speed loop bandwidth, rad/s


class Wheel:
    def __init__(self, w_set, i_lim):
        self.w = w_set
        self.w_set = w_set
        self.i_lim = i_lim
        self.w_meas = w_set           # eRPM sample (one period late)
        self.integ = t_loss(w_set) / KE
        self.d = (KE * w_set + R * self.integ) / V_PS
        self.i = self.integ
        self.kp = J_WHEEL * WC / KE
        self.ki = self.kp * WC / 4

    def control(self, vbus):
        e = self.w_set - self.w_meas
        self.integ = min(max(self.integ + self.ki * e * TS, 0.0), self.i_lim)
        i_cmd = min(max(self.kp * e + self.integ, 0.0), self.i_lim)   # no braking: Mean Well cannot sink regen
        self.d = min(max((KE * self.w_meas + R * i_cmd) / vbus, 0.0), 1.0)
        self.w_meas = self.w

    def step(self, vbus, t_load, dt):
        self.i = (self.d * vbus - KE * self.w) / R
        if self.i < 0:                # diode/complementary PWM: assume the ESC holds it at >= 0 by firmware
            self.i = 0.0
        self.w += (KE * self.i - t_loss(self.w) - t_load) / J_WHEEL * dt
        return self.d * self.i        # bus current


def friction(vs, va, vt, ua, ut, mun):
    sa, st = vs * ua - va, vs * ut - vt
    s = math.sqrt(sa * sa + st * st + EPS_SLIP * EPS_SLIP)
    return mun * sa / s, mun * st / s


def shot(m_g, theta_deg, dv_wheels, w_set, mu=0.5, n=22.5, i_lim=10.0, recover=False, trace=False):
    m = m_g * 1e-3
    ix = K_IX * m * RR * RR
    iy = m * (3 * RR * RR + LR * LR) / 12
    c, s = math.cos(math.radians(theta_deg)), math.sin(math.radians(theta_deg))
    # wheel 1 a little faster, wheel 2 a little slower: surface speed difference dv_wheels
    w1 = Wheel(w_set + 0.5 * dv_wheels / RW, i_lim)
    w2 = Wheel(w_set - 0.5 * dv_wheels / RW, i_lim)
    v, x, p, q = V_PUSH, 0.0, 0.0, 0.0
    vbus = V_PS - R_PS * I_OTHER
    t, dt, next_ctrl = 0.0, 2e-6, 0.0
    e_wheel0 = 0.5 * J_WHEEL * (w1.w ** 2 + w2.w ** 2)
    e_supply = 0.0
    pk_i, pk_bus = 0.0, 0.0
    tr = {"t": [], "rpm1": [], "rpm2": [], "v": [], "i1": [], "ibus": [], "vbus": []}
    in_contact = True
    t_exit = None
    w_min = w1.w
    settled_since = None
    t_recover = None
    while True:
        if t >= next_ctrl:
            w1.control(vbus)
            w2.control(vbus)
            next_ctrl += TS
        if in_contact:
            nn = n * min(1.0, x / 1e-3)          # arm opens over the first 1 mm
            mun = mu * nn
            f1a, f1t = friction(w1.w * RW, v + q * RR, p * RR, c, s, mun)
            f2a, f2t = friction(w2.w * RW, v - q * RR, p * RR, c, s, mun)
            v += (f1a + f2a) / m * dt
            p += (f1t + f2t) * RR / ix * dt
            q += (f1a - f2a) * RR / iy * dt
            x += v * dt
            tl1, tl2 = RW * (f1a * c + f1t * s), RW * (f2a * c + f2t * s)
            if x >= L_CONTACT:
                in_contact = False
                t_exit = t
                slip_exit = (w1.w * RW * c - v, w1.w * RW * s - p * RR)
                if not recover:
                    break
                dt = 20e-6
        else:
            tl1 = tl2 = 0.0
        ib = w1.step(vbus, tl1, dt) + w2.step(vbus, tl2, dt)
        vbus = V_PS - R_PS * (ib + I_OTHER)
        e_supply += vbus * ib * dt
        pk_i = max(pk_i, w1.i, w2.i)
        pk_bus = max(pk_bus, ib)
        w_min = min(w_min, w1.w)
        t += dt
        if trace and (len(tr["t"]) == 0 or t - tr["t"][-1] >= (5e-5 if t < 0.03 else 5e-4)):
            tr["t"].append(t); tr["rpm1"].append(w1.w * 60 / 2 / math.pi); tr["rpm2"].append(w2.w * 60 / 2 / math.pi)
            tr["v"].append(v)
            tr["i1"].append(w1.i); tr["ibus"].append(ib); tr["vbus"].append(vbus)
        if recover and not in_contact:
            ok = abs(w1.w - w1.w_set) / w1.w_set < 0.005 and abs(w2.w - w2.w_set) / w2.w_set < 0.005
            if ok:
                settled_since = settled_since if settled_since is not None else t
                if t - settled_since > 0.02:
                    t_recover = settled_since - t_exit
                    break
            else:
                settled_since = None
            if t > 3.0:
                t_recover = float("inf")
                break
    e_wheel1 = 0.5 * J_WHEEL * (w1.w ** 2 + w2.w ** 2)
    ke_t = 0.5 * m * v * v
    ke_r = 0.5 * ix * p * p + 0.5 * iy * q * q
    res = {"v_exit": v, "spin_rps": p / 2 / math.pi, "tumble_rps": q / 2 / math.pi,
           "t_contact_ms": t_exit * 1e3 if t_exit else None, "ke_trans": ke_t, "ke_rot": ke_r,
           "dip_pct": 100 * (1 - w_min / w1.w_set), "slip_exit": math.hypot(*slip_exit) if t_exit else None,
           "pk_motor_A": pk_i, "pk_bus_A": pk_bus + I_OTHER}
    if recover:
        res.update({"t_recover_ms": t_recover * 1e3, "e_supply": e_supply})
    if trace:
        res["trace"] = tr
    return res


def wheel_energy_drop(m_g, theta, dv, w_set):
    """Energy the two wheels give up during contact, with the speed loop off (pure flywheel)."""
    r = shot(m_g, theta, dv, w_set, i_lim=0.0)
    return r


def solve_wset(m_g, theta, dv, v_target, **kw):
    lo, hi = 100.0, 0.95 * 12.0 / KE
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if shot(m_g, theta, dv, mid, **kw)["v_exit"] < v_target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def gyro_sg(m_g, v, p_rps, munk_frac):
    m = m_g * 1e-3
    ix = K_IX * m * RR * RR
    iy = m * (3 * RR * RR + LR * LR) / 12
    m_alpha = munk_frac * 2 * (0.5 * RHO * v * v) * math.pi * RR * RR * LR
    p = 2 * math.pi * p_rps
    return ix * ix * p * p / (4 * iy * m_alpha)


def spinup(w_set, ramp_s=1.5, i_lim=10.0):
    w = Wheel(0.0, i_lim)
    w.integ = 0.0
    w2 = Wheel(0.0, i_lim)
    w2.integ = 0.0
    vbus = V_PS - R_PS * I_OTHER
    t, dt, nc, pk, e = 0.0, 1e-4, 0.0, 0.0, 0.0
    while t < ramp_s + 0.5:
        if t >= nc:
            ref = w_set * min(1.0, t / ramp_s)
            w.w_set = w2.w_set = ref
            w.control(vbus); w2.control(vbus)
            nc += TS
        ib = w.step(vbus, 0.0, dt) + w2.step(vbus, 0.0, dt)
        vbus = V_PS - R_PS * (ib + I_OTHER)
        pk = max(pk, ib)
        e += vbus * ib * dt
        t += dt
    i_hold = t_loss(w_set) / KE
    hold_w = 2 * (t_loss(w_set) * w_set + i_hold * i_hold * R)
    return {"spinup_pk_bus_A": pk + I_OTHER, "e_spinup_J": e, "hold_W_both": hold_w}


CASES = []
for mg in (8, 12):
    for dv in (0.0, 0.8):
        CASES.append(("tumble", mg, 0.0, dv))
    for th in (5, 10, 15, 20, 25):
        CASES.append(("point", mg, float(th), 0.0))


def run_case(kind, mg, th, dv):
    vt = TARGET[(kind, mg)]
    ws = solve_wset(mg, th, dv, vt)
    nom = shot(mg, th, dv, ws, recover=True)
    spread = {}
    for mu in (0.3, 0.7):
        spread[f"mu{mu}"] = shot(mg, th, dv, ws, mu=mu)["v_exit"]
    for n in (20.0, 25.0):
        spread[f"N{n:.0f}"] = shot(mg, th, dv, ws, n=n)["v_exit"]
    vs = [spread[k] for k in ("mu0.3", "mu0.7", "N20", "N25")] + [nom["v_exit"]]
    dv_spread = max(vs) - min(vs)
    rec = {}
    for lim in (4.0, 6.0, 10.0, 20.0):
        rr = shot(mg, th, dv, ws, i_lim=lim, recover=True)
        rec[f"{lim:.0f}A"] = {"t_ms": round(rr["t_recover_ms"], 1), "pk_bus_A": round(rr["pk_bus_A"], 2),
                             "pk_motor_A": round(rr["pk_motor_A"], 2)}
    for dm in (-1, 1):
        spread[f"m{dm:+d}g"] = shot(mg + dm, th, dv, ws)["v_exit"]
    dv_mass = abs(spread["m+1g"] - spread["m-1g"]) / 2
    sp = spinup(ws)
    out = {"kind": kind, "m_g": mg, "theta": th, "dv_wheels": dv, "v_target": vt,
           "rpm_set": ws * 60 / 2 / math.pi, "surface_mps": ws * RW,
           **{k: nom[k] for k in ("v_exit", "spin_rps", "tumble_rps", "t_contact_ms", "ke_trans", "ke_rot",
                                  "dip_pct", "slip_exit", "pk_motor_A", "pk_bus_A", "t_recover_ms", "e_supply")},
           "v_spread": spread, "v_spread_total": dv_spread,
           "range_spread_m": dv_spread * DRDV[(kind, mg)],
           "dv_per_g": dv_mass, "range_per_g_m": dv_mass * DRDV[(kind, mg)],
           "recover_ms_by_ilim": rec, **sp}
    if kind == "point":
        out["Sg_munk"] = gyro_sg(mg, nom["v_exit"], nom["spin_rps"], 1.0)
        out["Sg_half_munk"] = gyro_sg(mg, nom["v_exit"], nom["spin_rps"], 0.5)
    return out


def fig_png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    return base64.b64encode(buf.getvalue()).decode()


def make_html(results, traces, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    imgs = []
    # 1. time traces
    fig, ax = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
    for name, tr in traces.items():
        t = [1e3 * a for a in tr["t"]]
        ax[0].plot(t, tr["rpm1"], label=name)
        ax[1].plot(t, tr["i1"], label=name)
        ax[2].plot(t, tr["ibus"], label=name)
    ax[0].set_ylabel("wheel 1 rpm"); ax[1].set_ylabel("motor 1 current A"); ax[2].set_ylabel("bus current A (wheels)")
    ax[2].set_xlabel("time after contact starts, ms"); ax[0].legend(fontsize=8)
    for a in ax: a.grid(alpha=.3)
    ax[2].set_xlim(0, 400)
    imgs.append(("Shot transient, current limit 10 A per motor", fig_png(fig)))
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 3.2))
    for name, tr in traces.items():
        n = [i for i, a in enumerate(tr["t"]) if a < 0.02]
        ax.plot([1e3 * tr["t"][i] for i in n], [tr["v"][i] for i in n], label=name)
    ax.set_xlabel("ms"); ax.set_ylabel("round axial speed m/s"); ax.grid(alpha=.3); ax.legend(fontsize=8)
    imgs.append(("Round in the nip (zoom)", fig_png(fig)))
    plt.close(fig)
    with open(os.path.join(out_dir, "flywheel_sim.html"), "w", encoding="utf-8") as f:
        f.write("<!doctype html><html><head><meta charset='utf-8'><title>Flywheel sim</title>"
                "<style>body{font-family:system-ui;margin:16px;background:#fff;color:#111}img{max-width:100%}</style>"
                "</head><body>")
        for title, b64 in imgs:
            f.write(f"<h3>{title}</h3><img src='data:image/png;base64,{b64}'>")
        f.write("</body></html>")


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    print(f"J_wheel = {J_WHEEL*1e6:.2f} g*m^2*1e3 (kg m^2 x1e-6), tyre {m_tyre*1e3:.1f} g, "
          f"Ke = {KE*1e3:.3f} mV/(rad/s), W_NL = {W_NL*60/2/math.pi:.0f} rpm, P_NL = {P_NL:.1f} W", flush=True)
    results = []
    for kind, mg, th, dv in CASES:
        r = run_case(kind, mg, th, dv)
        results.append(r)
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else
                              {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()} if isinstance(v, dict) else v)
                          for k, v in r.items()}), flush=True)
    traces = {}
    for label, (kind, mg, th, dv) in {"tumble 8 g, 18.3 m/s": ("tumble", 8, 0.0, 0.8),
                                      "skew 20 deg 8 g, 11.7 m/s": ("point", 8, 20.0, 0.0),
                                      "skew 20 deg 12 g, 11.5 m/s": ("point", 12, 20.0, 0.0)}.items():
        r = next(x for x in results if x["kind"] == kind and x["m_g"] == mg and x["theta"] == th and x["dv_wheels"] == dv)
        ws = r["rpm_set"] * 2 * math.pi / 60
        traces[label] = shot(mg, th, dv, ws, recover=True, trace=True)["trace"]
    with open(os.path.join(out_dir, "flywheel_sim.json"), "w") as f:
        json.dump({"J_wheel": J_WHEEL, "results": results}, f, indent=1)
    make_html(results, traces, out_dir)
    print("done", flush=True)


if __name__ == "__main__":
    main()
