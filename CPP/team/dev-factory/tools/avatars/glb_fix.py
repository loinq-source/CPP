"""Post-process an exported GLB: alpha modes for hair, lashes and brows, double sided cloth, no metal. Pure Python (reads and rewrites the JSON chunk)."""
import json, struct


def fix(path, piece=None):
    """piece: None for the base person, else dict(alpha=bool, hair=bool) for one piece of the wardrobe (tintable, double sided)."""
    data = open(path, "rb").read()
    magic, ver, length = struct.unpack("<4sII", data[:12])
    assert magic == b"glTF"
    off = 12
    chunks = []
    while off < len(data):
        n, t = struct.unpack("<I4s", data[off:off + 8])
        chunks.append([t, data[off + 8:off + 8 + n]])
        off += 8 + n
    js = json.loads(chunks[0][1].decode("utf-8"))
    binchunk = chunks[1][1] if len(chunks) > 1 else b""
    binchunk = prune_animation(js, binchunk)
    chunks[1][1] = binchunk
    for m in js.get("materials", []):
        n = m.get("name", "").lower()
        if piece is not None:
            m.setdefault("pbrMetallicRoughness", {}).update(metallicFactor=0.0, roughnessFactor=.85)
            m["doubleSided"] = True
            m.pop("alphaMode", None); m.pop("alphaCutoff", None); m.pop("extensions", None)
            if piece.get("alpha"):
                m["alphaMode"] = "MASK"; m["alphaCutoff"] = .35
            continue
        pbr = m.setdefault("pbrMetallicRoughness", {})
        pbr["metallicFactor"] = 0.0
        pbr["roughnessFactor"] = max(.55, pbr.get("roughnessFactor", .8))
        m.pop("alphaMode", None)
        m.pop("alphaCutoff", None)
        if any(k in n for k in ("hair", "bob", "short", "long0", "ponytail", "afro", "braid")):
            m["alphaMode"] = "MASK"
            m["alphaCutoff"] = .35
            m["doubleSided"] = True
        elif "eyebrow" in n or "eyelash" in n:
            m["alphaMode"] = "BLEND"
            m["doubleSided"] = True
        elif "teeth" in n or "tongue" in n:
            pass
        elif "suit" in n or "shoes" in n or "shirt" in n or "dress" in n or "skirt" in n or "pants" in n or "boot" in n or "flats" in n:
            m["doubleSided"] = True
            pbr["roughnessFactor"] = .85
        elif "body" in n:
            pbr["roughnessFactor"] = .62
        m.pop("extensions", None)
    keep = [e for e in js.get("extensionsUsed", []) if e == "EXT_texture_webp"]
    js["extensionsUsed"] = keep
    if not keep:
        js.pop("extensionsUsed")
    js["extensionsRequired"] = [e for e in js.get("extensionsRequired", []) if e == "EXT_texture_webp"]
    if not js["extensionsRequired"]:
        js.pop("extensionsRequired")
    body = json.dumps(js, separators=(",", ":")).encode("utf-8")
    body += b" " * ((4 - len(body) % 4) % 4)
    chunks[0][1] = body
    out = b"".join(struct.pack("<I4s", len(c), t) + c for t, c in chunks)
    open(path, "wb").write(struct.pack("<4sII", b"glTF", 2, 12 + len(out)) + out)


def _read_accessor(js, bin_, idx):
    a = js["accessors"][idx]
    bv = js["bufferViews"][a["bufferView"]]
    ncomp = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
    off = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    n = a["count"] * ncomp
    return struct.unpack_from("<%df" % n, bin_, off), ncomp


