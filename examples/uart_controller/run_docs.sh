#!/usr/bin/env bash
# run_docs.sh — Build VeriScribe documentation for the UART Controller example
#
# Usage:
#   ./run_docs.sh                  # HTML + Markdown (default)
#   ./run_docs.sh --format html    # HTML only
#   ./run_docs.sh --format pdf     # PDF only (requires WeasyPrint)
#   ./run_docs.sh --verbose        # Show detailed build log
#   ./run_docs.sh --serve          # Build then open a live-reload dev server
#   ./run_docs.sh --lint           # Show documentation-coverage report only
#
# Prerequisites:
#   pip install veriscribe          # Install VeriScribe
#   npm install -g wavedrom-cli     # Optional: WaveDrom diagram rendering
#   npm install -g @mermaid-js/mermaid-cli  # Optional: Mermaid diagram rendering

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── Argument handling ──────────────────────────────────────────────────────────

FORMAT="html,markdown"
VERBOSE=0
SERVE=0
LINT=0

for arg in "$@"; do
    case "$arg" in
        --format=*) FORMAT="${arg#--format=}" ;;
        --format)   shift; FORMAT="$1" ;;
        --verbose)  VERBOSE=1 ;;
        --serve)    SERVE=1 ;;
        --lint)     LINT=1 ;;
        --help|-h)
            sed -n '2,14p' "$0"   # print the usage block at the top
            exit 0
            ;;
        *) echo "Unknown option: $arg"; exit 1 ;;
    esac
done

# ── Check veriscribe is installed ─────────────────────────────────────────────

if ! command -v veriscribe &>/dev/null; then
    echo "ERROR: 'veriscribe' not found on PATH."
    echo "Install it with:  pip install veriscribe"
    exit 1
fi

echo "Using veriscribe $(veriscribe version 2>/dev/null | head -1)"

# ── Lint mode ─────────────────────────────────────────────────────────────────

if [[ "$LINT" -eq 1 ]]; then
    echo ""
    echo "Running documentation coverage lint..."
    veriscribe lint
    exit 0
fi

# ── Build ─────────────────────────────────────────────────────────────────────

ARGS=("--format" "$FORMAT")
[[ "$VERBOSE" -eq 1 ]] && ARGS+=("--verbose")

echo ""
echo "Building UART Controller documentation..."
echo "  Format  : $FORMAT"
echo "  Output  : ./docs"
echo ""

veriscribe build "${ARGS[@]}"

echo ""
echo "Documentation written to: $SCRIPT_DIR/docs"

# ── Serve mode ────────────────────────────────────────────────────────────────

if [[ "$SERVE" -eq 1 ]]; then
    echo ""
    echo "Starting live-reload development server..."
    veriscribe serve --port 8080
fi
