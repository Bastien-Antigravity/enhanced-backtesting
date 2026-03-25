#!/usr/bin/env bash

# ==============================================
# ArcticDB macOS Automated Build Script (vcpkg-based)
# Optimized for Stability and KISS Principle
# ==============================================

# Strict mode: exit on error, use unset variables, and pipefail
set -euo pipefail

# --- Configuration ---
ENV_NAME="arcticdb-dev-env"
PYTHON_VERSION="3.11" # Use a modern, stable Python version
REPO_URL="https://github.com/man-group/ArcticDB.git"
REPO_DIR="ArcticDB"
CONDA_BASE=$(conda info --base)

echo "=============================================="
echo " ArcticDB macOS Source Build (vcpkg)"
echo " Environment: $ENV_NAME (Python $PYTHON_VERSION)"
echo "=============================================="

# -------------------------------
# 1. Check Prerequisites and Conda Setup
# -------------------------------
if ! command -v conda &> /dev/null; then
    echo "❌ ERROR: 'conda' not found. Install Anaconda or Miniconda first." >&2
    exit 1
fi

# Enable conda shell integration (needed for activation in a script)
# This is required to properly set $CONDA_PREFIX and other environment variables
# Check if the shell is interactive and if the base script exists
if [[ -f "$CONDA_BASE/etc/profile.d/conda.sh" ]]; then
    echo ">>> Initializing Conda shell integration..."
    source "$CONDA_BASE/etc/profile.d/conda.sh"
else
    echo "⚠️ WARNING: Conda shell script not found at $CONDA_BASE/etc/profile.d/conda.sh"
fi

# -------------------------------
# 2. Create and Activate Conda Environment
# -------------------------------
echo ">>> Removing existing environment '$ENV_NAME' if it exists..."
conda remove -y -n "$ENV_NAME" --all || true

echo ">>> Creating conda environment '$ENV_NAME' with Python $PYTHON_VERSION..."
conda create -y -n "$ENV_NAME" python="$PYTHON_VERSION"

echo ">>> Activating environment..."
conda activate "$ENV_NAME"

# -------------------------------
# 3. Install Build Tools
# -------------------------------
echo ">>> Installing required build tools (cmake, ninja)..."
# Use pip to ensure build tools are in the active environment for consistency
conda install -y -c conda-forge cmake ninja || true

# -------------------------------
# 4. Clone and Prepare ArcticDB
# -------------------------------
if [ -d "$REPO_DIR" ]; then
    echo ">>> Repository '$REPO_DIR' already exists. Cleaning up and using existing directory."
else
    echo ">>> Cloning ArcticDB repository..."
    git clone "$REPO_URL"
fi

cd "$REPO_DIR"

echo ">>> Initializing submodules (required for vcpkg and Sparrow)..."
git submodule update --init --recursive

# -------------------------------
# 5. Build ArcticDB C++ Core (vcpkg)
# -------------------------------
echo ">>> Building ArcticDB C++ core (using the ENABLED 'macos-release' preset)..."

# Ensure the build directory is clean before configuration
rm -rf cpp/out/macos-release-build || true

echo ">>> Configuring CMake, directly enforcing C++17 standard for all targets..."

# CRITICAL FIX: Explicitly set the C++ standard and disable extensions to force compliance.
cmake -DTEST=off \
      -DCMAKE_CXX_STANDARD=17 \
      -DCMAKE_CXX_STANDARD_REQUIRED=ON \
      -DCMAKE_CXX_EXTENSIONS=OFF \
      -DCMAKE_OSX_SYSROOT="/Library/Developer/CommandLineTools/SDKs/MacOSX.sdk" \
      --preset macos-release cpp

# Build
cd cpp
# Use -j 1 to prevent macOS memory exhaustion
echo ">>> Compiling C++ core (using -j1 to prevent macOS memory exhaustion)..."
cmake --build --preset macos-release -j 1
cd ..

# -------------------------------
# 6. Install Python Module
# -------------------------------
echo ">>> Installing ArcticDB python module in editable mode..."

python -m pip install --upgrade pip setuptools wheel

# Install the Python bindings. No-deps is crucial because vcpkg handled the C++ libs.
# Editable mode is standard for source builds.
python -m pip install --no-build-isolation --no-deps --verbose --editable .

# -------------------------------
# 7. Test Installation
# -------------------------------
echo "=============================================="
echo ">>> Testing installation..."
python - <<EOF
import arcticdb
print("✅ ArcticDB imported successfully!")
print("Version:", arcticdb.__version__)
EOF

echo "=============================================="
echo "✨ ArcticDB build completed successfully! ✨"
echo "To use, activate the environment:"
echo "   conda activate $ENV_NAME"
echo "=============================================="