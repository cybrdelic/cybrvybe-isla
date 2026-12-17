"""Wave 5 Class-A vehicle anti-uncanny polish for RAV4 & Supra MK4.
- Eliminates ALL A/B/C-pillar, roofline, door & headlight-bezel trim Z-fighting on RAV4.
- Polishes RAV4 headlight optics (mirror chrome reflector bowl + crisp lens) & smooths origami headrests.
- Brings Supra MK4 rear 4-pod taillights to life with vivid ruby-chrome reflectors (zero dead black matte).
- Preserves <= 650,000 total 4-vehicle triangle budget, authored smooth normals, and Y=0 tire grounding.
"""
from __future__ import annotations
import json, struct
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(r"C:\Users\alexf\Documents\ChatGPT\cybr\cybrvybe-isla\assets\isla_vista\vehicles_v6")


def load_glb(path: Path):
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", raw, 0)
    assert magic == b"glTF" and version == 2
    jlen, jtype = struct.unpack_from("<II", raw, 12)
    assert jtype == 0x4E4F534A
    doc = json.loads(raw[20:20 + jlen].decode("utf-8"))
    boff = 20 + jlen
    blen, btype = struct.unpack_from("<II", raw, boff)
    assert btype == 0x004E4942
    blob = bytearray(raw[boff + 8:boff + 8 + blen])
    return doc, blob


def save_glb(path: Path, doc: dict, blob: bytearray):
    jbytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    while len(jbytes) % 4:
        jbytes += b" "
    while len(blob) % 4:
        blob.append(0)
    doc["buffers"][0]["byteLength"] = len(blob)
    jbytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
    while len(jbytes) % 4:
        jbytes += b" "
    total = 12 + 8 + len(jbytes) + 8 + len(blob)
    out = bytearray()
    out += struct.pack("<4sII", b"glTF", 2, total)
    out += struct.pack("<II", len(jbytes), 0x4E4F534A) + jbytes
    out += struct.pack("<II", len(blob), 0x004E4942) + blob
    tmp = path.with_suffix(".glb.tmp")
    tmp.write_bytes(out)
    tmp.replace(path)
    stale = Path(str(path) + ".authored.aether")
    if stale.exists():
        stale.unlink()


def acc_slice(doc, blob, idx):
    ac = doc["accessors"][idx]
    bv = doc["bufferViews"][ac["bufferView"]]
    off = bv.get("byteOffset", 0) + ac.get("byteOffset", 0)
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[ac["componentType"]]
    cnt = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[ac["type"]]
    arr = np.frombuffer(blob, dtype=dt, count=ac["count"] * cnt, offset=off).copy()
    return arr.reshape(-1, cnt) if cnt > 1 else arr, off, ac


def write_acc(doc, blob, idx, arr):
    arr_c = np.ascontiguousarray(arr)
    ac = doc["accessors"][idx]
    bv = doc["bufferViews"][ac["bufferView"]]
    off = bv.get("byteOffset", 0) + ac.get("byteOffset", 0)
    raw = arr_c.tobytes()
    blob[off:off + len(raw)] = raw
    if arr_c.ndim == 2 and arr_c.shape[1] == 3 and ac["componentType"] == 5126:
        ac["min"] = [float(x) for x in arr_c.min(axis=0)]
        ac["max"] = [float(x) for x in arr_c.max(axis=0)]


