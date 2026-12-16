"""Bake compact, AAA-grade showroom real-time drivable GLBs from the newest
Supra-27, RAV4-47, and Willys-MB CAD builds into canonical driving orientation:
  +Z = Forward, +X = Left (+X LHD driver / -X JDM RHD), +Y = Up, Y=0 = tire road contact.

Key guarantees:
  1. Per-part proportional QEM decimation BEFORE material merging (zero cross-part
     welding across double-sided sheets -> eliminates non-manifold & inverted normal tears).
  2. Vectorized 38-deg crease-angle normal splitting so body panels, pillars,
     grilles, and trim stay razor-crisp with zero pillow-shading.
  3. UVs + compact embedded baseColorTextures (<= 512px) preserved on textured models
     (Willys WWII star/stencils/tread/canvas & RAV4 textures) with authored alpha modes.
  4. Exact door hinge pivots measured directly from physical hinge meshes.
"""
from __future__ import annotations

import json
import math
import pathlib
import sys
import time
from collections import defaultdict

import numpy as np
import open3d as o3d
import trimesh
from PIL import Image

OUT_DIR = pathlib.Path(r"C:\Users\alexf\Documents\ChatGPT\cybr\cybrvybe-isla\assets\isla_vista\vehicles")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def compute_creased_normals(verts: np.ndarray, faces: np.ndarray, crease_deg: float = 38.0) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """Compute crisp corner-split normals without welding across sharp edges.
    Returns (new_verts, new_faces, new_normals, face_corner_to_orig_vert_idx).
    """
    n_f = len(faces)
    if n_f == 0:
        return verts, faces, np.zeros_like(verts), None

    v0 = verts[faces[:, 0]]
    v1 = verts[faces[:, 1]]
    v2 = verts[faces[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fl = np.linalg.norm(fn, axis=1, keepdims=True)
    valid = fl[:, 0] > 1e-10
    fn = np.divide(fn, np.maximum(fl, 1e-12), out=np.zeros_like(fn), where=valid[:, None])
    fn[~valid] = [0.0, 1.0, 0.0]

    # Accumulate weighted smooth vertex normals per vertex first
    vn_smooth = np.zeros_like(verts, dtype=np.float64)
    wfn = fn.astype(np.float64) * np.maximum(fl, 1e-12)
    for c in range(3):
        np.add.at(vn_smooth, faces[:, c], wfn)
    vnl = np.linalg.norm(vn_smooth, axis=1, keepdims=True)
    vn_smooth = np.divide(vn_smooth, np.maximum(vnl, 1e-12))

    # For every face corner, check dot(face_normal, smooth_vert_normal);
    # corners exceeding crease_deg detach cleanly to flat/faceted normal!
    cos_thresh = math.cos(math.radians(crease_deg))
    corner_vidx = faces.reshape(-1)
    corner_fidx = np.repeat(np.arange(n_f, dtype=np.int32), 3)
    dots = np.sum(fn[corner_fidx] * vn_smooth[corner_vidx], axis=1)

    sharp_mask = dots < cos_thresh
    if not np.any(sharp_mask):
        return verts.astype(np.float32), faces.astype(np.int32), vn_smooth.astype(np.float32), None

    # Emit split vertices cleanly ONLY for corners where crease angle exceeds threshold
    n_base = len(verts)
    sharp_ids = np.flatnonzero(sharp_mask)
    new_verts = np.vstack([verts, verts[corner_vidx[sharp_ids]]]).astype(np.float32)
    new_normals = np.vstack([vn_smooth, fn[corner_fidx[sharp_ids]]]).astype(np.float32)
    new_corner_vidx = corner_vidx.copy()
    new_corner_vidx[sharp_ids] = n_base + np.arange(len(sharp_ids), dtype=np.int32)
    orig_map = np.concatenate([np.arange(n_base, dtype=np.int32), corner_vidx[sharp_ids]])
    return new_verts, new_corner_vidx.reshape(n_f, 3).astype(np.int32), new_normals, orig_map


def decimate_part_clean(
    v_in: np.ndarray,
    f_in: np.ndarray,
    uv_in: np.ndarray | None,
    target_tris: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """Decimate a SINGLE sub-part independently without welding disparate seams, preserve UVs & normals."""
    v = np.asarray(v_in, dtype=np.float32)
    f = np.asarray(f_in, dtype=np.int32)
    n_tris = len(f)
    uv = np.asarray(uv_in, dtype=np.float32) if (uv_in is not None and len(uv_in) == len(v)) else None

    if n_tris > target_tris and n_tris >= 24 and target_tris >= 12:
        mesh = o3d.geometry.TriangleMesh()
        mesh.vertices = o3d.utility.Vector3dVector(v.astype(np.float64))
        mesh.triangles = o3d.utility.Vector3iVector(f.astype(np.int32))
        mesh.remove_degenerate_triangles()
        mesh.remove_duplicated_triangles()
        cur = len(mesh.triangles)
        if cur > target_tris:
            mesh = mesh.simplify_quadric_decimation(
                target_number_of_triangles=int(target_tris),
                maximum_error=max(1e-12,(float(np.linalg.norm(np.ptp(v,axis=0)))*.001)**2),
                boundary_weight=24.0,
            )
        dv = np.asarray(mesh.vertices, dtype=np.float32)
        df = np.asarray(mesh.triangles, dtype=np.int32)
        if len(df) > 0 and len(dv) > 0:
            # Verify decimated winding agrees with nearest original triangles (fixes any rare QEM fold-overs)
            src_ctr = (v[f[:, 0]] + v[f[:, 1]] + v[f[:, 2]]) * (1.0 / 3.0)
            src_fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            dec_ctr = (dv[df[:, 0]] + dv[df[:, 1]] + dv[df[:, 2]]) * (1.0 / 3.0)
            dec_fn = np.cross(dv[df[:, 1]] - dv[df[:, 0]], dv[df[:, 2]] - dv[df[:, 0]])

            pc = o3d.geometry.PointCloud()
            pc.points = o3d.utility.Vector3dVector(src_ctr.astype(np.float64))
            kdt = o3d.geometry.KDTreeFlann(pc)
            flip_count = 0
            for i in range(len(df)):
                k, idx, d2 = kdt.search_knn_vector_3d(dec_ctr[i].astype(np.float64), 1)
                if k > 0 and d2[0] < 0.04:
                    if float(np.dot(dec_fn[i], src_fn[idx[0]])) < -1e-12:
                        # Check if opposing double-sided shell exists at same location before flipping
                        k2, idx2, d2_2 = kdt.search_knn_vector_3d(dec_ctr[i].astype(np.float64), 4)
                        has_same_dir = any(
                            d2_2[j] < 0.002 and float(np.dot(dec_fn[i], src_fn[idx2[j]])) > 0.0
                            for j in range(k2)
                        )
                        if not has_same_dir:
                            df[i, 1], df[i, 2] = df[i, 2], df[i, 1]
                            flip_count += 1

            # Accept QEM only if both surfaces stay close in both directions.
            # Keep authored geometry if a narrow panel vanishes at the target budget.
            def within(points,vertices,faces):
                surface=o3d.t.geometry.RaycastingScene()
                surface.add_triangles(np.ascontiguousarray(vertices,dtype=np.float32),
                                      np.ascontiguousarray(faces,dtype=np.uint32))
                distances=surface.compute_distance(np.ascontiguousarray(points,dtype=np.float32)).numpy()
                return np.isfinite(distances).all() and distances.max() <= tolerance
            tolerance=np.clip(.002*np.linalg.norm(np.ptp(v,axis=0)),.0005,.004)
            if not (within(np.vstack([v,src_ctr]),dv,df) and within(np.vstack([dv,dec_ctr]),v,f)):
                dv,df=v,f

            if uv is not None and dv is not v:
                # Interpolate in the source face instead of snapping to one
                # corner. Preserve the original topology on UV seam meshes.
                unique,inv=np.unique(v,axis=0,return_inverse=True)
                first=np.full(len(unique),len(v),dtype=np.int64)
                inv=inv.reshape(-1)
                np.minimum.at(first,inv,np.arange(len(v)))
                if not np.allclose(uv,uv[first[inv]],rtol=0,atol=1e-6):
                    dv,df=v,f
                else:
                    source=o3d.t.geometry.RaycastingScene()
                    source.add_triangles(np.ascontiguousarray(v,dtype=np.float32),np.ascontiguousarray(f,dtype=np.uint32))
                    hit=source.compute_closest_points(np.ascontiguousarray(dv,dtype=np.float32))
                    a,b=hit["primitive_uvs"].numpy().T
                    corners=uv[f[hit["primitive_ids"].numpy()]]
                    uv=np.einsum("ij,ijk->ik",np.stack((1-a-b,a,b),axis=1),corners)
            v, f = dv, df

    v_out, f_out, n_out, orig_map = compute_creased_normals(v, f, crease_deg=38.0)
    if uv is not None and orig_map is not None:
        uv = uv[orig_map]
    return v_out, f_out, n_out, uv


def compact_texture_image(tex_img) -> Image.Image | None:
    if tex_img is None:
        return None
    try:
        im = tex_img.convert("RGBA" if "A" in tex_img.getbands() or "transparency" in tex_img.info else "RGB")
        w, h = im.size
        max_dim = 512
        if max(w, h) > max_dim:
            scale = max_dim / float(max(w, h))
            im = im.resize((max(8, int(round(w * scale))), max(8, int(round(h * scale)))), Image.Resampling.LANCZOS)
        return im
    except Exception:
        return None


def extract_pbr_props(mat, force_mat_name: str | None = None, preserve_texture: bool = False) -> dict:
    """Read clean PBR material params from trimesh PBRMaterial/SimpleMaterial."""
    name = force_mat_name or (getattr(mat, "name", None) or "mat")
    bc = [0.65, 0.65, 0.65, 1.0]
    metallic = 0.0
    roughness = 0.45
    double_sided = bool(getattr(mat, "doubleSided", False)) if mat is not None else False
    if hasattr(mat, "baseColorFactor") and mat.baseColorFactor is not None:
        arr = np.asarray(mat.baseColorFactor, dtype=np.float32).flatten()
        if len(arr) >= 3:
            if arr.max() > 1.5:
                arr = arr / 255.0
            bc = [float(arr[0]), float(arr[1]), float(arr[2]), float(arr[3]) if len(arr) > 3 else 1.0]
    elif hasattr(mat, "main_color") and mat.main_color is not None:
        arr = np.asarray(mat.main_color, dtype=np.float32).flatten() / 255.0
        if len(arr) >= 3:
            bc = [float(arr[0]), float(arr[1]), float(arr[2]), float(arr[3]) if len(arr) > 3 else 1.0]
    if hasattr(mat, "metallicFactor") and mat.metallicFactor is not None:
        metallic = float(mat.metallicFactor)
    if hasattr(mat, "roughnessFactor") and mat.roughnessFactor is not None:
        roughness = float(mat.roughnessFactor)

    tex_img = getattr(mat, "baseColorTexture", None)
    compact_tex = compact_texture_image(tex_img) if preserve_texture else None
    if compact_tex is not None:
        # Leave baseColorFactor bright when baseColorTexture is embedded directly!
        if hasattr(mat, "baseColorFactor") and mat.baseColorFactor is not None:
            pass
        else:
            bc = [1.0, 1.0, 1.0, 1.0]
    elif tex_img is not None:
        try:
            small = tex_img.convert("RGB").resize((64, 64))
            arr_img = np.asarray(small, dtype=np.float32) / 255.0
            lin = np.where(arr_img <= 0.04045, arr_img / 12.92, np.power((arr_img + 0.055) / 1.055, 2.4))
            mean_lin = lin.mean(axis=(0, 1))
            bc = [bc[0] * float(mean_lin[0]), bc[1] * float(mean_lin[1]), bc[2] * float(mean_lin[2]), 1.0]
        except Exception:
            pass

    maps = {}
    for key in ("normalTexture","metallicRoughnessTexture","emissiveTexture","occlusionTexture"):
        image=getattr(mat,key,None)
        if image is not None:
            maps[key]=compact_texture_image(image)
    params={k:getattr(mat,k) for k in ("alphaCutoff","emissiveFactor") if getattr(mat,k,None) is not None}
    return {
        "maps":maps,"params":params,"mode":getattr(mat,"alphaMode",None) or "OPAQUE",
        "name": str(name),
        "baseColorFactor": [max(0.,min(1.,x)) for x in bc[:3]]+[float(bc[3]) if len(bc)>3 else 1.],
        "metallicFactor": max(0.0, min(1.0, metallic)),
        "roughnessFactor": max(0.02, min(1.0, roughness)),
        "doubleSided": double_sided,
        "tex": compact_tex,
    }


def merge_and_decimate_bucket(meshes_and_mats: list[tuple[trimesh.Trimesh, np.ndarray | None, dict]], budget_tris: int, group_name: str):
    """Allocate triangle budget per material, decimate EACH sub-part cleanly BEFORE merging, keep UVs & crease normals."""
    by_mat: dict[str, list[tuple[trimesh.Trimesh, np.ndarray | None]]] = defaultdict(list)
    mat_props: dict[str, dict] = {}
    for tm, uv, mp in meshes_and_mats:
        if len(tm.faces) == 0:
            continue
        mn = mp["name"]
        by_mat[mn].append((tm, uv))
        if mn not in mat_props:
            mat_props[mn] = mp

    if not by_mat:
        return []

    def mat_priority(mn_low: str) -> float:
        if any(k in mn_low for k in ("paint", "mica", "body", "pacific", "glass", "clear", "ruby", "polycarb", "lens", "crown", "chrome", "bright", "alloy", "cast silver", "polished", "signal", "stop", "foil", "prism")):
            return 4.8
        if any(k in mn_low for k in ("leather", "hide", "trim", "rubber", "tread", "tyre", "tire", "canvas", "dash", "satin", "rim", "brake")):
            return 1.8
        if any(k in mn_low for k in ("detail20", "primer", "steel", "zinc", "iron", "drawn", "felt", "isolator", "spring", "rust", "phosphate", "adhesive", "seal", "liner", "backing")):
            return 0.25
        return 1.0

    mat_items = [(mn, lst, mat_props[mn]) for mn, lst in by_mat.items()]
    weights = [sum(len(tm.faces) for tm, _ in lst) * mat_priority(mn.lower()) for mn, lst, _ in mat_items]
    w_sum = sum(weights) + 1e-6

    results = []
    for (mn, lst, mp), w in zip(mat_items, weights):
        frac = w / w_sum
        mn_low = mn.lower()
        is_hero_paint = any(k in mn_low for k in ("paint", "mica", "body", "pacific")) and "detail20" not in mn_low
        floor_tris = 450
        if is_hero_paint:
            if group_name == "Chassis_Body":
                floor_tris = 30000
            elif group_name in ("Chassis_Front", "Chassis_Rear"):
                floor_tris = 12000
            elif group_name in ("Door_FL", "Door_FR"):
                floor_tris = 6000
        src_mat_tris = sum(len(tm.faces) for tm, _ in lst)
        mat_tgt = max(min(src_mat_tris, floor_tris), int(round(budget_tris * frac)))

        # Decimate each sub-part independently FIRST, preserving sharp seams & winding!
        dec_v_list, dec_f_list, dec_n_list, dec_uv_list = [], [], [], []
        has_any_uv = False
        v_off = 0
        for tm, uv in lst:
            part_tris = len(tm.faces)
            part_tgt = max(12, int(round(mat_tgt * (part_tris / max(1, src_mat_tris)))))
            v_p, f_p, n_p, uv_p = decimate_part_clean(tm.vertices, tm.faces, uv, part_tgt)
            if len(f_p) == 0:
                continue
            dec_v_list.append(v_p)
            dec_n_list.append(n_p)
            dec_f_list.append(f_p + v_off)
            if uv_p is not None and (mp["tex"] is not None or mp["maps"]):
                dec_uv_list.append(uv_p)
                has_any_uv = True
            else:
                dec_uv_list.append(np.zeros((len(v_p), 2), dtype=np.float32))
            v_off += len(v_p)

        if not dec_f_list:
            continue

        all_v = np.vstack(dec_v_list)
        all_f = np.vstack(dec_f_list)
        all_n = np.vstack(dec_n_list)
        dec = trimesh.Trimesh(vertices=all_v, faces=all_f, vertex_normals=all_n, process=False)

        pbr_kwargs = dict(
            name=f"{group_name}__{mn}",
            baseColorFactor=mp["baseColorFactor"],
            metallicFactor=mp["metallicFactor"],
            roughnessFactor=mp["roughnessFactor"],
            alphaMode=mp["mode"], **mp["params"],
            doubleSided=bool(mp["doubleSided"]),
        )
        if has_any_uv:
            pbr_kwargs.update(mp["maps"])
            if mp["tex"] is not None:
                pbr_kwargs["baseColorTexture"]=mp["tex"]
            pbr = trimesh.visual.material.PBRMaterial(**pbr_kwargs)
            dec.visual = trimesh.visual.TextureVisuals(uv=np.vstack(dec_uv_list), material=pbr)
        else:
            pbr = trimesh.visual.material.PBRMaterial(**pbr_kwargs)
            dec.visual = trimesh.visual.TextureVisuals(material=pbr)
        results.append((mn, dec))
    return results


def build_vehicle(spec: dict) -> dict:
    t0 = time.time()
    src_path = pathlib.Path(spec["src"])
    print(f"\n=== Baking {spec['id']} from {src_path} ===")
    scene = trimesh.load(str(src_path), force="scene")
    R_canon = np.array(spec["R_canon"], dtype=np.float64)
    preserve_tex = bool(spec.get("preserve_textures", False))

    raw_items = []
    gmin = np.array([1e9, 1e9, 1e9])
    gmax = np.array([-1e9, -1e9, -1e9])

    for node_name in scene.graph.nodes_geometry:
        mat4, geom_name = scene.graph[node_name]
        g = scene.geometry[geom_name]
        if not isinstance(g, trimesh.Trimesh) or len(g.faces) == 0:
            continue
        if spec.get("skip_fn") and spec["skip_fn"](node_name, len(g.faces)):
            continue
        M = np.eye(4, dtype=np.float64)
        M[:3, :3] = R_canon
        T = M @ np.asarray(mat4, dtype=np.float64)
        v = trimesh.transform_points(np.asarray(g.vertices, dtype=np.float64), T).astype(np.float32)
        f = np.asarray(g.faces, dtype=np.int32)
        if np.linalg.det(T[:3, :3]) < 0:
            f = f[:, ::-1].copy()
        tm = trimesh.Trimesh(vertices=v, faces=f, process=False)
        uv = getattr(g.visual, "uv", None)
        if uv is not None and len(uv) == len(v):
            uv = np.asarray(uv, dtype=np.float32).copy()
        else:
            uv = None

        mat_override = spec["mat_override"](node_name, g.visual.material) if spec.get("mat_override") else None
        mp = extract_pbr_props(getattr(g.visual, "material", None), force_mat_name=mat_override, preserve_texture=preserve_tex)
        bmin, bmax = v.min(axis=0), v.max(axis=0)
        gmin = np.minimum(gmin, bmin)
        gmax = np.maximum(gmax, bmax)
        if spec.get("steer_hub") is not None and node_name.lower().startswith("controls_"):
            # A material batch can contain the fixed column and rotating rim.
            # Recover disconnected islands using position indices across UV seams.
            positions, index=np.unique(np.round(v,6),axis=0,return_inverse=True)
            topology=trimesh.Trimesh(vertices=positions,faces=index.reshape(-1)[f],process=False)
            pieces=trimesh.graph.connected_components(topology.face_adjacency,nodes=np.arange(len(f)),min_len=1)
            hub=R_canon@np.asarray(spec["steer_hub"])
            axis=R_canon@np.asarray((.765,.644,0.))
            for face_ids in pieces:
                ids,remap=np.unique(f[face_ids],return_inverse=True)
                verts=v[ids]
                local=verts-hub
                axial=local@axis
                radial=np.linalg.norm(local-axial[:,None]*axis,axis=1)
                moving=axial.min()>=-.065 and axial.max()<=.08 and radial.max()<=.24
                name=("controls_rotating_" if moving else "column_fixed_")+node_name
                part=trimesh.Trimesh(vertices=verts,faces=remap.reshape(-1,3),process=False)
                raw_items.append((name,part,None if uv is None else uv[ids],mp,verts.min(axis=0),verts.max(axis=0)))
        else:
            raw_items.append((node_name, tm, uv, mp, bmin, bmax))

    cx = 0.5 * (gmin[0] + gmax[0])
    cz = 0.5 * (gmin[2] + gmax[2])
    ground_y = float(spec.get("ground_y_override", gmin[1]))
    shift = np.array([-cx, -ground_y, -cz], dtype=np.float32)
    print(f"  kept {len(raw_items)} sub-meshes; raw canonical ext={np.round(gmax - gmin, 3)}, ground_y={ground_y:.3f}")

    buckets: dict[str, list[tuple[trimesh.Trimesh, np.ndarray | None, dict]]] = defaultdict(list)
    bucket_bounds: dict[str, list[np.ndarray]] = {}
    door_hinge_pts: dict[str, list[np.ndarray]] = defaultdict(list)
    door_body_bounds: dict[str, list[np.ndarray]] = {}

    for node_name, tm, uv, mp, bmin, bmax in raw_items:
        tm.vertices = tm.vertices + shift
        nbmin = bmin + shift
        nbmax = bmax + shift
        ctr = 0.5 * (nbmin + nbmax)
        ext = nbmax - nbmin
        grp = spec["classify"](node_name, mp["name"], ctr, ext, nbmin, nbmax)
        if grp is None:
            continue
        if grp in ("Door_FL","Door_FR"):
            label=node_name.lower()
            if ("door glass" in label or "pane" in label or "window_glass" in label) and not any(t in label for t in ("seal","strip","frame","guide","channel")):
                mp=dict(mp,name="MovingPane_"+mp["name"])
        buckets[grp].append((tm, uv, mp))
        if grp not in bucket_bounds:
            bucket_bounds[grp] = [nbmin.copy(), nbmax.copy()]
        else:
            bucket_bounds[grp][0] = np.minimum(bucket_bounds[grp][0], nbmin)
            bucket_bounds[grp][1] = np.maximum(bucket_bounds[grp][1], nbmax)

        nl = node_name.lower()
        if grp in ("Door_FL", "Door_FR"):
            if spec.get("hinge_fn") and spec["hinge_fn"](nl):
                door_hinge_pts[grp].append(ctr.copy())
            if not any(part in nl for part in ("mirror","trim","handle","glass","seal","gasket","lock","hinge")):
                if grp not in door_body_bounds:
                    door_body_bounds[grp] = [nbmin.copy(), nbmax.copy()]
                else:
                    door_body_bounds[grp][0] = np.minimum(door_body_bounds[grp][0], nbmin)
                    door_body_bounds[grp][1] = np.maximum(door_body_bounds[grp][1], nbmax)
        elif spec.get("hinge_fn") and spec["hinge_fn"](nl):
            # Capture door hinges even if hinge node itself went into Chassis_Body!
            if ctr[0] > 0.25:
                door_hinge_pts["Door_FL"].append(ctr.copy())
            elif ctr[0] < -0.25:
                door_hinge_pts["Door_FR"].append(ctr.copy())

    # Re-center X/Z precisely around the 4 wheels
    wheel_names = ["Wheel_FL", "Wheel_FR", "Wheel_RL", "Wheel_RR"]
    fine_shift=np.zeros(3,dtype=np.float32)
    if all(w in bucket_bounds for w in wheel_names):
        w_ctrs = np.array([0.5 * (bucket_bounds[w][0] + bucket_bounds[w][1]) for w in wheel_names])
        w_min_y = min(float(bucket_bounds[w][0][1]) for w in wheel_names)
        fine_shift = np.array([-float(w_ctrs[:, 0].mean()), -w_min_y, -float(w_ctrs[:, 2].mean())], dtype=np.float32)
        for grp, lst in buckets.items():
            for tm, _, _ in lst:
                tm.vertices = tm.vertices + fine_shift
            bucket_bounds[grp][0] = bucket_bounds[grp][0] + fine_shift
            bucket_bounds[grp][1] = bucket_bounds[grp][1] + fine_shift
        for d in door_hinge_pts:
            door_hinge_pts[d] = [p + fine_shift for p in door_hinge_pts[d]]
        for d in door_body_bounds:
            door_body_bounds[d][0] = door_body_bounds[d][0] + fine_shift
            door_body_bounds[d][1] = door_body_bounds[d][1] + fine_shift

    # Compute exact articulated pivots
    pivots: dict[str, np.ndarray] = {}
    for w in wheel_names:
        if w in bucket_bounds:
            pivots[w] = 0.5 * (bucket_bounds[w][0] + bucket_bounds[w][1])
    for d, sign in [("Door_FL", +1.0), ("Door_FR", -1.0)]:
        if d in door_hinge_pts and door_hinge_pts[d]:
            pivots[d] = np.mean(np.array(door_hinge_pts[d]), axis=0).astype(np.float32)
        elif d in door_body_bounds:
            b0, b1 = door_body_bounds[d]
            hx = b1[0] - 0.03 if sign > 0 else b0[0] + 0.03
            hy = 0.5 * (b0[1] + b1[1])
            hz = b1[2] - 0.05
            pivots[d] = np.array([hx, hy, hz], dtype=np.float32)
        elif d in bucket_bounds:
            raise ValueError(f"{d} contains only trim and has no measured pivot")
    if "Steering_Wheel" in bucket_bounds:
        pivots["Steering_Wheel"] = 0.5 * (bucket_bounds["Steering_Wheel"][0] + bucket_bounds["Steering_Wheel"][1])
        if spec.get("steer_hub") is not None:
            pivots["Steering_Wheel"] = (R_canon @ np.array(spec["steer_hub"]) + shift + fine_shift).astype(np.float32)

    out_scene = trimesh.Scene()
    budgets = spec["budgets"]
    total_out_tris = 0

    for grp, lst in buckets.items():
        b_tris = budgets.get(grp, 6000)
        piv = pivots.get(grp, np.zeros(3, dtype=np.float32))
        local_lst = []
        for tm, uv, mp in lst:
            if np.any(piv != 0):
                t_loc = tm.copy()
                t_loc.vertices = t_loc.vertices - piv
                local_lst.append((t_loc, uv, mp))
            else:
                local_lst.append((tm, uv, mp))
        parts = merge_and_decimate_bucket(local_lst, b_tris, grp)
        T_node = np.eye(4, dtype=np.float64)
        T_node[:3, 3] = piv.astype(np.float64)
        for idx, (mn, dec) in enumerate(parts):
            gname = f"{grp}__{idx}_{mn}"
            out_scene.add_geometry(dec, node_name=gname, geom_name=gname, transform=T_node)
            total_out_tris += len(dec.faces)
        print(f"  group {grp:18s}: src={sum(len(m.faces) for m,_,_ in lst):9,} -> out={sum(len(p[1].faces) for p in parts):7,} tris  piv={np.round(piv,3).tolist()}")

    out_glb = OUT_DIR / f"{spec['id']}.glb"
    out_scene.export(str(out_glb))
    from finish_vehicle_asset import finish
    total_out_tris = finish(out_glb)
    from vehicle_finish import finish_new_export
    finish_new_export(out_glb)
    size_mb = out_glb.stat().st_size / 1e6
    print(f"  Wrote {out_glb.name}: {total_out_tris:,} tris, {size_mb:.2f} MB in {time.time()-t0:.1f}s")

    all_min = np.min([b[0] for b in bucket_bounds.values()], axis=0)
    all_max = np.max([b[1] for b in bucket_bounds.values()], axis=0)
    wheel_meta = {}
    for w in wheel_names:
        if w in bucket_bounds:
            b0, b1 = bucket_bounds[w]
            wheel_meta[w] = {
                "pivot": np.round(pivots[w], 4).tolist(),
                "radius": round(float(0.5 * (b1[1] - b0[1])), 4),
            }
    return {
        "id": spec["id"],
        "glb": str(out_glb),
        "tris": int(total_out_tris),
        "size_mb": round(size_mb, 2),
        "bounds_min": np.round(all_min, 4).tolist(),
        "bounds_max": np.round(all_max, 4).tolist(),
        "wheels": wheel_meta,
        "doors": {d: np.round(pivots[d], 4).tolist() for d in ("Door_FL", "Door_FR") if d in pivots},
        "steering_pivot": np.round(pivots["Steering_Wheel"], 4).tolist() if "Steering_Wheel" in pivots else None,
    }


# ---------------------------------------------------------------------------
# Vehicle 1: Toyota Supra 27 (Dec 14, 2026 — output/supra/27/supra.glb)
# ---------------------------------------------------------------------------
def skip_supra(name: str, n_faces: int) -> bool:
    # Avoid treating the authored rear aerofoil as an oil-system part.
    nl = name.lower().replace("aerofoil", "spoiler")
    if any(k in nl for k in [
        "bolt", "screw", "nut", "stud", "washer", "clip", "crimp", "relay", "wire",
        "harness", "battery", "cam drive", "flywheel", "crank", "piston", "oil",
        "injector", "sensor", "bushing", "grommet", "sling", "v160",
        "bearing plate", "intermediate plate", "charge tube", "pressure plate",
        "power steering", "steering pump", "steering rack", "steering sheave",
        "steering reservoir", "filter crown", "timing case", "pickup tube",
        "propeller tube", "twin tube", "union gasket", "hose eye", "brake primary",
        "clutch primary", "throttle type", "pivot rubber", "shoe pivot", "rebound stop",
        "front r upper through", "front l upper through", "front r lower through", "front l lower through",
        "cradle pin", "damper thrust", "radiator cushion", "engine isolator",
    ]):
        return True
    return False


def supra_mat_override(name: str, mat) -> str | None:
    nl = name.lower()
    if "plate letter" in nl:
        return "plate_letter"
    return None


def classify_supra(name: str, mat: str, ctr, ext, bmin, bmax):
    nl = name.lower()
    ml = mat.lower()
    # Steering wheel (JDM RHD cockpit!)
    if nl in ("wheel rim", "steering airbag pad") or nl.startswith("wheel arm") or nl.startswith("wheel crest"):
        return "Steering_Wheel"
    # 4 Wheels & Brakes (include Front L/R Front disc, wheel flanges, spokes, tires; keep suspension struts/knuckles/calipers static)
    is_wheel_static = any(b in nl for b in ["caliper", "knuckle", "strut", "upper arm", "lower arm", "hose", "coupling", "isolator", "tower", "cushion", "seat", "backing", "wheelhouse", "ac wheel", "release", "headlight", "duct", "steering"])
    is_wheel_name = (not is_wheel_static) and (
        any(k in nl for k in [
            "front l wheel", "front l tyre", "front l rotor", "front l front disc", "front l disc", "front l hub", "front l lug",
            "front r wheel", "front r tyre", "front r rotor", "front r front disc", "front r disc", "front r hub", "front r lug",
            "rear l wheel", "rear l tyre", "rear l ventilated", "rear l rotor", "rear l disc", "rear l hub", "rear l lug",
            "rear r wheel", "rear r tyre", "rear r ventilated", "rear r rotor", "rear r disc", "rear r hub", "rear r lug",
            "lh forged five spoke", "lh sport radial", "rh forged five spoke", "rh sport radial",
        ]) or (
            ("wheel" in nl or "tyre" in nl or "tire" in nl or "sport radial" in nl or "forged five spoke" in nl)
            and abs(ctr[0]) > 0.45 and ctr[1] < 0.72 and max(ext) < 0.90
        )
    )
    if is_wheel_name:
        if ctr[2] > 0.35:
            return "Wheel_FL" if ctr[0] > 0 else "Wheel_FR"
        elif ctr[2] < -0.35:
            return "Wheel_RL" if ctr[0] > 0 else "Wheel_RR"
    # Left (+X) & Right (-X) Doors (including mirrors, handles, door cards & door glass!)
    if any(k in nl for k in [
        "door 1", "door stamping 1", "door edge return 1", "door card 1", "door glass 1", "door glass weatherstrip 1",
        "mirror glass 1", "mirror seal 1", "mirror housing 1", "mirror stalk 1", "handle escutcheon 1", "handle lever 1",
        "door -1", "door stamping -1", "door edge return -1", "door card -1", "door glass -1", "door glass weatherstrip -1",
        "mirror glass -1", "mirror seal -1", "mirror housing -1", "mirror stalk -1", "handle escutcheon -1", "handle lever -1",
    ]):
        return "Door_FL" if ctr[0] > 0 else "Door_FR"
    # Fixed Windshield, Rear Hatch Glass & Quarter Lights
    if "screen" in nl and "seal" not in nl and "frit" not in nl and "header" not in nl and ml == "glass":
        return "Glass_Windshield"
    if "hatch glass" in nl and "seal" not in nl and "frit" not in nl:
        return "Glass_Rear"
    if "quarter light" in nl and "weatherstrip" not in nl and ml == "glass":
        return "Glass_Side"
    # Headlights & Taillights
    if "headlight" in nl and any(k in nl for k in ["protective crystal", "projector glass", "beam flutes", "high beam rim", "machined lip"]):
        return "Lights_Head"
    if "stop bar" in nl or ("rear cluster" in nl and any(k in nl for k in ["protective crystal", "inner prisms", "tinted return", "zoned reflector", "prismatic", "edge land", "bulb", "silvered bowl"])):
        return "Lights_Tail"
    # Front & Rear Crumple Zones (keep Driver fascia interior dash in Chassis_Body!)
    if any(k in nl for k in ["front bumper", "front lip", "hood", "bumper port"]) and "hinge" not in nl and "fascia" not in nl:
        return "Chassis_Front"
    if any(k in nl for k in ["rear fascia", "rear bumper", "spoiler", "aerofoil", "registration plate", "plate border", "plate letter"]):
        return "Chassis_Rear"
    return "Chassis_Body"


# ---------------------------------------------------------------------------
# Vehicle 2: Toyota RAV4-47 (Dec 14, 2026 — output/rav4-engine/checkpoints/47/RAV4-47.glb)
# ---------------------------------------------------------------------------
def skip_rav4(name: str, n_faces: int) -> bool:
    nl = name.lower()
    engine_prefixes = (
        "accessory_", "air_fuel_", "alternator_", "bay_", "cam_", "casting_", "clamp_",
        "coil_", "conrod_", "crank", "cylinder_", "dipstick", "egr_", "engine_", "exhaust_manifold",
        "filter_", "flywheel", "fuel_", "gasket", "head_bolt", "head_waffle_", "idler_", "ignition_", "intake_",
        "knock_", "main_bearing", "mount_stud", "oil_", "pcv_", "pickup_", "piston_", "pulley_",
        "radiator_", "rocker_", "sensor_", "spark_", "starter_", "sump_", "tensioner_", "thermostat",
        "throttle_", "timing_", "valve_", "water_pump", "wiring_", "ch_26_", "ch_steering_rack_tooth",
        "ch_underhood_", "ch_atf_strainer"
    )
    if nl.startswith(engine_prefixes):
        return True
    if any(k in nl for k in ["_bolt", "_nut", "_washer", "_screw", "_clip", "_rivet", "_stud", "_hose", "_wire", "_clamp", "_grommet", "regulator_"]):
        return True
    return False


def classify_rav4(name: str, mat: str, ctr, ext, bmin, bmax):
    nl = name.lower()
    ml = mat.lower()
    # Complete Steering Wheel (rim + spokes + airbag cushion + insignia)
    if "handwheel" in nl or "steering_wheel" in nl or (nl.startswith("xa_wheel_") and not any(t in nl for t in ("tub","housing","arch","apron","support","trim"))):
        return "Steering_Wheel"
    # 4 Wheels & Tires (ONLY actual wheel/tire/rotor parts — NEVER wheel_tub or apron or arch_flange!)
    if not any(bad in nl for bad in ["wheel_tub", "arch_flange", "apron", "door", "sill", "trim", "cluster", "handwheel", "spare", "wheelhouse", "steering", "support"]):
        if any(k in nl for k in ["xa_front_lh_wheel", "ch_front_left_wheel"]):
            return "Wheel_FL"
        if any(k in nl for k in ["xa_front_rh_wheel", "ch_front_right_wheel"]):
            return "Wheel_FR"
        if any(k in nl for k in ["xa_rear_lh_wheel", "ch_rear_left_wheel"]):
            return "Wheel_RL"
        if any(k in nl for k in ["xa_rear_rh_wheel", "ch_rear_right_wheel"]):
            return "Wheel_RR"
    # Front Openable Doors (excluding stationary jamb feet, sill treads, stationary hinges, pinch lips)
    is_stationary_jamb = any(b in nl for b in ["_tread", "_step", "_keeper", "_jamb_foot", "_stationary", "_fixed_bulb", "_pinch_lip", "_bellows_0", "_loom_0", "_ferrule_0"])
    if not is_stationary_jamb:
        if nl.startswith("xa_l_driver_door"):
            return "Door_FL"
        if nl.startswith("xa_r_front_door"):
            return "Door_FR"
    # Destructible Fixed Glazing (exact names ONLY — never surround or panel!)
    if nl == "xa_windscreen_glass":
        return "Glass_Windshield"
    if nl == "xa_tailgate_glass":
        return "Glass_Rear"
    if nl in ("xa_r_body_rear_side_glass", "xa_l_body_rear_side_glass", "xa_l_rear_door_pane", "xa_r_rear_door_pane"):
        return "Glass_Side"
    # Headlights & Taillights
    if ("headlight" in nl or "optical_cell" in nl) and any(k in nl for k in ("reflector_cup","optic_lens","lens_rim","facet_lines","bulb","lens_glass","lens_cover")) and not any(k in nl for k in ("lens_seat","mount","bracket","housing")):
        return "Lights_Head"
    if "tail47" in nl or "rear_lens" in nl:
        return "Lights_Tail"
    # Front & Rear Crush Zones
    if any(k in nl for k in ["front_bumper", "front_moulding", "grille", "bonnet", "hood"]) and "underhood" not in nl and "latch" not in nl and "linkage" not in nl and "pivot" not in nl:
        return "Chassis_Front"
    if any(k in nl for k in ["rear_bumper", "tailgate", "moulded_spare", "spare_cover"]) and "glass" not in nl and "hinge" not in nl:
        return "Chassis_Rear"
    return "Chassis_Body"


# ---------------------------------------------------------------------------
# Vehicle 3: 1944 Willys MB (Dec 12, 2026 — output/willys-mb/Works/Willys-MB.glb)
# ---------------------------------------------------------------------------
def skip_willys(name: str, n_faces: int) -> bool:
    nl = name.lower()
    if any(k in nl for k in ["piston_", "connecting_rod_", "poppet_", "springcoil_", "camshaft", "crankshaft", "flywheel", "ground"]):
        return True
    return False


def classify_willys(name: str, mat: str, ctr, ext, bmin, bmax):
    nl = name.lower()
    ml = mat.lower()
    if "ground" in nl or ml == "ground":
        return None
    # Cockpit steering wheel is 'controls_*' (NOT undercarriage 'steering_*' tie-rods!)
    # The source exports controls by material. Reject the long fixed column
    # when separate and use the authored hub rather than the group AABB.
    if nl.startswith("controls_rotating_"):
        return "Steering_Wheel"
    if nl.startswith("front_l_wheel") or nl.startswith("front_l_drum"):
        return "Wheel_FL"
    if nl.startswith("front_r_wheel") or nl.startswith("front_r_drum"):
        return "Wheel_FR"
    if nl.startswith("rear_l_wheel") or nl.startswith("rear_l_drum"):
        return "Wheel_RL"
    if nl.startswith("rear_r_wheel") or nl.startswith("rear_r_drum"):
        return "Wheel_RR"
    if nl.startswith("screen_") and ("glass" in ml or "lens" in ml):
        return "Glass_Windshield"
    if nl.startswith("grille_") and ml == "lens":
        return "Lights_Head"
    if nl.startswith("tub_") and ml == "red" and ctr[2] < -1.0:
        return "Lights_Tail"
    if nl.startswith("bonnet_") or nl.startswith("grille_") or nl.startswith("bumper_"):
        return "Chassis_Front"
    return "Chassis_Body"


SPECS = [
    {
        "id": "supra27_rt",
        "src": r"C:\Users\alexf\Documents\ChatGPT\cybr\output\supra\27\supra.glb",
        "R_canon": [[0, 0, 1], [0, 1, 0], [-1, 0, 0]],
        "skip_fn": skip_supra,
        "mat_override": supra_mat_override,
        "hinge_fn": lambda nl: nl.startswith("door hinge"),
        "classify": classify_supra,
        "preserve_textures": True,
        "budgets": {
            "Chassis_Body": 82000, "Chassis_Front": 22000, "Chassis_Rear": 16000,
            "Door_FL": 12000, "Door_FR": 12000,
            "Wheel_FL": 6500, "Wheel_FR": 6500, "Wheel_RL": 6500, "Wheel_RR": 6500,
            "Steering_Wheel": 5000, "Glass_Windshield": 2000, "Glass_Rear": 2000,
            "Glass_Side": 1400, "Lights_Head": 3500, "Lights_Tail": 4500,
        },
    },
    {
        "id": "rav4_47_rt",
        "src": r"C:\Users\alexf\Documents\ChatGPT\cybr\output\rav4-engine\checkpoints\47\RAV4-47.glb",
        "R_canon": [[-1, 0, 0], [0, 1, 0], [0, 0, -1]],
        "skip_fn": skip_rav4,
        "hinge_fn": lambda nl: ("door_pivot_" in nl and ("l_driver" in nl or "r_front" in nl)),
        "classify": classify_rav4,
        "preserve_textures": True,
        "budgets": {
            "Chassis_Body": 82000, "Chassis_Front": 22000, "Chassis_Rear": 18000,
            "Door_FL": 12000, "Door_FR": 12000,
            "Wheel_FL": 6500, "Wheel_FR": 6500, "Wheel_RL": 6500, "Wheel_RR": 6500,
            "Steering_Wheel": 4500, "Glass_Windshield": 2000, "Glass_Rear": 2000,
            "Glass_Side": 1800, "Lights_Head": 3500, "Lights_Tail": 4000,
        },
    },
    {
        "id": "willys_mb_rt",
        "steer_hub": [.053,1.071,.36],  # output/willys-mb/detail.py
        "src": r"C:\Users\alexf\Documents\ChatGPT\cybr\output\willys-mb\Works\Willys-MB.glb",
        "R_canon": [[0, 0, 1], [0, 1, 0], [-1, 0, 0]],
        "skip_fn": skip_willys,
        "classify": classify_willys,
        "preserve_textures": True,
        "budgets": {
            "Chassis_Body": 74000, "Chassis_Front": 18000, "Chassis_Rear": 8000,
            "Wheel_FL": 6500, "Wheel_FR": 6500, "Wheel_RL": 6500, "Wheel_RR": 6500,
            "Steering_Wheel": 3500, "Glass_Windshield": 1200,
            "Lights_Head": 2000, "Lights_Tail": 1400,
        },
    },
]

if __name__ == "__main__":
    only = set(sys.argv[1:])
    manifest = {}
    mpath = OUT_DIR / "vehicles_rig.json"
    if mpath.exists():
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    for spec in SPECS:
        if only and spec["id"] not in only:
            continue
        manifest[spec["id"]] = build_vehicle(spec)
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("\nSaved rig manifest:", mpath)
