import json
from urllib.request import Request, urlopen
from uuid import uuid4

for version, port in [("v1", 8181), ("v2", 8182)]:
    base = f"http://127.0.0.1:{port}"
    assert json.load(urlopen(base + "/health", timeout=5))["version"] == version
    data = dict(group_code="SE-01", submission_key=uuid4().hex)
    req = Request(base + "/submissions", json.dumps(data).encode(), {"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        number = json.load(response)["id"]
        assert response.status == 201 and number > 0
        assert json.load(urlopen(f"{base}/submissions/{number}", timeout=5)) == dict(data, id=number)
        print(version, response.status, number)