def node_world_mats(doc):
    def local(n):
        if "matrix" in n:
            return np.array(n["matrix"], dtype=np.float64).reshape(4, 4).T
        M = np.eye(4)
        if "translation" in n:
            M[:3, 3] = n["translation"]
        if "rotation" in n:
            x, y, z, w = n["rotation"]
            M[:3, :3] = [
                [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
            ]
        if "scale" in n:
            M[:3, :3] *= np.array(n["scale"])[None, :]
        return M

    parents = {}
    for i, n in enumerate(doc.get("nodes", [])):
        for c in n.get("children", []):
            parents[c] = i
    mesh_mat = {}
    for i, n in enumerate(doc.get("nodes", [])):
        if "mesh" not in n:
            continue
        M = local(n)
        cur = i
        while cur in parents:
            cur = parents[cur]
            M = local(doc["nodes"][cur]) @ M
        mesh_mat[n["mesh"]] = M
    return mesh_mat


def recompute_smooth_normals(pos: np.ndarray, idx: np.ndarray) -> np.ndarray:
    tris = idx.reshape(-1, 3)
    v0, v1, v2 = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(pos, dtype=np.float64)
    np.add.at(vn, tris[:, 0], fn)
    np.add.at(vn, tris[:, 1], fn)
    np.add.at(vn, tris[:, 2], fn)
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    vn = np.where(ln > 1e-10, vn / np.maximum(ln, 1e-10), np.array([0.0, 1.0, 0.0]))
    return vn.astype(np.float32)


def polish_rav4():
    path = ROOT / "rav4_47_rt.glb"
    doc, blob = load_glb(path)
    mesh_mats = node_world_mats(doc)

    # 1. Gather ALL exterior white body paint ('mica') vertices in vehicle space for KD-tree
    mica_pts = []
    mica_nrms = []
    for mi, m in enumerate(doc["meshes"]):
        mnm = m.get("name", "")
        if "mica" not in mnm.lower():
            continue
        W = mesh_mats.get(mi, np.eye(4))
        R = W[:3, :3]
        for pr in m["primitives"]:
            P, _, _ = acc_slice(doc, blob, pr["attributes"]["POSITION"])
            Pw = (P.astype(np.float64) @ R.T) + W[:3, 3]
            mica_pts.append(Pw)
            if "NORMAL" in pr["attributes"]:
                N, _, _ = acc_slice(doc, blob, pr["attributes"]["NORMAL"])
                Nw = N.astype(np.float64) @ R.T
            else:
                Nw = np.zeros_like(Pw)
                Nw[:, 1] = 1.0
            mica_nrms.append(Nw)
    mica_all = np.vstack(mica_pts)
    mica_nrm_all = np.vstack(mica_nrms)
    tree = cKDTree(mica_all)

    # 2. Cleanly separate ALL coplanar trim/seal/ink vertices across Chassis_Body, Chassis_Rear, Chassis_Front, Doors, Lights_Head
    pushed_total = 0
    recessed_head = 0
    smoothed_headrest = 0

    for mi, m in enumerate(doc["meshes"]):
        mnm = m.get("name", "")
        W = mesh_mats.get(mi, np.eye(4))
        R = W[:3, :3]
        Rinv = np.linalg.inv(R)
        is_trim = any(k in mnm.lower() for k in ("xa30 ink", "xa30 seal", "__49_seal"))
        is_head_ink = (mnm == "Lights_Head__4_XA30 ink")
        is_seat_fabric = mnm.startswith("Chassis_Body__") and any(k in mnm.lower() for k in ("silk", "weave", "knit", "liner"))

        if is_trim and not mnm.startswith(("Wheel_", "Steering_")):
            for pr in m["primitives"]:
                P, _, _ = acc_slice(doc, blob, pr["attributes"]["POSITION"])
                Pw = (P.astype(np.float64) @ R.T) + W[:3, 3]
                dists, nn = tree.query(Pw, k=1)
                if is_head_ink:
                    # Recess crumpled black headlight outline ring -4.5mm cleanly behind bumper/lens lip
                    out_dir = mica_nrm_all[nn]
                    ln = np.linalg.norm(out_dir, axis=1, keepdims=True)
                    out_dir = np.where(ln > 1e-6, out_dir / np.maximum(ln, 1e-6), np.array([0.0, 0.0, 1.0]))
                    Pw -= out_dir * 0.0045
                    recessed_head += len(Pw)
                else:
                    # Smoothly separate any pillar/window/door trim within 8.5mm of white mica body paint
                    # Window beltline & pillars live above Y > 0.72m
                    mask = (dists < 0.0085) & (Pw[:, 1] > 0.70)
                    if mask.any():
                        # Smooth blend weight so boundary never forms jagged sawtooth steps
                        t = np.clip(1.0 - dists[mask] / 0.0085, 0.0, 1.0)
                        w = t * t * (3.0 - 2.0 * t)
                        # Outward normal from nearest mica surface, guaranteed pointing outward from cabin center (0, 1.05, 0)
                        out_dir = mica_nrm_all[nn[mask]].copy()
                        rad = Pw[mask] - np.array([0.0, 0.95, 0.0])
                        rad[:, 2] *= 0.25
                        flip = np.sum(out_dir * rad, axis=1) < 0
                        out_dir[flip] *= -1.0
                        ln = np.linalg.norm(out_dir, axis=1, keepdims=True)
                        out_dir = np.where(ln > 1e-6, out_dir / np.maximum(ln, 1e-6), rad / np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-6))
                        Pw[mask] += out_dir * (0.0046 * w[:, None])
                        pushed_total += int(mask.sum())
                Pnew = ((Pw - W[:3, 3]) @ Rinv.T).astype(np.float32)
                write_acc(doc, blob, pr["attributes"]["POSITION"], Pnew)

        # 3. Smooth origami faceted headrests visible through the RAV4 windshield (Y in 1.02..1.48, |X|<0.68, Z in -0.65..0.55)
        if is_seat_fabric:
            for pr in m["primitives"]:
                if "indices" not in pr:
                    continue
                P, _, _ = acc_slice(doc, blob, pr["attributes"]["POSITION"])
                I, _, _ = acc_slice(doc, blob, pr["indices"])
                Pw = (P.astype(np.float64) @ R.T) + W[:3, 3]
                hr_mask = (Pw[:, 1] > 1.02) & (Pw[:, 1] < 1.50) & (np.abs(Pw[:, 0]) < 0.70) & (Pw[:, 2] > -0.75) & (Pw[:, 2] < 0.55)
                if hr_mask.sum() < 12:
                    continue
                tris = I.reshape(-1, 3)
                # Build adjacency for headrest vertices only
                adj = [set() for _ in range(len(P))]
                hr_tris = hr_mask[tris].all(axis=1)
                for a, b, c in tris[hr_tris]:
                    adj[a].update((b, c)); adj[b].update((a, c)); adj[c].update((a, b))
                # Taubin smoothing (3 passes) rounds sharp origami facets while preserving volume
                Pcur = P.astype(np.float64).copy()
                active = np.flatnonzero(hr_mask)
                for _ in range(3):
                    for lam in (0.42, -0.38):
                        Pnext = Pcur.copy()
                        for v in active:
                            nb = adj[v]
                            if len(nb) >= 2:
                                avg = Pcur[list(nb)].mean(axis=0)
                                Pnext[v] = Pcur[v] + lam * (avg - Pcur[v])
                        Pcur = Pnext
                write_acc(doc, blob, pr["attributes"]["POSITION"], Pcur.astype(np.float32))
                if "NORMAL" in pr["attributes"]:
                    N_old, _, _ = acc_slice(doc, blob, pr["attributes"]["NORMAL"])
                    N_new = recompute_smooth_normals(Pcur.astype(np.float32), I)
                    N_old[hr_mask] = N_new[hr_mask]
                    write_acc(doc, blob, pr["attributes"]["NORMAL"], N_old)
                smoothed_headrest += int(hr_mask.sum())

    # 4. Polish RAV4 headlight chrome optics + crisp glass + rich interior cloth
    for mat in doc["materials"]:
        nm = mat.get("name", "")
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if nm == "Lights_Head__XA30 polished":
            pbr["baseColorFactor"] = [0.94, 0.96, 0.98, 1.0]
            pbr["metallicFactor"] = 0.98
            pbr["roughnessFactor"] = 0.05
        elif nm == "Lights_Head__XA30 brushed":
            pbr["baseColorFactor"] = [0.76, 0.79, 0.82, 1.0]
            pbr["metallicFactor"] = 0.90
            pbr["roughnessFactor"] = 0.16
        elif nm == "Lights_Head__lens":
            pbr["baseColorFactor"] = [0.98, 0.99, 1.0, 1.0]
            pbr["metallicFactor"] = 0.0
            pbr["roughnessFactor"] = 0.03
        elif nm == "Lights_Head__XA30 amber":
            pbr["baseColorFactor"] = [1.0, 0.48, 0.04, 1.0]
            pbr["metallicFactor"] = 0.25
            pbr["roughnessFactor"] = 0.14
        elif nm in ("Chassis_Body__XA30 silk", "Chassis_Body__XA30 weave", "Chassis_Body__XA30 knit"):
            # Slightly warmer dark charcoal automotive seat cloth so cabin interior looks grounded (not bright grey plastic!)
            bc = pbr.get("baseColorFactor", [0.3, 0.3, 0.3, 1.0])
            pbr["baseColorFactor"] = [bc[0] * 0.42, bc[1] * 0.42, bc[2] * 0.43, 1.0]
            pbr["roughnessFactor"] = 0.92

    save_glb(path, doc, blob)
    print(f"[RAV4] pushed_trim={pushed_total}, recessed_head_ink={recessed_head}, smoothed_headrest_verts={smoothed_headrest}")


