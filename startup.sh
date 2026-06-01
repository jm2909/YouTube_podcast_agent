#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
#  Podcast Intelligence Agent — Startup Script
#  Assumes: python -m venv venv already run in this repo directory
# ═══════════════════════════════════════════════════════════════════

set -euo pipefail

# Colours
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

print_banner() {
cat << 'EOF'
  ╔══════════════════════════════════════════════════════════════╗
  ║           🎙️  Podcast Intelligence Agent v1.0                ║
  ║   LangGraph + LangSmith + Sarvam AI (Indian Language First)  ║
  ║   YouTube • Whisper • Sarvam STT • 11 Specialist Agents      ║
  ╚══════════════════════════════════════════════════════════════╝
EOF
}

log_ok()   { echo -e "${GREEN}[OK]${RESET}   $1"; }
log_info() { echo -e "${CYAN}[INFO]${RESET} $1"; }
log_warn() { echo -e "${YELLOW}[WARN]${RESET} $1"; }
log_err()  { echo -e "${RED}[ERROR]${RESET} $1"; exit 1; }

print_banner
echo ""

# ── 1. Check we are in the right directory ──────────────────────────
if [ ! -f "main.py" ]; then
    log_err "main.py not found. Run this script from the podcast_agent root directory."
fi
log_ok "Project root confirmed."

# ── 2. Check Python ─────────────────────────────────────────────────
if ! command -v python3 &>/dev/null; then
    log_err "python3 not found. Install Python 3.11+ first."
fi
PYTHON_VERSION=$(python3 --version 2>&1)
log_ok "Python found: ${PYTHON_VERSION}"

# ── 3. Check venv exists (user must create it) ───────────────────────
if [ ! -d "venv" ]; then
    log_warn "venv not found. Creating it now with: python3 -m venv venv"
    python3 -m venv venv
    log_ok "venv created."
else
    log_ok "venv found."
fi

# ── 4. Activate venv ────────────────────────────────────────────────
source venv/bin/activate
log_ok "venv activated — $(python --version)"

# ── 5. Check .env ───────────────────────────────────────────────────
if [ ! -f ".env" ]; then
    log_warn ".env not found — copying from .env.example ..."
    if [ -f ".env.example" ]; then
        cp .env.example .env
        log_warn "Please edit .env and fill in your API keys, then re-run this script."
        echo ""
        echo -e "  ${BOLD}Minimum required:${RESET}"
        echo "    LLM_PROVIDER=sarvam  →  SARVAM_API_KEY=..."
        echo "    or"
        echo "    LLM_PROVIDER=openai  →  OPENAI_API_KEY=..."
        echo ""
        echo "  Then run: ./startup.sh"
        exit 0
    else
        log_err ".env.example not found. Repository may be incomplete."
    fi
fi
log_ok ".env found."

# ── 6. Install / update dependencies ────────────────────────────────
log_info "Installing dependencies from requirements.txt ..."
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet
log_ok "Dependencies installed."

# ── 7. Create runtime directories ────────────────────────────────────
mkdir -p cache logs
log_ok "Runtime directories ready (cache/ logs/)."

# ── 8. Check ffmpeg (needed for audio chunking) ──────────────────────
if command -v ffmpeg &>/dev/null; then
    log_ok "ffmpeg found — audio file transcription enabled."
else
    log_warn "ffmpeg not found. Audio file upload will be limited."
    log_warn "Install: sudo apt install ffmpeg  OR  brew install ffmpeg"
fi

# ── 9. Print active config ───────────────────────────────────────────
echo ""
echo -e "  ${BOLD}── Active Configuration ────────────────────────────────${RESET}"
source_env() {
    local key="$1"
    local val
    val=$(grep "^${key}=" .env 2>/dev/null | cut -d= -f2- | tr -d '"' | tr -d "'")
    echo "$val"
}
LLM_PROV=$(source_env "LLM_PROVIDER")
TRANS_PROV=$(source_env "TRANSCRIPTION_PROVIDER")
OUT_LANG=$(source_env "OUTPUT_LANGUAGE")
CACHE_ON=$(source_env "CACHE_ENABLED")
LS_PROJ=$(source_env "LANGCHAIN_PROJECT")

echo "    LLM Provider          : ${LLM_PROV:-sarvam}"
echo "    Transcription         : ${TRANS_PROV:-sarvam}"
echo "    Output Language       : ${OUT_LANG:-hi-IN}"
echo "    Cache Enabled         : ${CACHE_ON:-true}"
echo "    LangSmith Project     : ${LS_PROJ:-podcast-intelligence-agent}"
echo -e "  ${BOLD}────────────────────────────────────────────────────────${RESET}"
echo ""

# ── 10. Start the server ─────────────────────────────────────────────
echo -e "  ${GREEN}${BOLD}Starting Podcast Intelligence Agent ...${RESET}"
echo ""
echo -e "  ${CYAN}API         →${RESET} http://localhost:8000"
echo -e "  ${CYAN}Swagger UI  →${RESET} http://localhost:8000/docs"
echo -e "  ${CYAN}Graph View  →${RESET} http://localhost:8000/graph/visualise"
echo -e "  ${CYAN}HTML Graph  →${RESET} open html/graph.html in browser"
echo -e "  ${CYAN}Health      →${RESET} http://localhost:8000/"
echo ""
echo -e "  Press ${BOLD}Ctrl+C${RESET} to stop."
echo ""

uvicorn main:app --host 0.0.0.0 --port 8000 --reload
