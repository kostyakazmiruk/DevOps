import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("test").add_argument("--timeout", type=int, default=60)
    commands.add_parser("logs").add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "test":
        try:
            return subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"],
                                  timeout=args.timeout).returncode
        except subprocess.TimeoutExpired:
            print("pytest timed out", file=sys.stderr)
            return 124
    counts = Counter()
    try:
        with args.path.open() as stream:
            for line in stream:
                row = json.loads(line)
                if row["event"] == "completed":
                    counts[row["version"], row["status"]] += 1
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    for (version, status), count in sorted(counts.items()):
        print(version, status, count)


if __name__ == "__main__":
    sys.exit(main())
