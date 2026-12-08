#!/usr/bin/env python3
"""Minimal stdlib WebDriverAgent client; base URL comes from WDA_URL (default http://127.0.0.1:8100)."""

import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

BASE = os.environ.get("WDA_URL", "http://127.0.0.1:8100").rstrip("/")
TIMEOUT = float(os.environ.get("WDA_TIMEOUT", "60"))
ELEMENT_KEY = "element-6066-11e4-a52e-4f735466cecf"
_SESSION = None


def req(method, path, body=None, timeout=TIMEOUT):
    """Send one JSON request to WDA and return the decoded `value` field; raises RuntimeError on a WDA error."""
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        payload = json.loads(exc.read().decode())
        raise RuntimeError(f"{method} {path} -> {str(payload.get('value', payload))[:300]}") from None
    return payload.get("value", payload)


def session():
    """Return a cached WDA session id, creating one if needed."""
    global _SESSION
    if not _SESSION:
        _SESSION = req("POST", "/session", {"capabilities": {"alwaysMatch": {}}})["sessionId"]
    return _SESSION


def s(path):
    """Prefix a path with the current session."""
    return f"/session/{session()}{path}"


def foreground():
    """Bundle id of the frontmost app."""
    return req("GET", "/wda/activeAppInfo")["bundleId"]


def screenshot(path):
    """Save a PNG screenshot and return its path."""
    with open(path, "wb") as fh:
        fh.write(base64.b64decode(req("GET", "/screenshot")))
    return path


def tap(x, y):
    """Tap a point given in WDA points."""
    return req("POST", s("/wda/tap"), {"x": x, "y": y})


def flick(x1, y1, x2, y2, velocity=2500):
    """Fast swipe that never lifts an icon (10 ms press), for paging and dismissing."""
    return req("POST", s("/wda/pressAndDragWithVelocity"), {
        "fromX": x1, "fromY": y1, "toX": x2, "toY": y2, "pressDuration": 0.01, "holdDuration": 0, "velocity": velocity})


def gesture(steps):
    """Run one W3C touch sequence; steps are ("down",), ("up",), ("pause", ms) or ("move", x, y, ms)."""
    acts = []
    for step in steps:
        kind = step[0]
        if kind == "down":
            acts.append({"type": "pointerDown", "button": 0})
        elif kind == "up":
            acts.append({"type": "pointerUp", "button": 0})
        elif kind == "pause":
            acts.append({"type": "pause", "duration": step[1]})
        elif kind == "move":
            acts.append({"type": "pointerMove", "x": step[1], "y": step[2], "duration": step[3], "origin": "viewport"})
        else:
            raise ValueError(f"unknown step {step!r}")
    body = {"actions": [{"type": "pointer", "id": "finger1", "parameters": {"pointerType": "touch"}, "actions": acts}]}
    return req("POST", s("/actions"), body, timeout=180)


def long_press(x, y, ms=1000):
    """Press a point without moving."""
    return gesture([("move", x, y, 0), ("down",), ("pause", ms), ("up",)])


def find(predicate):
    """Element ids matching an NSPredicate string (fast; avoids dumping the whole tree)."""
    got = req("POST", s("/elements"), {"using": "predicate string", "value": predicate})
    return [e.get(ELEMENT_KEY) or e["ELEMENT"] for e in got]


def rect(element):
    """Rect dict of an element."""
    return req("GET", s(f"/element/{element}/rect"))


def attr(element, name):
    """One attribute of an element."""
    return req("GET", s(f"/element/{element}/attribute/{name}"))


def centre(element):
    """Centre of an element, or None when it has no size (off screen)."""
    r = rect(element)
    return (r["x"] + r["width"] // 2, r["y"] + r["height"] // 2) if r["width"] > 0 else None


def quote(text):
    """Escape a string for use inside a single-quoted predicate literal."""
    return text.replace("\\", "\\\\").replace("'", "\\'")


def button(label):
    """Centre of the visible button with exactly this label, or None."""
    for element in find(f"type == 'XCUIElementTypeButton' AND label == '{quote(label)}'"):
        point = centre(element)
        if point:
            return point
    return None


def type_keys(text):
    """Type into whatever has keyboard focus."""
    return req("POST", s("/wda/keys"), {"value": list(text)})


def source_tags(kind):
    """Attribute dicts of every element of one XCUIElementType in the full tree (slow: seconds on the home screen)."""
    out = []
    for tag in re.findall(rf"<XCUIElementType{kind} ([^>]*)>", req("GET", s("/source"))):
        out.append(dict(re.findall(r'(\w+)="([^"]*)"', tag)))
    return out


def wait_ready(timeout=120):
    """Block until /status answers; raises on timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return req("GET", "/status", timeout=5)
        except Exception:
            time.sleep(1)
    raise RuntimeError(f"WDA not reachable at {BASE} after {timeout}s")