def prune_animation(js, bin_):
    """drop the animation channels that never move away from the bone's rest value, then rebuild the binary chunk without unused data"""
    nodes = js["nodes"]
    REST = {"translation": (0, 0, 0), "rotation": (0, 0, 0, 1), "scale": (1, 1, 1)}
    for anim in js.get("animations", []):
        keep = []
        for ch in anim["channels"]:
            smp = anim["samplers"][ch["sampler"]]
            vals, nc = _read_accessor(js, bin_, smp["output"])
            path = ch["target"]["path"]
            if path == "scale":
                continue
            rest = nodes[ch["target"]["node"]].get(path, REST[path])
            first = vals[:nc]
            moving = any(abs(vals[i] - first[i % nc]) > 1e-5 for i in range(len(vals))) or any(abs(first[k] - rest[k]) > 1e-4 for k in range(nc))
            if moving:
                keep.append(ch)
        anim["channels"] = keep
    # rebuild: keep only the bufferViews that something still points to
    used_acc = set()
    for m in js["meshes"]:
        for p in m["primitives"]:
            used_acc.update(p["attributes"].values())
            if "indices" in p:
                used_acc.add(p["indices"])
            for t in p.get("targets", []):
                used_acc.update(t.values())
    for a in js.get("animations", []):
        used = {c["sampler"] for c in a["channels"]}
        for i in used:
            used_acc.add(a["samplers"][i]["input"]); used_acc.add(a["samplers"][i]["output"])
    for s in js.get("skins", []):
        if "inverseBindMatrices" in s:
            used_acc.add(s["inverseBindMatrices"])
    used_bv = {js["accessors"][i]["bufferView"] for i in used_acc if "bufferView" in js["accessors"][i]}
    for i in used_acc:                               # sparse accessors point at bufferViews too
        sp = js["accessors"][i].get("sparse")
        if sp:
            used_bv.add(sp["indices"]["bufferView"]); used_bv.add(sp["values"]["bufferView"])
    for im in js.get("images", []):
        if "bufferView" in im:
            used_bv.add(im["bufferView"])
    # re-index accessors
    acc_map, new_acc = {}, []
    for i, a in enumerate(js["accessors"]):
        if i in used_acc:
            acc_map[i] = len(new_acc); new_acc.append(a)
    for m in js["meshes"]:
        for p in m["primitives"]:
            p["attributes"] = {k: acc_map[v] for k, v in p["attributes"].items()}
            if "indices" in p:
                p["indices"] = acc_map[p["indices"]]
            p["targets"] = [{k: acc_map[v] for k, v in t.items()} for t in p.get("targets", [])] if "targets" in p else None
            if p["targets"] is None:
                p.pop("targets")
    for a in js.get("animations", []):
        used = sorted({c["sampler"] for c in a["channels"]})
        smap = {old: new for new, old in enumerate(used)}
        a["samplers"] = [{**a["samplers"][i], "input": acc_map[a["samplers"][i]["input"]], "output": acc_map[a["samplers"][i]["output"]]} for i in used]
        for c in a["channels"]:
            c["sampler"] = smap[c["sampler"]]
    for s in js.get("skins", []):
        if "inverseBindMatrices" in s:
            s["inverseBindMatrices"] = acc_map[s["inverseBindMatrices"]]
    js["accessors"] = new_acc
    # compact the binary
    bv_map, new_bv, out = {}, [], bytearray()
    for i, bv in enumerate(js["bufferViews"]):
        if i not in used_bv:
            continue
        data = bin_[bv.get("byteOffset", 0):bv.get("byteOffset", 0) + bv["byteLength"]]
        while len(out) % 4:
            out.append(0)
        nb = dict(bv); nb["byteOffset"] = len(out)
        out += data
        bv_map[i] = len(new_bv); new_bv.append(nb)
    for a in js["accessors"]:
        if "bufferView" in a:
            a["bufferView"] = bv_map[a["bufferView"]]
        sp = a.get("sparse")
        if sp:
            sp["indices"]["bufferView"] = bv_map[sp["indices"]["bufferView"]]; sp["values"]["bufferView"] = bv_map[sp["values"]["bufferView"]]
    for im in js.get("images", []):
        if "bufferView" in im:
            im["bufferView"] = bv_map[im["bufferView"]]
    js["bufferViews"] = new_bv
    while len(out) % 4:
        out.append(0)
    js["buffers"] = [{"byteLength": len(out)}]
    return bytes(out)
