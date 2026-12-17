"""Cross-process cache serialization on macOS/Linux."""
from contextlib import contextmanager
import fcntl
from time import monotonic,sleep
from providers import ProviderError

@contextmanager
def asset_lock(path, timeout):
    deadline=monotonic()+timeout
    path.parent.mkdir(parents=True,exist_ok=True)
    with open(str(path)+".lock","a") as f:
        while True:
            try:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if monotonic()>=deadline:
                    raise ProviderError("asset lock deadline exceeded")
                sleep(min(0.05,max(0,deadline-monotonic())))
        try:
            remaining=deadline-monotonic()
            if remaining<=0:
                raise ProviderError("asset deadline exceeded")
            yield remaining
        finally:
            fcntl.flock(f,fcntl.LOCK_UN)
