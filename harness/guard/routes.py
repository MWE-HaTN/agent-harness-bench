"""Explicit OpenAI-compatible routes. Select only a configured model alias."""
import hashlib
import hmac
import http.client
import ipaddress
import json
import os
import re
import threading
from urllib.parse import urlsplit


class RouteError(ValueError):
    pass


FEATURES = {"reasoning_effort","logit_bias","script_filter","chat_template_kwargs","tools","stream"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")


def positive(value):
    if type(value) is not int or value<1:
        raise RouteError("Expected a positive integer limit")
    return value


def unique(pairs):
    result = dict(pairs)
    if len(result)!=len(pairs):
        raise RouteError("Duplicate configuration or request field")
    return result


class Router:
    """Fallback is possible only before dispatch and only between local providers."""
    def __init__(self, path, allow_remote=False):
        raw = path.read_bytes()
        self.digest = hashlib.sha256(raw).hexdigest()
        cfg = json.loads(raw,object_pairs_hook=unique)
        if set(cfg)!={"version","providers","routes","limits"} or cfg["version"]!=1:
            raise RouteError("Unknown provider configuration")
        self.token = os.environ.get("HARNESS_ROUTER_KEY","")
        if not self.token.isascii() or len(self.token)<24:
            raise RouteError("Configure a separate HARNESS_ROUTER_KEY")
        limits = cfg["limits"]
        if set(limits)!={"body_bytes","output_tokens","requests","seconds"}:
            raise RouteError("Missing provider limits")
        self.limits = {k:positive(v) for k,v in limits.items()}
        self.lock = threading.Lock()
        self.used = 0
        self.providers = {}
        for name,item in cfg["providers"].items():
            if not NAME.fullmatch(name) or set(item)!={"endpoint","model","features","key_env","remote"}:
                raise RouteError("Invalid provider")
            endpoint = item["endpoint"]
            url = urlsplit(endpoint)
            if (not url.hostname or url.username is not None or url.password is not None
                    or url.query or url.fragment or url.path!="/v1/chat/completions"
                    or url.scheme not in ("https","http") or url.port==0
                    or any(ord(c)<=32 or c in "\\%" for c in endpoint)):
                raise RouteError("Expected a fixed chat completions endpoint")
            try:
                local = ipaddress.ip_address(url.hostname).is_loopback
            except ValueError:
                local = False
            if item["remote"] is not (not local) or (not local and (not allow_remote or url.scheme!="https")):
                raise RouteError("Remote providers require explicit authorization and HTTPS")
            if (not isinstance(item["model"],str) or not item["model"].strip() or
                    not isinstance(item["features"],list) or not set(item["features"])<=FEATURES or
                    not re.fullmatch(r"HARNESS_PROVIDER_[A-Z0-9_]+_KEY",item["key_env"])):
                raise RouteError("Invalid model, capabilities or credential name")
            self.providers[name] = (url,item)
        self.routes = cfg["routes"]
        if not self.routes:
            raise RouteError("No provider routes")
        for alias,names in self.routes.items():
            if (not NAME.fullmatch(alias) or not isinstance(names,list) or not 1<=len(names)<=2 or
                    len(set(names))!=len(names) or any(n not in self.providers for n in names)):
                raise RouteError("Invalid alias or fallback")
            if len(names)>1 and any(self.providers[n][1]["remote"] for n in names):
                raise RouteError("No remote fallback")

    def authorize(self, auth, size):
        if not isinstance(auth,str) or not auth.isascii() or not hmac.compare_digest(auth,"Bearer "+self.token):
            raise PermissionError("Invalid route credentials")
        if not 0<size<=self.limits["body_bytes"]:
            raise RouteError("Body outside budget")

    def connect(self, body):
        if len(body)>self.limits["body_bytes"]:
            raise RouteError("Input budget exceeded")
        data=json.loads(body,object_pairs_hook=unique)
        if (not isinstance(data,dict) or not isinstance(data.get("model"),str)
                or data["model"] not in self.routes or not isinstance(data.get("messages"),list)):
            raise RouteError("Unauthorised model alias")
        names=self.routes[data["model"]]
        if "max_completion_tokens" in data and "max_tokens" in data:
            raise RouteError("Conflicting output limits")
        field="max_completion_tokens" if "max_completion_tokens" in data else "max_tokens"
        cap=self.limits["output_tokens"]
        data[field]=min(positive(data.get(field,cap)),cap)
        if positive(data.get("n",1))!=1:
            raise RouteError("Multiple completions are disabled")
        with self.lock:
            if self.used>=self.limits["requests"]:
                raise RouteError("Process request budget exhausted")
            self.used+=1
        for index,name in enumerate(names):
            url,item=self.providers[name]
            key=os.environ.get(item["key_env"])
            if not key or key==self.token:
                raise RouteError("Missing or reused upstream credential")
            payload=dict(data,model=item["model"])
            features=set(item["features"])
            for required in ("tools","stream"):
                if payload.get(required) and required not in features:
                    raise RouteError("Required capability unavailable")
            omitted=sorted((FEATURES-{"tools","stream"}-features)&payload.keys())
            for k in omitted:
                del payload[k]
            request=json.dumps(payload,ensure_ascii=False,allow_nan=False).encode()
            if len(request)>self.limits["body_bytes"]:
                raise RouteError("Encoded request exceeds budget")
            cls=http.client.HTTPSConnection if url.scheme=="https" else http.client.HTTPConnection
            conn=cls(url.hostname,url.port,timeout=self.limits["seconds"])
            try:
                conn.connect()
            except OSError:
                conn.close()
                if index+1<len(names):
                    continue
                raise
            audit=dict(provider=name,config_sha256=self.digest,fallback=bool(index),
                       omitted=omitted,output_cap=payload[field])
            return conn,request,{"Content-Type":"application/json","Authorization":"Bearer "+key},audit
