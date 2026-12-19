#!/usr/bin/env bash
# Builds RDKit's MinimalLib (RDKit.js, WebAssembly) from the official RDKit source, with Kekule Sketch's
# additions in kekule_rdkit.cpp (3D embedding, MMFF94/UFF, more file formats), and copies the result to
# src/vendor/rdkit/. It follows RDKit's own recipe in Code/MinimalLib/docker/ (01_deps and 03_build), with
# 3D enabled, and drawing extras Kekule Sketch does not use (FreeType, Coordgen, MCS, MMPA, R-groups) off.
#
# Needs: git, curl, cmake, make, g++ and python3. Takes about 30-60 minutes from scratch. Run from anywhere:  tools/rdkit-wasm/build.sh
# The GitHub Actions workflow .github/workflows/rdkit-wasm.yml runs this script and checks the result.
set -euo pipefail

RDKIT_TAG=Release_2026_09_3
EMSDK_VERSION=7.0.5
BOOST_VERSION=1.87.0
ZLIB_VERSION=1.3.2
EH="-fwasm-exceptions"

HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HERE/work}
OUT=${OUT:-$HERE/../../src/vendor/rdkit}
JOBS=${JOBS:-$(nproc)}
mkdir -p "$WORK" "$OUT"
WORK=$(cd "$WORK" && pwd)
OUT=$(cd "$OUT" && pwd)
cd "$WORK"
# Reproducible output: no build folder paths in the binary (RDKit's error messages use __FILE__), and a fixed
# date for __DATE__/__TIME__ (used by InChI), set below to the RDKit release commit's time
REPRO="-ffile-prefix-map=$WORK=/build"

# Emscripten
[ -d emsdk ] || git clone -q https://github.com/emscripten-core/emsdk.git
(cd emsdk && ./emsdk install "$EMSDK_VERSION" && ./emsdk activate "$EMSDK_VERSION") > /dev/null
# shellcheck disable=SC1091
source emsdk/emsdk_env.sh > /dev/null 2>&1

# Boost (RDKit only needs its headers and boost_system)
if [ ! -d "$WORK/boost" ]; then
  [ -d "boost-$BOOST_VERSION" ] || { curl -sfL "https://github.com/boostorg/boost/releases/download/boost-$BOOST_VERSION/boost-$BOOST_VERSION-b2-nodocs.tar.gz" | tar xz; }
  (cd "boost-$BOOST_VERSION" && ./bootstrap.sh --prefix="$WORK/boost" --with-libraries=system > /dev/null && ./b2 install > /dev/null)
fi

# zlib, built for WebAssembly
if [ ! -d "$WORK/zlib" ]; then
  [ -d "zlib-$ZLIB_VERSION" ] || { curl -sfL "https://github.com/madler/zlib/releases/download/v$ZLIB_VERSION/zlib-$ZLIB_VERSION.tar.gz" | tar xz; }
  mkdir -p "zlib-$ZLIB_VERSION/build" && (cd "zlib-$ZLIB_VERSION/build" &&
    emcmake cmake -DCMAKE_BUILD_TYPE=Release -DZLIB_BUILD_TESTING=OFF -DZLIB_BUILD_SHARED=OFF \
      -DCMAKE_C_FLAGS="$EH $REPRO" -DCMAKE_EXE_LINKER_FLAGS="$EH" -DCMAKE_INSTALL_PREFIX="$WORK/zlib" .. > /dev/null &&
    make -j"$JOBS" > /dev/null && make install > /dev/null)
fi

# RDKit source, with kekule_rdkit.cpp added to the RDKit_minimal target and the 3D libraries linked
SRC="$WORK/rdkit-$RDKIT_TAG"
[ -d "$SRC" ] || git clone -q --depth 1 --branch "$RDKIT_TAG" https://github.com/rdkit/rdkit.git "$SRC"
SOURCE_DATE_EPOCH=$(git -C "$SRC" log -1 --format=%ct)
export SOURCE_DATE_EPOCH
cp "$HERE/kekule_rdkit.cpp" "$SRC/Code/MinimalLib/"
ML="$SRC/Code/MinimalLib/CMakeLists.txt"
if ! grep -q kekule_rdkit.cpp "$ML"; then
  sed -i 's/add_executable(RDKit_minimal jswrapper.cpp minilib.cpp JSONParsers.cpp)/add_executable(RDKit_minimal jswrapper.cpp minilib.cpp JSONParsers.cpp kekule_rdkit.cpp)/' "$ML"
  sed -i 's/    target_link_libraries(RDKit_minimal ${MINIMAL_LIB_LIBRARIES})/    target_link_libraries(RDKit_minimal ${MINIMAL_LIB_LIBRARIES} DistGeomHelpers ForceFieldHelpers DistGeometry ForceField Alignment)/' "$ML"
  grep -q kekule_rdkit.cpp "$ML" && grep -q "DistGeomHelpers ForceFieldHelpers DistGeometry" "$ML" || { echo "Could not patch $ML"; exit 1; }
fi
# RingDecomposerLib, which RDKit's cmake would download as a GitHub archive: clone the same tag instead and
# check it is the expected commit (some networks block GitHub archive downloads)
RDL="$SRC/External/RingFamilies/RingDecomposerLib"
if [ ! -f "$RDL/src/RingDecomposerLib/RingDecomposerLib.h" ]; then
  rm -rf "$RDL" && git clone -q --depth 1 --branch v1.1.3_rdkit https://github.com/rareylab/RingDecomposerLib.git "$RDL" 2> /dev/null
  [ "$(git -C "$RDL" rev-parse HEAD)" = 7b1629781cfb7fda29716d1af14a6110bb553892 ] || { echo "Unexpected RingDecomposerLib commit"; exit 1; }
