"""Optional asynchronous image-to-video via Runway Dev, including Kling models."""
import os
import json
import re
import hashlib
import sqlite3
import urllib.request
from urllib.parse import urlsplit
from time import monotonic,sleep
from providers import Response,ProviderError,money

from network_transport import json_request,NetworkDeadline

def request_json(method,url,headers,body,timeout):
    return json_request(method,url,headers,body,timeout,1_000_000)

class RunwayVideo:
    base="https://api.dev.runwayml.com/v1"
    def __init__(self,database,model,max_cost_micros,*,enabled=False,transport=request_json,poll_interval=5,cancel_on_timeout=False):
        self.database=str(database)
        self.model=model
        self.cost=money(max_cost_micros)
        if not self.cost or poll_interval<0:
            raise ValueError("positive cost ceiling and valid polling interval required")
        self.enabled=enabled
        self.transport=transport
        self.poll_interval=poll_interval
        self.cancel_on_timeout=cancel_on_timeout

    def quote(self,request):
        return self.cost

    def body(self,data):
        prompt=data.get("prompt")
        image=data.get("image_url")
        duration=data.get("seconds",5)
        if not isinstance(prompt,str) or not 1<=len(prompt)<=1000 or not isinstance(image,str) or len(image)>4096 or urlsplit(image).scheme!="https" or not urlsplit(image).hostname or type(duration) is not int or duration not in (5,10):
            raise ProviderError("expected prompt, HTTPS reference image and 5 or 10 seconds")
        return {"model":self.model,"promptImage":image,"promptText":prompt,"duration":duration,"ratio":"1280:720"}

    def generate(self,request,*,timeout,key):
        if not self.enabled:
            raise ProviderError("video generation disabled")
        secret=os.environ.get("RUNWAYML_API_SECRET")
        if not secret:
            raise ProviderError("Runway credentials missing")
        body=self.body(request.get("payload",request))
        digest=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
        headers={"Authorization":"Bearer "+secret,"X-Runway-Version":"2024-11-06","Content-Type":"application/json"}
        deadline=monotonic()+timeout
        def call(method,path,payload=None):
            remaining=deadline-monotonic()
            if remaining<=0:
                raise NetworkDeadline("video polling deadline exceeded")
            return self.transport(method,self.base+path,headers,payload,remaining)
        # Persist submission intent before the paid request. Ambiguous submissions
        # require manual reconciliation rather than automatic duplicate billing.
        with sqlite3.connect(self.database,timeout=max(0.001,min(timeout,5))) as db:
            db.execute("CREATE TABLE IF NOT EXISTS video_tasks (key TEXT PRIMARY KEY, digest TEXT NOT NULL, task TEXT)")
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT digest,task FROM video_tasks WHERE key=?",(key,)).fetchone()
            if row is None:
                db.execute("INSERT INTO video_tasks VALUES (?,?,NULL)",(key,digest))
        if row is None:
            result=call("POST","/image_to_video",body)
            task=result.get("id")
            if not isinstance(task,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}",task):
                raise ProviderError("invalid video task ID; reconcile submission")
            with sqlite3.connect(self.database) as db:
                db.execute("UPDATE video_tasks SET task=? WHERE key=?",(task,key))
        else:
            if row[0]!=digest or not row[1]:
                raise ProviderError("video key conflict or unresolved submission")
            task=row[1]
        try:
            while True:
                result=call("GET","/tasks/"+task)
                status=result.get("status")
                if status=="SUCCEEDED":
                    urls=result.get("output")
                    if not isinstance(urls,list) or not urls or not isinstance(urls[0],str) or urlsplit(urls[0]).scheme!="https" or not urlsplit(urls[0]).hostname:
                        raise ProviderError("invalid video output")
                    return Response({"video_url":urls[0],"task_id":task,"provider":self.model,"seconds":body["duration"]},self.cost)
                if status not in ("PENDING","RUNNING","THROTTLED"):
                    raise ProviderError("video task failed or unexpected status")
                sleep(min(self.poll_interval,max(0,deadline-monotonic())))
        except NetworkDeadline:
            if self.cancel_on_timeout:
                try:
                    self.transport("DELETE",self.base+"/tasks/"+task,headers,None,2)
                except (ProviderError,OSError,TimeoutError):
                    pass
            raise

class KlingVideo(RunwayVideo):
    """Kling model served through Runway Dev, not direct Kling credentials."""
    def __init__(self,database,max_cost_micros,**kwargs):
        super().__init__(database,"kling3.0_standard",max_cost_micros,**kwargs)
    def body(self,data):
        return dict(super().body(data),audio=False)
