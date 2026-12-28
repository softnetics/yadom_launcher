"""Large-deflection 2D FEA of a spoked TPU tyre: force vs squeeze, buckling and spoke strain.

Answers "does the tyre collapse and lose force when it is squeezed too far". tools/tyre_fea.py is linear (small
strain, fixed geometry) and cannot show buckling; this one can.

Model:
- The tyre's mid-plane, plane strain (the spokes are 12 mm wide plates, so a 1 mm slice cannot shrink in z).
- Compressible neo-Hookean TPU, total-Lagrangian 4-node quads, 2x2 Gauss, full Newton with line search.
- Mesh: polar grid; an element is TPU if its centre is inside the shape (same shape as tyre_fea.shape_spoked and
  cad/v2/tyre_coupon.py), the spokes rotated by `offset` so the contact sits on a spoke end or between two.
- Inner radius clamped to the hub. Load: a rigid flat (the round's side, seen in the wheel plane) moved down by
  delta, active-set contact (contact nodes held on the flat, released in tension), Coulomb friction mu*N along the flat in direction `fric` (+1, -1, 0): while the round is
  slower than the wheel, it drags the tyre surface back, so the sign depends on the spin direction vs the lean.
- Self-contact (spoke on spoke, band on band) is not modelled: the run reports the squeeze where two surfaces that
  start >= 1 mm apart come within 0.1 mm, and the result past that point is not valid (in reality the force rises).
- Output per step: force per mm of slice width (N/mm), largest principal stretch-1 (tension and compression).
  tools/tyre_nl_report.py integrates the slices across the tyre width against the round's curvature.

Material ASSUMED as in tyre_fea.py: TPU 95A, E = 26 MPa, nu = 0.45. Absolute force scales with E; the printed
coupon test calibrates it. Friction mu = 0.5 ASSUMED (TPU on the yadom's tube, sliding).

Usage: python -u tools/tyre_nl.py <A|B|C|N20_t1.2_l45_o1.5> <offset: end|mid> <fric: 0|+1|-1> <out.jsonl> [h_mesh=0.1] [d_max=4]
"""
import json
import math
import sys
import time

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.spatial import cKDTree

E, NU, MU_F = 26.0, 0.45, 0.5
LAM = E * NU / ((1 + NU) * (1 - 2 * NU))
MU = E / (2 * (1 + NU))
R_IN, R_OUT, T_IN, T_OUT = 16.0, 22.5, 1.0, 1.5
TYRES = {"A": (12, 0.8, 45.0), "B": (12, 1.2, 30.0), "C": (20, 1.2, 45.0)}   # = cad/v2/tyre_coupon.CANDIDATES


def shape(n, ts, lean_deg, offset, t_out=T_OUT):
    lean = math.radians(lean_deg)
    r0, r1 = R_IN + T_IN, R_OUT - t_out
    dphi = math.atan2((r1 - r0) * math.tan(lean), r1)
    segs = []
    for k in range(n):
        ph = 2 * math.pi * k / n + offset
        segs.append((r0 * math.cos(ph), r0 * math.sin(ph), r1 * math.cos(ph + dphi), r1 * math.sin(ph + dphi)))

    def inside(r, th):
        m = (r >= r1) | (r <= r0)
        x, y = r * np.cos(th), r * np.sin(th)
        for ax, ay, bx, by in segs:
            vx, vy = bx - ax, by - ay
            t = np.clip(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy), 0, 1)
            m |= (x - ax - t * vx) ** 2 + (y - ay - t * vy) ** 2 <= (ts / 2) ** 2
        return m
    return inside, dphi


