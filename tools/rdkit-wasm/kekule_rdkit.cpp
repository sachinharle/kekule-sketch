// Kekule Sketch's additions to RDKit's MinimalLib (RDKit.js).
//
// RDKit's official WebAssembly build leaves out 3D embedding and force fields. This file is compiled into the
// same RDKit_minimal module (see build.sh) and exposes the RDKit functions Kekule Sketch needs:
//   kekule_convert(text, inFmt, outFmt)   read and write file formats
//   kekule_embed3d(molblock, optionsJson) 3D coordinates with ETKDGv3, then MMFF94 (or UFF) minimization
//   kekule_add_hs_3d(molblock)            add hydrogens with 3D coordinates
//   kekule_energy(molblock)               MMFF94 energy, or UFF when MMFF94 has no parameters
// Each returns a JSON string: {"ok":true,...} or {"ok":false,"error":"..."}.
//
// Written for Kekule Sketch (MIT license). RDKit is BSD-3-Clause.

#include <emscripten/bind.h>

#include <GraphMol/GraphMol.h>
#include <GraphMol/MolOps.h>
#include <GraphMol/FileParsers/FileParsers.h>
#include <GraphMol/FileParsers/FileWriters.h>
#include <GraphMol/SmilesParse/SmilesParse.h>
#include <GraphMol/SmilesParse/SmilesWrite.h>
#include <GraphMol/DistGeomHelpers/Embedder.h>
#include <GraphMol/ForceFieldHelpers/MMFF/MMFF.h>
#include <GraphMol/ForceFieldHelpers/UFF/UFF.h>
#include <GraphMol/ForceFieldHelpers/UFF/AtomTyper.h>
#include <ForceField/ForceField.h>
#include <INCHI-API/inchi.h>

#include <algorithm>
#include <memory>
#include <sstream>
#include <string>

using namespace RDKit;

namespace {

std::string jsonEscape(const std::string &s) {
  std::ostringstream o;
  for (unsigned char c : s) {
    switch (c) {
      case '"': o << "\\\""; break;
      case '\\': o << "\\\\"; break;
      case '\n': o << "\\n"; break;
      case '\r': o << "\\r"; break;
      case '\t': o << "\\t"; break;
      default:
        if (c < 0x20) {
          char buf[8];
          snprintf(buf, sizeof(buf), "\\u%04x", c);
          o << buf;
        } else {
          o << c;
        }
    }
  }
  return o.str();
}

std::string fail(const std::string &msg) {
  return "{\"ok\":false,\"error\":\"" + jsonEscape(msg) + "\"}";
}

std::string okText(const std::string &text, const std::string &extra = "") {
  return "{\"ok\":true,\"text\":\"" + jsonEscape(text) + "\"" + extra + "}";
}

// First record of an SDF, or the whole text for a Molfile
std::string firstRecord(const std::string &text) {
  auto p = text.find("$$$$");
  return p == std::string::npos ? text : text.substr(0, p);
}

std::unique_ptr<RWMol> readMol(const std::string &text, const std::string &fmt) {
  std::unique_ptr<RWMol> m;
  if (fmt == "mol" || fmt == "sdf" || fmt == "sd" || fmt == "mdl") {
    m.reset(MolBlockToMol(firstRecord(text), true, false));
  } else if (fmt == "smi" || fmt == "smiles" || fmt == "cxsmi" || fmt == "cxsmiles") {
    std::string line = text.substr(0, text.find('\n'));
    m.reset(SmilesToMol(line));
  } else if (fmt == "pdb" || fmt == "ent") {
    m.reset(PDBBlockToMol(text, true, false));
  } else if (fmt == "mol2" || fmt == "ml2") {
    m.reset(Mol2BlockToMol(text, true, false));
  } else if (fmt == "inchi") {
    ExtraInchiReturnValues rv;
    std::string line = text.substr(0, text.find('\n'));
    m.reset(InchiToMol(line, rv, true, false));
  } else {
    throw std::runtime_error("Reading ." + fmt + " files is not supported");
  }
  if (!m) throw std::runtime_error("RDKit could not read this ." + fmt + " file");
  return m;
}

std::string writeMol(RWMol &m, const std::string &fmt) {
  if (fmt == "mol") return MolToMolBlock(m);
  if (fmt == "mol3000" || fmt == "v3000") return MolToV3KMolBlock(m);
  if (fmt == "sdf" || fmt == "sd") return MolToMolBlock(m) + "$$$$\n";
  if (fmt == "smi" || fmt == "smiles") return MolToSmiles(m) + "\n";
  if (fmt == "cxsmi" || fmt == "cxsmiles") return MolToCXSmiles(m) + "\n";
  if (fmt == "pdb") return MolToPDBBlock(m);
  if (fmt == "xyz") return MolToXYZBlock(m);
  if (fmt == "cml") return MolToCMLBlock(m);
  if (fmt == "inchi" || fmt == "inchikey") {
    ExtraInchiReturnValues rv;
    std::string inchi = MolToInchi(m, rv);
    if (inchi.empty()) throw std::runtime_error("InChI could not be generated" + (rv.messagePtr.empty() ? std::string() : ": " + rv.messagePtr));
    return (fmt == "inchi" ? inchi : InchiToInchiKey(inchi)) + "\n";
  }
  throw std::runtime_error("Writing ." + fmt + " files is not supported");
}

bool optBool(const std::string &json, const std::string &key, bool def) {
  auto p = json.find("\"" + key + "\"");
  if (p == std::string::npos) return def;
  auto v = json.find_first_not_of(" :", p + key.size() + 2);
  if (v == std::string::npos) return def;
  return json.compare(v, 4, "true") == 0;
}

int optInt(const std::string &json, const std::string &key, int def) {
  auto p = json.find("\"" + key + "\"");
  if (p == std::string::npos) return def;
  auto v = json.find_first_not_of(" :", p + key.size() + 2);
  if (v == std::string::npos) return def;
  try { return std::stoi(json.substr(v)); } catch (...) { return def; }
}

// Energy of conformer 0: MMFF94 if it has parameters for every atom, else UFF. Empty string if neither.
std::string energyJson(ROMol &m) {
  MMFF::MMFFMolProperties props(m, "MMFF94");
  if (props.isValid()) {
    std::unique_ptr<ForceFields::ForceField> ff(MMFF::constructForceField(m, &props));
    ff->initialize();
    return ",\"energy\":" + std::to_string(ff->calcEnergy()) + ",\"forcefield\":\"MMFF94\",\"unit\":\"kcal/mol\"";
  }
  if (UFF::getAtomTypes(m).second) {
    std::unique_ptr<ForceFields::ForceField> ff(UFF::constructForceField(m));
    ff->initialize();
    return ",\"energy\":" + std::to_string(ff->calcEnergy()) + ",\"forcefield\":\"UFF\",\"unit\":\"kcal/mol\"";
  }
  return "";
}

// ETKDG embeds each fragment of a salt or mixture on its own, so they can land on top of each other. Centre
// each fragment and line them up along x with a 4 A gap between them.
void separateFragments(ROMol &m) {
  std::vector<std::vector<int>> frags;
  if (MolOps::getMolFrags(m, frags) < 2 || !m.getNumConformers()) return;
  auto &conf = m.getConformer();
  double cursor = 0.0;
  for (const auto &f : frags) {
    RDGeom::Point3D c(0, 0, 0);
    for (int i : f) c += conf.getAtomPos(i);
    c /= static_cast<double>(f.size());
    double minx = 1e300, maxx = -1e300;
    for (int i : f) {
      double x = conf.getAtomPos(i).x - c.x;
      minx = std::min(minx, x);
      maxx = std::max(maxx, x);
    }
    const double shift = cursor - minx;
    for (int i : f) {
      RDGeom::Point3D p = conf.getAtomPos(i) - c;
      p.x += shift;
      conf.setAtomPos(i, p);
    }
    cursor = shift + maxx + 4.0;
  }
}

}  // namespace

