import base64
import json
from pathlib import Path
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent.parent
VALUES = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
BASE = "http://127.0.0.1:19000/api/system/inputs"
AUTH = base64.b64encode(("admin:" + VALUES["GRAYLOG_ADMIN_PASSWORD"]).encode()).decode()
HEADERS = {"Authorization": "Basic " + AUTH, "X-Requested-By": "sim", "Content-Type": "application/json"}


def get(url: str) -> dict:
    with urlopen(Request(url, headers=HEADERS), timeout=15) as response:
        return json.load(response)


inputs = get(BASE)["inputs"]
existing = next((item for item in inputs if item["title"] == "SIM Docker GELF"), None)
if existing:
    print("Graylog GELF HTTP input уже существует:", existing["id"])
else:
    configuration = {"bind_address": "0.0.0.0", "port": 12201, "recv_buffer_size": 1048576, "number_worker_threads": 2, "decompress_size_limit": 8388608}
    body = {"title": "SIM Docker GELF", "type": "org.graylog2.inputs.gelf.http.GELFHttpInput", "global": True, "configuration": configuration}
    with urlopen(Request(BASE, data=json.dumps(body).encode(), headers=HEADERS), timeout=15) as response:
        result = json.load(response)
    print("Graylog GELF HTTP input создан:", result.get("id"))
