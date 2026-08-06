from graphics import *
import graphics as g
import system
import config_store
import network
import socket
import time
import os

# -------------------------
# UI THEME (GLOBAL) — dark, flat
# -------------------------
WIDTH = 240
HEIGHT = 135

THEME = {
    "bg": 0x101014,         # near-black background
    "fg": 0xF2F2F2,         # off-white text
    "accent": 0x2FD480,     # flat accent (selection / primary action)
    "accent_fg": 0x0A0A0A,  # text drawn on top of accent fill
    "muted": 0x707078,      # secondary / dim text
    "border": 0x2A2A30,     # rarely used now — flat design leans on color, not lines
    "input_bg": 0x1B1B20,   # raised flat surface for inputs
    "button_bg": 0x1B1B20,  # flat unselected button surface
    "button_sel": 0x2FD480, # flat selected button = accent
    "track": 0x26262C,      # scrollbar track
}


class Chooser(UIObject):
    def __init__(self, items, x, y, fg=0xFFFFFF, bg=None):
        self.items = items
        self.index = 0
        self.x = x
        self.y = y
        self.fg = fg
        self.bg = bg

    def next(self):
        self.index += 1
        if self.index >= len(self.items):
            self.index = 0

    def prev(self):
        self.index -= 1
        if self.index < 0:
            self.index = len(self.items) - 1

    def get(self):
        return self.index

    def draw(self, c):
        visible_items = 10
        row_h = 18
        text_y_offset = (row_h - 8) // 2 + 3
        start = max(0, self.index - 5)
        end = min(start + visible_items, len(self.items))
        if end - start < visible_items:
            start = max(0, end - visible_items)
        for screen_row, item_index in enumerate(range(start, end)):
            item = self.items[item_index]
            item_y = self.y + (screen_row * row_h)
            selected = item_index == self.index
            if selected:
                bg = self.bg if self.bg is not None else THEME["accent"]
                fg = THEME["accent_fg"] if self.bg is None else self.fg
                c.fillRect(0, item_y, WIDTH, row_h, bg)
                c.setTextColor(fg, bg)
                c.setCursor(self.x, item_y + text_y_offset)
                c.print("> " + str(item))
            else:
                c.setTextColor(self.fg, THEME["bg"])
                c.setCursor(self.x, item_y + text_y_offset)
                c.print("  " + str(item))


def wrap_text(text, width):
    lines = []
    text = str(text)
    while len(text) > width:
        lines.append(text[:width])
        text = text[width:]
    lines.append(text)
    return lines


def index_to_y(index, length):
    if length <= 1:
        return 67
    return 1 + (index * 132) // (length - 1)


exit_hold_start = None


def check_exit():
    global exit_hold_start
    if system.key1_pressed() and system.key2_pressed():
        if exit_hold_start is None:
            exit_hold_start = time.ticks_ms()
        elif time.ticks_diff(time.ticks_ms(), exit_hold_start) > 2000:
            return True
    else:
        exit_hold_start = None
    return False


def find_exit_or_return(items):
    for i, item in enumerate(items):
        s = str(item).lower()
        if "exit" in s or "return" in s or "back" in s or ".." in s:
            return i
    return 0

BACK_KEYWORDS = {"back", "cancel", "exit"}

def _is_back_option(text):
    s = str(text).strip().lower()
    if s in BACK_KEYWORDS:
        return True
    if s == "..":  # exact match, so "..." won't trigger
        return True
    return False

def find_back_index(items):
    for i, item in enumerate(items):
        if _is_back_option(item):
            return i
    return None

