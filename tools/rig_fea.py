"""3D voxel FEA of the whole assembled test rig: where the load goes, how far the gap opens, the first vibration modes.

  cad-bench-venv python tools/rig_fea.py <out folder> [--h 2.0] [--theta 20] [--rig rig_v46] [--set NAME=value,..] [--static] [--strong WALLS INFILL] [--test]

Model
- 8-node bricks of size h on the rig as assembled (cad/v2/rig_v46.py or --rig, 15 deg stand, deck level). Each brick's stiffness is the mean
  over 0.5 mm samples: plastic shell (the slicer's wall loops and top/bottom layers) or infill. A part has its own nodes; two parts
  share nodes only within TIE mm of a screw or dowel, so joints can open anywhere else (pessimistic).
- Stand feet fixed to the table. Linear, small strain.
- Solver: conjugate gradients with a two-level smoothed-aggregation preconditioner (rigid-body modes per aggregate); idea of the
  multigrid-CG of Amir, Aage, Lazarov, Struct Multidisc Optim 49 (2014) 815, but for parts with separate nodes.
Material
- PLA+: E 1973 MPa (eSUN PLA+ TDS V4.0, flexural), 1.23 g/cm3, nu 0.35. Infill: E x density^2.2 (gyroid power law, n = 2.2).
- Strength: 14 MPa between layers (the lowest printed PLA value found); 63 MPa along them (TDS). Limit used: 14 / 3 = 4.7 MPa, any direction.
Loads (each already the worst case, no dynamic model)
- shot: 41 N squeeze on each wheel (tyre D at the Ø17 band) + friction 0.7 x 41 N back along x
- kick: solenoid 20 N x 2 for the impact, pushed back into its cradle
- lean: a hand pressing 50 N down on motor A;  knock: 30 N sideways on motor A
"""
import json
import math
import os
import sys
import time

import numpy as np
import scipy.ndimage as ndi
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
E0, NU, RHO = 1973.0, 0.35, 1.23e-9         # MPa, -, tonne/mm3
GYROID_N, LIMIT = 2.2, 14.0 / 3
SUB = 0.5
TIE = 5.5
NORMAL, MEDIUM, STRONG, SOLID = (1.26, 0.15), (1.68, 0.20), (2.1, 0.40), (9.0, 1.0)     # wall thickness (loops x 0.42), infill
TOPBOT = 0.9                                                      # 5 top / 4 bottom layers of 0.2, mean
# part: (print axis, wall/infill) or (mass in grams) for bought parts
PLASTIC = {"deck": (2, NORMAL), "feed_deck": (2, NORMAL), "rail": (2, NORMAL), "sol_cradle": (2, NORMAL), "sol_strap": (2, STRONG),
           "saddle": (2, MEDIUM), "carrier": (1, MEDIUM), "stand": (1, NORMAL), "hub": (2, SOLID)}
BOUGHT = {"motor": 33.8, "solenoid": 100.0, "pin": 1.6}          # solenoid mass is an estimate
E_BOUGHT = 20000.0
TYRE_G = 8.0


# ---------------------------------------------------------------- voxels
def fill(v, f, org, n, s):
    """Inside test on sample centres: parity of the mesh crossings along z."""
    out = np.zeros(n, np.int32)
    p = (v - org) / s - 0.5 + np.array([1.3e-4, 2.7e-4, 0])
    for a, b, c in p[f]:
        x0, x1 = max(0, math.ceil(min(a[0], b[0], c[0]))), min(n[0] - 1, math.floor(max(a[0], b[0], c[0])))
        y0, y1 = max(0, math.ceil(min(a[1], b[1], c[1]))), min(n[1] - 1, math.floor(max(a[1], b[1], c[1])))
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if x0 > x1 or y0 > y1 or abs(det) < 1e-12:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1), indexing="ij")
        u = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / det
        w = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / det
        hit = (u >= 0) & (w >= 0) & (u + w <= 1)
        if not hit.any():
            continue
        z = np.ceil(a[2] + u[hit] * (b[2] - a[2]) + w[hit] * (c[2] - a[2])).astype(int).clip(0, n[2])
        ok = z < n[2]
        np.add.at(out, (X[hit][ok], Y[hit][ok], z[ok]), 1)
    return np.cumsum(out, axis=2) % 2 == 1


