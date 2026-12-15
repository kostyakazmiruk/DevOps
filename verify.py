import json
from urllib.request import urlopen

from load import OUT, URL, stats


def read(name):
    return [json.loads(line) for line in (OUT / (name + ".jsonl")).read_text().splitlines()]


summary = json.loads((OUT / "summary.json").read_text())
events = {e["request_id"]: e for e in read("server") if e["event"] == "completed"}
keys = set()
for phase in ("before", "canary", "after"):
    rows = read(phase)
    assert len(rows) == 200 and stats(rows) == summary[phase + "-all"]
    for i, row in enumerate(rows, 1):
        is_v2 = phase == "canary" and i % 10 == 0
        assert row["version"] == ("v2" if is_v2 else "v1")
        assert row["status"] == events[row["request_id"]]["status"] == (503 if is_v2 else 201)
        keys.add(row["key"])
        if is_v2:
            saved = json.load(urlopen(f"{URL['v1']}/submissions/{row['id']}", timeout=5))
            assert saved["submission_key"] == row["key"] and saved["id"] == row["id"]
            print("v1 GET", saved["id"], "OK")
assert len(keys) == 600
print("600 unique keys, 600 matching responses, 20 recovered submissions")
