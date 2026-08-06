import base64
import json
import os
import requests
import graphics as g
import system
import ui

g.init()

APPS_DIR = "/flash/apps"
SETTINGS_PATH = "/flash/config/settings.json"
APP_LIST_PATH = "/flash/apps/app_store/applist"


# --------------------------------------------------
# FILESYSTEM HELPERS
# --------------------------------------------------
def mkdir_p(path):
    current = ""
    for part in path.split("/"):
        if not part:
            continue
        current += "/" + part
        try:
            os.mkdir(current)
        except:
            pass


def parent(path):
    return "/".join(path.split("/")[:-1])


def url_quote(s):
    safe = "-_.~"
    out = ""
    for ch in s:
        c = ord(ch)
        if 48 <= c <= 57 or 65 <= c <= 90 or 97 <= c <= 122 or ch in safe:
            out += ch
        else:
            out += "%%%02X" % c
    return out


def short_name(repo):
    """'Kin1009/m5os_snake' -> 'snake'"""
    name = repo.split("/")[-1]
    if name.startswith("m5os_"):
        name = name[5:]
    return name


# --------------------------------------------------
# UI FEEDBACK — flat, dark, consistent with ui.THEME
# --------------------------------------------------
def show_status(text):
    """Full-screen progress readout. Splits on explicit newlines,
    then word-wraps each paragraph to the screen width."""
    c = g.canvas
    c.fillScreen(ui.THEME["bg"])
    c.setTextColor(ui.THEME["muted"], ui.THEME["bg"])
    c.setCursor(5, 5)
    c.print("App Store")

    lines = []
    for paragraph in str(text).split("\n"):
        while len(paragraph) > 28:
            lines.append(paragraph[:28])
            paragraph = paragraph[28:]
        lines.append(paragraph)

    c.setTextColor(ui.THEME["fg"], ui.THEME["bg"])
    y = 26
    for line in lines:
        if y > ui.HEIGHT - 12:
            break
        c.setCursor(5, y)
        c.print(line)
        y += 15
    c.push(0, 0)
    print("[APPSTORE]", text)


def notify(message, title=None):
    """Single-button dialog, used for both errors and confirmations."""
    text = str(message)
    if len(text) > 34:
        text = text[:33] + "…"
    label = (title + ": " + text) if title else text
    ui.chooser(["OK"], label=label)


def error(message):
    print("[APPSTORE] ERROR", message)
    notify(message, title="Error")


# --------------------------------------------------
# WIFI GATE
# --------------------------------------------------
def wifi_ready():
    return system.wifi_status() == "CONNECTED"


def require_wifi():
    if wifi_ready():
        return True
    notify("Connect to WiFi first", title="No WiFi")
    return False


# --------------------------------------------------
# SERVER CONFIG
# --------------------------------------------------
def load_server_base():
    try:
        with open(SETTINGS_PATH, "r") as f:
            settings = json.loads(f.read())
        ip = settings.get("appstoreip")
        if ip:
            return "http://" + ip
    except Exception as e:
        print("[APPSTORE] settings error", repr(e))
    return None


SERVER = load_server_base()


def api_get(path):
    """GET a JSON/text endpoint on the configured app-store server.
    Returns the response object, or None (after showing a dialog) on
    any failure — no WiFi, no server configured, network error, or a
    non-200 status."""
    if not require_wifi():
        return None
    if not SERVER:
        notify("No server configured")
        return None
    url = SERVER + path
    print("[APPSTORE] GET", url)
    try:
        r = requests.get(url)
    except Exception as e:
        error("Network error: " + repr(e))
        return None
    print("[APPSTORE] Status:", r.status_code)
    if r.status_code != 200:
        error("Server returned " + str(r.status_code))
        return None
    return r


def parse_json(response, context="response"):
    try:
        return json.loads(response.text)
    except Exception as e:
        error("Bad " + context + ": " + repr(e))
        return None


# --------------------------------------------------
# FIRMWARE BUNDLE
# --------------------------------------------------
def decode_bundle(text):
    bundle = json.loads(text)
    files = {}
    for path, entry in bundle["files"].items():
        if entry["type"] == "text":
            files[path] = entry["data"]
        elif entry["type"] == "binary":
            files[path] = base64.b64decode(entry["data"])
    return {
        "version": bundle.get("__version__"),
        "numeric_version": bundle.get("__numeric_version__"),
        "files": files,
    }


