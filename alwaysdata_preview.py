"""alwaysdata User program launcher; uses only the assigned public listener."""
import ipaddress
import os
import threading
from functools import lru_cache
from http.server import ThreadingHTTPServer

for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(name, "1")

import hosted_preview as gateway
import react_api
import uvicorn

def run():
    if not gateway.configured():
        raise SystemExit("Configure the two HTTPS origins and a strong preview access code.")
    ip = str(ipaddress.ip_address(os.environ["IP"]))
    port = int(os.environ["PORT"])
    if not 1 <= port <= 65535:
        raise SystemExit("Invalid listener port.")
    backend = ThreadingHTTPServer(("127.0.0.1", 0), react_api.Handler)
    inner_port = backend.server_port
    react_api.HOSTS = {f"127.0.0.1:{inner_port}"}
    react_api.ORIGINS = {f"http://127.0.0.1:{inner_port}"}
    react_api.prepared = lru_cache(maxsize=3)(react_api.prepared.__wrapped__)
    gateway.LOCAL = f"http://127.0.0.1:{inner_port}"
    gateway.MAX_CALLS = 20
    threading.Thread(target=backend.serve_forever, daemon=True).start()
    try:
        uvicorn.run(gateway.app, host=ip, port=port, lifespan="off",
                    proxy_headers=False, access_log=False,
                    ws_max_size=8192, ws_max_queue=8, limit_concurrency=10)
    finally:
        backend.shutdown()
        backend.server_close()

if __name__ == "__main__":
    run()

