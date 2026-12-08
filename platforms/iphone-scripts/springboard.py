#!/usr/bin/env python3
"""Guarded iOS home-screen (SpringBoard) unit actions over WDA: every action checks its own result and raises instead of retrying."""

import os
import re
import time

import wda

SPRINGBOARD = "com.apple.springboard"
# Screen geometry in WDA points; override per device with env vars (measure once from a screenshot).
WIDTH = int(os.environ.get("SB_WIDTH", "440"))
SWIPE_Y = int(os.environ.get("SB_SWIPE_Y", "745"))        # empty strip between the last icon row and the dock
DOTS = (WIDTH // 2, int(os.environ.get("SB_DOTS_Y", "776")))  # page dots / Search pill
DONE = (int(os.environ.get("SB_DONE_X", "361")), int(os.environ.get("SB_DONE_Y", "33")))  # Done button in edit mode
LIB_SEARCH = (WIDTH // 2, int(os.environ.get("SB_LIB_SEARCH_Y", "118")))  # App Library search field
DOCK_Y = int(os.environ.get("SB_DOCK_Y", "800"))           # icons with a centre below this are in the dock
TOL = int(os.environ.get("SB_TOL", "30"))


def log(*parts):
    """Timestamped progress line."""
    print(time.strftime("%H:%M:%S"), *parts, flush=True)


def guard():
    """Assert the home screen is frontmost, so a notification or stray tap that opened an app stops the run."""
    app = wda.foreground()
    assert app == SPRINGBOARD, f"foreground is {app}, not the home screen"


def page():
    """(current, total) from the page indicator; current is 0 in the Today view and total+1 in the App Library; None if absent."""
    elements = wda.find("type == 'XCUIElementTypePageIndicator'")
    if not elements:
        return None
    match = re.match(r"Page (\d+) of (\d+)", wda.attr(elements[0], "value") or "")
    return (int(match.group(1)), int(match.group(2))) if match else None


def on_home_page():
    """True when the indicator shows a real home page (not Today view, App Library, an open folder's pages or an app)."""
    p = page()
    return bool(p) and 1 <= p[0] <= p[1]


def goto(n):
    """Swipe to home page n by reading the indicator after every swipe; asserts arrival."""
    guard()
    for _ in range(40):
        p = page()
        assert p, "no page indicator"
        if p[0] == n:
            return p
        if p[0] < n:
            wda.flick(WIDTH - 40, SWIPE_Y, 60, SWIPE_Y)
        else:
            wda.flick(60, SWIPE_Y, WIDTH - 40, SWIPE_Y)
        time.sleep(1.2)
    raise AssertionError(f"could not reach page {n}; indicator {page()}")


def where(name):
    """Centres of on-screen icons with this exact name (a leading U+200E in the stored name is tolerated)."""
    q = wda.quote(name)
    out = []
    for element in wda.find(f"type == 'XCUIElementTypeIcon' AND (name == '{q}' OR name == '‎{q}')"):
        point = wda.centre(element)
        if point and 0 <= point[0] < WIDTH:
            out.append(point)
    return out


def icon_list():
    """[(name, cx, cy)] of visible non-dock icons in reading order, duplicates kept (full dump: slow, use at batch ends)."""
    out = []
    for a in wda.source_tags("Icon"):
        x, y, w, h = (int(a[k]) for k in ("x", "y", "width", "height"))
        if a.get("visible") == "true" and w > 0 and 0 <= x < WIDTH and y + h // 2 < DOCK_Y:
            out.append((a["name"].strip("‎"), x + w // 2, y + h // 2))
    return sorted(out, key=lambda t: (round(t[2] / 50), t[1]))


def near(point, target, tol=TOL):
    """True when two points are within the tolerance on both axes."""
    return abs(point[0] - target[0]) <= tol and abs(point[1] - target[1]) <= tol


def same_places(before, after, tol=12):
    """Assert every icon of `before` is still at its spot in `after` (catches reflow, merges into folders, vanished icons)."""
    spots = {}
    for name, x, y in after:
        spots.setdefault(name, []).append((x, y))
    for name, x, y in before:
        assert any(near((x, y), p, tol) for p in spots.get(name, [])), f"{name} moved or vanished: was {(x, y)}, now {spots.get(name)}"


def edit_mode(empty_spot):
    """Enter edit (jiggle) mode by long-pressing a spot the caller knows is empty wallpaper; asserts the Done button."""
    guard()
    assert on_home_page(), f"not on a home page (indicator {page()}); the same spot may be a widget elsewhere"
    assert not wda.button("Remove App") and not wda.button("Remove Widget"), "a context menu is open; refusing to press"
    if not wda.button("Done"):
        wda.long_press(empty_spot[0], empty_spot[1], 1300)
        time.sleep(1.2)
    assert wda.button("Done"), "could not enter edit mode"


def leave_edit_mode():
    """Tap Done if edit mode is on."""
    if wda.button("Done"):
        wda.tap(*DONE)
        time.sleep(1.0)


def remove_from_home(name, ymin, ymax):
    """Send one icon (or dock icon) to the App Library through its menu; never taps Delete; asserts it is gone."""
    guard()
    hits = [p for p in where(name) if ymin <= p[1] <= ymax]
    assert len(hits) == 1, f"{name}: expected 1 icon in y {ymin}-{ymax}, got {hits}"
    wda.long_press(hits[0][0], hits[0][1] - 12, 900)
    time.sleep(1.2)
    b = wda.button("Remove App")
    assert b, f"{name}: no 'Remove App' in the menu"
    wda.tap(*b)
    time.sleep(1.2)
    b = wda.button("Remove from Home Screen")
    assert b, f"{name}: no 'Remove from Home Screen' button; nothing else is tapped"
    wda.tap(*b)
    time.sleep(1.5)
    left = [p for p in where(name) if ymin <= p[1] <= ymax]
    assert not left, f"{name} still there: {left}"
    log("PASS remove", name)


def move_icon(name, target, empty_spot, via=None, ymin=0, ymax=None):
    """Drag one icon on the current page to an empty cell or the dock, from edit mode; asserts where it landed."""
    ymax = DOCK_Y if ymax is None else ymax
    hits = [p for p in where(name) if ymin <= p[1] <= ymax]
    assert len(hits) == 1, f"{name}: expected 1 icon, got {hits}"
    start_page = page()
    x, y = hits[0]
    via = via or (target[0] + 50, target[1] + 54)   # come in through the gap below-right, never across another icon
    edit_mode(empty_spot)
    wda.gesture([("move", x, y, 0), ("down",), ("pause", 350), ("move", x + 15, y + 25, 300),
                 ("move", via[0], via[1], 700), ("pause", 300), ("move", target[0], target[1], 500),
                 ("pause", 1200), ("up",)])
    time.sleep(1.5)
    leave_edit_mode()
    guard()
    assert page() == start_page, f"page changed during the move: {start_page} -> {page()}"
    now = where(name)
    assert len(now) == 1 and near(now[0], target), f"{name}: wanted {target}, got {now}"
    log("PASS move", name, "->", target)
    return now[0]


def to_app_library():
    """Swipe forward until the indicator reads total+1 (the App Library); asserts arrival."""
    guard()
    for _ in range(40):
        p = page()
        assert p, "no page indicator"
        if p[0] == p[1] + 1:
            return p
        wda.flick(WIDTH - 40, SWIPE_Y, 60, SWIPE_Y)
        time.sleep(0.8)
    raise AssertionError(f"could not reach the App Library; indicator {page()}")


def library_result(name):
    """Open App Library search, type the name and return the centre of the single exact result; LookupError if not exactly one."""
    to_app_library()
    wda.tap(*LIB_SEARCH)
    time.sleep(1.5)
    assert wda.button("Cancel"), "App Library search did not open"
    wda.type_keys(name)
    time.sleep(1.5)
    hits = [p for p in where(name) if p[0] < 70]   # list rows sit at the left edge; pods behind the list do not
    if len(hits) != 1:
        wda.tap(*wda.button("Cancel"))
        time.sleep(1.2)
        raise LookupError(f"{name}: expected 1 exact search result, got {hits}")
    return hits[0]


def pull_from_library(name, cell, onto=False, via=None):
    """Drag an app out of App Library search to `cell` on the LAST home page; with onto=True it must merge into the icon/folder there."""
    total = page()[1] if page() else None
    before = None
    if onto:
        goto(total)
        before = icon_list()
    x, y = library_result(name)
    y -= 12
    via = via or (cell[0] + 50, cell[1] + 54)
    wda.gesture([("move", x, y, 0), ("down",), ("pause", 750), ("move", x + 6, y + 8, 150), ("move", x + 30, y + 40, 300),
                 ("move", x + 100, y + 200, 600), ("pause", 2000), ("move", WIDTH // 2, SWIPE_Y + 15, 600), ("pause", 600),
                 ("move", via[0], via[1], 700), ("move", cell[0], cell[1], 500), ("pause", 1500 if onto else 1200), ("up",)])
    time.sleep(2)
    # the screen often stays on the search view although the icon was placed: close it, then verify on the page itself
    if wda.button("Cancel"):
        wda.tap(*wda.button("Cancel"))
        time.sleep(1.2)
        wda.flick(60, SWIPE_Y, WIDTH - 40, SWIPE_Y)
        time.sleep(1.2)
    else:
        leave_edit_mode()
    guard()
    assert page() == (total, total), f"expected the last page {(total, total)}, indicator {page()}"
    got = where(name)
    if onto:
        assert not got, f"{name} is loose on the page at {got}, not merged"
        after = icon_list()
        assert len(after) == len(before), f"icon count changed: {len(before)} -> {len(after)}"
        same_places([t for t in before if not near((t[1], t[2]), cell)], after)
    else:
        assert len(got) == 1 and near(got[0], cell), f"{name}: wanted exactly one at {cell}, got {got}"
    log("PASS pull", name, "onto" if onto else "->", cell)


def toggle_pages(editor_numbers, expect_total, empty_spot, tick_dy=95):
    """Hide or show home pages in the page editor by their editor number; asserts the visible page count afterwards."""
    edit_mode(empty_spot)
    wda.tap(*DOTS)
    time.sleep(1.8)
    spots = {}
    for a in wda.source_tags("Other"):
        if a.get("label", "").startswith("Page ") and a.get("visible") == "true":
            spots[a["label"]] = (int(a["x"]) + int(a["width"]) // 2, int(a["y"]) + int(a["height"]) // 2)
    for n in editor_numbers:
        assert f"Page {n}" in spots, f"no thumbnail 'Page {n}' in the editor: {sorted(spots)}"
        wda.tap(spots[f"Page {n}"][0], spots[f"Page {n}"][1] + tick_dy)   # the tick circle sits under the thumbnail
        time.sleep(0.7)
    wda.tap(*DONE)
    time.sleep(1.2)
    leave_edit_mode()
    p = page()
    assert p and p[1] == expect_total, f"expected {expect_total} visible pages, indicator {p}"
    log("PASS pages toggled", editor_numbers, "->", p)
    return p


def wait_until_idle(checks=2, every=10, timeout=1200):
    """Block until the home screen has been frontmost for several checks in a row, so the owner is not using the phone."""
    seen, deadline = 0, time.time() + timeout
    while time.time() < deadline:
        seen = seen + 1 if wda.foreground() == SPRINGBOARD else 0
        if seen >= checks:
            return True
        time.sleep(every)
    raise TimeoutError("the phone never sat idle on the home screen")
