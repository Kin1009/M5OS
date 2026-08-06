import time
import machine
from fw_update import apply_update, message

# optional injected global: exec(open('core.py').read(), {'fw_path': '/flash/some.json'})
try:
    fw_path
except NameError:
    fw_path = None


def update(path=None):
    ok = apply_update(path)
    if ok:
        message(["Update complete", "Restart device"])
        time.sleep(2)
        machine.reset()
    return ok


update(fw_path)