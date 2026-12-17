"""Wall-clock bounded HTTP transport with kill-and-reap on timeout."""
import json
import math
from pathlib import Path
import subprocess
import sys
from time import monotonic
from providers import ProviderError

class NetworkDeadline(ProviderError):
    pass

def bounded_request(method,url,headers,body,timeout,limit=24_000_000):
    if not isinstance(timeout,(int,float)) or not math.isfinite(timeout) or timeout<=0:
        raise NetworkDeadline("network deadline exceeded")
    deadline=monotonic()+timeout
    spec=json.dumps(dict(method=method,url=url,headers=headers,body=body,timeout=timeout,limit=limit)).encode()
    remaining=deadline-monotonic()
    if remaining<=0:
        raise NetworkDeadline("network deadline exceeded")
    try:
        result=subprocess.run([sys.executable,str(Path(__file__).with_name("network_worker.py"))],
            input=spec,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=remaining)
    except subprocess.TimeoutExpired:
        raise NetworkDeadline("network deadline exceeded; remote billing unknown") from None
    except (OSError,subprocess.CalledProcessError):
        raise ProviderError("provider transport failed") from None
    if monotonic()>deadline:
        raise NetworkDeadline("network deadline exceeded; remote billing unknown")
    return result.stdout

def json_request(method,url,headers,body,timeout,limit=24_000_000):
    raw=bounded_request(method,url,{"Content-Type":"application/json",**headers},body,timeout,limit)
    try:
        return {} if method=="DELETE" and not raw else json.loads(raw)
    except ValueError:
        raise ProviderError("invalid provider JSON") from None
