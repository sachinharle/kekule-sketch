#!/usr/bin/env python3
"""Benchmark Kekule Sketch's chemistry code and its bundled RDKit against native RDKit.

Usage (from the repository root):
    pip install rdkit
    python3 bench/run_benchmark.py            # writes bench/RESULTS.md and bench/results.json
    python3 bench/run_benchmark.py --n3d 0    # skip the 3D parts

See bench/README.md for what is measured.
"""
import argparse
import json
import math
import platform
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

from rdkit import Chem, RDLogger, rdBase
from rdkit.Chem import AllChem, Descriptors, rdMolAlign, rdMolDescriptors
from rdkit.Chem import rdForceFieldHelpers

RDLogger.DisableLog("rdApp.*")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = HERE / "data" / "nci_first_5k.smi"


# ---------------------------------------------------------------- reference values (RDKit)
def strip_for_compare(mol):
    """Copy without stereo and isotopes, which Kekule Sketch does not model."""
    m = Chem.Mol(mol)
    Chem.RemoveStereochemistry(m)
    for a in m.GetAtoms():
        a.SetIsotope(0)
    return m


def canon(mol):
    return Chem.MolToSmiles(strip_for_compare(mol), isomericSmiles=False)


def element_counts(mol):
    m = Chem.AddHs(mol)
    c = Counter(a.GetSymbol() for a in m.GetAtoms())
    return dict(c)


def has_stereo(mol):
    return any(a.GetChiralTag() != Chem.ChiralType.CHI_UNSPECIFIED for a in mol.GetAtoms()) or any(
        b.GetStereo() != Chem.BondStereo.STEREONONE for b in mol.GetBonds())


def has_isotope(mol):
    return any(a.GetIsotope() for a in mol.GetAtoms())


def reference(smiles):
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    kek = Chem.Mol(mol)
    Chem.Kekulize(kek, clearAromaticFlags=True)
    return {
        "mol": mol,
        "canon": canon(mol),
        "counts": element_counts(mol),
        "charge": Chem.GetFormalCharge(mol),
        "mw": Descriptors.MolWt(mol),
        "stereo": has_stereo(mol),
        "isotope": has_isotope(mol),
        "molblock": Chem.MolToMolBlock(kek),
        "heavy": mol.GetNumHeavyAtoms(),
    }


# ---------------------------------------------------------------- 2D layout quality
def layout_metrics(mol):
    """Bond length spread, atom clashes and bond crossings for a molecule with 2D coordinates."""
    conf = mol.GetConformer()
    pts = [conf.GetAtomPosition(i) for i in range(mol.GetNumAtoms())]
    bonds = [(b.GetBeginAtomIdx(), b.GetEndAtomIdx()) for b in mol.GetBonds()]
    if not bonds:
        return None
    lens = [math.dist((pts[a].x, pts[a].y), (pts[b].x, pts[b].y)) for a, b in bonds]
    med = statistics.median(lens) or 1.0
    cv = statistics.pstdev(lens) / statistics.mean(lens) if len(lens) > 1 else 0.0
    bonded = {frozenset(b) for b in bonds}
    clash = False
    n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if frozenset((i, j)) in bonded:
                continue
            if math.dist((pts[i].x, pts[i].y), (pts[j].x, pts[j].y)) < 0.4 * med:
                clash = True
                break
        if clash:
            break

    def cross(p1, p2, p3, p4):
        def orient(a, b, c):
            v = (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x)
            return 0 if abs(v) < 1e-9 else (1 if v > 0 else -1)
        return orient(p1, p2, p3) * orient(p1, p2, p4) < 0 and orient(p3, p4, p1) * orient(p3, p4, p2) < 0

    crossing = False
    for x in range(len(bonds)):
        a, b = bonds[x]
        for y in range(x + 1, len(bonds)):
            c, d = bonds[y]
            if len({a, b, c, d}) < 4:
                continue
            if cross(pts[a], pts[b], pts[c], pts[d]):
                crossing = True
                break
        if crossing:
            break
    return {"cv": cv, "clash": clash, "crossing": crossing}