def shell(inside, axis, wall, s):
    """True where the slicer puts solid plastic: walls round each layer, top and bottom skins."""
    m = np.moveaxis(np.pad(inside, 1), axis + 0, 0)
    near = np.stack([ndi.distance_transform_edt(k, sampling=s) if k.any() else np.zeros(k.shape) for k in m]) <= wall + 0.5 * s
    k = max(1, round(TOPBOT / s))
    core = m.copy()
    for i in range(1, k + 1):
        core[i:] &= m[:-i]
        core[:-i] &= m[i:]
    r = m & (near | ~core)
    return np.moveaxis(r, 0, axis)[1:-1, 1:-1, 1:-1]


def hex_k():
    """8-node brick, unit size, E = 1: 24x24 (2x2x2 Gauss) and the strain matrix at the centre."""
    c = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)], float)
    D = np.zeros((6, 6))
    D[:3, :3] = NU
    D[range(3), range(3)] = 1 - NU
    D[range(3, 6), range(3, 6)] = (1 - 2 * NU) / 2
    D /= (1 + NU) * (1 - 2 * NU)

    def Bm(x):
        B = np.zeros((6, 24))
        for a in range(8):
            t = [x[i] if c[a, i] else 1 - x[i] for i in range(3)]
            g = [(1 if c[a, i] else -1) * np.prod([t[j] for j in range(3) if j != i]) for i in range(3)]
            for i in range(3):
                B[i, 3 * a + i] = g[i]
            B[3, 3 * a], B[3, 3 * a + 1] = g[1], g[0]
            B[4, 3 * a + 1], B[4, 3 * a + 2] = g[2], g[1]
            B[5, 3 * a], B[5, 3 * a + 2] = g[2], g[0]
        return B
    q = 0.5 + np.array([-1, 1]) / (2 * math.sqrt(3))
    K = sum(Bm((x, y, z)).T @ D @ Bm((x, y, z)) for x in q for y in q for z in q) / 8
    return K, D, Bm((0.5, 0.5, 0.5))


