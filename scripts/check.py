"""Single quality gate: lint, dead code, private data, tests. Used by CI and the pre-push hook."""
import subprocess
import sys

PY = sys.executable
PROD = ["plex", "dlna", "settings", "utils", "main.py"]

STEPS = {
    "ruff": [PY, "-m", "ruff", "check", "."],
    "vulture": [PY, "-m", "vulture", *PROD, "--min-confidence", "80"],
    "privacy": [PY, "scripts/check_private_data.py"],
    "pytest": [PY, "-m", "pytest", "tests/", "-q", "-m", "not hardware", "-p", "no:cacheprovider"],
}


def main() -> int:
    failed = []
    for name, cmd in STEPS.items():
        print(f"== {name}", flush=True)
        if subprocess.run(cmd).returncode:
            failed.append(name)
    print(f"FAILED: {', '.join(failed)}" if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
