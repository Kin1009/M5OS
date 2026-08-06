import base64
import json
import os
import time
import graphics as g
import system
from ui import THEME, WIDTH, HEIGHT

g.init()
canvas = g.canvas

SETTINGS_PATH = "/flash/config/settings.json"
VERSION_PATH = "/flash/config/version"
TMP_FW_PATH = "/flash/tmp_firmware.json"

DEFAULT_SETTINGS = {
    "wifiinput": 0,
    "brightness": 100,
    "autowifi": 1,
    "bootapp": "/flash/apps/startup/startup.py",
    "updaterepo": "Kin1009/M5OS",
    "appstoreip": "0.0.0.0",
    "volume": 75,
    "timezone": "GMT0",
    "forceupdate": 0,
}


def load_settings():
    try:
        with open(SETTINGS_PATH, "r") as f:
            cfg = json.load(f)
    except Exception:
        cfg = {}
    for key, value in DEFAULT_SETTINGS.items():
        if key not in cfg:
            cfg[key] = value
    return cfg


def get_repo_url(filename):
    repo = load_settings().get("updaterepo", "Kin1009/M5OS")
    return "https://raw.githubusercontent.com/" + repo + "/main/" + filename


def read_version():
    try:
        with open(VERSION_PATH, "r") as f:
            return int(f.read().strip())
    except Exception:
        return 0


def write_version(v):
    with open(VERSION_PATH, "w") as f:
        f.write(str(v))


def wait_any_key():
    while True:
        if system.key1_just_pressed() or system.key2_just_pressed():
            return
        time.sleep_ms(20)


def message(lines):
    if isinstance(lines, str):
        lines = [lines]
    while True:
        canvas.fillScreen(THEME["bg"])
        canvas.setTextColor(THEME["fg"], THEME["bg"])
        y = 10
        for line in lines:
            canvas.setCursor(5, y)
            canvas.print(str(line))
            y += 15
        canvas.push(0, 0)
        if system.key1_just_pressed() or system.key2_just_pressed():
            return
        time.sleep_ms(20)


# simple bar: "<title> (<current>/<total>)" + fill bar
def draw_progress(title, current, total):
    canvas.fillScreen(THEME["bg"])
    canvas.setTextColor(THEME["fg"], THEME["bg"])
    canvas.setCursor(5, 5)
    canvas.print(title + " (" + str(current) + "/" + str(total) + ")")

    bar_x, bar_y = 5, 30
    bar_w, bar_h = WIDTH - 10, 12
    fill_w = int(bar_w * current / total) if total else 0
    fill_w = min(fill_w, bar_w)

    canvas.fillRect(bar_x, bar_y, bar_w, bar_h, THEME["track"])
    canvas.fillRect(bar_x, bar_y, fill_w, bar_h, THEME["accent"])
    canvas.push(0, 0)


def download_bytes(url, title):
    import requests
    r = requests.get(url, stream=True)
    try:
        if r.status_code != 200:
            raise Exception("HTTP " + str(r.status_code))
        total = int(r.headers.get("Content-Length", "0"))
        received = 0
        data = b""
        while True:
            if system.key1_just_pressed() or system.key2_just_pressed():
                message(["Download", "cancelled"])
                return None
            chunk = r.raw.read(1024)
            if not chunk:
                break
            data += chunk
            received += len(chunk)
            draw_progress(title, received, total or received)
        return data
    finally:
        try:
            r.close()
        except Exception:
            pass


def download_to_file(url, title, path):
    import requests
    r = requests.get(url, stream=True)
    try:
        if r.status_code != 200:
            raise Exception("HTTP " + str(r.status_code))
        total = int(r.headers.get("Content-Length", "0"))
        received = 0
        with open(path, "wb") as f:
            while True:
                if system.key1_just_pressed() or system.key2_just_pressed():
                    try:
                        os.remove(path)
                    except Exception:
                        pass
                    message(["Download", "cancelled"])
                    return False
                chunk = r.raw.read(2048)
                if not chunk:
                    break
                f.write(chunk)
                received += len(chunk)
                draw_progress(title, received, total or received)
        return True
    finally:
        try:
            r.close()
        except Exception:
            pass


def decode_firmware(text):
    bundle = json.loads(text)
    if "files" not in bundle:
        raise ValueError("bundle missing 'files'")
    files = {}
    items = list(bundle["files"].items())
    total = len(items)
    for i, (path, entry) in enumerate(items, 1):
        draw_progress("Decoding", i, total)
        if entry["type"] == "text":
            files[path] = entry["data"]
        elif entry["type"] == "binary":
            files[path] = base64.b64decode(entry["data"])
        else:
            raise ValueError("unknown file type: " + path)
    return {
        "version": bundle.get("__version__"),
        "numeric_version": bundle.get("__numeric_version__"),
        "files": files,
    }

def ensure_parent(path):
    parts = path.split("/")[:-1]
    current = ""
    for part in parts:
        if not part:
            continue
        current += "/" + part
        try:
            os.mkdir(current)
        except OSError:
            pass  # already exists


# writes every file in the bundle, self included - safe to overwrite
# the running script since only the on-disk bytes change
def install_files(files):
    total = len(files)
    for i, (path, data) in enumerate(files.items(), 1):
        draw_progress("Updating", i, total)
        ensure_parent(path)
        try:
            mode = "w" if isinstance(data, str) else "wb"
            with open(path, mode) as f:
                f.write(data)
        except Exception as e:
            message(["Install failed", path[-28:], str(e)])
            return False
    return True


# fw_path: path to a local firmware .json bundle already on disk
# if omitted, downloads the bundle from the configured repo first
def apply_update(fw_path=None):
    downloaded = False
    if fw_path is None:
        if not system.wifi_ssid():
            message(["No WiFi", "connect first"])
            return False
        ok = download_to_file(get_repo_url("flash.json"), "Downloading FW", TMP_FW_PATH)
        if not ok:
            return False
        fw_path = TMP_FW_PATH
        downloaded = True

    message(["Reading firmware..."])
    try:
        with open(fw_path, "r") as f:
            text = f.read()
    except Exception as e:
        message(["Read failed", str(e)])
        return False

    message(["Parsing firmware..."])
    try:
        bundle = decode_firmware(text)
    except Exception as e:
        message(["Bad firmware", str(e)])
        return False

    ok = install_files(bundle["files"])

    if downloaded:
        try:
            os.remove(fw_path)
        except Exception:
            pass

    if not ok:
        return False

    if bundle.get("numeric_version") is not None:
        write_version(bundle["numeric_version"])

    message(["Update complete"])
    return True