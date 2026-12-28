"""2D plane-stress FEA of a flywheel tyre section: radial contact stiffness, ripple and spin growth.

Model (the tyre's mid-plane, the round's side as a rigid flat):
- Polar grid of 4-node quads over r_in..r_out; an element is TPU if its centre lies inside the tyre shape
  (outer band + inner band + N leaning spokes), otherwise it is removed. Inner radius fixed to the hub.
- Contact: a rigid frictionless flat pushed radially into the top of the tyre by delta (active set).
  Force per mm of width from the plane-stress solve, times an effective contact width across the tyre
  b = min(W, 2 sqrt(2 R_round delta)) (the round is curved across the tyre width). ASSUMED, crude.
- Spin: body force rho w^2 r, outer-band radial growth.
- Linear elastic, small strain: good for trends between geometries, not for absolute numbers. The printed
  coupon test (weights on the tyre) is what calibrates it.

Material ASSUMED: TPU 95A, E = 26 MPa (range 20-40: filament datasheets give 26-30 MPa for 95A),
nu = 0.45, rho = 1210 kg/m^3.

Usage: python tools/tyre_fea.py <job: solid | sweep:<N>> <out.json>
"""
import json
import math
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

E, NU, RHO = 26.0, 0.45, 1.21e-9          # MPa (N/mm^2), -, tonne/mm^3 (so rho w^2 r is N/mm^3)
R_OUT, W_TYRE, R_ROUND = 22.5, 12.0, 7.85


def shape_solid(r_in, r_out):
    return lambda r, th: np.ones_like(r, dtype=bool)


def shape_spoked(r_in, r_out, n, ts, lean_deg, t_out, t_in=1.0):
    """Outer band t_out, inner band t_in, n straight spokes leaning by lean_deg (thickness ts)."""
    lean = math.radians(lean_deg)
    r0, r1 = r_in + t_in, r_out - t_out

    def inside(r, th):
        m = (r >= r1) | (r <= r0)
        # spoke k runs from (r0, phi_k) to (r1, phi_k + dphi), dphi from the lean
        x, y = r * np.cos(th), r * np.sin(th)
        dphi = math.atan2((r1 - r0) * math.tan(lean), r1)
        for k in range(n):
            ph = 2 * math.pi * k / n
            ax, ay = r0 * math.cos(ph), r0 * math.sin(ph)
            bx, by = r1 * math.cos(ph + dphi), r1 * math.sin(ph + dphi)
            vx, vy = bx - ax, by - ay
            L2 = vx * vx + vy * vy
            t = np.clip(((x - ax) * vx + (y - ay) * vy) / L2, 0, 1)
            dx, dy = x - (ax + t * vx), y - (ay + t * vy)
            m |= (dx * dx + dy * dy) <= (ts / 2) ** 2
        return m
    return inside


