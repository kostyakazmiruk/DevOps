import json
import math
import subprocess
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

OUT = Path("results")
LIMIT = 250
URL = {"v1": "http://127.0.0.1:8081", "v2": "http://127.0.0.1:8082"}


def post(version, key):
    data = dict(group_code="SE-01", submission_key=key)
    req = Request(URL[version] + "/submissions", json.dumps(data).encode(),
                  {"Content-Type": "application/json"})
    start = time.perf_counter_ns()
    try:
        try:
            response = urlopen(req, timeout=3)
        except HTTPError as error:
            response = error
        with response:
            body = response.read()
            elapsed = time.perf_counter_ns() - start
            status = response.status
            request_id = response.headers.get("X-Request-ID")
    except (TimeoutError, OSError):
        elapsed = time.perf_counter_ns() - start
        status = request_id = None
        body = b"{}"
    return dict(version=version, key=key, status=status, request_id=request_id,
                ms=elapsed / 1e6, id=json.loads(body).get("id"))


def stats(rows):
    times = sorted(r["ms"] for r in rows if r["status"] is not None)
    n = len(rows)
    errors = sum(500 <= (r["status"] or 0) < 600 for r in rows)
    missing = n - len(times)
    good = sum(r["status"] == 201 and r["ms"] <= 1000 for r in rows)

    def percentile(p):
        return times[math.ceil(len(times) * p / 100) - 1] if times else None

    return dict(n=n, server_errors=errors, missing=missing,
                error_pct=100 * (errors + missing) / n,
                p95=percentile(95), p99=percentile(99), sli=100 * good / n)


def save(name, value):
    (OUT / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n")


def run(phase):
    rows = []
    with (OUT / (phase + ".jsonl")).open("w") as stream:
        for i in range(1, 201):
            version = "v2" if phase == "canary" and i % 10 == 0 else "v1"
            row = post(version, uuid4().hex)
            stream.write(json.dumps(row) + "\n")
            rows.append(row)
    for name in ["v1", "v2", "all"]:
        subset = [r for r in rows if name == "all" or r["version"] == name]
        if subset:
            summary[phase + "-" + name] = stats(subset)
            print(phase, name, stats(subset), flush=True)
    save("summary", summary)
    return rows


def snapshot(name):
    time.sleep(2)
    query = "http://127.0.0.1:9090/api/v1/query?query=submission_requests_total"
    result = json.load(urlopen(query, timeout=5))["data"]["result"]
    assert result
    save(name + "-metrics", result)


def demo():
    OUT.mkdir(exist_ok=False)
    save("threshold", {"p95_ms": LIMIT, "max_errors_pct": 5, "min_requests": 20})
    run("before")
    subprocess.run(["./deploy.sh", "canary"], check=True)
    try:
        with (OUT / "stats.txt").open("w") as stream:
            sample = subprocess.Popen(["docker", "stats", "--no-stream", "--format",
                                       "{{.Name}} {{.CPUPerc}} {{.MemUsage}}",
                                       "sr7prod-v1-1", "sr7prod-v2-1"], stdout=stream)
            rows = run("canary")
            assert sample.wait(timeout=15) == 0
        health = json.load(urlopen(URL["v2"] + "/health", timeout=5))
        save("health", health)
        s = summary["canary-v2"]
        promote = (s["n"] >= 20 and s["error_pct"] <= 5 and
                   s["p95"] is not None and s["p95"] <= LIMIT)
        save("decision", dict(promote=promote, **s))
        snapshot("canary")
        assert not promote, "Failure simulation did not trigger rollback"
    finally:
        subprocess.run(["./deploy.sh", "rollback"], check=True)

    run("after")
    snapshot("after")
    failed = next(r for r in rows if r["version"] == "v2" and r["status"] == 503)
    saved = json.load(urlopen(f"{URL['v1']}/submissions/{failed['id']}", timeout=5))
    assert saved == dict(group_code="SE-01", submission_key=failed["key"], id=failed["id"])
    retry = post("v1", failed["key"])
    assert retry["status"] == 200 and retry["id"] == failed["id"]
    save("recovery", dict(failed=failed, saved=saved, retry=retry))
    with (OUT / "server.jsonl").open("w") as log:
        for version in URL:
            lines = subprocess.check_output(["docker", "logs", f"sr7prod-{version}-1"],
                                            stderr=subprocess.DEVNULL, text=True)
            for line in lines.splitlines():
                if line.startswith("{"):
                    print(line, file=log)
                    if failed["request_id"] in line:
                        print(line)


summary = {}
if __name__ == "__main__":
    demo()