# ---------------------------------------------------------------- 3D structures
def broken_copies(sid, block, rng):
    """Two broken copies of a 3D structure: one bond stretched by 0.8 A, and one atom 0.3 A from an unbonded atom."""
    out = []
    m = Chem.MolFromMolBlock(block, sanitize=False, removeHs=False)
    if m is None or m.GetNumBonds() == 0:
        return out
    s = Chem.Mol(m)
    b = s.GetBondWithIdx(rng.randrange(s.GetNumBonds()))
    a1, a2 = b.GetBeginAtomIdx(), b.GetEndAtomIdx()
    c = s.GetConformer()
    p1, p2 = c.GetAtomPosition(a1), c.GetAtomPosition(a2)
    d = p2 - p1
    d /= d.Length() or 1.0
    c.SetAtomPosition(a2, p2 + d * 0.8)
    out.append({"id": sid, "kind": "stretched", "molblock": Chem.MolToMolBlock(s, kekulize=False)})
    o = Chem.Mol(m)
    n = o.GetNumAtoms()
    if n >= 3:
        i = rng.randrange(n)
        nbrs = {x.GetIdx() for x in o.GetAtomWithIdx(i).GetNeighbors()}
        others = [j for j in range(n) if j != i and j not in nbrs]
        if others:
            j = rng.choice(others)
            c = o.GetConformer()
            c.SetAtomPosition(i, c.GetAtomPosition(j) + Chem.rdGeometry.Point3D(0.3, 0.0, 0.0))
            out.append({"id": sid, "kind": "overlap", "molblock": Chem.MolToMolBlock(o, kekulize=False)})
    return out