class Model:
    def __init__(self, inside, h):
        nr = int(round((R_OUT - R_IN) / h))
        nt = int(round(2 * math.pi * (R_IN + R_OUT) / 2 / h))
        rs = np.linspace(R_IN, R_OUT, nr + 1)
        ts = np.linspace(0, 2 * math.pi, nt + 1)[:-1]
        R, T = np.meshgrid(rs, ts, indexing="ij")
        xy = np.stack([(R * np.cos(T)).ravel(), (R * np.sin(T)).ravel()], 1)
        idx = np.arange((nr + 1) * nt).reshape(nr + 1, nt)
        jn = np.roll(np.arange(nt), -1)
        el = np.stack([idx[:-1, :], idx[:-1, jn], idx[1:, jn], idx[1:, :]], 2).reshape(-1, 4)
        rc = ((rs[:-1] + rs[1:]) / 2)[:, None] * np.ones((1, nt))
        tc = (ts + math.pi / nt)[None, :] * np.ones((nr, 1))
        keep = inside(rc.ravel(), tc.ravel())
        el = el[keep]
        used = np.unique(el)
        remap = -np.ones(len(xy), int)
        remap[used] = np.arange(len(used))
        self.X = xy[used]
        self.el = remap[el]
        self.nn = len(self.X)
        rr = np.hypot(self.X[:, 0], self.X[:, 1])
        self.fixed = np.where(np.isclose(rr, R_IN))[0]
        self.cand = np.where((rr > R_OUT - 1e-6) & (self.X[:, 1] > R_OUT * 0.5))[0]   # outer surface, top
        # shape-function derivatives in the reference frame
        g = 1 / math.sqrt(3)
        Xe = self.X[self.el]
        self.dNdX, self.w = [], []
        for xi, eta in ((-g, -g), (g, -g), (g, g), (-g, g)):
            dN = 0.25 * np.array([[-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)],
                                  [-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]])
            J = np.einsum("ak,nkb->nab", dN, Xe)
            det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
            inv = np.stack([np.stack([J[:, 1, 1], -J[:, 0, 1]], 1), np.stack([-J[:, 1, 0], J[:, 0, 0]], 1)], 1) / det[:, None, None]
            self.dNdX.append(np.einsum("nab,bk->nka", inv, dN))           # (ne, 4 nodes, 2)
            self.w.append(np.abs(det))                                   # the polar grid is wound clockwise
        ne = len(self.el)
        dofs = np.stack([2 * self.el, 2 * self.el + 1], 2).reshape(ne, 8)
        self.dofs = dofs
        self.rows = np.repeat(dofs, 8, 1).ravel()
        self.cols = np.tile(dofs, (1, 8)).ravel()
        free = np.ones(2 * self.nn, bool)
        free[2 * self.fixed] = free[2 * self.fixed + 1] = False
        self.free = np.where(free)[0]
        # boundary nodes for the self-contact check: nodes on fewer than 4 elements
        cnt = np.bincount(self.el.ravel(), minlength=self.nn)
        self.bnd = np.where((cnt < 4) & ~np.isclose(rr, R_IN))[0]

    def assemble(self, u):
        """fint and K with the Gauss weights applied per point."""
        ue = u[self.dofs].reshape(-1, 4, 2)
        ne = len(self.el)
        fint = np.zeros((ne, 4, 2))
        Ke = np.zeros((ne, 4, 2, 4, 2))
        I = np.eye(2)
        emax, emin = -1.0, 1.0
        for dN, w in zip(self.dNdX, self.w):
            F = I + np.einsum("nai,naJ->niJ", ue, dN)
            J = F[:, 0, 0] * F[:, 1, 1] - F[:, 0, 1] * F[:, 1, 0]
            if np.any(J <= 1e-6):
                return None
            Fi = np.stack([np.stack([F[:, 1, 1], -F[:, 0, 1]], 1), np.stack([-F[:, 1, 0], F[:, 0, 0]], 1)], 1) / J[:, None, None]
            FiT = np.transpose(Fi, (0, 2, 1))
            lnJ = np.log(J)
            P = MU * (F - FiT) + LAM * lnJ[:, None, None] * FiT
            fint += np.einsum("niJ,naJ->nai", P, dN) * w[:, None, None]
            GA = np.einsum("naJ,nJi->nai", dN, Fi)
            k = MU * np.einsum("naJ,nbJ->nab", dN, dN)[:, :, None, :, None] * I[None, None, :, None, :]
            k = k + LAM * np.einsum("nai,nbk->naibk", GA, GA)
            k = k + (MU - LAM * lnJ)[:, None, None, None, None] * np.einsum("nak,nbi->naibk", GA, GA)
            Ke += k * w[:, None, None, None, None]
            C = np.einsum("nki,nkj->nij", F, F)
            tr, dt = C[:, 0, 0] + C[:, 1, 1], C[:, 0, 0] * C[:, 1, 1] - C[:, 0, 1] ** 2
            disc = np.sqrt(np.maximum(tr * tr / 4 - dt, 0))
            emax = max(emax, float((np.sqrt(tr / 2 + disc) - 1).max()))
            emin = min(emin, float((np.sqrt(np.maximum(tr / 2 - disc, 1e-12)) - 1).min()))
        f = np.zeros(2 * self.nn)
        np.add.at(f, self.dofs.ravel(), fint.reshape(ne, 8).ravel())
        K = sp.csr_matrix((Ke.reshape(ne, 8, 8).ravel(), (self.rows, self.cols)), shape=(2 * self.nn,) * 2)
        return f, K, (emax, emin)

    def self_touch(self, u):
        b = self.bnd
        x = self.X[b] + np.stack([u[2 * b], u[2 * b + 1]], 1)
        tree = cKDTree(x)
        pairs = tree.query_pairs(0.1, output_type="ndarray")
        if len(pairs) == 0:
            return False
        d0 = np.hypot(*(self.X[b[pairs[:, 0]]] - self.X[b[pairs[:, 1]]]).T)
        return bool(np.any(d0 > 1.0))