def chooser(
    items,
    label=None,
    scroll_after=7,
    wrap_after=22,
    x=0,
    y=0,
    fg=0xFFFFFF,
    bg=0x4BAB65,
    index=0,
):
    LINE_H = 18
    text_y_offset = (LINE_H - 8) // 2 - 4

    HOLD_MS = 2000
    combo_hold_start = None
    combo_triggered = False

    while True:
        if check_exit():
            return find_exit_or_return(items)

        # input
        if system.key2_just_pressed():
            index = (index + 1) % len(items)
        if system.key1_just_pressed():
            return index

        # K1+K2 held 2s -> jump to back/cancel/exit/".."
        both_held = system.key1_pressed() and system.key2_pressed()
        if both_held:
            now = time.ticks_ms()
            if combo_hold_start is None:
                combo_hold_start = now
            elif not combo_triggered and time.ticks_diff(now, combo_hold_start) >= HOLD_MS:
                combo_triggered = True
                back_idx = find_back_index(items)
                if back_idx is not None:
                    return back_idx
        else:
            combo_hold_start = None
            combo_triggered = False

        canvas = g.canvas
        canvas.fillScreen(THEME["bg"])

        # header
        list_y = y
        if label is not None:
            canvas.setTextColor(THEME["muted"], THEME["bg"])
            canvas.setCursor(x, y)
            canvas.print(str(label))
            list_y += LINE_H

        # pre-compute item block heights
        wrapped_items = []
        item_heights = []
        for item in items:
            lines = wrap_text(str(item), wrap_after)
            wrapped_items.append(lines)
            item_heights.append(len(lines))

        # scroll position (pixel-based)
        max_visible_lines = scroll_after
        selected_pixel_y = 0
        for i in range(index):
            selected_pixel_y += item_heights[i] * LINE_H
        start_pixel = max(0, selected_pixel_y - (max_visible_lines // 2) * LINE_H)

        # render list — flat full-width selection bar, no borders
        y_cursor = list_y
        pixel_cursor = 0
        for item_i, lines in enumerate(wrapped_items):
            item_block_height = len(lines) * LINE_H
            if pixel_cursor + item_block_height < start_pixel:
                pixel_cursor += item_block_height
                continue
            if y_cursor > HEIGHT - 10:
                break
            for line_i, line in enumerate(lines):
                if pixel_cursor < start_pixel:
                    pixel_cursor += LINE_H
                    continue
                item_y = y_cursor
                is_selected = item_i == index and line_i == 0
                if is_selected:
                    canvas.fillRect(0, item_y, WIDTH - 12, LINE_H, THEME["accent"])
                    canvas.setTextColor(THEME["accent_fg"], THEME["accent"])
                    canvas.setCursor(x + 8, item_y + text_y_offset)
                    canvas.print(line)
                else:
                    canvas.setTextColor(THEME["fg"], THEME["bg"])
                    canvas.setCursor(x + 8, item_y + text_y_offset)
                    canvas.print(line)
                y_cursor += LINE_H
                pixel_cursor += LINE_H

        # scrollbar — flat track + thumb, drawn once
        canvas.fillRoundRect(233, 2, 3, HEIGHT - 4, 1, THEME["track"])
        if len(items) <= 1:
            bar_y = 2
        else:
            bar_y = 2 + int((index * (HEIGHT - 14)) / (len(items) - 1))
        canvas.fillRoundRect(232, bar_y, 5, 10, 2, THEME["accent"])

        # fraction label
        frac = "{}/{}".format(index + 1, len(items))
        text_w = canvas.textWidth(frac)
        fx = WIDTH - text_w - 20
        canvas.setTextColor(THEME["muted"], THEME["bg"])
        canvas.setCursor(fx, 2)
        canvas.print(frac)
        canvas.push(0, 0)

BTN_W = 39
BTN_H = 39
START_X = 5
START_Y = 50
KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0", "Del", "OK"]

INPUT_BTN_W = 45
INPUT_BTN_H = 25
INPUT_KEYS = [
    "ABCDEF",
    "GHIJKL",
    "MNOPQR",
    "STUVWX",
    "YZ",
    "01234",
    "56789",
    "+-*/^",
    "()[];",
    "{}.,/",
    "!@#$%",
    "&_=:\\",
    "Shift",
    "Del",
    "OK",
]


def draw_button(canvas, label, x, y, selected=False):
    """Flat, rounded button tile. A small inset creates a visible gap
    between grid cells instead of drawing a border around each one."""
    inset = 2
    w = BTN_W - inset * 2
    h = BTN_H - inset * 2
    bg = THEME["button_sel"] if selected else THEME["button_bg"]
    fg = THEME["accent_fg"] if selected else THEME["fg"]
    canvas.fillRoundRect(x + inset, y + inset, w, h, 6, bg)
    canvas.setFont(Widgets.FONTS.ASCII7)
    canvas.setTextColor(fg, bg)
    tw = canvas.textWidth(label)
    canvas.setCursor(x + inset + max(0, (w - tw) // 2), y + inset + (h - 8) // 2)
    canvas.print(label)
    canvas.setFont(Widgets.FONTS.Montserrat12)


def draw_input_button(canvas, label, x, y, selected=False):
    inset = 1
    w = INPUT_BTN_W - inset * 2
    h = INPUT_BTN_H - inset * 2
    bg = THEME["button_sel"] if selected else THEME["button_bg"]
    fg = THEME["accent_fg"] if selected else THEME["fg"]
    canvas.fillRoundRect(x + inset, y + inset, w, h, 4, bg)
    canvas.unloadFont()
    canvas.setTextColor(fg, bg)
    tw = len(label) * 8
    canvas.setCursor(x + inset + max(0, (w - tw) // 2), y + inset + (h - 8) // 2)
    canvas.print(label)
    canvas.setFont(Widgets.FONTS.Montserrat12)


def keypad(prompt="Enter number"):
    input_str = ""
    index = 0
    while True:
        # -------------------------
        # INPUT
        # -------------------------
        if system.key2_just_pressed():
            index = (index + 1) % len(KEYS)
        if system.key1_just_pressed():
            key = KEYS[index]
            if key == "OK":
                return input_str
            elif key == "Del":
                input_str = input_str[:-1]
            else:
                input_str += key
        # -------------------------
        # RENDER — flat surfaces, no boxed borders
        # -------------------------
        canvas = g.canvas
        canvas.fillScreen(THEME["bg"])
        canvas.fillRoundRect(5, 22, 230, 20, 4, THEME["input_bg"])
        canvas.setTextColor(THEME["muted"], THEME["bg"])
        canvas.setCursor(5, 2)
        canvas.print(prompt)
        canvas.setTextColor(THEME["fg"], THEME["input_bg"])
        canvas.setCursor(10, 27)
        canvas.print(input_str)
        for i in range(12):
            row = i // 6
            col = i % 6
            x = START_X + col * BTN_W
            y = START_Y + row * BTN_H
            draw_button(canvas, KEYS[i], x, y, selected=(i == index))
        canvas.push(0, 0)


def button_label(key):
    if key in ("Shift", "Del", "OK"):
        return key
    if len(key) > 1:
        return key[0] + "-" + key[-1]
    return key


# -------------------------
# WIFI TEXT INPUT
# -------------------------
HTML = """\
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  :root{color-scheme:dark;}
  body{background:#101014;color:#f2f2f2;font-family:-apple-system,Helvetica,Arial,sans-serif;margin:0;padding:24px;}
  h2{margin:0 0 16px;font-weight:600;font-size:20px;}
  input{
    width:100%;
    padding:14px;
    font-size:18px;
    background:#1b1b20;
    border:none;
    border-radius:8px;
    color:#f2f2f2;
    box-sizing:border-box;
  }
  input:focus{outline:2px solid #2fd480;}
  button{
    width:100%;
    padding:14px;
    margin-top:12px;
    font-size:18px;
    font-weight:600;
    background:#2fd480;
    color:#0a0a0a;
    border:none;
    border-radius:8px;
  }
</style>
</head>
<body>
<h2>%PROMPT%</h2>
<form method="POST">
<input
    name="text"
    autocomplete="off"
    autofocus
>
<button type="submit">
Submit
</button>
</form>
</body>
</html>
"""


def wifi_input(prompt="Enter text:"):
    canvas = g.canvas
    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(essid="StickS3", authmode=network.AUTH_OPEN)
    ip = ap.ifconfig()[0]
    addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(addr)
    server.listen(1)
    result = None
    try:
        while result is None:
            # -------------------------
            # CANCEL INPUT
            # -------------------------
            if system.key1_just_pressed() or system.key2_just_pressed():
                result = ""
                break
            # -------------------------
            # SCREEN — flat, dark
            # -------------------------
            canvas.fillScreen(THEME["bg"])
            canvas.setTextColor(THEME["fg"], THEME["bg"])
            canvas.setCursor(5, 8)
            canvas.print("WiFi Hotspot Input")
            canvas.setTextColor(THEME["muted"], THEME["bg"])
            canvas.setCursor(5, 28)
            canvas.print("SSID: StickS3")
            canvas.setCursor(5, 48)
            canvas.print("Open in browser:")
            canvas.setTextColor(THEME["accent"], THEME["bg"])
            canvas.setCursor(5, 66)
            canvas.print("http://" + ip)
            canvas.fillRoundRect(3, 88, 234, 30, 6, THEME["input_bg"])
            canvas.setTextColor(THEME["fg"], THEME["input_bg"])
            canvas.setCursor(10, 98)
            canvas.print(prompt)
            canvas.push(0, 0)
            # -------------------------
            # SOCKET
            # -------------------------
            server.settimeout(0.1)
            try:
                client, addr = server.accept()
            except:
                continue
            try:
                request = client.recv(2048).decode()
                if request.startswith("POST"):
                    body = request.split("\r\n\r\n", 1)[1]
                    if "text=" in body:
                        text = body.split("text=", 1)[1]
                        text = text.split("&", 1)[0]
                        text = url_decode(text)
                        result = text
                        client.send(
                            "HTTP/1.1 200 OK\r\n"
                            "Content-Type: text/html\r\n\r\n"
                            "<h2>Saved. You can close this page.</h2>"
                        )
                    else:
                        client.send("HTTP/1.1 400 OK\r\n\r\n")
                else:
                    page = HTML.replace("%PROMPT%", prompt)
                    client.send("HTTP/1.1 200 OK\r\n" "Content-Type: text/html\r\n\r\n")
                    client.send(page)
            except:
                pass
            try:
                client.close()
            except:
                pass
    finally:
        try:
            server.close()
        except:
            pass
        try:
            ap.active(False)
        except:
            pass
    return result


def url_decode(s):
    s = s.replace("+", " ")
    out = ""
    i = 0
    while i < len(s):
        if s[i] == "%" and i + 2 < len(s):
            try:
                out += chr(int(s[i + 1 : i + 3], 16))
                i += 3
                continue
            except:
                pass
        out += s[i]
        i += 1
    return out


def input(prompt="Enter text:"):
    try:
        settings = config_store.load_settings()
        wifiinput = settings.get("wifiinput", 0)
    except:
        wifiinput = 0
    if wifiinput:
        return wifi_input(prompt)
    return local_input(prompt)


def local_input(prompt="Enter text:"):
    text = ""
    group_index = 0
    char_index = 0
    shift = True
    last_hold = time.ticks_ms()
    subtracted = 0
    k1_down_time = None
    space_inserted = False
    while True:
        # -------------------------
        # K2 short press
        # -------------------------
        if system.key2_just_pressed():
            group_index += 1
            if group_index >= len(INPUT_KEYS):
                group_index = 0
            char_index = 0
        # -------------------------
        # K2 hold = cycle character
        # -------------------------
        now = time.ticks_ms()
        if system.key2_pressed():
            if time.ticks_diff(now, last_hold) > 150:
                if not subtracted:
                    group_index -= 1
                    if group_index < 0:
                        group_index = len(INPUT_KEYS) - 1
                    subtracted = 1
                key = INPUT_KEYS[group_index]
                if key not in ("Shift", "Del", "OK"):
                    char_index += 1
                    if char_index >= len(key):
                        char_index = 0
                last_hold = now
        else:
            last_hold = now
            subtracted = 0
        # -------------------------
        # K1 hold = space
        # -------------------------
        if system.key1_pressed():
            if k1_down_time is None:
                k1_down_time = now
            elif not space_inserted and time.ticks_diff(now, k1_down_time) > 500:
                text += " "
                space_inserted = True
        else:
            k1_down_time = None
            space_inserted = False
        # -------------------------
        # K1 press
        # -------------------------
        if system.key1_just_pressed():
            key = INPUT_KEYS[group_index]
            if key == "OK":
                return text
            elif key == "Del":
                text = text[:-1]
            elif key == "Shift":
                shift = not shift
            else:
                char = key[char_index]
                char = char.upper() if shift else char.lower()
                text += char
        # -------------------------
        # RENDER — flat input surface + blinking cursor
        # -------------------------
        canvas = g.canvas
        canvas.fillScreen(THEME["bg"])
        canvas.setTextColor(THEME["muted"], THEME["bg"])
        canvas.setCursor(5, 2)
        canvas.print(prompt)
        canvas.fillRoundRect(5, 20, 230, 22, 4, THEME["input_bg"])
        canvas.setTextColor(THEME["fg"], THEME["input_bg"])
        cursor = "_" if (now // 400) % 2 == 0 else ""
        canvas.setCursor(10, 26)
        canvas.print(text + cursor)
        # preview + shift indicator, top-right
        preview = INPUT_KEYS[group_index]
        if preview not in ("Shift", "Del", "OK"):
            preview = preview[char_index]
            if not preview.isdigit():
                preview = preview.upper() if shift else preview.lower()
        canvas.setTextColor(THEME["accent"], THEME["bg"])
        canvas.setCursor(190, 2)
        canvas.print("[" + preview + "]")
        canvas.setTextColor(THEME["muted"], THEME["bg"])
        canvas.setCursor(160, 2)
        canvas.print("ABC" if shift else "abc")
        # buttons
        for i in range(len(INPUT_KEYS)):
            row = i // 5
            col = i % 5
            x = 5 + col * INPUT_BTN_W
            y = 50 + row * INPUT_BTN_H
            label = INPUT_KEYS[i]
            if label == "Shift":
                label = "ABC" if shift else "abc"
            else:
                label = button_label(label)
            draw_input_button(canvas, label, x, y, selected=(i == group_index))
        canvas.push(0, 0)


def _is_dir(path):
    try:
        os.listdir(path)
        return True
    except:
        return False


def _parent_dir(path):
    if path == "/":
        return "/"
    parts = path.rstrip("/").split("/")
    if len(parts) <= 1:
        return "/"
    return "/".join(parts[:-1]) or "/"


def dirchooser(start="/flash"):
    cwd = start
    while True:
        entries = []
        entries.append("[Select This Folder]")
        if cwd == "/flash":
            entries.append("Exit")
        elif cwd != "/":
            entries.append("..")
        try:
            names = sorted(os.listdir(cwd))
        except:
            names = []
        for name in names:
            full = cwd + "/" + name
            if _is_dir(full):
                entries.append("[D] " + name)
        choice = chooser(entries, label=cwd)
        selected = entries[choice]
        if selected == "[Select This Folder]":
            return cwd
        if selected == "Exit":
            return None
        if selected == "..":
            cwd = _parent_dir(cwd)
            continue
        if selected.startswith("[D] "):
            dirname = selected[4:]
            cwd = cwd + "/" + dirname


def _parent(path):
    if path in ("/", "/flash"):
        return path
    parts = path.rstrip("/").split("/")
    if len(parts) <= 1:
        return "/"
    return "/".join(parts[:-1]) or "/"


def getfile(start="/flash"):
    cwd = start
    while True:
        entries = []
        if cwd != "/flash":
            entries.append("..")
        entries.append("[New file]")
        try:
            names = sorted(os.listdir(cwd))
        except:
            names = []
        for n in names:
            full = cwd + "/" + n
            if _is_dir(full):
                entries.append("[D] " + n)
            else:
                entries.append(n)
        entries.append("[Cancel]")
        choice = chooser(entries, label="Pick file: " + cwd)
        selected = entries[choice]
        # -------------------------
        # New file
        # -------------------------
        if selected == "[New file]":
            name = input("File name")
            if not name:
                continue
            path = cwd + "/" + name
            try:
                with open(path, "w") as f:
                    f.write("")
            except:
                pass
            return path
        # -------------------------
        # Cancel
        # -------------------------
        if selected == "[Cancel]":
            return None
        # -------------------------
        # Parent dir
        # -------------------------
        if selected == "..":
            cwd = _parent(cwd)
            continue
        # -------------------------
        # Directory enter
        # -------------------------
        if selected.startswith("[D] "):
            cwd = cwd + "/" + selected[4:]
            continue
        # -------------------------
        # File selected
        # -------------------------
        return cwd + "/" + selected
