#!/usr/bin/env bash
set -e

cd "$(dirname "$(realpath "$0")")"

# Create virtual environment if needed
if [ ! -d .venv ]; then
    python3 -m venv .venv
fi

source .venv/bin/activate

# Install dependencies if missing
python -c "import openai" 2>/dev/null || pip install openai
python -c "import chromadb" 2>/dev/null || python -m pip install chromadb
python -c "from ddgs import DDGS" 2>/dev/null || python -m pip install ddgs

# OpenRouter configuration
export BASE_URL="${BASE_URL:-https://openrouter.ai/api/v1}"
export LLM_MODEL="${LLM_MODEL:-openai/gpt-5-mini}"
export ITER_TUI="${ITER_TUI:-1}"

# Request OpenRouter API key
if [ -z "${AI_API_KEY:-}" ]; then
    if [ ! -t 0 ]; then
        echo "Set AI_API_KEY when launching Iter without a terminal." >&2
        exit 1
    fi
    read -rsp "OpenRouter API key: " AI_API_KEY
    echo
    export AI_API_KEY
fi

if [ -t 0 ] && [ -z "${SLACK_BOT_TOKEN+x}" ]; then
    read -rsp "Slack bot token (Enter to skip Slack): " SLACK_BOT_TOKEN
    echo
fi
if [ -n "${SLACK_BOT_TOKEN:-}" ] && [ -z "${SLACK_CHANNEL_ID:-}" ]; then
    if [ ! -t 0 ]; then
        echo "Set SLACK_CHANNEL_ID when launching with a Slack bot token without a terminal." >&2
        exit 1
    fi
    while [ -z "$SLACK_CHANNEL_ID" ]; do
        read -rp "Slack channel ID: " SLACK_CHANNEL_ID
    done
fi
export SLACK_BOT_TOKEN SLACK_CHANNEL_ID

if [ -t 0 ] && [ -z "${GITHUB_REPO_URL+x}" ]; then
    read -rp "GitHub repository reference (Enter to skip): " GITHUB_REPO_URL
fi
if [ -t 0 ] && [ -n "${GITHUB_REPO_URL:-}" ] && [ -z "${GITHUB_SSH_KEY:-}" ]; then
    read -rp "GitHub SSH private key file: " github_key_file
    if [ ! -f "$github_key_file" ] || [ ! -r "$github_key_file" ] || [ ! -s "$github_key_file" ]; then
        echo "Provide a readable, nonempty GitHub SSH private key file." >&2
        exit 1
    fi
    GITHUB_SSH_KEY=$(cat -- "$github_key_file")
fi
export GITHUB_REPO_URL GITHUB_SSH_KEY

if [ -t 0 ] && { [ -e experience.json ] || [ -e experience.tmp ] || [ -e memory ] || [ -d "$HOME/PeTTa/chroma_db" ]; }; then
    read -rp "Permanently reset Iter's saved history, memory/, and the shared PeTTa Chroma 'memories' collection? [y/N] " reset_iter_state
    case "$reset_iter_state" in
        [Yy]|[Yy][Ee][Ss])
            python - <<'PY'
from pathlib import Path

import chromadb

db_path = Path.home() / "PeTTa" / "chroma_db"
client = chromadb.PersistentClient(path=str(db_path))
if any(collection.name == "memories" for collection in client.list_collections()):
    client.delete_collection(name="memories")
client.get_or_create_collection(name="memories", embedding_function=None)
PY
            rm -f -- experience.json experience.tmp
            rm -rf -- memory
            ;;
    esac
fi

# Launch Iter
exec python -u iter.py
