from __future__ import annotations
import os,signal,time
from api.cloud import CloudStore
_STOP=False
def _stop(*_):
    global _STOP
    _STOP=True
def main():
    global _STOP
    signal.signal(signal.SIGTERM,_stop); signal.signal(signal.SIGINT,_stop)
    url=os.environ.get("DATABASE_URL","")
    if not url: raise SystemExit("DATABASE_URL is required")
    store=CloudStore(url); store.initialize()
    interval=max(5,min(60,int(os.environ.get("ASTRA_WORKER_POLL_SECONDS","15"))))
    while not _STOP:
        # Inference and execution are disabled until separately approved.
        time.sleep(interval)
if __name__=="__main__": main()