class Model:
    """parts: name -> (vertices, faces, print axis, (wall, infill)) or (vertices, faces, mass in tonnes)."""

    def __init__(self, parts, h, ties=(), glue=(), z_plane=0.0):
        self.h, m = h, int(round(h / SUB))
        lo = np.min([p[0].min(0) for p in parts.values()], axis=0)
        hi = np.max([p[0].max(0) for p in parts.values()], axis=0)
        self.org = np.array([math.floor(a / h) * h for a in lo]) - h
        self.org[2] = z_plane - (math.ceil((z_plane - lo[2]) / h) + 1) * h      # a grid plane on the deck's top face
        self.n = np.ceil((hi - self.org) / h).astype(int) + 1
        corner = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)])
        self.el, base = {}, 0
        cells, Es, Ms, tag, node_ijk, node_part = [], [], [], [], [], []
        self.names = list(parts)
        for ip, (name, p) in enumerate(parts.items()):
            a = np.floor((p[0].min(0) - self.org) / h).astype(int) - 0
            b = np.ceil((p[0].max(0) - self.org) / h).astype(int) + 0
            ins = fill(p[0], p[1], self.org + a * h, tuple((b - a) * m), SUB)
            if len(p) == 3:
                e, r = ins * E_BOUGHT, ins * (p[2] / (ins.sum() * SUB ** 3))
            else:
                wall, inf = p[3]
                sh = shell(ins, p[2], wall, SUB) if inf < 1 else ins
                e = np.where(sh, E0, np.where(ins, E0 * inf ** GYROID_N, 0))
                r = np.where(sh, RHO, np.where(ins, RHO * inf, 0))
            shp = [x for q in (b - a) for x in (q, m)]
            e, r, v = (np.asarray(x, float).reshape(shp).mean(axis=(1, 3, 5)) for x in (e, r, ins))
            keep = np.argwhere(v > 0.12)
            ijk = keep + a
            nd = (ijk[:, None, :] + corner[None]).reshape(-1, 3)
            uq, inv = np.unique(nd, axis=0, return_inverse=True)
            cells.append(inv.reshape(-1, 8) + base)
            Es.append(e[tuple(keep.T)]); Ms.append(r[tuple(keep.T)] * h ** 3); tag.append(np.full(len(keep), ip))
            node_ijk.append(uq); node_part.append(np.full(len(uq), ip))
            base += len(uq)
        self.cells, self.E, self.M, self.tag = map(np.concatenate, (cells, Es, Ms, tag))
        ijk, part = np.concatenate(node_ijk), np.concatenate(node_part)
        xyz = self.org + ijk * h
        # tie coincident nodes of different parts near screws, or everywhere for glued pairs
        near = np.zeros(len(ijk), bool)
        for p0, d, L in ties:
            t = ((xyz - p0) @ d).clip(0, L)
            near |= np.linalg.norm(xyz - p0 - t[:, None] * d, axis=1) < TIE
        key = np.ravel_multi_index(ijk.T, self.n + 2)
        parent = np.arange(len(ijk))
        order = np.argsort(key, kind="stable")
        pairs = {frozenset((self.names.index(a), self.names.index(b))) for a, b in glue}
        rows, cols = [], []
        for off in range(1, 5):
            i, j = order[:-off], order[off:]
            same = key[i] == key[j]
            i, j = i[same], j[same]
            g = np.array([frozenset((part[x], part[y])) in pairs for x, y in zip(i, j)], bool) if pairs and len(i) else np.zeros(len(i), bool)
            ok = (near[i] & near[j]) | g
            rows.append(i[ok]); cols.append(j[ok])
        rows, cols = np.concatenate(rows), np.concatenate(cols)
        nc, lab = sp.csgraph.connected_components(sp.coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(ijk),) * 2), directed=False)
        self.ties = len(ijk) - nc
        first = np.full(nc, -1)
        first[lab[::-1]] = parent[::-1]
        self.lab, self.ijk, self.part, self.xyz = lab, ijk[first], part[first], xyz[first]
        self.xyz_all, self.part_all = xyz, part
        self.cells = lab[self.cells]
        self.nn = nc
        self.K1, self.D, self.Bc = hex_k()
        dof = (self.cells[:, :, None] * 3 + np.arange(3)).reshape(-1, 24)
        self.dof = dof
        I = np.repeat(dof, 24, axis=1).ravel().astype(np.int32)
        J = np.tile(dof, (1, 24)).ravel().astype(np.int32)
        self.K = sp.csr_matrix(((self.E[:, None] * h * self.K1.ravel()[None]).ravel(), (I, J)), shape=(3 * nc,) * 2)
        mm = np.zeros(nc)
        np.add.at(mm, self.cells.ravel(), np.repeat(self.M / 8, 8))
        self.mass = np.repeat(mm, 3)

    def fix(self, nodes):
        free = np.ones(self.nn, bool)
        free[nodes] = False
        # bits of plastic hanging on nothing (a sliver cut off by the grid) are dropped
        g = sp.coo_matrix((np.ones(self.cells.size - len(self.cells)), (np.repeat(self.cells[:, 0], 7), self.cells[:, 1:].ravel())), shape=(self.nn,) * 2)
        _, lab = sp.csgraph.connected_components(g, directed=False)
        held = np.isin(lab, np.unique(lab[nodes]))
        self.loose = {self.names[k]: int(c) for k, c in zip(*np.unique(self.part[~held], return_counts=True))}
        self.free = free & held
        fd = np.repeat(self.free, 3)
        self.fd = np.flatnonzero(fd)
        self.A = self.K[self.fd][:, self.fd].tocsr()
        self._amg()

    def _amg(self):
        ids = np.flatnonzero(self.free)
        block = self.ijk[ids] // 3
        key = np.ravel_multi_index(block.T, self.n // 3 + 2) * len(self.names) + self.part[ids]
        # an aggregate must be one connected lump: split blocks by connectivity inside the block
        g = self.A[::3][:, ::3].tocoo()
        same = key[g.row] == key[g.col]
        nagg, agg = sp.csgraph.connected_components(sp.coo_matrix((np.ones(same.sum()), (g.row[same], g.col[same])), shape=(len(ids),) * 2), directed=False)
        x = self.xyz[ids]
        cen = np.stack([np.bincount(agg, x[:, i], nagg) / np.bincount(agg, minlength=nagg) for i in range(3)], 1)
        d = (x - cen[agg]) / self.h
        Rb = np.zeros((len(ids), 3, 6))
        Rb[:, range(3), range(3)] = 1
        Rb[:, 1, 3], Rb[:, 2, 3] = -d[:, 2], d[:, 1]
        Rb[:, 0, 4], Rb[:, 2, 4] = d[:, 2], -d[:, 0]
        Rb[:, 0, 5], Rb[:, 1, 5] = -d[:, 1], d[:, 0]
        r = np.repeat(np.arange(3 * len(ids)), 6)
        c = np.repeat(agg[:, None] * 6 + np.arange(6), 3, axis=0).ravel()
        P = sp.csr_matrix((Rb.reshape(-1), (r, c)), shape=(3 * len(ids), 6 * nagg))
        dinv = 1 / self.A.diagonal()
        DA = sp.diags(dinv) @ self.A
        v = np.random.default_rng(0).random(DA.shape[0])
        for _ in range(12):
            v = DA @ v
            lam = np.linalg.norm(v)
            v /= lam
        self.lam, self.dinv = lam * 1.1, dinv
        self.P = (P - (4 / 3 / self.lam) * (DA @ P)).tocsr()
        Ac = (self.P.T @ (self.A @ self.P)).tocsc()
        Ac += sp.diags(np.full(Ac.shape[0], 1e-9 * Ac.diagonal().max()))
        self.coarse = spla.splu(Ac, permc_spec="MMD_AT_PLUS_A", options=dict(SymmetricMode=True, DiagPivotThresh=0.0))
        self.R = self.P.T.tocsr()

    def _smooth(self, x, b):
        for w in (1.6, 0.75):                                              # two damped Jacobi steps, the same set both ways
            x = x + w / self.lam * self.dinv * (b - self.A @ x)
        return x

    def _prec(self, r):
        w = (1.6 / self.lam, 0.75 / self.lam)
        x = w[0] * self.dinv * r
        x = x + w[1] * self.dinv * (r - self.A @ x)
        x = x + self.P @ self.coarse.solve(self.R @ (r - self.A @ x))
        x = x + w[1] * self.dinv * (r - self.A @ x)
        return x + w[0] * self.dinv * (r - self.A @ x)

    def solve(self, b, tol=1e-6):
        x, r = np.zeros_like(b), b.copy()
        z = self._prec(r)
        p, rz, n0 = z.copy(), r @ z, np.linalg.norm(b)
        for self.its in range(1, 600):
            q = self.A @ p
            a = rz / (p @ q)
            x += a * p
            r -= a * q
            if np.linalg.norm(r) < tol * n0:
                return x
            z = self._prec(r)
            rz, old = r @ z, rz
            p = z + rz / old * p
        raise SystemExit("solver did not converge")

    def static(self, loads):
        """loads: [(node ids, force vector)], spread evenly."""
        f = np.zeros(3 * self.nn)
        for nodes, F in loads:
            for i in range(3):
                np.add.at(f, 3 * nodes + i, F[i] / len(nodes))
        u = np.zeros(3 * self.nn)
        u[self.fd] = self.solve(f[self.fd])
        return u

    def modes(self, k=4):
        n = len(self.fd)
        op = spla.LinearOperator((n, n), matvec=lambda b: self.solve(np.asarray(b).ravel(), 1e-5), dtype=float)
        w, v = spla.eigsh(self.A, k, M=sp.diags(self.mass[self.fd]), sigma=0, OPinv=op, tol=1e-3)
        return np.sqrt(w) / (2 * math.pi), v

    def stress(self, u):
        """von Mises in the solid plastic of each brick (strain at its centre x the plastic's own E)."""
        e = u[self.dof] @ self.Bc.T / self.h
        s = E0 * e @ self.D
        return np.sqrt(((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2) / 2 + 3 * (s[:, 3:] ** 2).sum(1))

    def nodes(self, part, box=None):
        k = self.names.index(part)
        m = self.part_all == k
        if box is not None:
            m &= np.all((self.xyz_all >= np.array(box[0])) & (self.xyz_all <= np.array(box[1])), axis=1)
        return np.unique(self.lab[m])


# ---------------------------------------------------------------- the rig
def rig(R, B, theta, h):
    g = R.parts(theta, 15)
    parts = {}
    for name, s in g.items():
        kind = next((k for k in list(PLASTIC) + list(BOUGHT) if name.rstrip("AB") == k or (k == "stand" and name.startswith("stand"))), None)
        if kind is None:
            continue                                                        # tyre, cap, leads, round: no stiffness; tyre mass is added below
        v, f = s.tessellate(0.05)
        v = np.array([[q.X, q.Y, q.Z] for q in v])
        f = np.array(f)
        parts[name] = (v, f, *PLASTIC[kind]) if kind in PLASTIC else (v, f, BOUGHT[kind] * 1e-6)
    ties = []
    for f in R.fasteners(theta, 15):
        if f["name"] in ("motor", "hub cap"):
            continue
        a = f["loc"] * B.Pos(0, 0, 0)
        b = f["loc"] * B.Pos(0, 0, -f["len"])
        p, q = (np.array([o.position.X, o.position.Y, o.position.Z]) for o in (a, b))
        L = np.linalg.norm(q - p)
        ties.append((p, (q - p) / L, L))
    glue = [("solenoid", "sol_cradle"), ("solenoid", "sol_strap")]
    for s in "AB":
        glue += [("motor" + s, "hub" + s), ("motor" + s, "carrier" + s), ("pin" + s, "carrier" + s), ("pin" + s, "saddle" + s)]
    m = Model(parts, h, ties, glue, R.TOP)
    feet = []
    zt = {}
    for y in ("stand-58", "stand+58"):                                      # the foot is the lower long edge, tilted by 15 deg
        v = parts[y][0]
        a = v[v[:, 0].argmin()]
        t = math.radians(15)
        nrm = np.array([math.sin(t), 0, math.cos(t)])
        nd = m.nodes(y)
        dist = m.xyz[nd] @ nrm
        feet.append(nd[dist < (v @ nrm).min() + 0.8 * h])
    m.fix(np.concatenate(feet))
    for s in "AB":                                                          # tyre rides on the hub
        nd = m.nodes("hub" + s)
        m.mass[np.repeat(nd * 3, 3) + np.tile(range(3), len(nd))] += TYRE_G * 1e-6 / len(nd)
    return m


def cases(m):
    A, B_, S = m.nodes("hubA"), m.nodes("hubB"), m.nodes("solenoid")
    ya = np.sign(m.xyz[A][:, 1].mean())
    N, T = 41.0, 0.7 * 41.0
    return {"shot": [(A, (-T, ya * N, 0)), (B_, (-T, -ya * N, 0))], "kick": [(S, (-40.0, 0, 0))],
            "lean": [(m.nodes("motorA"), (0, 0, -50.0))], "knock": [(m.nodes("motorA"), (0, ya * 30.0, 0))]}


def run(R, B, out, theta, h, log=print):
    t0 = time.time()
    m = rig(R, B, theta, h)
    log("theta %d, h %.1f: %d bricks, %d dof, %d tied nodes, loose %s, %.0f s" % (theta, h, len(m.cells), len(m.fd), m.ties, m.loose, time.time() - t0))
    res = {"theta": theta, "h": h, "mass_g": {}, "stress": {}}
    for i, n in enumerate(m.names):
        res["mass_g"][n] = round(m.M[m.tag == i].sum() * 1e6, 1)
    worst = np.zeros(len(m.cells))
    tied = np.zeros(m.nn, bool)
    cnt = np.bincount(m.lab, minlength=m.nn)
    tied[cnt > 1] = True
    edge = tied[m.cells].any(1)                                             # stress there is an artefact of the point-like tie
    for name, ld in cases(m).items():
        u = m.static(ld)
        U = u.reshape(-1, 3)
        s = m.stress(u)
        worst = np.maximum(worst, s)
        if name in ("shot", "kick"):                                        # which part gives way: its share of the strain energy
            e = u[m.dof]
            w = np.einsum("ij,jk,ik->i", e, m.K1, e) * m.E * m.h
            w = np.bincount(m.tag, w, len(m.names)) / w.sum()
            res[name + "_share"] = {n: round(float(x), 3) for n, x in zip(m.names, w) if x > 0.005}
        if name == "shot":
            a, b = m.nodes("hubA"), m.nodes("hubB")
            res["gap_open_mm"] = round(float(abs((U[a] - U[b]).mean(0)[1])), 4)
            res["wheel_back_mm"] = round(float(abs((U[a, 0].mean() + U[b, 0].mean()) / 2)), 4)
        res[name + "_max_mm"] = round(float(np.linalg.norm(U, axis=1).max()), 3)
        log("  %-6s max move %.3f mm, %d iterations, %.0f s" % (name, res[name + "_max_mm"], m.its, time.time() - t0))
    for i, n in enumerate(m.names):
        if n.rstrip("AB") in BOUGHT:
            continue
        q = worst[(m.tag == i) & ~edge]
        res["stress"][n] = [round(float(np.percentile(q, 50)), 2), round(float(np.percentile(q, 99)), 2), round(float(q.max()), 2)]
    res["modes_hz"] = [round(float(x), 1) for x in m.modes()[0]] if "--static" not in sys.argv else []
    log("  modes %s Hz, gap opens %.3f mm, %.0f s" % (res["modes_hz"], res["gap_open_mm"], time.time() - t0))
    os.makedirs(out, exist_ok=True)
    cen = m.xyz[m.cells].mean(1)
    np.savez_compressed(os.path.join(out, "fea_t%d.npz" % theta), cen=cen.astype("f4"), stress=worst.astype("f4"), tag=m.tag, names=m.names, h=h)
    json.dump(res, open(os.path.join(out, "fea_t%d.json" % theta), "w"), indent=1)
    return res


def box_mesh(a, b, c):
    v = np.array([[x, y, z] for x in (0, a) for y in (0, b) for z in (0, c)], float)
    f = [[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]
    return v, np.array(f)


def selftest():
    """Solid cantilever 100 x 12 x 6 against beam theory: tip deflection, first mode, root stress; then two screwed plates."""
    for h in (2.0, 1.5):
        L, b, t = 100.0 if h == 2 else 99.0, 12.0, 6.0
        m = Model({"beam": (*box_mesh(L, b, t), 2, SOLID)}, h)
        m.fix(m.nodes("beam", ((-1, -1, -1), (0.1, 99, 99))))
        tip = m.nodes("beam", ((L - 0.1, -1, -1), (L + 1, 99, 99)))
        u = m.static([(tip, (0, 0, -10.0))])
        I = b * t ** 3 / 12
        w = 10 * L ** 3 / (3 * E0 * I)
        f = 1.875 ** 2 / (2 * math.pi) * math.sqrt(E0 * I / (RHO * b * t * L ** 4))
        c = m.xyz[m.cells].mean(1)
        k = np.argmin(np.linalg.norm(c - [L / 2, b / 2, t], axis=1))
        s_th = 10 * (L - c[k, 0]) * (c[k, 2] - t / 2) / I
        print("h %.1f: tip %.3f / %.3f mm, mode %.1f / %.1f Hz, stress %.2f / %.2f MPa, mass %.2f / %.2f g, %d iterations" % (
            h, -u.reshape(-1, 3)[tip, 2].mean(), w, m.modes(2)[0][0], f, m.stress(u)[k], s_th, m.M.sum() * 1e6, L * b * t * RHO * 1e6, m.its))


if __name__ == "__main__":
    if "--test" in sys.argv:
        selftest()
        sys.exit()
    sys.path.insert(0, os.path.join(HERE, "..", "cad", "v2"))
    arg = lambda k, d: type(d)(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
    R = __import__(arg("--rig", "rig_v46"))
    import brep as B
    for kv in filter(None, arg("--set", "").split(",")):                    # try a layout value without editing the CAD: --set RIB_H=18
        k, v = kv.split("=", 1)
        assert hasattr(R, k), k
        setattr(R, k, eval(v.replace("/", ",")))
    if "--strong" in sys.argv:                                              # other slicer settings for saddle and carrier: --strong 4 0.2
        n = sys.argv.index("--strong")
        for k in ("saddle", "carrier"):
            PLASTIC[k] = (PLASTIC[k][0], (0.42 * int(sys.argv[n + 1]), float(sys.argv[n + 2])))
    r = run(R, B, sys.argv[1], arg("--theta", 20), arg("--h", 2.0), lambda s: print(s, flush=True))
    print(json.dumps(r, indent=1))
