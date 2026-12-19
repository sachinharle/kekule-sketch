#!/usr/bin/env python3
"""Benchmark Kekule Sketch's chemistry code against RDKit (and Open Babel for 3D).

Usage (from the repository root):
    pip install rdkit
    python3 bench/run_benchmark.py            # writes bench/RESULTS.md and bench/results.json
    python3 bench/run_benchmark.py --n3d 0    # skip the 3D check part (needs Open Babel's obabel)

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
from rdkit.Chem import AllChem, Descriptors, rdMolDescriptors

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


# ---------------------------------------------------------------- 3D structures (Open Babel)
def make_3d(samples, obabel):
    """Generate 3D structures with Open Babel, then make two broken copies of each."""
    out = []
    rng = random.Random(7)
    for sid, smi in samples:
        try:
            r = subprocess.run([obabel, "-:" + smi, "-omol", "--gen3d", "-h"], capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            continue
        block = r.stdout
        if "M  END" not in block:
            continue
        m = Chem.MolFromMolBlock(block, sanitize=False, removeHs=False)
        if m is None or m.GetNumBonds() == 0:
            continue
        out.append({"id": sid, "kind": "clean", "molblock": block})
        conf = m.GetConformer()
        # Broken copy 1: stretch one bond by 0.8 angstrom (moves one end atom outwards)
        s = Chem.Mol(m)
        b = s.GetBondWithIdx(rng.randrange(s.GetNumBonds()))
        a1, a2 = b.GetBeginAtomIdx(), b.GetEndAtomIdx()
        c = s.GetConformer()
        p1, p2 = c.GetAtomPosition(a1), c.GetAtomPosition(a2)
        d = p2 - p1
        length = d.Length() or 1.0
        d /= length
        c.SetAtomPosition(a2, p2 + d * 0.8)
        out.append({"id": sid, "kind": "stretched", "molblock": Chem.MolToMolBlock(s, kekulize=False)})
        # Broken copy 2: put one atom 0.3 angstrom from another atom it is not bonded to
        o = Chem.Mol(m)
        n = o.GetNumAtoms()
        if n >= 3:
            i = rng.randrange(n)
            nbrs = {x.GetIdx() for x in o.GetAtomWithIdx(i).GetNeighbors()}
            others = [j for j in range(n) if j != i and j not in nbrs]
            if others:
                j = rng.choice(others)
                c = o.GetConformer()
                pj = c.GetAtomPosition(j)
                c.SetAtomPosition(i, pj + Chem.rdGeometry.Point3D(0.3, 0.0, 0.0))
                out.append({"id": sid, "kind": "overlap", "molblock": Chem.MolToMolBlock(o, kekulize=False)})
    return out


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


def obabel_formula(obabel, smi):
    if not obabel:
        return None
    r = subprocess.run([obabel, "-:" + smi, "-otxt", "--append", "formula"], capture_output=True, text=True, timeout=60)
    return r.stdout.strip() or None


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

    # 3D sample: molecules Kekule Sketch can read, small enough for quick 3D generation
    n3d = args.n3d if obabel else 0
    payload = {"items": [{"id": sid, "smiles": smi, "molblock": refs[sid]["molblock"]} for sid, smi in rows if sid in refs]}

    with tempfile.TemporaryDirectory() as tmp:
        inp, outp = Path(tmp) / "in.json", Path(tmp) / "out.json"
        inp.write_text(json.dumps(payload))
        subprocess.run([args.node, str(HERE / "ks_batch.js"), str(inp), str(outp)], check=True)
        ks = json.loads(outp.read_text())

        threeD = []
        if n3d:
            ok_ids = [it["id"] for it in ks["items"] if it["ok"] and 3 <= refs[it["id"]]["heavy"] <= 40]
            sample = random.Random(42).sample(ok_ids, min(n3d, len(ok_ids)))
            smi_of = dict(rows)
            t0 = time.time()
            three_items = make_3d([(sid, smi_of[sid]) for sid in sample], obabel)
            gen_s = time.time() - t0
            inp.write_text(json.dumps({"items": [], "threeD": three_items}))
            subprocess.run([args.node, str(HERE / "ks_batch.js"), str(inp), str(outp)], check=True)
            threeD = json.loads(outp.read_text())["threeD"]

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
                           "openbabel": obabel_formula(obabel, smi_of[sid]),
                           "kekule_sketch": next(i["formula"] for i in ks["items"] if i["id"] == sid)})

    def layout_summary(L):
        return {"n": len(L), "clash": sum(x["clash"] for x in L), "crossing": sum(x["crossing"] for x in L),
                "median_cv": statistics.median(x["cv"] for x in L) if L else None}

    lk, lr = layout_summary(ks_layout), layout_summary(rd_layout)
    tq = {k: quantiles(v) for k, v in timings.items()}
    three = {}
    for kind in ("clean", "stretched", "overlap"):
        rs = [r for r in threeD if r["kind"] == kind and r["ok"]]
        three[kind] = {"n": len(rs), "with_errors": sum(r["errors"] > 0 for r in rs),
                       "with_warnings": sum(r["warnings"] > 0 for r in rs)}
    clean_err_msgs = Counter(m.split(":")[1].strip().split(" ")[0] if ":" in m else m
                             for r in threeD if r["kind"] == "clean" and r["ok"] for m in r["items"] if m.startswith("error"))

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
        "check3d": three, "check3d_clean_error_kinds": dict(clean_err_msgs.most_common()),
        "examples": {"check3d_clean_warnings": [m for r in threeD if r["kind"] == "clean" and r["ok"] for m in r["items"] if m.startswith("warn")],
                     "check3d_missed": [{"id": r["id"], "kind": r["kind"], "items": r["items"]} for r in threeD if r["kind"] != "clean" and r["ok"] and not r["errors"]],
                     "check3d_clean_flagged": [{"id": r["id"], "smiles": smi_of[r["id"]], "errors": [m for m in r["items"] if m.startswith("error")][:3]}
                                               for r in threeD if r["kind"] == "clean" and r["ok"] and r["errors"]],
                     "formula_mismatch": adjudicate, "smiles_roundtrip_fail": rt_smiles_bad[:10],
                     "molfile_roundtrip_fail": rt_mol_bad[:10], "molfile_import_fail": mi_bad[:10]},
        "environment": {"node": ks["node"], "rdkit": rdBase.rdkitVersion, "python": platform.python_version(),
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
    w(f"Environment: Node {e['node']}, RDKit {e['rdkit']}, {e['obabel'] or 'no Open Babel'}, {e['platform']}.\n")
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
        w("Formula disagreements (first ones), with Open Babel as a third opinion:\n")
        w("| NCI id | SMILES | RDKit | Open Babel | Kekule Sketch |\n|---|---|---|---|---|")
        for a in adjudicate:
            w(f"| {a['id']} | `{a['smiles']}` | {a['rdkit']} | {a['openbabel'] or ''} | {a['kekule_sketch']} |")
        w("")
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
    if threeD:
        w("## 3D structure check\n")
        w(f"{three['clean']['n']} random molecules (3 to 40 heavy atoms) were given 3D coordinates with Open Babel "
          "(`--gen3d -h`). Each was checked as generated, then with one bond stretched by 0.8 Å, and with one atom moved "
          "0.3 Å from an atom it is not bonded to.\n")
        w("| Structures | Checked | Flagged with an error | With a warning |\n|---|---|---|---|")
        labels = {"clean": "As generated by Open Babel (should pass)", "stretched": "One bond stretched (should fail)",
                  "overlap": "Two atoms overlapping (should fail)"}
        for kind, label in labels.items():
            s = three[kind]
            w(f"| {label} | {s['n']} | {s['with_errors']} ({pct(s['with_errors'], s['n'])}) | "
              f"{s['with_warnings']} ({pct(s['with_warnings'], s['n'])}) |")
        w("")
        flagged = summary["examples"]["check3d_clean_flagged"]
        if flagged:
            w("Structures from Open Babel that the check reported an error for, with the first error. Look at them to judge "
              "whether the check or the generated structure is at fault:\n")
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