def obabel_3d(obabel, sid, smi):
    """Open Babel's --gen3d, the engine Kekule Sketch used before 1.0.4 (comparison only)."""
    t0 = time.perf_counter()
    try:
        r = subprocess.run([obabel, "-:" + smi, "-omol", "--gen3d", "-h"], capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        return None, None
    dt = (time.perf_counter() - t0) * 1000
    return (r.stdout if "M  END" in r.stdout else None), dt


def native_rdkit(input_block):
    """Native (Python) RDKit with the settings the app uses: ETKDGv3, seed 42, MMFF94 with 2000 steps."""
    m = Chem.MolFromMolBlock(input_block, removeHs=False)
    if m is None:
        return None
    m = Chem.AddHs(m)
    ps = AllChem.ETKDGv3()
    ps.randomSeed = 42
    if AllChem.EmbedMolecule(m, ps) < 0:
        ps.useRandomCoords = True
        if AllChem.EmbedMolecule(m, ps) < 0:
            return None
    if rdForceFieldHelpers.MMFFHasAllMoleculeParams(m):
        rdForceFieldHelpers.MMFFOptimizeMolecule(m, maxIters=2000)
    elif rdForceFieldHelpers.UFFHasAllMoleculeParams(m):
        rdForceFieldHelpers.UFFOptimizeMolecule(m, maxIters=2000)
    separate_fragments(m)
    return m


def separate_fragments(m):
    """Same as the app (kekule_rdkit.cpp): centre each fragment and line them up along x with a 4 A gap."""
    frags = Chem.GetMolFrags(m)
    if len(frags) < 2:
        return
    conf = m.GetConformer()
    cursor = 0.0
    for f in frags:
        pts = [conf.GetAtomPosition(i) for i in f]
        cx, cy, cz = (sum(p.x for p in pts) / len(f), sum(p.y for p in pts) / len(f), sum(p.z for p in pts) / len(f))
        xs = [p.x - cx for p in pts]
        shift = cursor - min(xs)
        for i, p in zip(f, pts):
            conf.SetAtomPosition(i, Chem.rdGeometry.Point3D(p.x - cx + shift, p.y - cy, p.z - cz))
        cursor = shift + max(xs) + 4.0


def mmff_energy(m):
    props = AllChem.MMFFGetMoleculeProperties(m)
    if props is None:
        return None
    return AllChem.MMFFGetMoleculeForceField(m, props).CalcEnergy()


# ---------------------------------------------------------------- helpers
def pct(a, b):
    if not b:
        return "n/a"
    t = f"{100.0 * a / b:.1f}%"
    return ">99.9%" if t == "100.0%" and a < b else t


def quantiles(values):
    v = sorted(values)
    if not v:
        return {}
    q = lambda p: v[min(len(v) - 1, int(round(p * (len(v) - 1))))]
    return {"median": q(0.5), "p95": q(0.95), "max": v[-1]}


def same_counts(a, b):
    return {k: v for k, v in a.items() if v} == {k: v for k, v in b.items() if v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n3d", type=int, default=300, help="molecules for the 3D check test (0 to skip)")
    ap.add_argument("--node", default="node")
    args = ap.parse_args()
    obabel = shutil.which("obabel")

    rows = []
    for line in DATA.read_text().splitlines():
        parts = line.split()
        if parts:
            rows.append((parts[1] if len(parts) > 1 else str(len(rows) + 1), parts[0]))

    refs, rd_fail = {}, 0
    for sid, smi in rows:
        r = reference(smi)
        if r is None:
            rd_fail += 1
        else:
            refs[sid] = r

    payload = {"items": [{"id": sid, "smiles": smi, "molblock": refs[sid]["molblock"]} for sid, smi in rows if sid in refs]}
    smi_of = dict(rows)

    def node(data):
        with tempfile.TemporaryDirectory() as tmp:
            inp, outp = Path(tmp) / "in.json", Path(tmp) / "out.json"
            inp.write_text(json.dumps(data))
            subprocess.run([args.node, str(HERE / "ks_batch.js"), str(inp), str(outp)], check=True)
            return json.loads(outp.read_text())

    # 1. Kekule Sketch's own code: read, formula, layout, write
    ks = node(payload)
    ok_ids = [it["id"] for it in ks["items"] if it["ok"]]

    # 2. The bundled RDKit: file formats for every molecule, and Generate 3D for a seeded random sample
    sample = []
    if args.n3d:
        small = [sid for sid in ok_ids if 3 <= refs[sid]["heavy"] <= 40]
        sample = random.Random(42).sample(small, min(args.n3d, len(small)))
    rd = node({"formats": [{"id": sid, "smiles": smi_of[sid]} for sid in ok_ids],
               "gen3d": [{"id": sid, "smiles": smi_of[sid]} for sid in sample]})

    # 3. 3D check on broken copies of the app's RDKit structures, and on Open Babel's structures for comparison
    rng = random.Random(7)
    to_check, ob_time, ob_fail = [], {}, 0
    for g in rd["gen3d"]:
        if g["ok"]:
            to_check += broken_copies(g["id"], g["molblock"], rng)
    if obabel:
        for sid in sample:
            block, dt = obabel_3d(obabel, sid, smi_of[sid])
            if block:
                to_check.append({"id": sid, "kind": "obabel", "molblock": block})
                ob_time[sid] = dt
            else:
                ob_fail += 1
    threeD = node({"items": [], "threeD": to_check})["threeD"] if to_check else []

    # ------------------------------------------------------------ compare
    smi_of = dict(rows)
    n = len(refs)
    errors = Counter()
    supported = []
    formula_ok = charge_ok = 0
    formula_bad = []
    mw_diffs = []
    rt_smiles_ok = rt_mol_ok = 0
    rt_smiles_bad, rt_mol_bad = [], []
    mi_ok = mi_n = 0
    mi_bad = []
    stereo_n = iso_n = 0
    ks_layout, rd_layout = [], []
    timings = {k: [] for k in ("t_parse", "t_layout", "t_smiles", "t_molfile", "t_molfile_in")}

    for it in ks["items"]:
        ref = refs[it["id"]]
        stereo_n += ref["stereo"]
        iso_n += ref["isotope"]
        if it["ok"] and "molfile_in" in it:
            mi_n += 1
            if same_counts(it["molfile_in"]["counts"], ref["counts"]) and it["molfile_in"]["charge"] == ref["charge"]:
                mi_ok += 1
            else:
                mi_bad.append(it["id"])
        elif it["ok"] and "molfile_in_error" in it:
            mi_n += 1
            mi_bad.append(it["id"])
        if not it["ok"]:
            msg = it["error"]
            if msg.startswith("Unknown element"):
                msg = "Unknown element (" + msg.split()[-1] + ")"
            errors[msg] += 1
            continue
        supported.append(it["id"])
        for k in timings:
            if k in it:
                timings[k].append(it[k])
        f_ok = same_counts(it["counts"], ref["counts"])
        c_ok = it["charge"] == ref["charge"]
        formula_ok += f_ok
        charge_ok += c_ok
        if not (f_ok and c_ok):
            formula_bad.append(it["id"])
        elif not ref["isotope"]:
            mw_diffs.append(abs(it["mass"] - ref["mw"]))
        m2 = Chem.MolFromSmiles(it["smiles_out"])
        if m2 is not None and canon(m2) == ref["canon"]:
            rt_smiles_ok += 1
        else:
            rt_smiles_bad.append(it["id"])
        m3 = Chem.MolFromMolBlock(it["molfile_out"])
        if m3 is not None and canon(m3) == ref["canon"]:
            rt_mol_ok += 1
        else:
            rt_mol_bad.append(it["id"])
        # layout quality: Kekule Sketch's coordinates vs RDKit's own 2D layout of the same molecule
        mk = Chem.MolFromMolBlock(it["molfile_out"], sanitize=False)
        if mk is not None:
            lm = layout_metrics(mk)
            if lm:
                ks_layout.append(lm)
        mr = Chem.Mol(ref["mol"])
        AllChem.Compute2DCoords(mr)
        lr = layout_metrics(mr)
        if lr:
            rd_layout.append(lr)

    ns = len(supported)
    adjudicate = []
    for sid in formula_bad[:15]:
        adjudicate.append({"id": sid, "smiles": smi_of[sid], "rdkit": rdMolDescriptors.CalcMolFormula(refs[sid]["mol"]),
                           "kekule_sketch": next(i["formula"] for i in ks["items"] if i["id"] == sid)})

    # File formats through the bundled RDKit
    fmt_stats = {f: {"n": 0, "same": 0, "fail": []} for f in ("sdf", "mol3000")}
    inchi_n = inchi_same = inchi_struct = 0
    inchi_bad = []

    def no_stereo_layers(s):
        return "/".join(p for p in (s or "").split("/") if not p[:1] in ("b", "t", "m", "s"))
    for r in rd["formats"]:
        ref = refs[r["id"]]
        for f, st in fmt_stats.items():
            st["n"] += 1
            b = r.get("back", {}).get(f, {})
            m = Chem.MolFromMolBlock(b["molblock"]) if "molblock" in b else None
            if m is not None and canon(m) == ref["canon"]:
                st["same"] += 1
            else:
                st["fail"].append(r["id"])
        inchi_n += 1
        same_input = Chem.MolFromMolBlock(r["molblock"]) if r.get("molblock") else None
        native = Chem.MolToInchi(same_input) if same_input is not None else None
        if r.get("inchi") and r["inchi"] == native:
            inchi_same += 1
        else:
            inchi_bad.append({"id": r["id"], "smiles": smi_of[r["id"]], "app": r.get("inchi") or r.get("inchi_error"), "native": native})
        if r.get("inchi") and no_stereo_layers(r["inchi"]) == no_stereo_layers(Chem.MolToInchi(ref["mol"])):
            inchi_struct += 1

    # Generate 3D: the app's bundled RDKit against native RDKit with the same settings
    g3 = {"n": len(rd["gen3d"]), "ok": 0, "same_structure": 0, "same_coords": 0, "energy_match": 0, "mmff": 0, "uff": 0,
          "rmsd": [], "time": [], "fail": [], "structure_changed": [], "pdb_same": 0, "pdb_fail": [], "de": []}
    for g in rd["gen3d"]:
        if not g["ok"]:
            g3["fail"].append({"id": g["id"], "smiles": smi_of[g["id"]], "error": g.get("error")})
            continue
        g3["ok"] += 1
        g3["time"].append(g["t_gen3d"])
        g3["mmff"] += g.get("minimizedWith") == "MMFF94"
        g3["uff"] += g.get("minimizedWith") == "UFF"
        app = Chem.MolFromMolBlock(g["molblock"], removeHs=False)
        if app is not None and canon(Chem.RemoveHs(app)) == refs[g["id"]]["canon"]:
            g3["same_structure"] += 1
        else:
            g3["structure_changed"].append(g["id"])
        pb = Chem.MolFromMolBlock(g["pdb_back"]) if g.get("pdb_back") else None
        if pb is not None and canon(pb) == refs[g["id"]]["canon"]:
            g3["pdb_same"] += 1
        else:
            g3["pdb_fail"].append(g["id"])
        nat = native_rdkit(g["input"])
        if app is not None and nat is not None and app.GetNumAtoms() == nat.GetNumAtoms():
            rmsd = rdMolAlign.AlignMol(Chem.Mol(app), nat, atomMap=[(i, i) for i in range(app.GetNumAtoms())])
            g3["rmsd"].append(rmsd)
            g3["same_coords"] += rmsd < 0.01
            e_app = mmff_energy(app)
            if g.get("energy") is not None and e_app is not None and abs(e_app - g["energy"]) < 0.01:
                g3["energy_match"] += 1
            e_nat = mmff_energy(nat)
            if rmsd >= 0.01 and e_app is not None and e_nat is not None:
                g3["de"].append(e_app - e_nat)

    def layout_summary(L):
        return {"n": len(L), "clash": sum(x["clash"] for x in L), "crossing": sum(x["crossing"] for x in L),
                "median_cv": statistics.median(x["cv"] for x in L) if L else None}

    lk, lr = layout_summary(ks_layout), layout_summary(rd_layout)
    tq = {k: quantiles(v) for k, v in timings.items()}
    clean = [dict(g, kind="clean") for g in rd["gen3d"] if g["ok"]]
    three = {}
    for kind, rs in (("clean", clean), ("stretched", None), ("overlap", None), ("obabel", None)):
        rs = rs if rs is not None else [r for r in threeD if r["kind"] == kind and r["ok"]]
        three[kind] = {"n": len(rs), "with_errors": sum(r["errors"] > 0 for r in rs),
                       "with_warnings": sum(r["warnings"] > 0 for r in rs)}
    three["obabel"]["failed"] = ob_fail

    summary = {
        "dataset": {"file": str(DATA.relative_to(ROOT)), "molecules": len(rows), "rdkit_unreadable": rd_fail,
                    "with_stereo": stereo_n, "with_isotopes": iso_n},
        "supported": ns, "unsupported": dict(errors.most_common()),
        "formula_counts_match": formula_ok, "charge_match": charge_ok,
        "mw": {"n": len(mw_diffs), "max_abs_diff": max(mw_diffs) if mw_diffs else None,
               "within_0.01": sum(d <= 0.01 for d in mw_diffs), "within_0.1": sum(d <= 0.1 for d in mw_diffs)},
        "smiles_roundtrip": rt_smiles_ok, "molfile_roundtrip": rt_mol_ok,
        "molfile_import": {"n": mi_n, "match": mi_ok},
        "layout": {"kekule_sketch": lk, "rdkit": lr},
        "timing_ms": tq, "total2D_ms": ks["total2D_ms"],
        "formats": {f: {"n": st["n"], "same": st["same"]} for f, st in fmt_stats.items()},
        "inchi": {"n": inchi_n, "same_as_native": inchi_same},
        "gen3d": {k: v for k, v in g3.items() if k not in ("rmsd", "time", "fail", "structure_changed", "pdb_fail", "de")},
        "gen3d_energy_diff_when_coords_differ": {"n": len(g3["de"]), "median": statistics.median(g3["de"]) if g3["de"] else None,
                                                 "within_1": sum(abs(d) <= 1 for d in g3["de"]),
                                                 "app_lower": sum(d < 0 for d in g3["de"])},
        "inchi_structure_same_as_smiles": inchi_struct,
        "gen3d_rmsd": quantiles(g3["rmsd"]), "gen3d_time_ms": quantiles(g3["time"]),
        "obabel_time_ms": quantiles(list(ob_time.values())),
        "check3d": three,
        "examples": {"gen3d_fail": g3["fail"], "gen3d_structure_changed": g3["structure_changed"], "pdb_fail": g3["pdb_fail"][:10],
                     "format_fail": {f: st["fail"][:10] for f, st in fmt_stats.items()}, "inchi_mismatch": inchi_bad[:10],
                     "check3d_clean_warnings": [m for r in clean for m in r["items"] if m.startswith("warn")],
                     "check3d_missed": [{"id": r["id"], "kind": r["kind"], "items": r["items"]} for r in threeD if r["kind"] in ("stretched", "overlap") and r["ok"] and not r["errors"]],
                     "check3d_clean_flagged": [{"id": r["id"], "smiles": smi_of[r["id"]], "errors": [m for m in r["items"] if m.startswith("error")][:3]}
                                               for r in clean if r["errors"]],
                     "check3d_obabel_flagged": [{"id": r["id"], "smiles": smi_of[r["id"]], "errors": [m for m in r["items"] if m.startswith("error")][:3]}
                                                for r in threeD if r["kind"] == "obabel" and r["ok"] and r["errors"]],
                     "formula_mismatch": adjudicate, "smiles_roundtrip_fail": rt_smiles_bad[:10],
                     "molfile_roundtrip_fail": rt_mol_bad[:10], "molfile_import_fail": mi_bad[:10]},
        "environment": {"node": ks["node"], "rdkit": rdBase.rdkitVersion, "rdkit_app": rd["rdkit"], "python": platform.python_version(),
                        "platform": platform.platform(), "cpu": platform.processor() or platform.machine(),
                        "obabel": subprocess.run([obabel, "-V"], capture_output=True, text=True).stdout.strip() if obabel else None},
    }
    (HERE / "results.json").write_text(json.dumps(summary, indent=2))

    # ------------------------------------------------------------ report
    L = []
    w = L.append
    w("# Kekule Sketch benchmark results\n")
    w("Generated by `python3 bench/run_benchmark.py`. See [README.md](README.md) for the method.\n")
    e = summary["environment"]
    w(f"Environment: Node {e['node']}; the app's bundled RDKit {e['rdkit_app']} (WebAssembly); native RDKit {e['rdkit']} "
      f"(Python {e['python']}) as the reference; {e['obabel'] or 'no Open Babel'} for comparison; {e['platform']}.\n")
    w("## Dataset\n")
    w(f"{len(rows)} molecules from the NCI Open Database (`{summary['dataset']['file']}`). "
      f"RDKit could not read {rd_fail}; the remaining {n} are compared."
      + (f" {stereo_n} have stereochemistry and {iso_n} have isotope labels." if stereo_n or iso_n else "") + "\n")
    w("## Coverage\n")
    w(f"Kekule Sketch read **{ns} of {n} ({pct(ns, n)})**. The rest were rejected with a clear error:\n")
    w("| Reason | Molecules |\n|---|---|")
    for msg, c in errors.most_common():
        w(f"| {msg} | {c} |")
    w("")
    w("## Correctness (molecules Kekule Sketch read)\n")
    w("| Check | Agreement with RDKit |\n|---|---|")
    w(f"| Element counts (molecular formula) | {formula_ok} / {ns} ({pct(formula_ok, ns)}) |")
    w(f"| Net charge | {charge_ok} / {ns} ({pct(charge_ok, ns)}) |")
    md = summary["mw"]
    w(f"| Molecular weight within 0.01 g/mol | {md['within_0.01']} / {md['n']} ({pct(md['within_0.01'], md['n'])}) |")
    w(f"| Molecular weight within 0.1 g/mol | {md['within_0.1']} / {md['n']} ({pct(md['within_0.1'], md['n'])}) |")
    w(f"| SMILES written, read back by RDKit as the same structure | {rt_smiles_ok} / {ns} ({pct(rt_smiles_ok, ns)}) |")
    w(f"| Molfile written, read back by RDKit as the same structure | {rt_mol_ok} / {ns} ({pct(rt_mol_ok, ns)}) |")
    w(f"| RDKit Molfile read by Kekule Sketch with the same formula and charge | {mi_ok} / {mi_n} ({pct(mi_ok, mi_n)}) |")
    w("")
    w("Stereochemistry and isotope labels are not modelled by Kekule Sketch, so they are removed from both sides before "
      "structures are compared, and molecules with isotope labels are left out of the molecular weight comparison.")
    if md["max_abs_diff"] is not None:
        w(f"The largest molecular weight difference was {md['max_abs_diff']:.4f} g/mol (different atomic weight tables).\n")
    if adjudicate:
        w("Formula disagreements (first ones):\n")
        w("| NCI id | SMILES | RDKit | Kekule Sketch |\n|---|---|---|---|")
        for a in adjudicate:
            w(f"| {a['id']} | `{a['smiles']}` | {a['rdkit']} | {a['kekule_sketch']} |")
        w("")
    w("## File formats (bundled RDKit)\n")
    w("Every molecule Kekule Sketch read was written as a Molfile by the app, converted to each format by the app's "
      "bundled RDKit, converted back, and compared with the original by native RDKit (canonical SMILES).\n")
    w("| Format | Same structure after the round trip |\n|---|---|")
    labels = {"sdf": "SD file", "mol3000": "Molfile V3000"}
    for f, st in fmt_stats.items():
        w(f"| {labels[f]} | {st['same']} / {st['n']} ({pct(st['same'], st['n'])}) |")
    if rd["gen3d"]:
        w(f"| PDB, on the 3D structures below (PDB is a 3D format) | {g3['pdb_same']} / {g3['ok']} ({pct(g3['pdb_same'], g3['ok'])}) |")
    w("")
    w("| InChI | Result |\n|---|---|")
    w(f"| Identical to native RDKit's InChI for the same Molfile | {inchi_same} / {inchi_n} ({pct(inchi_same, inchi_n)}) |")
    w(f"| Same as the InChI of the original SMILES, stereo layers aside | {inchi_struct} / {inchi_n} ({pct(inchi_struct, inchi_n)}) |")
    w("")
    w("The app's InChI includes E/Z for double bonds as they are drawn, because a 2D drawing fixes their geometry. The "
      "NCI SMILES carry no stereo, so the stereo layers are left out of the second comparison.\n")
    w("## 2D layout quality\n")
    w("Same molecules, laid out by Kekule Sketch and by RDKit's `Compute2DCoords`. A clash is two unbonded atoms closer "
      "than 0.4 bond lengths; a crossing is two bonds that intersect.\n")
    w("| Layout | Molecules | With a clash | With a bond crossing | Median bond length spread (CV) |\n|---|---|---|---|---|")
    for name, s in (("Kekule Sketch", lk), ("RDKit", lr)):
        w(f"| {name} | {s['n']} | {s['clash']} ({pct(s['clash'], s['n'])}) | {s['crossing']} ({pct(s['crossing'], s['n'])}) | "
          f"{s['median_cv']:.3f} |")
    w("")
    w("## Speed\n")
    w(f"Time per molecule in Kekule Sketch's code (Node {e['node']}, after warm-up). "
      f"All {ns} molecules took {ks['total2D_ms'] / 1000:.2f} s in total, including writing both formats.\n")
    w("| Step | Median | 95th percentile | Slowest |\n|---|---|---|---|")
    names = {"t_parse": "Read SMILES", "t_layout": "2D layout", "t_smiles": "Write SMILES", "t_molfile": "Write Molfile",
             "t_molfile_in": "Read Molfile"}
    for k, label in names.items():
        q = tq[k]
        if q:
            w(f"| {label} | {q['median']:.3f} ms | {q['p95']:.3f} ms | {q['max']:.1f} ms |")
    w("")
    if rd["gen3d"]:
        gt, rq = summary["gen3d_time_ms"], summary["gen3d_rmsd"]
        w("## Generate 3D (bundled RDKit)\n")
        w(f"{g3['n']} random molecules with 3 to 40 heavy atoms, drawn from SMILES and laid out by Kekule Sketch, then given "
          "3D coordinates the way the app does it: ETKDGv3 (seed 42), then MMFF94 minimization (UFF when MMFF94 has no "
          "parameters). Native RDKit was run on the same input with the same settings for comparison.\n")
        w("| Measure | Result |\n|---|---|")
        w(f"| 3D structure generated | {g3['ok']} / {g3['n']} ({pct(g3['ok'], g3['n'])}) |")
        w(f"| Minimized with MMFF94 / UFF | {g3['mmff']} / {g3['uff']} |")
        w(f"| Same molecule as the input (bonds, charges) | {g3['same_structure']} / {g3['ok']} ({pct(g3['same_structure'], g3['ok'])}) |")
        if rq:
            w(f"| Same coordinates as native RDKit (RMSD under 0.01 Å) | {g3['same_coords']} / {len(g3['rmsd'])} ({pct(g3['same_coords'], len(g3['rmsd']))}); median RMSD {rq['median']:.4f} Å, largest {rq['max']:.3f} Å |")
        de = summary["gen3d_energy_diff_when_coords_differ"]
        if de["n"]:
            w(f"| Where the coordinates differ: MMFF94 energy of the app's structure minus native RDKit's | median {de['median']:+.2f} kcal/mol; within 1 kcal/mol for {de['within_1']} of {de['n']}; app lower for {de['app_lower']} |")
        w(f"| App's MMFF94 energy matches native RDKit's for the same coordinates (within 0.01 kcal/mol) | {g3['energy_match']} / {g3['mmff']} ({pct(g3['energy_match'], g3['mmff'])}) |")
        if gt:
            line = f"| Time per molecule | median {gt['median']:.0f} ms, 95th percentile {gt['p95']:.0f} ms, slowest {gt['max']:.0f} ms"
            ot = summary["obabel_time_ms"]
            if ot:
                line += f" (Open Babel `--gen3d`: median {ot['median']:.0f} ms, 95th percentile {ot['p95']:.0f} ms)"
            w(line + " |")
        w("")
        if g3["fail"]:
            w("Molecules RDKit could not embed: " + ", ".join(f"NCI {f['id']} (`{f['smiles']}`)" for f in g3["fail"]) + ".\n")
    if clean:
        w("## 3D structure check\n")
        w("The app's own 3D check was run on the 3D structures above, on two broken copies of each (one bond stretched by "
          "0.8 Å; one atom moved 0.3 Å from an atom it is not bonded to)"
          + (", and on Open Babel's `--gen3d -h` structures for the same molecules (the engine used before 1.0.4)" if three["obabel"]["n"] else "")
          + ".\n")
        w("| Structures | Checked | Flagged with an error | With a warning |\n|---|---|---|---|")
        labels = {"clean": "Generated by the app's RDKit (should pass)", "stretched": "One bond stretched (should fail)",
                  "overlap": "Two atoms overlapping (should fail)", "obabel": "Generated by Open Babel, for comparison"}
        for kind, label in labels.items():
            st = three[kind]
            if st["n"]:
                w(f"| {label} | {st['n']} | {st['with_errors']} ({pct(st['with_errors'], st['n'])}) | "
                  f"{st['with_warnings']} ({pct(st['with_warnings'], st['n'])}) |")
        w("")
        for key, title in (("check3d_clean_flagged", "RDKit structures"), ("check3d_obabel_flagged", "Open Babel structures")):
            flagged = summary["examples"][key]
            if flagged:
                w(f"{title} that the check reported an error for, with the first error:\n")
                w("| NCI id | SMILES | First error |\n|---|---|---|")
                for f in flagged:
                    w(f"| {f['id']} | `{f['smiles']}` | {f['errors'][0].split(': ', 1)[1] if f['errors'] else ''} |")
                w("")
        missed = summary["examples"]["check3d_missed"]
        if missed:
            w("Broken structures the check did not report an error for: "
              + ", ".join(f"NCI {m['id']} ({m['kind']})" for m in missed) + ".\n")
    (HERE / "RESULTS.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    sys.exit(main())