def fetch_bundle(url):
    if not require_wifi():
        return None
    show_status("Downloading...")
    try:
        r = requests.get(url)
    except Exception as e:
        error("Download failed: " + repr(e))
        return None
    if r.status_code != 200:
        error("Server returned " + str(r.status_code))
        return None
    try:
        return decode_bundle(r.text)
    except Exception as e:
        error("Corrupt bundle: " + repr(e))
        return None


def install_bundle(display_name, bundle):
    version = str(bundle.get("numeric_version", "?"))
    choice = ui.chooser(["Install", "Cancel"], label=display_name + " v" + version)
    if choice == 1:
        return False

    files = bundle["files"]
    total = len(files)
    for i, (path, data) in enumerate(files.items()):
        dest = APPS_DIR + path
        show_status("{}/{}\n{}".format(i + 1, total, dest))
        print("[APPSTORE] INSTALL", dest)
        mkdir_p(parent(dest))
        mode = "wb" if isinstance(data, bytes) else "w"
        with open(dest, mode) as f:
            f.write(data)

    print("[APPSTORE] Installed", total, "files")
    notify("Installed " + display_name)
    return True


# --------------------------------------------------
# INSTALL FROM REPO (raw github convention)
# --------------------------------------------------
def repo_bundle_url(repo):
    app_name = short_name(repo)
    return "https://raw.githubusercontent.com/" + repo + "/main/" + app_name + ".json"


def install_repo_name(repo):
    if not require_wifi():
        return
    app_name = short_name(repo)
    url = repo_bundle_url(repo)
    print("[APPSTORE] Repo:", repo)
    print("[APPSTORE] URL :", url)
    try:
        bundle = fetch_bundle(url)
        if bundle is None:
            return
        install_bundle(app_name, bundle)
    except Exception as e:
        error(str(e))


def install_repo():
    repo = ui.input("Repo (user/repo)")
    if not repo:
        return
    install_repo_name(repo)


# --------------------------------------------------
# INSTALL FROM LOCAL LIST
# --------------------------------------------------
def load_local_repo_list():
    try:
        with open(APP_LIST_PATH, "r") as f:
            return [line.strip() for line in f if line.strip()]
    except Exception as e:
        error(str(e))
        return None


def install_from_list():
    repos = load_local_repo_list()
    if repos is None:
        return
    if not repos:
        notify("No apps in list")
        return

    labels = [short_name(r) for r in repos] + ["Cancel"]
    choice = ui.chooser(labels, label="Apps")
    if choice >= len(repos):
        return
    install_repo_name(repos[choice])


# --------------------------------------------------
# SERVER: BROWSE / SEARCH / INSTALL
# --------------------------------------------------
def install_from_server(name):
    show_status("Fetching info...")
    r = api_get("/package?name=" + url_quote(name))
    if r is None:
        return
    info = parse_json(r, context="package info")
    if info is None:
        return
    repo = info.get("download")
    if not repo:
        error("No repo set for " + name)
        return
    # 'download' on the registry is an "owner/repo" string (e.g.
    # "Kin1009/snake"), not a file URL — install it exactly the same
    # way "Install from repo" does.
    install_repo_name(repo)


def pick_and_install(names):
    if not names:
        notify("No packages")
        return
    labels = list(names) + ["Cancel"]
    choice = ui.chooser(labels, label="Packages")
    if choice >= len(names):
        return
    install_from_server(names[choice])


def browse_apps():
    r = api_get("/list?page=0")
    if r is None:
        return
    names = parse_json(r, context="app list")
    if names is None:
        return
    pick_and_install(names)


def search_apps():
    if not require_wifi():
        return
    if not SERVER:
        notify("No server configured")
        return
    query = ui.input("Search")
    if not query:
        return
    show_status("Searching...")
    r = api_get("/search?q=" + url_quote(query))
    if r is None:
        return
    names = parse_json(r, context="search results")
    if names is None:
        return
    pick_and_install(names)


# --------------------------------------------------
# MAIN MENU
# --------------------------------------------------
MENU = [
    ("Browse apps", browse_apps),
    ("Search apps", search_apps),
    ("Install from repo", install_repo),
    ("Install from list", install_from_list),
    ("Exit", None),
]


def app_store():
    while True:
        status = "C" if wifi_ready() else "NC"
        labels = [name for name, _ in MENU]
        choice = ui.chooser(labels, label="App Store - " + status)
        name, action = MENU[choice]
        if action is None:
            return
        action()


app_store()