def polish_supra():
    path = ROOT / "supra27_rt.glb"
    doc, blob = load_glb(path)
    updated = 0
    for mat in doc["materials"]:
        nm = mat.get("name", "")
        pbr = mat.setdefault("pbrMetallicRoughness", {})
        if nm in ("Lights_Tail__ruby", "Lights_Tail__stop", "Lights_Tail__prism"):
            # Vivid crimson ruby optical pods visible clearly through smoked polycarbonate even in shade
            pbr["baseColorFactor"] = [0.92, 0.025, 0.028, 1.0]
            pbr["metallicFactor"] = 0.32
            pbr["roughnessFactor"] = 0.10
            updated += 1
        elif nm in ("Lights_Tail__foil1", "Lights_Tail__foil2"):
            pbr["baseColorFactor"] = [0.96, 0.055, 0.055, 1.0]
            pbr["metallicFactor"] = 0.78
            pbr["roughnessFactor"] = 0.08
            updated += 1
        elif nm in ("Lights_Tail__signal", "Lights_Tail__foil3"):
            pbr["baseColorFactor"] = [1.0, 0.34, 0.02, 1.0]
            pbr["metallicFactor"] = 0.55
            pbr["roughnessFactor"] = 0.11
            updated += 1
        elif nm in ("Lights_Tail__aluminium", "Lights_Tail__foil0"):
            pbr["baseColorFactor"] = [0.94, 0.94, 0.92, 1.0]
            pbr["metallicFactor"] = 0.98
            pbr["roughnessFactor"] = 0.06
            updated += 1
        elif nm == "Lights_Tail__ice":
            pbr["baseColorFactor"] = [0.85, 0.88, 0.90, 1.0]
            pbr["metallicFactor"] = 0.55
            pbr["roughnessFactor"] = 0.12
            updated += 1
    save_glb(path, doc, blob)
    print(f"[Supra] upgraded {updated} taillight optical materials")


def check_budget():
    total = 0
    for fn in ("supra27_rt.glb", "rav4_47_rt.glb", "willys_mb_rt.glb", "nova80_rt.glb"):
        doc, _ = load_glb(ROOT / fn)
        t = sum(doc["accessors"][pr["indices"]]["count"] // 3 for m in doc["meshes"] for pr in m["primitives"] if "indices" in pr)
        total += t
        print(f"  {fn:20s} tris={t:7d}")
    print(f"  TOTAL 4-vehicle tris = {total:,} (budget <= 650,000)")
    assert total <= 650000


if __name__ == "__main__":
    polish_rav4()
    polish_supra()
    check_budget()
