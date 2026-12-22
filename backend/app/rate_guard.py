import ipaddress
import logging
import os
import time
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
import redis


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
app = FastAPI(title="WAF rate guard")
RATE_CHECKS = Counter("sim_waf_rate_checks_total", "WAF rate decisions", ["result"])
RATE_CHECKS.labels("allowed")
RATE_CHECKS.labels("blocked")

CHECK = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - 60000)
if redis.call('ZCARD', key) >= 10 then
  return 0
end
redis.call('ZADD', key, now, ARGV[2])
redis.call('PEXPIRE', key, 60000)
return 1
"""


def redis_client():
    return redis.Redis(host=os.environ.get("REDIS_HOST", "redis"), socket_connect_timeout=1, socket_timeout=1)


@app.get("/health")
def health():
    try:
        redis_client().ping()
    except redis.RedisError as exc:
        raise HTTPException(status_code=503, detail="Redis недоступен") from exc
    return {"status": "ok"}


@app.get("/metrics", include_in_schema=False)
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/check", status_code=204)
def check(request: Request, x_client_ip: str | None = Header(default=None)):
    if request.client.host != os.environ.get("SIM_TRUSTED_WAF_IP", "172.30.90.10"):
        raise HTTPException(status_code=403, detail="Источник не является WAF")
    try:
        ip = str(ipaddress.ip_address(x_client_ip or ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Некорректный IP") from exc
    key = f"waf:rate:{ip}"
    try:
        allowed = redis_client().eval(CHECK, 1, key, int(time.time() * 1000), str(uuid4()))
    except redis.RedisError as exc:
        logger.error("WAF RATE CHECK FAILED ip=%s", ip)
        raise HTTPException(status_code=503, detail="Лимит недоступен") from exc
    if not allowed:
        RATE_CHECKS.labels("blocked").inc()
        logger.warning("WAF RATE BLOCK ip=%s", ip)
        raise HTTPException(status_code=403, detail="Превышен лимит запросов")
    RATE_CHECKS.labels("allowed").inc()