def newton(m, v, pres, pvals, fext, it_max=25):
    """Solve fint(v) = fext on the free dofs, with dofs `pres` held at `pvals`."""
    v = v.copy()
    v[pres] = pvals
    fr = np.setdiff1d(m.free, pres)
    for it in range(it_max):
        a = m.assemble(v)
        if a is None:
            return None
        fi, K, ex = a
        r = fi - fext
        rn = np.linalg.norm(r[fr])
        if rn < 1e-7 * max(1.0, np.abs(fi[pres]).sum() if len(pres) else 1.0):
            return v, fi, ex, it
        du = spla.spsolve(K[fr][:, fr].tocsc(), -r[fr])
        s = 1.0
        for _ in range(10):
            vt = v.copy()
            vt[fr] += s * du
            at = m.assemble(vt)
            if at is not None and np.linalg.norm((at[0] - fext)[fr]) < rn:
                break
            s *= 0.5
        else:
            return None
        v = vt
    return None


def solve_step(m, u, yf, fric, act0):
    """Active-set contact with a rigid flat y = yf, sliding friction fric*MU_F*N along x (lagged)."""
    c = m.cand
    act = act0.copy()
    fx = np.zeros(len(c))
    for outer in range(40):
        A = c[act]
        fext = np.zeros(2 * m.nn)
        fext[2 * c] = fx
        res = newton(m, u, 2 * A + 1, yf - m.X[A, 1], fext)
        if res is None:
            return None
        v, fi, ex, it = res
        N = np.zeros(len(c))
        N[act] = -fi[2 * A + 1]                       # flat pushes down: N > 0
        y = m.X[c, 1] + v[2 * c + 1]
        new = (act & (N > -1e-9)) | (~act & (y > yf + 1e-7))
        fx_new = fric * MU_F * np.where(new, np.maximum(N, 0), 0)
        if np.array_equal(new, act) and np.allclose(fx_new, fx, atol=1e-4 * max(1, N.sum())):
            return v, float(N.sum()), int(act.sum()), ex, act
        act, fx = new, fx_new
        u = v
    return None


def parse(tyre):
    """A, B, C, or a spec N<n>_t<spoke>_l<lean>_o<outer band>, e.g. N20_t1.2_l45_o1.5."""
    if tyre in TYRES:
        return TYRES[tyre] + (T_OUT,)
    p = dict((f[0], f[1:]) for f in tyre.split("_"))
    return int(p["N"]), float(p["t"]), float(p["l"]), float(p["o"])


def run(tyre, off, fric, out, h=0.1, d_max=4.0):
    n, ts, lean, t_out = parse(tyre)
    _, dphi = shape(n, ts, lean, 0.0, t_out)
    # contact at the top (90 deg): put a spoke's outer end there, or midway between two
    offset = math.pi / 2 - dphi + (0.0 if off == "end" else math.pi / n)
    inside, _ = shape(n, ts, lean, offset, t_out)
    m = Model(inside, h)
    u = np.zeros(2 * m.nn)
    act = np.zeros(len(m.cand), bool)
    d, step = 0.0, 0.1
    touched = None
    t0 = time.time()
    head = {"tyre": tyre, "N": n, "ts": ts, "lean": lean, "t_out": t_out, "offset": off, "fric": fric, "h": h,
            "n_el": len(m.el), "n_dof": 2 * m.nn, "E": E, "nu": NU, "mu_f": MU_F}
    with open(out, "w") as fo:
        fo.write(json.dumps(head) + chr(10))
        print(json.dumps(head), flush=True)
        while d < d_max - 1e-9 and step > 0.004:
            dn = min(d + step, d_max)
            yf = R_OUT - dn
            a0 = act | (m.X[m.cand, 1] + u[2 * m.cand + 1] > yf)
            res = solve_step(m, u, yf, fric, a0)
            if res is None:
                step /= 2
                continue
            u, N, nc, ex, act = res
            d = dn
            t = m.self_touch(u)
            if t and touched is None:
                touched = d
            row = {"d": round(d, 4), "f_per_mm": round(N, 4), "contact_nodes": nc, "e_max": round(ex[0], 4),
                   "e_min": round(ex[1], 4), "self_touch": t, "s": round(time.time() - t0, 1)}
            fo.write(json.dumps(row) + chr(10))
            fo.flush()
            print(json.dumps(row), flush=True)
            step = min(step * 1.5, 0.1)
        tail = {"done": True, "d_reached": d, "first_self_touch": touched, "stopped_small_step": step <= 0.004}
        fo.write(json.dumps(tail) + chr(10))
        print(json.dumps(tail), flush=True)


if __name__ == "__main__":
    a = sys.argv
    run(a[1], a[2], float(a[3]), a[4], float(a[5]) if len(a) > 5 else 0.1, float(a[6]) if len(a) > 6 else 4.0)
