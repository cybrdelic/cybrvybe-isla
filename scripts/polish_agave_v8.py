"""Wave 5 museum-grade botanical upgrade for sb_agave_succulent_cluster.glb.
Replaces the smooth teal plastic star with a gnarled, powdery-glaucous coastal Blue Agave
featuring organic leaf cup/curl, burgundy marginal teeth, sharp terminal apical spines,
withered dry tan basal leaves at the soil line, and 1024x1024 embedded PBR albedo/MR/normal maps.
Strictly OPAQUE fast-path, minY = 0.000.
"""
from __future__ import annotations
import io, json, math, struct
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path(r"C:\Users\alexf\Documents\ChatGPT\cybr\cybrvybe-isla\assets\isla_props\micro_craft_v2\sb_agave_succulent_cluster.glb")


def fbm2(u, v, seed=11):
    rng = np.random.default_rng(seed)
    out = np.zeros_like(u, dtype=np.float32)
    amp = 0.5
    for freq in (4, 8, 16, 32, 64):
        tab = rng.random((freq, freq), dtype=np.float32)
        x = (u * freq) % freq
        y = (v * freq) % freq
        x0 = np.floor(x).astype(int)
        y0 = np.floor(y).astype(int)
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        fx = x - x0; fy = y - y0
        fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
        val = ((1 - fx) * (1 - fy) * tab[y0, x0] + fx * (1 - fy) * tab[y0, x1] +
               (1 - fx) * fy * tab[y1, x0] + fx * fy * tab[y1, x1])
        out += amp * val
        amp *= 0.5
    return out


