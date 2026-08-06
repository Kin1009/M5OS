"""
M5 Canvas-based scene graph renderer.

Two independent layers ("system" and "user") are each a possibly-nested
list of UIObject instances. render() flattens both, draws system first
(so user content overlays it), and pushes the composited canvas to the
display.
"""

import M5
from M5 import *

DEBUG = True
DEFAULT_BG = 0x000000
CANVAS_W = 240
CANVAS_H = 135
CANVAS_DEPTH = 16

canvas = None
_system_scene = []
_user_scene = []


def _log(*args):
    if DEBUG:
        print("[debug]", *args)


# -------------------------
# INIT
# -------------------------
def init():
    """Bring up the display and allocate the off-screen canvas."""
    global canvas
    _log("init: begin")
    M5.begin()
    Widgets.setRotation(1)
    Widgets.fillScreen(DEFAULT_BG)
    canvas = M5.Lcd.newCanvas(CANVAS_W, CANVAS_H, CANVAS_DEPTH, True)
    canvas.setFont(Widgets.FONTS.Montserrat12)
    _log("init: complete, canvas", CANVAS_W, "x", CANVAS_H)


# -------------------------
# UPDATE PHASE
# -------------------------
def update_system(new_list):
    """Replace the system (background) objects list."""
    global _system_scene
    _log("update_system: objects =", len(new_list))
    _system_scene = list(new_list)


def update(new_list):
    """Replace the user (foreground) objects list."""
    global _user_scene
    _log("update: objects =", len(new_list))
    _user_scene = list(new_list)


# -------------------------
# RENDER PHASE
# -------------------------
def flatten(scene):
    """Recursively flatten a nested list of drawables into one flat list."""
    result = []
    for item in scene:
        if isinstance(item, list):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result


def _draw_layer(objects, target):
    for obj in objects:
        try:
            obj.draw(target)
        except Exception as e:
            _log("draw failed for", obj, ":", e)


def render(bg=DEFAULT_BG):
    """Clear, draw system then user layers, and push to the physical display."""
    global canvas
    if canvas is None:
        _log("render called before init")
        return

    canvas.fillScreen(bg)
    flat_system = flatten(_system_scene)
    flat_user = flatten(_user_scene)
    _log("render: system =", len(flat_system), "user =", len(flat_user))

    _draw_layer(flat_system, canvas)
    _draw_layer(flat_user, canvas)

    canvas.push(0, 0)


# -------------------------
# DRAWABLES
# -------------------------
class UIObject:
    """Base class for anything that can be drawn onto a canvas."""

    def draw(self, canvas):
        raise NotImplementedError


class Text(UIObject):
    def __init__(self, text, fg, x, y, bg=None):
        _log("Text", repr(text), "@", x, y)
        self.text = text
        self.fg = fg
        self.bg = bg
        self.x = x
        self.y = y

    def draw(self, c):
        c.setCursor(self.x, self.y)
        if self.bg is not None:
            c.setTextColor(self.fg, self.bg)
        else:
            c.setTextColor(self.fg)
        c.print(self.text)


class Rectangle(UIObject):
    def __init__(self, color, x, y, w, h):
        _log("Rectangle", x, y, w, h)
        self.color = color
        self.x = x
        self.y = y
        self.w = w
        self.h = h

    def draw(self, c):
        c.fillRect(self.x, self.y, self.w, self.h, self.color)


class Circle(UIObject):
    def __init__(self, color, x, y, r):
        _log("Circle", x, y, r)
        self.color = color
        self.x = x
        self.y = y
        self.r = r

    def draw(self, c):
        c.fillCircle(self.x, self.y, self.r, self.color)


class Line(UIObject):
    def __init__(self, color, x1, y1, x2, y2):
        _log("Line", x1, y1, x2, y2)
        self.color = color
        self.x1 = x1
        self.y1 = y1
        self.x2 = x2
        self.y2 = y2

    def draw(self, c):
        c.drawLine(self.x1, self.y1, self.x2, self.y2, self.color)


class BorderedRectangle(UIObject):
    def __init__(self, x, y, w, h, border_color, fill_color):
        _log("BorderedRectangle", x, y, w, h)
        self.x = x
        self.y = y
        self.w = w
        self.h = h
        self.border_color = border_color
        self.fill_color = fill_color
        self.border = Rectangle(border_color, x, y, w, h)
        self.fill = Rectangle(fill_color, x + 1, y + 1, w - 2, h - 2)

    def draw(self, c):
        self.fill.draw(c)
        self.border.draw(c)


_log("graphics module ready")