class Mesh:
    def __init__(self, r_in, r_out, inside, dr=0.2, ds=0.2, phase=0.0):
        nr = max(4, int(round((r_out - r_in) / dr)))
        nt = int(round(2 * math.pi * (r_in + r_out) / 2 / ds))
        rs = np.linspace(r_in, r_out, nr + 1)
        ts = np.linspace(0, 2 * math.pi, nt + 1)[:-1] + phase
        R, T = np.meshgrid(rs, ts, indexing="ij")                    # (nr+1, nt)
        self.xy = np.stack([R.ravel() * np.cos(T.ravel()), R.ravel() * np.sin(T.ravel())], 1)
        idx = np.arange((nr + 1) * nt).reshape(nr + 1, nt)
        e = []
        for i in range(nr):
            for j in range(nt):
                jn = (j + 1) % nt
                e.append((idx[i, j], idx[i, jn], idx[i + 1, jn], idx[i + 1, j]))
        e = np.array(e)
        rc = (rs[:-1, None] + rs[1:, None]) / 2 * np.ones((1, nt))
        tc = (ts[None, :] + np.roll(ts, -1)[None, :] + np.where(np.arange(nt) == nt - 1, 2 * math.pi, 0)[None, :]) / 2
        keep = inside(rc.ravel(), (tc * np.ones((nr, 1))).ravel())
        self.el = e[keep]
        used = np.unique(self.el)
        remap = -np.ones(len(self.xy), int)
        remap[used] = np.arange(len(used))
        self.xy = self.xy[used]
        self.el = remap[self.el]
        self.rr = np.hypot(self.xy[:, 0], self.xy[:, 1])
        self.inner = np.where(np.isclose(self.rr, r_in))[0]
        self.r_in, self.r_out = r_in, r_out
        self.K = self._stiffness()

    def _stiffness(self):
        D = E / (1 - NU * NU) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
        g = 1 / math.sqrt(3)
        X = self.xy[self.el]                                          # (ne, 4, 2)
        ne = len(self.el)
        Ke = np.zeros((ne, 8, 8))
        for xi, eta in ((-g, -g), (g, -g), (g, g), (-g, g)):
            dN = 0.25 * np.array([[-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)],
                                  [-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)]])
            J = np.einsum("ak,nkb->nab", dN, X)
            det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
            inv = np.stack([np.stack([J[:, 1, 1], -J[:, 0, 1]], 1), np.stack([-J[:, 1, 0], J[:, 0, 0]], 1)], 1) / det[:, None, None]
            dNx = np.einsum("nab,bk->nak", inv, dN)                   # (ne, 2, 4)
            Bm = np.zeros((ne, 3, 8))
            Bm[:, 0, 0::2] = dNx[:, 0]
            Bm[:, 1, 1::2] = dNx[:, 1]
            Bm[:, 2, 0::2] = dNx[:, 1]
            Bm[:, 2, 1::2] = dNx[:, 0]
            Ke += np.einsum("nia,ij,njb->nab", Bm, D, Bm) * np.abs(det)[:, None, None]
        dofs = np.stack([2 * self.el, 2 * self.el + 1], 2).reshape(ne, 8)
        rows = np.repeat(dofs, 8, 1).ravel()
        cols = np.tile(dofs, (1, 8)).ravel()
        n = 2 * len(self.xy)
        return sp.csr_matrix((Ke.ravel(), (rows, cols)), shape=(n, n))

    def solve(self, fixed, fvals, F=None):
        n = 2 * len(self.xy)
        F = np.zeros(n) if F is None else F
        u = np.zeros(n)
        u[fixed] = fvals
        free = np.setdiff1d(np.arange(n), fixed)
        rhs = F[free] - self.K[free][:, fixed] @ u[fixed]
        u[free] = spla.spsolve(self.K[free][:, free].tocsc(), rhs)
        return u

    def contact(self, delta):
        """Rigid flat y = r_out - delta pressed down on the top. Returns force per mm width (N/mm)."""
        base = np.concatenate([2 * self.inner, 2 * self.inner + 1])
        top = np.where(self.xy[:, 1] > self.r_out - delta - 1e-9)[0]
        act = top[(self.xy[top, 1] > self.r_out - delta)]
        for _ in range(12):
            fixed = np.concatenate([base, 2 * act + 1])
            vals = np.concatenate([np.zeros(len(base)), (self.r_out - delta) - self.xy[act, 1]])
            u = self.solve(fixed, vals)
            reac = self.K @ u
            fy = reac[2 * act + 1]
            # release nodes pulled by the flat (tension), add nodes that now poke through
            keep = act[fy < 1e-9]
            yy = self.xy[:, 1] + u[1::2]
            poke = np.where((yy > self.r_out - delta + 1e-6) & (self.xy[:, 1] > 0))[0]
            new = np.union1d(keep, poke)
            if len(new) == len(act) and np.all(new == np.sort(act)):
                break
            act = new
        return -float(np.sum(reac[2 * act + 1])), u

    def spin_growth(self, rpm):
        w = rpm * 2 * math.pi / 60
        n = 2 * len(self.xy)
        F = np.zeros(n)
        # lumped nodal body force: element area / 4 per node
        X = self.xy[self.el]
        a = 0.5 * np.abs((X[:, 2, 0] - X[:, 0, 0]) * (X[:, 3, 1] - X[:, 1, 1]) - (X[:, 3, 0] - X[:, 1, 0]) * (X[:, 2, 1] - X[:, 0, 1]))
        for k in range(4):
            nd = self.el[:, k]
            np.add.at(F, 2 * nd, RHO * w * w * X[:, k, 0] * a / 4)
            np.add.at(F, 2 * nd + 1, RHO * w * w * X[:, k, 1] * a / 4)
        base = np.concatenate([2 * self.inner, 2 * self.inner + 1])
        u = self.solve(base, np.zeros(len(base)), F)
        out = np.where(np.isclose(self.rr, self.r_out))[0]
        ur = (u[2 * out] * self.xy[out, 0] + u[2 * out + 1] * self.xy[out, 1]) / self.r_out
        return float(ur.max()), float(ur.min())


def width(delta):
    return min(W_TYRE, 2 * math.sqrt(2 * R_ROUND * max(delta, 1e-6)))


def evaluate(r_in, inside, label, n_spokes=None):
    res = {"label": label}
    phases = [0.0] if n_spokes is None else [0.0, math.pi / n_spokes]       # contact over a spoke / between
    curves = []
    for ph in phases:
        m = Mesh(r_in, R_OUT, inside, phase=ph)
        pts = []
        for dlt in (0.5, 1.0, 1.5, 2.0):
            f_per_mm, _ = m.contact(dlt)
            pts.append((dlt, f_per_mm * width(dlt)))
        curves.append(pts)
        if ph == 0.0:
            res["growth_6500"] = m.spin_growth(6500)[0]
            res["growth_10000"] = m.spin_growth(10000)[0]
            res["n_el"] = len(m.el)
    res["F"] = [[d, round(f, 2)] for d, f in curves[0]]
    if len(curves) > 1:
        res["F_between"] = [[d, round(f, 2)] for d, f in curves[1]]
        res["ripple_1mm"] = abs(curves[0][1][1] - curves[1][1][1]) / ((curves[0][1][1] + curves[1][1][1]) / 2)
    res["k_1mm"] = curves[0][1][1] / 1.0
    return res


def main():
    job, out = sys.argv[1], sys.argv[2]
    rows = []
    if job == "solid":
        rows.append(evaluate(18.0, shape_solid(18.0, R_OUT), "solid 4.5 (current)"))
    elif job.startswith("sweep:"):
        n = int(job.split(":")[1])
        for lean in (0.0, 30.0, 45.0):
            for ts in (0.8, 1.2, 1.6):
                for t_out in (1.5, 2.0):
                    lab = "N%d ts%.1f lean%.0f out%.1f" % (n, ts, lean, t_out)
                    r = evaluate(16.0, shape_spoked(16.0, R_OUT, n, ts, lean, t_out), lab, n)
                    r.update({"N": n, "ts": ts, "lean": lean, "t_out": t_out})
                    rows.append(r)
                    print(json.dumps(r), flush=True)
    for r in rows:
        print(json.dumps(r), flush=True)
    with open(out, "w") as f:
        json.dump(rows, f, indent=1)


if __name__ == "__main__":
    main()
