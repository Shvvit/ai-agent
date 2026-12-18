from __future__ import annotations
from urllib.parse import urlsplit
from typing import Any
import httpx

class CloudClientError(RuntimeError): pass

class AstraCloudClient:
    """HTTPS-only desktop client for authenticated Astra Cloud account data."""
    def __init__(self,base_url:str,timeout:float=10):
        p=urlsplit(base_url)
        if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment:
            raise ValueError("Cloud URL must be HTTPS without embedded credentials")
        if not 1<=timeout<=30: raise ValueError("Timeout must be between 1 and 30 seconds")
        self.http=httpx.Client(base_url=base_url.rstrip("/"),timeout=timeout,follow_redirects=False)
        self.csrf:str|None=None
    def login(self,email:str,password:str)->dict[str,Any]:
        r=self.http.post("/api/cloud/login",json={"email":email,"password":password})
        if r.status_code!=200: raise CloudClientError("Cloud login failed")
        data=r.json(); self.csrf=data.get("csrf")
        if not isinstance(self.csrf,str) or len(self.csrf)!=43: raise CloudClientError("Invalid cloud session")
        return data["user"]
    def me(self):
        r=self.http.get("/api/cloud/me")
        if r.status_code!=200: raise CloudClientError("Cloud session is not active")
        return r.json()["user"]
    def list_orders(self):
        r=self.http.get("/api/cloud/orders")
        if r.status_code!=200: raise CloudClientError("Could not load cloud orders")
        return r.json()["orders"]
    def create_order(self,payload:dict[str,Any]):
        r=self.http.post("/api/cloud/orders",json=payload,headers={"X-CSRF-Token":self.csrf or ""})
        if r.status_code!=201: raise CloudClientError("Could not create cloud order")
        return r.json()
    def logout(self):
        self.http.post("/api/cloud/logout",headers={"X-CSRF-Token":self.csrf or ""})
        self.csrf=None; self.http.cookies.clear()
    def close(self): self.http.close()
