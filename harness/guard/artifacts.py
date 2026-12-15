"""Bounded, in-memory text outputs for one trusted MCP process. No filesystem API."""
from collections import OrderedDict
import hashlib
import secrets
import time


class Outputs:
    def __init__(self, *, clock=time.monotonic, ttl=1800, capacity=16<<20, max_item=8<<20, limit=32):
        self.clock, self.ttl = clock, ttl
        self.capacity, self.max_item, self.limit = capacity, max_item, limit
        self.entries = OrderedDict()
        self.bytes = 0

    def _drop(self, handle):
        self.bytes -= len(self.entries.pop(handle)[2])

    def _expire(self):
        now = self.clock()
        for handle,(deadline,_,_) in list(self.entries.items()):
            if deadline<=now:
                self._drop(handle)

    def save(self, text):
        self._expire()
        cap = min(self.capacity,self.max_item)
        if not text or len(text)>cap or self.limit<1:
            return None
        data = text.encode("utf8")
        if len(data)>cap:
            return None
        digest = hashlib.sha256(data).hexdigest()
        for key,(_,sha,_) in self.entries.items():
            if sha==digest:
                return key,sha
        while self.bytes+len(data)>self.capacity or len(self.entries)>=self.limit:
            self._drop(next(iter(self.entries)))
        handle = secrets.token_hex(20)
        self.entries[handle] = (self.clock()+self.ttl,digest,data)
        self.bytes += len(data)
        return handle,digest

    def find(self, handle, query="", offset=0, size=3000):
        self._expire()
        if (not isinstance(handle,str) or len(handle)!=40 or handle not in self.entries or
                not isinstance(query,str) or len(query)>256 or type(offset) is not int or offset<0 or
                type(size) is not int or not 256<=size<=8000):
            raise ValueError("Invalid request or expired artifact")
        _,digest,data = self.entries[handle]
        if hashlib.sha256(data).hexdigest()!=digest:
            self._drop(handle)
            raise ValueError("Artifact checksum mismatch")
        text = data.decode("utf8")
        if offset>len(text):
            raise ValueError("Invalid offset")
        hit = text.find(query,offset)
        if hit<0:
            return digest,len(text),None,None,""
        begin = max(offset,hit-min(300,(size-len(query))//2)) if query else offset
        end = min(len(text),begin+size)
        return digest,len(text),begin,end,text[begin:end]
