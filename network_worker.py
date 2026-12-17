"""Single-request subprocess. Secrets travel over stdin, never argv."""
import json
import sys
import urllib.request
import urllib.error

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def main():
    try:
        spec=json.load(sys.stdin)
        req=urllib.request.Request(spec["url"],headers=spec["headers"],data=None if spec["body"] is None else json.dumps(spec["body"]).encode(),method=spec["method"])
        opener=urllib.request.build_opener(NoRedirect())
        try:
            with opener.open(req,timeout=spec["timeout"]) as res:
                raw=res.read(spec["limit"]+1)
        except urllib.error.HTTPError as exc:
            if spec["method"]=="DELETE" and exc.code==404:
                raw=b""
            else:
                raise
        if len(raw)>spec["limit"]:
            raise ValueError()
        sys.stdout.buffer.write(raw)
    except Exception:
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())
