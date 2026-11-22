#!/usr/bin/env python3
"""ZT-MAOF v4 preparation. Called by setup_v4.sh; every subcommand is safe to re-run.

  weights   cache pretrained weights under models/, smoke-test each model -> models/weights_manifest.json
  sar       pair EuroSAT-SAR tiles with the 12,000-tile MS pool          -> data/sar_pairs.csv
  cci       fetch ESA CCI Biomass 2017 (AGB + SD), sample every tile     -> data/biomass_cci_2017.csv
            (--local-only: sample files already in data/cci_biomass/; --version vX.Y: force a version)
  summary   check everything                                              -> data/setup_v4_summary.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
POOL = DATA / "ms_pool"
MANIFEST = DATA / "eurosat_ms_pool_manifest.txt"
FOOT_CSV = DATA / "pool_footprints.csv"
MODELS = ROOT / "models"
SAR_DIR = DATA / "eurosat_sar"
SAR_ZIP = DATA / "EuroSAT-SAR.zip"
SAR_CSV = DATA / "sar_pairs.csv"
CCI_DIR = DATA / "cci_biomass"
CCI_CSV = DATA / "biomass_cci_2017.csv"
SUMMARY = DATA / "setup_v4_summary.json"

CCI_PATH = "/neodc/esacci/biomass/data/agb/maps/"
CCI_LIST_HOSTS = ("https://data.ceda.ac.uk", "https://dap.ceda.ac.uk")
CCI_DL_HOST = "https://dap.ceda.ac.uk"
CCI_GUESS = ("v7.0", "v6.0", "v5.01", "v5.0", "v4.0")
FN_RE = re.compile(r"([NS]\d{2}[EW]\d{3})_ESACCI-BIOMASS-L4-(AGB|AGB_SD)-MERGED-100m-2017-fv(\d+(?:\.\d+)*)\.tif")
FILE_EXT = (".tif", ".tiff", ".nc", ".txt", ".pdf", ".json", ".zip", ".xml", ".md", ".csv", ".html", ".htm",
            ".png", ".jpg", ".kml", ".kmz", ".gz", ".tar", ".vrt", ".ovr", ".aux", ".sha256", ".md5")
UA = "ZT-MAOF-setup/1.0 (academic research; curl)"
SAR_TOL_M = 100.0          # max centre distance for a SAR/MS pair (tiles are 640 m wide)

TV_MODELS = [("A1", "resnet50", "ResNet50_Weights", "IMAGENET1K_V2"),
             ("A2", "densenet121", "DenseNet121_Weights", "IMAGENET1K_V1"),
             ("A3", "efficientnet_b0", "EfficientNet_B0_Weights", "IMAGENET1K_V1")]
TIMM_MODELS = [("A4", "vit_base_patch16_224.augreg_in21k"),
               ("A4_fallback", "vit_small_patch16_224.augreg_in21k")]


def log(*a):
    print("[prep]", *a, flush=True)


def sha256(path, buf=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(buf), b""):
            h.update(b)
    return h.hexdigest()


def members():
    with open(MANIFEST) as fh:
        return [ln.strip() for ln in fh if ln.strip()]


def haversine_m(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371008.8 * math.asin(min(1.0, math.sqrt(a)))


def bounds_ll(path):
    """(west, south, east, north) in EPSG:4326, or None if the GeoTIFF has no CRS."""
    import rasterio
    from rasterio.warp import transform_bounds
    with rasterio.open(path) as src:
        if src.crs is None:
            return None
        return transform_bounds(src.crs, "EPSG:4326", *src.bounds, densify_pts=21)


def centre(b):
    return (b[1] + b[3]) / 2, (b[0] + b[2]) / 2          # lat, lon


def footprints():
    """Lon/lat footprint of every pool tile, cached in data/pool_footprints.csv."""
    mem = members()
    if FOOT_CSV.exists():
        with open(FOOT_CSV) as fh:
            rows = {r["member"]: tuple(float(r[k]) for k in ("west", "south", "east", "north"))
                    for r in csv.DictReader(fh)}
        if all(m in rows for m in mem):
            return {m: rows[m] for m in mem}
    log(f"computing footprints of {len(mem)} pool tiles ...")
    out = {}
    for i, m in enumerate(mem, 1):
        b = bounds_ll(POOL / m)
        if b is None:
            raise SystemExit(f"pool tile without georeferencing: {m}")
        out[m] = b
        if i % 3000 == 0:
            log(f"  {i}/{len(mem)}")
    with open(FOOT_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["member", "west", "south", "east", "north", "lat", "lon"])
        for m, b in out.items():
            w.writerow([m, *(f"{v:.7f}" for v in b), *(f"{v:.7f}" for v in centre(b))])
    return out


# ----------------------------------------------------------------------------------------------- weights
def cmd_weights(args):
    import torch
    import torchvision
    import timm
    from huggingface_hub import try_to_load_from_cache

    torch.manual_seed(0)
    x = torch.rand(2, 3, 64, 64)
    man = {"torch": torch.__version__, "torchvision": torchvision.__version__, "timm": timm.__version__,
           "TORCH_HOME": os.environ.get("TORCH_HOME"), "HF_HOME": os.environ.get("HF_HOME"), "models": {}}
    ok = True
    for tag, arch, wcls, wname in TV_MODELS:
        try:
            weights = getattr(torchvision.models, wcls)[wname]
            model = getattr(torchvision.models, arch)(weights=weights).eval()
            with torch.no_grad():
                y = model(x)
            f = Path(torch.hub.get_dir()) / "checkpoints" / Path(weights.url).name
            man["models"][tag] = {"source": "torchvision", "arch": arch, "weights": f"{wcls}.{wname}",
                                  "url": weights.url, "file": str(f.relative_to(ROOT)), "bytes": f.stat().st_size,
                                  "sha256": sha256(f), "n_params": sum(p.numel() for p in model.parameters()),
                                  "test_output": list(y.shape)}
            log(f"{tag} {arch} {wname}: ok ({f.stat().st_size / 1e6:.0f} MB)")
            del model
        except Exception as e:
            ok = False
            man["models"][tag] = {"arch": arch, "error": repr(e)}
            log(f"{tag} {arch}: FAILED {e!r}")
    for tag, name in TIMM_MODELS:
        try:
            model = timm.create_model(name, pretrained=True, img_size=64, num_classes=10).eval()
            with torch.no_grad():
                y = model(x)
            hub_id = model.pretrained_cfg.get("hf_hub_id")
            rec = {"source": "timm", "arch": name, "hf_hub_id": hub_id, "img_size": 64,
                   "pos_embed": list(model.pos_embed.shape),
                   "n_params": sum(p.numel() for p in model.parameters()), "test_output": list(y.shape)}
            for fn in ("model.safetensors", "pytorch_model.bin"):
                p = try_to_load_from_cache(hub_id, fn)
                if isinstance(p, str) and os.path.exists(p):
                    f = Path(p)
                    rec.update(file=str(f.relative_to(ROOT)), bytes=f.stat().st_size, sha256=sha256(f),
                               hf_revision=f.parent.name)
                    break
            man["models"][tag] = rec
            log(f"{tag} {name}: ok (pos_embed {tuple(model.pos_embed.shape)})")
            del model
        except Exception as e:
            ok = False
            man["models"][tag] = {"arch": name, "error": repr(e)}
            log(f"{tag} {name}: FAILED {e!r}")
    MODELS.mkdir(exist_ok=True)
    (MODELS / "weights_manifest.json").write_text(json.dumps(man, indent=2))
    log("wrote models/weights_manifest.json")
    return 0 if ok else 1


# ----------------------------------------------------------------------------------------------- SAR
def cmd_sar(args):
    import rasterio
    mem = members()
    tifs = sorted(p for p in SAR_DIR.rglob("*") if p.suffix.lower() in (".tif", ".tiff")
                  and "__MACOSX" not in p.parts and not p.name.startswith("._"))
    if not tifs:
        log(f"no .tif files under {SAR_DIR}")
        return 1
    with rasterio.open(tifs[0]) as s:
        log(f"{len(tifs)} SAR tiles; sample {tifs[0].relative_to(SAR_DIR)}: bands={s.count} dtype={s.dtypes[0]} "
            f"size={s.width}x{s.height} crs={s.crs} band_names={s.descriptions}")
    foot = footprints()
    cen = {m: centre(b) for m, b in foot.items()}
    cls = {m: m.split("/")[-2] for m in mem}

    by_name = {}
    for p in tifs:
        by_name.setdefault(p.name, []).append(p)
    pairs, dist, how = {}, {}, {}
    for m in mem:
        cands = by_name.get(m.split("/")[-1], [])
        pick = [p for p in cands if p.parent.name == cls[m]] or cands
        if pick:
            pairs[m], how[m] = pick[0], "name"
    log(f"matched by file name: {len(pairs)}/{len(mem)}; checking coordinates ...")

    georef = True
    for m, p in pairs.items():
        b = bounds_ll(p)
        if b is None:
            georef = False
            break
        dist[m] = haversine_m(*cen[m], *centre(b))
    if not georef:
        log("SAR tiles carry no georeferencing: keeping name matches unchecked")
        how = {m: "name-unchecked" for m in pairs}
        dist = {}
    else:
        need = [m for m in mem if dist.get(m, 1e18) > SAR_TOL_M]
        if need:
            log(f"{len(need)} tiles unmatched or farther than {SAR_TOL_M:.0f} m: matching by coordinates ...")
            import numpy as np
            from scipy.spatial import cKDTree

            def xyz(lat, lon):
                la, lo = math.radians(lat), math.radians(lon)
                return (math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la))
            sc, sp = [], []
            for p in tifs:
                b = bounds_ll(p)
                if b is not None:
                    sc.append(centre(b))
                    sp.append(p)
            tree = cKDTree(np.array([xyz(*c) for c in sc]))
            for m in need:
                _, j = tree.query(xyz(*cen[m]))
                d = haversine_m(*cen[m], *sc[j])
                if d <= SAR_TOL_M:
                    pairs[m], dist[m], how[m] = sp[j], d, "coord"
                else:
                    pairs.pop(m, None), dist.pop(m, None), how.pop(m, None)

    used = {}
    for m, p in pairs.items():
        used.setdefault(p, []).append(m)
    dup = sum(len(v) - 1 for v in used.values() if len(v) > 1)
    cls_mismatch = sum(1 for m, p in pairs.items() if p.parent.name != cls[m])
    with open(SAR_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["member", "sar_file", "method", "centre_dist_m"])
        for m in mem:
            if m in pairs:
                w.writerow([m, str(pairs[m].relative_to(DATA)), how[m],
                            f"{dist[m]:.1f}" if m in dist else ""])
    missing = [m for m in mem if m not in pairs]
    (DATA / "sar_unpaired.txt").write_text("\n".join(missing) + ("\n" if missing else ""))
    counts = {k: sum(1 for v in how.values() if v == k) for k in sorted(set(how.values()))}
    if dist:
        ds = sorted(dist.values())
        log(f"centre distance: median {ds[len(ds) // 2]:.1f} m, max {ds[-1]:.1f} m")
    log(f"paired {len(pairs)}/{len(mem)} {counts}; unpaired {len(missing)}; shared SAR tiles {dup}; "
        f"class-folder mismatches {cls_mismatch} -> data/sar_pairs.csv")
    return 0 if pairs else 1


# ----------------------------------------------------------------------------------------------- CCI
def tile_name(lat, lon):
    top, left = int(math.ceil(lat / 10.0)) * 10, int(math.floor(lon / 10.0)) * 10
    return f"{'N' if top >= 0 else 'S'}{abs(top):02d}{'E' if left >= 0 else 'W'}{abs(left):03d}"


def tiles_for(b):
    w, s, e, n = b
    return {tile_name(la, lo) for la in (s, n) for lo in (w, e)}


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def curl_text(url, timeout=90):
    r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", str(timeout), "-A", UA, url],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl exit {r.returncode}: {r.stderr.strip()[:160]}")
    return r.stdout


def probe(url):
    """Remote size in bytes (-1 if it exists but the size is unknown), or None if it is not there."""
    r = subprocess.run(["curl", "-sSIL", "--fail", "--max-time", "60", "-A", UA, url], capture_output=True, text=True)
    if r.returncode == 0:
        sizes = re.findall(r"(?im)^content-length:\s*(\d+)", r.stdout)
        return int(sizes[-1]) if sizes else -1
    r = subprocess.run(["curl", "-sSL", "--fail", "--max-time", "60", "-A", UA, "-r", "0-0", "--max-filesize", "1024",
                        "-D", "-", "-o", os.devnull, url], capture_output=True, text=True)
    if r.returncode in (0, 63):
        m = re.findall(r"(?im)^content-range:\s*bytes\s+\d+-\d+/(\d+)", r.stdout)
        return int(m[-1]) if m else -1
    return None


def list_page(rel):
    errs = []
    for host in CCI_LIST_HOSTS:
        try:
            return curl_text(host + CCI_PATH + rel)
        except Exception as e:
            errs.append(f"{host}: {e}")
    raise RuntimeError("; ".join(errs))


def children(text, rel):
    names = set(re.findall(re.escape(CCI_PATH + rel) + r"([^/\"'?#<>\s]+)", text))
    names |= set(re.findall(r'href="(?!https?:|/|\.|#|\?)([^"/?#]+)/?"', text))
    return sorted(n for n in names if not n.lower().endswith(FILE_EXT) and n not in (".", ".."))


def find_2017(ver, max_pages=40):
    """{(tile, 'AGB'|'AGB_SD'): url} for 2017 under one version folder, and the folder it was found in."""
    def prio(n):
        n = n.lower()
        return 0 if n == "2017" else 1 if "tif" in n else 3 if n in ("netcdf", "nc", "docs", "doc", "quicklooks") else 2
    heap, seen, k = [(0, 0, f"{ver}/geotiff/2017/"), (1, 1, f"{ver}/")], set(), 2
    while heap and len(seen) < max_pages:
        _, _, rel = heapq.heappop(heap)
        if rel in seen:
            continue
        seen.add(rel)
        try:
            text = list_page(rel)
        except Exception:
            continue
        hits = {(t, kind): f"{CCI_DL_HOST}{CCI_PATH}{rel}{t}_ESACCI-BIOMASS-L4-{kind}-MERGED-100m-2017-fv{fv}.tif"
                for t, kind, fv in FN_RE.findall(text)}
        if hits:
            return hits, rel
        for n in children(text, rel):
            heapq.heappush(heap, (prio(n), k, rel + n + "/"))
            k += 1
    return {}, None


def discover(needed, force=None):
    versions = [force] if force else []
    if not versions:
        try:
            text = list_page("")
            versions = sorted(set(re.findall(re.escape(CCI_PATH) + r"(v\d+(?:\.\d+)*)", text))
                              | set(re.findall(r'href="(v\d+(?:\.\d+)*)/?"', text)), key=vkey, reverse=True)
            log("versions listed:", ", ".join(versions) or "none")
        except Exception as e:
            log("could not list versions:", e)
        versions = versions or list(CCI_GUESS)
    best = None
    for ver in versions:
        hits, rel = find_2017(ver)
        if not hits:
            rel = f"{ver}/geotiff/2017/"
            url = f"{CCI_DL_HOST}{CCI_PATH}{rel}{needed[0]}_ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv{ver.lstrip('v')}.tif"
            if probe(url) is None:
                log(f"{ver}: no 2017 GeoTIFFs found")
                continue
        fv = max({u.rsplit("-fv", 1)[1][:-4] for u in hits.values()} or {ver.lstrip("v")}, key=vkey)
        for t in needed:                                   # fill gaps (paged listings) by the naming rule
            for kind in ("AGB", "AGB_SD"):
                if (t, kind) not in hits:
                    url = f"{CCI_DL_HOST}{CCI_PATH}{rel}{t}_ESACCI-BIOMASS-L4-{kind}-MERGED-100m-2017-fv{fv}.tif"
                    if probe(url) is not None:
                        hits[(t, kind)] = url
        cover = sum((t, "AGB") in hits for t in needed)
        log(f"{ver}: 2017 AGB available for {cover}/{len(needed)} needed tiles ({rel})")
        if best is None or cover > best[0]:
            best = (cover, ver, {key: u for key, u in hits.items() if key[0] in needed})
        if cover == len(needed):
            break
    return best


def download(url, dest, size):
    done = dest.parent / (dest.name + ".done")
    if dest.exists() and done.exists():
        log(f"  have {dest.name}")
        return True
    part = dest.parent / (dest.name + ".part")
    if not (part.exists() and size and size > 0 and part.stat().st_size == size):
        cmd = ["curl", "-L", "--fail", "--retry", "8", "--retry-delay", "15", "-A", UA, "--progress-bar",
               "-C", "-", "-o", str(part), url]
        for attempt in range(2):
            if subprocess.run(cmd).returncode == 0:
                break
            log(f"  curl failed; restarting {dest.name} from zero")
            part.unlink(missing_ok=True)
        else:
            return False
        if size and size > 0 and part.stat().st_size != size:
            log(f"  size mismatch {dest.name}: {part.stat().st_size} vs {size}")
            return False
    part.rename(dest)
    done.touch()
    return True


def local_files():
    """Complete CCI files in data/cci_biomass, restricted to one product version (best coverage, then newest)."""
    found = {}
    for p in CCI_DIR.glob("*.tif"):
        m = FN_RE.fullmatch(p.name)
        if m:
            found.setdefault(m.group(3), {})[(m.group(1), m.group(2))] = p
    if not found:
        return None, {}
    fv = max(found, key=lambda v: (sum(k[1] == "AGB" for k in found[v]), vkey(v)))
    return fv, found[fv]


def weighted(src, b):
    """Area-weighted sums of band 1 over lon/lat box b: (sum w*v, sum w valid, sum w all, n valid pixels)."""
    import numpy as np
    from rasterio.windows import Window, from_bounds
    L, B, R, T = src.bounds
    w, s, e, n = max(b[0], L), max(b[1], B), min(b[2], R), min(b[3], T)
    if w >= e or s >= n:
        return 0.0, 0.0, 0.0, 0
    win = from_bounds(w, s, e, n, transform=src.transform)
    ro, co, h, wd = win.row_off, win.col_off, win.height, win.width
    r0, c0 = max(int(math.floor(ro)), 0), max(int(math.floor(co)), 0)
    r1, c1 = min(int(math.ceil(ro + h)), src.height), min(int(math.ceil(co + wd)), src.width)
    if r1 <= r0 or c1 <= c0:
        return 0.0, 0.0, 0.0, 0
    rows, cols = np.arange(r0, r1), np.arange(c0, c1)
    fr = np.clip(np.minimum(rows + 1, ro + h) - np.maximum(rows, ro), 0, 1)
    fc = np.clip(np.minimum(cols + 1, co + wd) - np.maximum(cols, co), 0, 1)
    wt = np.outer(fr, fc)
    v = src.read(1, window=Window(c0, r0, c1 - c0, r1 - r0)).astype("float64")
    ok = np.isfinite(v) & (v >= 0) & (wt > 0)
    if src.nodata is not None:
        ok &= v != src.nodata
    if src.dtypes[0] == "uint16":
        ok &= v != 65535
    return float((wt * v)[ok].sum()), float(wt[ok].sum()), float(wt.sum()), int(ok.sum())


def cmd_cci(args):
    import rasterio
    foot = footprints()
    needed = sorted({t for b in foot.values() for t in tiles_for(b)})
    CCI_DIR.mkdir(parents=True, exist_ok=True)
    (CCI_DIR / "NEEDED_TILES.txt").write_text("\n".join(needed) + "\n")
    log(f"{len(needed)} CCI tiles needed: {' '.join(needed)}")
    if not args.local_only:
        best = discover(needed, args.version)
        if best is None:
            log("could not locate CCI Biomass 2017 GeoTIFFs online")
        else:
            _, ver, urls = best
            (CCI_DIR / "urls.txt").write_text("\n".join(sorted(urls.values())) + "\n")
            sizes = {k: probe(u) for k, u in urls.items()}
            est = sum(s for s in sizes.values() if s and s > 0)
            log(f"downloading {len(urls)} files of {ver} (about {est / 1e9:.1f} GB) into data/cci_biomass/")
            for i, (k, u) in enumerate(sorted(urls.items()), 1):
                dest = CCI_DIR / u.rsplit("/", 1)[1]
                log(f"[{i}/{len(urls)}] {dest.name}")
                if not download(u, dest, sizes.get(k)):
                    log(f"  FAILED {dest.name}; re-run to resume")

    fv, files = local_files()
    for key, p in list(files.items()):                     # drop unreadable files
        try:
            with rasterio.open(p) as s:
                s.read(1, window=((0, 1), (0, 1)))
        except Exception as e:
            log(f"unreadable {p.name}: {e}; renamed to .bad")
            p.rename(p.parent / (p.name + ".bad"))
            (p.parent / (p.name + ".done")).unlink(missing_ok=True)
            files.pop(key)
    have = sorted(t for t in needed if (t, "AGB") in files)
    log(f"local CCI files: version fv{fv}, AGB for {len(have)}/{len(needed)} tiles, "
        f"SD for {sum((t, 'AGB_SD') in files for t in needed)}/{len(needed)}")
    if not have:
        print_manual(needed)
        return 1

    acc = {m: [0.0, 0.0, 0.0, 0, 0.0, 0.0, set()] for m in foot}   # swv, swok, swall, npix, sd_swv, sd_swok, tiles
    by_tile = {}
    for m, b in foot.items():
        for t in tiles_for(b):
            by_tile.setdefault(t, []).append(m)
    for t in sorted(by_tile):
        if (t, "AGB") not in files:
            continue
        with rasterio.open(files[(t, "AGB")]) as src:
            for m in by_tile[t]:
                swv, swok, swall, npx = weighted(src, foot[m])
                a = acc[m]
                a[0] += swv; a[1] += swok; a[2] += swall; a[3] += npx
                if swall > 0:
                    a[6].add(t)
        if (t, "AGB_SD") in files:
            with rasterio.open(files[(t, "AGB_SD")]) as src:
                for m in by_tile[t]:
                    swv, swok, _, _ = weighted(src, foot[m])
                    acc[m][4] += swv; acc[m][5] += swok
        log(f"  sampled {t}: {len(by_tile[t])} pool tiles")

    n_ok, per_cls = 0, {}
    with open(CCI_CSV, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["member", "class", "lat", "lon", "agb_mg_ha", "agb_sd_mg_ha", "n_pix", "valid_frac",
                    "cci_tiles", "cci_version"])
        for m, b in foot.items():
            a = acc[m]
            agb = a[0] / a[1] if a[1] > 0 else float("nan")
            sd = a[4] / a[5] if a[5] > 0 else float("nan")
            lat, lon = centre(b)
            c = m.split("/")[-2]
            w.writerow([m, c, f"{lat:.6f}", f"{lon:.6f}", f"{agb:.3f}", f"{sd:.3f}", a[3],
                        f"{a[1] / a[2]:.3f}" if a[2] > 0 else "0", "+".join(sorted(a[6])), f"fv{fv}"])
            if a[1] > 0:
                n_ok += 1
                per_cls.setdefault(c, []).append(agb)
    log(f"biomass for {n_ok}/{len(foot)} pool tiles -> data/biomass_cci_2017.csv")
    for c in sorted(per_cls):
        v = sorted(per_cls[c])
        log(f"  {c:22s} n={len(v):5d}  mean AGB {sum(v) / len(v):7.1f} Mg/ha  median {v[len(v) // 2]:7.1f}")
    if n_ok < len(foot):
        print_manual([t for t in needed if (t, "AGB") not in files])
    return 0 if n_ok == len(foot) else 1


def print_manual(tiles):
    log("Manual route for the missing tiles: open https://data.ceda.ac.uk/neodc/esacci/biomass/data/agb/maps/ ,"
        " choose the newest version, open its 2017 GeoTIFF folder, and save both "
        "<TILE>_ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv*.tif and <TILE>_ESACCI-BIOMASS-L4-AGB_SD-MERGED-100m-2017-fv*.tif"
        f" into data/cci_biomass/ for TILE in: {' '.join(tiles)} ; then run: .venv/bin/python prepare_v4_data.py cci --local-only")


# ----------------------------------------------------------------------------------------------- summary
def cmd_summary(args):
    s, problems = {"date": time.strftime("%Y-%m-%d %H:%M:%S")}, []
    try:
        import torch, torchvision, timm, rasterio
        s["packages"] = {"torch": torch.__version__, "torchvision": torchvision.__version__, "timm": timm.__version__,
                         "rasterio": rasterio.__version__, "gdal": rasterio.__gdal_version__, "python": sys.version.split()[0]}
    except Exception as e:
        problems.append(f"packages: {e!r}")
    wm = MODELS / "weights_manifest.json"
    if wm.exists():
        man = json.loads(wm.read_text())
        s["weights"] = {k: v.get("sha256", "ERROR: " + v.get("error", "no file"))[:64] for k, v in man["models"].items()}
        problems += [f"weights {k} failed" for k, v in man["models"].items() if "error" in v]
    else:
        problems.append("weights not downloaded")
    if SAR_ZIP.exists():
        s["sar_zip"] = {"bytes": SAR_ZIP.stat().st_size, "sha256": sha256(SAR_ZIP)}
    if SAR_CSV.exists():
        rows = list(csv.DictReader(open(SAR_CSV)))
        s["sar_pairs"] = {"paired": len(rows), "methods": {k: sum(r["method"] == k for r in rows)
                                                          for k in sorted({r["method"] for r in rows})}}
        if len(rows) < 12000:
            problems.append(f"SAR paired for {len(rows)}/12000 tiles (v4 rebuilds the pool from paired tiles)")
    else:
        problems.append("SAR not paired")
    if CCI_CSV.exists():
        rows = list(csv.DictReader(open(CCI_CSV)))
        ok = [r for r in rows if r["agb_mg_ha"] != "nan"]
        s["cci"] = {"rows": len(rows), "with_agb": len(ok), "version": rows[0]["cci_version"] if rows else None,
                    "max_agb": max((float(r["agb_mg_ha"]) for r in ok), default=None),
                    "files": {p.name: p.stat().st_size for p in sorted(CCI_DIR.glob("*.tif"))}}
        if len(ok) < len(rows):
            problems.append(f"CCI biomass for {len(ok)}/{len(rows)} tiles")
    else:
        problems.append("CCI biomass not sampled")
    s["problems"] = problems
    SUMMARY.write_text(json.dumps(s, indent=2))
    print(json.dumps({k: v for k, v in s.items() if k != "cci" or not isinstance(v, dict)}, indent=2)[:3000])
    if "cci" in s:
        print(f"CCI: {s['cci']['with_agb']}/{s['cci']['rows']} tiles, {s['cci']['version']}, "
              f"{len(s['cci']['files'])} files, max AGB {s['cci']['max_agb']}")
    print("READY" if not problems else "NOT READY: " + " | ".join(problems))
    return 0 if not problems else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("weights")
    sub.add_parser("sar")
    c = sub.add_parser("cci")
    c.add_argument("--local-only", action="store_true")
    c.add_argument("--version", default=None)
    sub.add_parser("summary")
    a = ap.parse_args()
    sys.exit({"weights": cmd_weights, "sar": cmd_sar, "cci": cmd_cci, "summary": cmd_summary}[a.cmd](a))


if __name__ == "__main__":
    main()