fi

mkdir -p "$SRC/build" && cd "$SRC/build"
emcmake cmake -DRDK_BUILD_MINIMAL_LIB=ON -DRDK_BUILD_FREETYPE_SUPPORT=OFF \
  -DRDK_BUILD_BOOST_PYTHON_WRAPPERS=OFF -DRDK_BUILD_NANOBIND_WRAPPERS=OFF \
  -DRDK_BUILD_CPP_TESTS=OFF -DRDK_BUILD_INCHI_SUPPORT=ON \
  -DRDK_USE_BOOST_SERIALIZATION=OFF -DRDK_OPTIMIZE_POPCNT=OFF -DRDK_BUILD_THREADSAFE_SSS=OFF \
  -DRDK_BUILD_DESCRIPTORS3D=OFF -DRDK_TEST_MULTITHREADED=OFF \
  -DRDK_BUILD_CHEMDRAW_SUPPORT=OFF -DRDK_BUILD_MAEPARSER_SUPPORT=OFF -DRDK_BUILD_COORDGEN_SUPPORT=OFF \
  -DRDK_BUILD_SLN_SUPPORT=OFF -DRDK_USE_BOOST_IOSTREAMS=OFF -DRDK_BUILD_YAEHMOP_SUPPORT=OFF \
  -DRDK_BUILD_PUBCHEMSHAPE_SUPPORT=OFF \
  -DBoost_DIR="$WORK/boost/lib/cmake/Boost-$BOOST_VERSION" \
  -Dboost_headers_DIR="$WORK/boost/lib/cmake/boost_headers-$BOOST_VERSION" \
  -DZLIB_INCLUDE_DIR="$WORK/zlib/include" -DZLIB_LIBRARY="$WORK/zlib/lib/libz.a" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS="$EH $REPRO -O3 -DNDEBUG" \
  -DCMAKE_C_FLAGS="$EH $REPRO -O3 -DNDEBUG -DCOMPILE_ANSI_ONLY" \
  -DCMAKE_EXE_LINKER_FLAGS="$EH -s STACK_OVERFLOW_CHECK=1 -s USE_PTHREADS=0 -s ALLOW_MEMORY_GROWTH=1 -s MAXIMUM_MEMORY=4GB -s MODULARIZE=1 -s EXPORT_NAME='initRDKitModule'" \
  .. > cmake.log
# Same InChI fix as RDKit's own build (the InChI source is downloaded by the cmake step above)
sed -i 's/&& defined(__APPLE__)//' "$SRC/External/INCHI-API/src/INCHI_BASE/src/util.c"
make -j"$JOBS" RDKit_minimal

cp Code/MinimalLib/RDKit_minimal.js Code/MinimalLib/RDKit_minimal.wasm "$OUT/"
cp "$SRC/license.txt" "$OUT/LICENSE-RDKit.txt"
# Licences of everything compiled into RDKit_minimal.wasm
notice() { printf '\n==============================================================================\n%s\n%s\n==============================================================================\n\n' "$1" "$2"; cat; }
{
  echo "Third-party software in RDKit_minimal.js and RDKit_minimal.wasm, built by tools/rdkit-wasm/build.sh."
  notice "RDKit $RDKIT_TAG" "https://github.com/rdkit/rdkit (BSD 3-Clause)" < "$SRC/license.txt"
  sed -n '/MIT License/,/SOFTWARE\./p' "$SRC/External/INCHI-API/src/INCHI_BASE/src/ichican2.c" | sed 's/^ *\* \{0,1\}//' |
    notice "InChI 1.07" "https://github.com/IUPAC-InChI/InChI (MIT)"
  notice "RingDecomposerLib 1.1.3_rdkit" "https://github.com/rareylab/RingDecomposerLib (BSD 3-Clause)" < "$SRC/External/RingFamilies/RingDecomposerLib/LICENSE"
  notice "Boost $BOOST_VERSION" "https://www.boost.org (Boost Software License 1.0)" < "$WORK/boost-$BOOST_VERSION/LICENSE_1_0.txt"
  notice "zlib $ZLIB_VERSION" "https://zlib.net (zlib License)" < "$WORK/zlib-$ZLIB_VERSION/LICENSE"
  notice "Emscripten $EMSDK_VERSION runtime" "https://emscripten.org (MIT or University of Illinois/NCSA)" < "$WORK/emsdk/upstream/emscripten/LICENSE"
} > "$OUT/THIRD-PARTY-NOTICES.txt"
{
  echo "RDKit MinimalLib built from https://github.com/rdkit/rdkit tag $RDKIT_TAG"
  echo "with tools/rdkit-wasm/kekule_rdkit.cpp, by tools/rdkit-wasm/build.sh."
  echo "Emscripten $EMSDK_VERSION, Boost $BOOST_VERSION, zlib $ZLIB_VERSION."
  echo "sha256:"
  (cd "$OUT" && sha256sum RDKit_minimal.js RDKit_minimal.wasm)
} > "$OUT/BUILD-INFO.txt"
echo "Built: $OUT"