std::string kekule_convert(const std::string &text, const std::string &inFmt, const std::string &outFmt) {
  try {
    auto m = readMol(text, inFmt);
    return okText(writeMol(*m, outFmt));
  } catch (const std::exception &e) {
    return fail(e.what());
  } catch (...) {
    return fail("RDKit could not convert this structure");
  }
}

std::string kekule_embed3d(const std::string &molblock, const std::string &options) {
  try {
    std::unique_ptr<RWMol> m(MolBlockToMol(molblock, true, false));
    if (!m) return fail("RDKit could not read the structure");
    MolOps::addHs(*m);
    DGeomHelpers::EmbedParameters ps = DGeomHelpers::ETKDGv3;
    ps.randomSeed = optInt(options, "seed", 42);
    ps.useRandomCoords = optBool(options, "randomCoords", false);
    int cid = DGeomHelpers::EmbedMolecule(*m, ps);
    if (cid < 0) {
      // Large or strained molecules sometimes embed only from random starting coordinates
      ps.useRandomCoords = true;
      cid = DGeomHelpers::EmbedMolecule(*m, ps);
    }
    if (cid < 0) return fail("RDKit could not generate 3D coordinates for this structure");
    std::string ffUsed = "none";
    if (optBool(options, "minimize", true)) {
      int steps = optInt(options, "steps", 2000);
      MMFF::MMFFMolProperties props(*m, "MMFF94");
      if (props.isValid()) {
        MMFF::MMFFOptimizeMolecule(*m, steps, "MMFF94");
        ffUsed = "MMFF94";
      } else if (UFF::getAtomTypes(*m).second) {
        UFF::UFFOptimizeMolecule(*m, steps);
        ffUsed = "UFF";
      }
    }
    separateFragments(*m);
    return okText(MolToMolBlock(*m), ",\"minimizedWith\":\"" + ffUsed + "\"" + energyJson(*m));
  } catch (const std::exception &e) {
    return fail(e.what());
  } catch (...) {
    return fail("RDKit could not generate 3D coordinates");
  }
}

std::string kekule_add_hs_3d(const std::string &molblock) {
  try {
    std::unique_ptr<RWMol> m(MolBlockToMol(molblock, true, false));
    if (!m) return fail("RDKit could not read the structure");
    MolOps::addHs(*m, false, true);
    return okText(MolToMolBlock(*m));
  } catch (const std::exception &e) {
    return fail(e.what());
  } catch (...) {
    return fail("RDKit could not add hydrogens");
  }
}

std::string kekule_energy(const std::string &molblock) {
  try {
    std::unique_ptr<RWMol> m(MolBlockToMol(molblock, true, false));
    if (!m) return fail("RDKit could not read the structure");
    std::string e = energyJson(*m);
    if (e.empty()) return fail("No MMFF94 or UFF parameters for this structure");
    return "{\"ok\":true" + e + "}";
  } catch (const std::exception &e) {
    return fail(e.what());
  } catch (...) {
    return fail("RDKit could not compute the energy");
  }
}

EMSCRIPTEN_BINDINGS(kekule_rdkit) {
  emscripten::function("kekule_convert", &kekule_convert);
  emscripten::function("kekule_embed3d", &kekule_embed3d);
  emscripten::function("kekule_add_hs_3d", &kekule_add_hs_3d);
  emscripten::function("kekule_energy", &kekule_energy);
}
