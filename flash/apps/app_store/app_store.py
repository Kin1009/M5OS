import base64
import json
import os
import requests
import graphics as g
import ui

g.init()


# --------------------------------------------------
# HELPERS
# --------------------------------------------------
def mkdir_p(path):
    parts = path.split("/")
    current = ""
    for part in parts:
        if not part:
            continue
        current += "/" + part
        try:
            os.mkdir(current)
        except:
            pass


def parent(path):
    parts = path.split("/")
    return "/".join(parts[:-1])


def show_log(text):
    c = g.canvas
    c.fillScreen(0x000000)
    c.setTextColor(0xFFFFFF)
    c.setCursor(5, 5)
    c.print("Installing...")
    lines = []
    while len(text) > 28:
        lines.append(text[:28])
        text = text[28:]
    lines.append(text)
    y = 25
    for line in lines:
        c.setCursor(5, y)
        c.print(line)
        y += 15
    c.push(0, 0)
    print("[APPSTORE]", text)


def url_quote(s):
    safe = "-_.~"
    out = ""

    for ch in s:
        c = ord(ch)
        if (
            48 <= c <= 57  # 0-9
            or 65 <= c <= 90  # A-Z
            or 97 <= c <= 122  # a-z
            or ch in safe
        ):
            out += ch
        else:
            out += "%%%02X" % c

    return out


# --------------------------------------------------
# SERVER CONFIG
# --------------------------------------------------
def load_server_base():
    try:
        with open("/flash/config/settings.json", "r") as f:
            settings = json.loads(f.read())
        ip = settings.get("appstoreip")
        if ip:
            return "http://" + ip
    except Exception as e:
        print("[APPSTORE] settings error", repr(e))
    return None


SERVER = load_server_base()


def server_get(path):
    if not SERVER:
        ui.chooser(["OK"], label="No server configured")
        return None
    url = SERVER + path
    print("[APPSTORE] GET", url)
    try:
        r = requests.get(url)
    except Exception as e:
        print("[APPSTORE] ERROR", repr(e))
        ui.chooser(["OK"], label="Network error")
        return None
    print("[APPSTORE] Status:", r.status_code)
    if r.status_code != 200:
        return None
    return r


# --------------------------------------------------
# FIRMWARE DECODER
# --------------------------------------------------
def decode_firmware(text):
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
    show_log("Downloading...")
    try:
        r = requests.get(url)
    except Exception as e:
        print("[APPSTORE] ERROR", repr(e))
        return None
    print("[APPSTORE] Status:", r.status_code)
    if r.status_code != 200:
        return None
    return decode_firmware(r.text)


def install_bundle(display_name, bundle):
    version = str(bundle.get("numeric_version", "?"))
    choice = ui.chooser(["Install", "Cancel"], label=display_name + " v" + version)
    if choice == 1:
        return False
    files = bundle["files"]
    count = 0
    for path, data in files.items():
        dest = "/flash/apps" + path
        show_log(dest)
        print("[APPSTORE] INSTALL", dest)
        mkdir_p(parent(dest))
        if isinstance(data, bytes):
            with open(dest, "wb") as f:
                f.write(data)
        else:
            with open(dest, "w") as f:
                f.write(data)
        count += 1
    print("[APPSTORE] Installed", count, "files")
    ui.chooser(["OK"], label="Installed!")
    return True


# --------------------------------------------------
# INSTALL FROM REPO (manual, raw github convention)
# --------------------------------------------------
def install_repo_name(repo):
    try:
        repo_name = repo.split("/")[-1]
        app_name = repo_name
        if app_name.startswith("m5os_"):
            app_name = app_name[5:]
        url = (
            "https://raw.githubusercontent.com/" + repo + "/main/" + app_name + ".json"
        )
        print("[APPSTORE] Repo:", repo)
        print("[APPSTORE] URL :", url)
        bundle = fetch_bundle(url)
        if bundle is None:
            ui.chooser(["OK"], label="Repo not found")
            return
        install_bundle(app_name, bundle)
    except Exception as e:
        print("[APPSTORE] ERROR", repr(e))
        ui.chooser(["OK"], label=str(e))


def install_repo():
    repo = ui.input("Repo (user/repo)")
    if not repo:
        return
    install_repo_name(repo)


# --------------------------------------------------
# INSTALL FROM LOCAL LIST
# --------------------------------------------------
def install_from_list():
    try:
        with open("/flash/apps/app_store/applist", "r") as f:
            repos = []
            for line in f:
                line = line.strip()
                if line:
                    repos.append(line)
    except Exception as e:
        ui.chooser(["OK"], label=str(e))
        return
    if not repos:
        ui.chooser(["OK"], label="No apps")
        return
    labels = []
    for repo in repos:
        name = repo.split("/")[-1]
        if name.startswith("m5os_"):
            name = name[5:]
        labels.append(name)
    labels.append("Cancel")
    choice = ui.chooser(labels, label="Apps")
    if choice >= len(repos):
        return
    install_repo_name(repos[choice])


# --------------------------------------------------
# SERVER: BROWSE / SEARCH / INSTALL
# --------------------------------------------------
def install_from_server(name):
    try:
        show_log("Fetching info...")
        r = server_get("/package?name=" + url_quote(name))
        if r is None:
            ui.chooser(["OK"], label="Not found")
            return
        info = json.loads(r.text)
        repo = info.get("download")
        if not repo:
            ui.chooser(["OK"], label="No repo set")
            return
    except Exception as e:
        print("[APPSTORE] ERROR", repr(e))
        ui.chooser(["OK"], label=str(e))
        return
    # 'download' on the registry is an "owner/repo" string (e.g.
    # "Kin1009/snake"), not a file URL — install it exactly the same
    # way "Install from repo" does.
    install_repo_name(repo)


def pick_and_install(names):
    if not names:
        ui.chooser(["OK"], label="No packages")
        return
    labels = list(names)
    labels.append("Cancel")
    choice = ui.chooser(labels, label="Packages")
    if choice >= len(names):
        return
    install_from_server(names[choice])


def browse_apps():
    r = server_get("/list?page=0")
    if r is None:
        return
    try:
        names = json.loads(r.text)
    except Exception as e:
        print("[APPSTORE] ERROR", repr(e))
        ui.chooser(["OK"], label="Bad response")
        return
    pick_and_install(names)


def search_apps():
    if not SERVER:
        ui.chooser(["OK"], label="No server configured")
        return
    query = ui.input("Search")
    if not query:
        return
    show_log("Searching...")
    r = server_get("/search?q=" + url_quote(query))
    if r is None:
        ui.chooser(["OK"], label="Search failed")
        return
    try:
        names = json.loads(r.text)
    except Exception as e:
        print("[APPSTORE] ERROR", repr(e))
        ui.chooser(["OK"], label="Bad response")
        return
    pick_and_install(names)


# --------------------------------------------------
# MAIN MENU
# --------------------------------------------------
def app_store():
    while True:
        choice = ui.chooser(
            [
                "Browse apps",
                "Search apps",
                "Install from repo",
                "Install from list",
                "Exit",
            ],
            label="App Store",
        )
        if choice == 0:
            browse_apps()
        elif choice == 1:
            search_apps()
        elif choice == 2:
            install_repo()
        elif choice == 3:
            install_from_list()
        else:
            return


app_store()