def make_agave_textures(size=512):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    # U = across leaf width (0=left edge, 0.5=midrib, 1=right edge), V = base(0) to tip(1)
    edge = np.abs(xx - 0.5) * 2.0  # 0 center, 1 margin
    n1 = fbm2(xx * 1.5, yy * 2.5, seed=71)
    n2 = fbm2(xx * 6.0, yy * 14.0, seed=93)
    veins = 0.5 + 0.5 * np.sin(xx * 95.0 * math.pi + n1 * 4.5)
    # Powdery glaucous blue-sage farina wax streaks (authentic California Agave americana / attenuata!)
    farina = np.clip((n1 - 0.35) * 1.45 + 0.28 * (1.0 - yy * 0.5), 0.0, 1.0)
    base_col = np.array([0.23, 0.34, 0.30], dtype=np.float32)     # deep olive-blue-green core
    wax_col  = np.array([0.52, 0.62, 0.59], dtype=np.float32)     # chalky silvery-sage farina bloom
    heart_col = np.array([0.46, 0.54, 0.36], dtype=np.float32)    # warmer pale chartreuse leaf base
    tip_col  = np.array([0.16, 0.07, 0.05], dtype=np.float32)     # dark mahogany-burgundy apical spine
    margin_col = np.array([0.29, 0.14, 0.09], dtype=np.float32)   # reddish-brown spiny margin

    col = base_col[None, None, :] * (1.0 - 0.58 * farina[:, :, None]) + wax_col[None, None, :] * (0.58 * farina[:, :, None])
    # Pale warm base heart near V < 0.25
    base_w = np.clip(1.0 - yy / 0.28, 0.0, 1.0) ** 1.6
    col = col * (1.0 - 0.45 * base_w[:, :, None]) + heart_col[None, None, :] * (0.45 * base_w[:, :, None])
    # Lengthwise vascular striations + subtle sun-scorch speckles
    col *= (0.91 + 0.13 * veins[:, :, None] + 0.08 * (n2[:, :, None] - 0.5))
    # Reddish-brown fibrous margin + dark mahogany terminal tip (V > 0.89)
    m_w = np.clip((edge - 0.84) / 0.16, 0.0, 1.0) ** 1.5
    t_w = np.clip((yy - 0.87) / 0.11, 0.0, 1.0) ** 1.8
    col = col * (1.0 - 0.65 * m_w[:, :, None]) + margin_col[None, None, :] * (0.65 * m_w[:, :, None])
    col = col * (1.0 - t_w[:, :, None]) + tip_col[None, None, :] * t_w[:, :, None]
    albedo = np.clip(col * 255.0, 0, 255).astype(np.uint8)

    # Roughness (G channel in glTF MR): powdery wax is matte 0.64-0.80, rubbed streaks & hard tip 0.38-0.48
    rough = np.clip(0.54 + 0.24 * farina - 0.18 * t_w + 0.08 * (n2 - 0.5), 0.34, 0.86)
    mr = np.zeros((size, size, 3), dtype=np.uint8)
    mr[:, :, 0] = 255
    mr[:, :, 1] = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
    mr[:, :, 2] = 0

    # Normal map from veins + farina micro-relief
    h = 0.45 * veins + 0.35 * n2 + 0.20 * n1
    gx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * 2.2
    gy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * 2.2
    nx, ny, nz = -gx, -gy, np.ones_like(h)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([(nx / ln * 0.5 + 0.5), (ny / ln * 0.5 + 0.5), (nz / ln * 0.5 + 0.5)], axis=-1)
    nrm_u8 = np.clip(nrm * 255.0, 0, 255).astype(np.uint8)

    def to_png(arr):
        bio = io.BytesIO()
        Image.fromarray(arr).save(bio, format="PNG", optimize=True)
        return bio.getvalue()

    # Dry weathered basal leaf textures (256x256)
    ds = 256
    dy, dx = np.mgrid[0:ds, 0:ds].astype(np.float32) / ds
    dn = fbm2(dx * 4.0, dy * 8.0, seed=131)
    dvein = 0.5 + 0.5 * np.sin(dx * 55.0 * math.pi + dn * 3.0)
    dcol = np.stack([
        0.38 + 0.16 * dn + 0.06 * dvein,
        0.30 + 0.12 * dn + 0.04 * dvein,
        0.20 + 0.08 * dn,
    ], axis=-1) * (0.72 + 0.28 * dy[:, :, None])
    dry_albedo = np.clip(dcol * 255.0, 0, 255).astype(np.uint8)
    dry_mr = np.zeros((ds, ds, 3), dtype=np.uint8)
    dry_mr[:, :, 0] = 255; dry_mr[:, :, 1] = 224; dry_mr[:, :, 2] = 0
    return to_png(albedo), to_png(mr), to_png(nrm_u8), to_png(dry_albedo), to_png(dry_mr)


