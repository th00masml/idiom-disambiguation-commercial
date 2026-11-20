"""Record what a run actually used -> outputs/environment_<tag>.json.

Run it on the machine that scored, right after scoring. Captures Python and
numpy versions, the Ollama model digest (the exact weights behind
`qwen2.5:14b`) and the Claude CLI version. Anything unavailable is recorded as
null rather than guessed.
Usage: python record_env.py [tag]
"""
import datetime
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request

import numpy as np

from common import LOCAL_MODEL, OLLAMA_URL, OUT


def ollama_digest():
    try:
        url = OLLAMA_URL.replace("/api/generate", "/api/tags")
        d = json.load(urllib.request.urlopen(url, timeout=5))
        for m in d.get("models", []):
            if m.get("name") == LOCAL_MODEL:
                return {"name": m["name"], "digest": m.get("digest"),
                        "size": m.get("size"), "modified_at": m.get("modified_at")}
    except Exception:
        pass
    return None


def cli_version():
    if not shutil.which("claude"):
        return None
    try:
        return subprocess.run(["claude", "--version"], capture_output=True,
                              text=True, timeout=20).stdout.strip() or None
    except Exception:
        return None


def main(tag="run"):
    rec = {"recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "python": sys.version.split()[0], "platform": platform.platform(),
           "numpy": np.__version__, "ollama_model": ollama_digest(),
           "claude_cli": cli_version(),
           "api_model": os.environ.get("CLAUDE_API_MODEL"),
           "api_key_present": bool(os.environ.get("ANTHROPIC_API_KEY"))}
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, f"environment_{tag}.json")
    json.dump(rec, open(p, "w"), indent=2)
    print(json.dumps(rec, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "run")
