import time
import system
import machine
import ui
from fw_update import (
    load_settings,
    get_repo_url,
    read_version,
    download_bytes,
    apply_update,
    message,
)


def check_for_updates():
    if not system.wifi_ssid():
        message(["No WiFi", "connect first"])
        return

    local_ver = read_version()
    ver_bytes = download_bytes(get_repo_url("NUMERIC_VERSION"), "Checking Version")
    if ver_bytes is None:
        return  # cancelled, message already shown

    try:
        remote_ver = int(ver_bytes.decode().strip())
    except Exception as e:
        message(["Bad version", str(e)])
        return

    settings = load_settings()
    force_update = settings.get("forceupdate", 0)
    if remote_ver <= local_ver and not force_update:
        message(["Up to date!", "", "Current: " + str(local_ver)])
        return

    choice = ui.chooser(
        [
            "Current: " + str(local_ver),
            "Remote: " + str(remote_ver),
            "Install",
            "Cancel",
        ],
        label="Update",
    )
    if choice != 2:
        return

    ok = apply_update()  # no path -> downloads from repo itself
    if ok:
        message(["Update complete", "Version " + str(remote_ver), "", "Restart device"])
        time.sleep(3)
        machine.reset()


def firmware_updater():
    while True:
        version = read_version()
        choice = ui.chooser(
            ["Version: " + str(version), "Check for updates", "Exit"],
            label="Firmware Updater",
        )
        if choice == 0:
            continue
        elif choice == 1:
            check_for_updates()
        elif choice == 2:
            return


firmware_updater()