def build_leaf(length, max_w, thick, pitch_rad, yaw_rad, curl, twist, droop, center_off, rng, include_teeth=True):
    """Build a thick fleshy cupped agave leaf with real V-trough cross-section, terminal spine & marginal teeth."""
    n_len = 8
    n_cross = 6  # top 3 + bottom 3 forming solid watertight fleshy succulent cross-section
    verts = []
    uvs = []
    tris = []

    cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)
    # Cross-section angles: top left -> top mid (cupped concave) -> top right -> bot right -> bot mid (convex keel) -> bot left
    xs_prof = np.array([-1.0, -0.45, 0.0, 0.45, 1.0, 0.45, 0.0, -0.45], dtype=np.float32)
    ys_prof = np.array([ 0.18, -0.10, -0.22, -0.10, 0.18, -0.58, -0.82, -0.58], dtype=np.float32)
    us_prof = np.array([ 0.0,   0.26,  0.50,  0.74, 1.0,   0.74,  0.50,  0.26], dtype=np.float32)
    n_ring = len(xs_prof)

    # Centerline points along leaf
    ring_bases = []
    for i in range(n_len):
        t = i / (n_len - 1)
        # Authentic lance-spatulate agave width profile: narrows slightly at neck, widens mid-blade, tapers sharply to spine
        w = max_w * (0.58 + 0.55 * math.sin(t * math.pi * 0.92) ** 0.72) * (1.0 - 0.94 * (t ** 2.6))
        th = thick * (1.0 - 0.88 * (t ** 1.4)) + 0.003
        # S-curve arch: rises at pitch, arches outward/downward with gravity droop & upturned/recurved tip
        r_dist = length * t
        arch_y = r_dist * math.sin(pitch_rad) - droop * (t ** 2.1) * length + curl * math.sin(t * math.pi) * 0.06
        arch_r = r_dist * math.cos(pitch_rad) + 0.04 * (t ** 1.5)
        # Slight natural lateral wave
        lat = math.sin(t * 2.7 + yaw_rad) * 0.025 * t
        ang_local = pitch_rad - droop * 1.9 * t
        tw = twist * t

        base_idx = len(verts)
        ring_bases.append(base_idx)
        for j in range(n_ring):
            lx = xs_prof[j] * w * 0.5
            ly = ys_prof[j] * th
            # Apply leaf twist around centerline
            ct, st = math.cos(tw), math.sin(tw)
            rx = lx * ct - ly * st
            ry = lx * st + ly * ct
            # Rotate local cross-section by tangent pitch
            ca, sa = math.cos(ang_local), math.sin(ang_local)
            fr = arch_r - ry * sa
            fy = arch_y + ry * ca
            fx = rx + lat
            # Transform to world by yaw + offset
            wx = center_off[0] + fr * cy - fx * sy
            wy = center_off[1] + fy
            wz = center_off[2] + fr * sy + fx * cy
            verts.append([wx, wy, wz])
            uvs.append([us_prof[j], t * 0.94])

    # Connect rings
    for i in range(n_len - 1):
        b0, b1 = ring_bases[i], ring_bases[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            tris.append([b0 + j, b1 + j, b1 + jn])
            tris.append([b0 + j, b1 + jn, b0 + jn])

    # Sharp terminal apical spine cone (solid mahogany needle tip!)
    last_ring = ring_bases[-1]
    last_c = np.mean(verts[last_ring:last_ring + n_ring], axis=0)
    prev_c = np.mean(verts[ring_bases[-2]:ring_bases[-2] + n_ring], axis=0)
    tip_dir = last_c - prev_c
    tip_dir /= max(1e-6, np.linalg.norm(tip_dir))
    spine_tip_idx = len(verts)
    verts.append((last_c + tip_dir * (0.042 * length)).tolist())
    uvs.append([0.5, 1.0])
    for j in range(n_ring):
        jn = (j + 1) % n_ring
        tris.append([last_ring + j, spine_tip_idx, last_ring + jn])

    # Fine marginal teeth along left (j=0) and right (j=4) edges on living leaves (verified outward CCW winding!)
    if include_teeth:
        for i in range(2, n_len - 1, 2):
            for side_j, sgn in ((0, -1.0), (4, 1.0)):
                p0 = np.array(verts[ring_bases[i] + side_j])
                p_prev = np.array(verts[ring_bases[i - 1] + side_j])
                p_next = np.array(verts[ring_bases[i + 1] + side_j])
                tvec = p_next - p_prev
                tvec /= max(1e-6, np.linalg.norm(tvec))
                out = np.array([-sy * sgn, 0.15, cy * sgn])
                out /= np.linalg.norm(out)
                tooth_tip = p0 + out * 0.015 + tvec * 0.008
                p_a = p0 - tvec * 0.009
                p_b = p0 + tvec * 0.009
                p_c = p0 + np.array([0.0, -0.006, 0.0])
                tb = len(verts)
                verts.extend([p_a.tolist(), p_b.tolist(), p_c.tolist(), tooth_tip.tolist()])
                uvs.extend([[0.02, 0.96], [0.02, 0.96], [0.02, 0.96], [0.5, 0.99]])
                center_t = 0.25 * (p_a + p_b + p_c + tooth_tip)
                pts_t = [p_a, p_b, p_c, tooth_tip]
                for ia, ib, ic in ((0, 1, 3), (1, 2, 3), (2, 0, 3)):
                    tri_c = (pts_t[ia] + pts_t[ib] + pts_t[ic]) / 3.0
                    fn = np.cross(pts_t[ib] - pts_t[ia], pts_t[ic] - pts_t[ia])
                    if np.dot(fn, tri_c - center_t) < 0.0:
                        tris.append([tb + ia, tb + ic, tb + ib])
                    else:
                        tris.append([tb + ia, tb + ib, tb + ic])

    return np.array(verts, dtype=np.float32), np.array(uvs, dtype=np.float32), np.array(tris, dtype=np.uint32)


def merge_parts(parts):
    vs, us, ts = [], [], []
    off = 0
    for v, u, t in parts:
        vs.append(v); us.append(u); ts.append(t + off)
        off += len(v)
    V = np.vstack(vs)
    U = np.vstack(us)
    T = np.vstack(ts)
    # Compute smooth vertex normals
    v0, v1, v2 = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    N = np.zeros_like(V, dtype=np.float64)
    np.add.at(N, T[:, 0], fn); np.add.at(N, T[:, 1], fn); np.add.at(N, T[:, 2], fn)
    ln = np.linalg.norm(N, axis=1, keepdims=True)
    N = np.where(ln > 1e-10, N / np.maximum(ln, 1e-10), np.array([0.0, 1.0, 0.0])).astype(np.float32)
    return V, N, U, T.ravel()


def build_agave_glb():
    rng = np.random.default_rng(808)
    living = []
    dry = []

    # Main hero rosette + 2 smaller offset coastal pups (compact ~4.8k-tri botanical clump, 0 inverted normals!)
    rosettes = [
        (np.array([0.0, 0.05, 0.0]), 1.00, 20),
        (np.array([0.32, 0.03, 0.19]), 0.56, 11),
        (np.array([-0.28, 0.03, -0.22]), 0.48, 9),
    ]
    for center, sc, n_leaves in rosettes:
        # Withered dry papery tan basal leaves hugging the soil line
        for k in range(max(4, n_leaves // 4)):
            yaw = k * 2.39996 + rng.uniform(-0.3, 0.3)
            v, u, t = build_leaf(
                length=0.46 * sc * rng.uniform(0.82, 1.15),
                max_w=0.10 * sc, thick=0.022 * sc,
                pitch_rad=math.radians(rng.uniform(4, 14)),
                yaw_rad=yaw, curl=-0.4, twist=rng.uniform(-0.25, 0.25),
                droop=rng.uniform(0.18, 0.30),
                center_off=center + np.array([0.0, 0.02, 0.0]), rng=rng, include_teeth=False
            )
            dry.append((v, u, t))

        # Living glaucous succulent leaves in golden-angle phyllotaxis with organic asymmetry
        for k in range(n_leaves):
            frac = k / max(1, n_leaves - 1)  # 0=innermost upright spear, 1=outermost sprawling blade
            yaw = k * 2.399963 + rng.uniform(-0.14, 0.14)
            pitch = math.radians(82.0 - 68.0 * (frac ** 0.78) + rng.uniform(-5.5, 5.5))
            length = (0.34 + 0.42 * math.sin(frac * math.pi * 0.78 + 0.25)) * sc * rng.uniform(0.90, 1.12)
            max_w = (0.068 + 0.058 * frac) * sc
            thick = (0.028 + 0.018 * (1.0 - frac * 0.4)) * sc
            droop = (0.04 + 0.36 * (frac ** 1.35)) * rng.uniform(0.8, 1.25)
            curl = rng.uniform(-0.6, 0.8)
            twist = rng.uniform(-0.24, 0.24) * frac
            v, u, t = build_leaf(
                length, max_w, thick, pitch, yaw, curl, twist, droop,
                center + np.array([0.0, 0.04 + 0.04 * (1.0 - frac), 0.0]),
                rng=rng, include_teeth=(frac > 0.35)
            )
            living.append((v, u, t))

    V1, N1, U1, I1 = merge_parts(living)
    V2, N2, U2, I2 = merge_parts(dry)

    # Exact Y=0.000 grounding across both primitives
    min_y = float(min(V1[:, 1].min(), V2[:, 1].min()))
    V1[:, 1] -= min_y
    V2[:, 1] -= min_y

    alb_png, mr_png, nrm_png, dry_alb_png, dry_mr_png = make_agave_textures(1024)

    blob = bytearray()
    bvs = []
    accs = []

    def add_bv(data: bytes, target=None):
        while len(blob) % 4:
            blob.append(0)
        off = len(blob)
        blob.extend(data)
        bv = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        idx = len(bvs)
        bvs.append(bv)
        return idx

    def add_acc(arr, target, comp_type, atype, minmax=False):
        bv = add_bv(np.ascontiguousarray(arr).tobytes(), target)
        ac = {"bufferView": bv, "componentType": comp_type, "count": len(arr), "type": atype}
        if minmax:
            ac["min"] = [float(x) for x in arr.min(axis=0)]
            ac["max"] = [float(x) for x in arr.max(axis=0)]
        idx = len(accs)
        accs.append(ac)
        return idx

    prims = []
    for mat_i, (V, N, U, I) in enumerate([(V1, N1, U1, I1), (V2, N2, U2, I2)]):
        prims.append({
            "attributes": {
                "POSITION": add_acc(V, 34962, 5126, "VEC3", True),
                "NORMAL": add_acc(N, 34962, 5126, "VEC3"),
                "TEXCOORD_0": add_acc(U, 34962, 5126, "VEC2"),
            },
            "indices": add_acc(I, 34963, 5125, "SCALAR"),
            "material": mat_i,
        })

    img_bvs = [add_bv(p) for p in (alb_png, mr_png, nrm_png, dry_alb_png, dry_mr_png)]
    images = [{"bufferView": bv, "mimeType": "image/png"} for bv in img_bvs]
    textures = [{"sampler": 0, "source": i} for i in range(len(images))]

    doc = {
        "asset": {"version": "2.0", "generator": "Antigravity Wave 5 Botanical Author"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "sb_agave_succulent_cluster", "mesh": 0}],
        "meshes": [{"name": "sb_agave_succulent_cluster", "primitives": prims}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": images,
        "textures": textures,
        "materials": [
            {
                "name": "Agave_Glaucous_Leaf",
                "alphaMode": "OPAQUE",
                "doubleSided": False,
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicRoughnessTexture": {"index": 1},
                    "metallicFactor": 0.0,
                    "roughnessFactor": 1.0,
                },
                "normalTexture": {"index": 2, "scale": 1.15},
            },
            {
                "name": "Agave_Dry_Basal",
                "alphaMode": "OPAQUE",
                "doubleSided": False,
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 3},
                    "metallicRoughnessTexture": {"index": 4},
                    "metallicFactor": 0.0,
                    "roughnessFactor": 1.0,
                },
            },
        ],
        "accessors": accs,
        "bufferViews": bvs,
        "buffers": [{"byteLength": len(blob)}],
    }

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
    tmp = OUT.with_suffix(".glb.tmp")
    tmp.write_bytes(out)
    tmp.replace(OUT)
    stale = Path(str(OUT) + ".authored.aether")
    if stale.exists():
        stale.unlink()
    total_tris = (len(I1) + len(I2)) // 3
    print(f"[Agave v8] Wrote {OUT.name}: {total_tris:,} tris, minY={min(V1[:,1].min(), V2[:,1].min()):.4f}, maxY={max(V1[:,1].max(), V2[:,1].max()):.3f}, bytes={len(out):,}")


if __name__ == "__main__":
    build_agave_glb()
