# iPhone home screen (SpringBoard) over WebDriverAgent

From one home-screen reorganisation run (about 130 icons, WDA over Wi-Fi, a recent iOS on a large phone). Each rule was learned from a failure or a measurement in that run. Coordinates and timings are what that device needed; measure your own.

Helpers that implement these rules are in `iphone-scripts/`: `wda.py` (stdlib client, `WDA_URL`), `springboard.py` (guarded unit actions, geometry from `SB_*` env vars) and `rec.py` (record the MJPEG stream, keep a contact sheet on failure). They were extracted from the run's working code and cleaned, but the cleaned versions have not been re-run on a device. Run each device-facing function once on yours before relying on it.

## Reading state

1. **Read the page indicator, do not infer the page from what is on it.** `XCUIElementTypePageIndicator` has the value `Page X of Y`. About 1 s.
   - Today view reads `Page 0 of Y`.
   - App Library reads `Page Y+1 of Y`.
   - While a folder is open, the indicator reports the folder's own pages. Close the folder before trusting it.
   - In edit mode `Y` includes the blank page iOS adds at the end.
2. **Find icons with a predicate, not a tree dump.** `type == 'XCUIElementTypeIcon' AND name == '<name>'` plus `/rect` takes under a second. `/source` on SpringBoard took about 9 s because it lists every installed app, on or off screen.
3. **Off-screen matches come back with a zero-size rect.** Filter on `width > 0` and `0 <= x < screen width`.
4. **Some icon names start with an invisible U+200E.** Match both `name` and `‎` + `name`.
5. **Widgets are icons too, with the app's name.** A widget and its app both match the same name. Tell them apart by position or size before you press.
6. **`/wda/homescreen` leaves an app but does not change the home page.** It will not take you to page 1, and it can be ignored while the owner is actively in an app.
7. **Check the frontmost app before every action.** `/wda/activeAppInfo` is a 10 ms call and catches the stray tap that opened Settings or a notification that opened an app.

## Gestures

8. **Page swipes: use `pressAndDragWithVelocity` with a 10 ms press.** A slower drag lifts an icon instead.
9. **Swipe from an empty strip**, the gap between the last icon row and the dock. Repeated swipes inside the Today view land on widgets and can open apps.
10. **Never overshoot into the Today view to "reset" navigation.** Go forward into the App Library and count back, or step with the indicator.
11. **Lift icons from edit mode, never from normal mode.** In normal mode a 900 ms press can open the context menu instead of lifting; the finger then slides across menu items and a release over one would trigger it. In edit mode a 350 ms press lifts and no menu exists.
12. **Enter edit mode by long-pressing wallpaper you know is empty, then assert the Done button.** First assert the indicator shows a home page: in the Today view the same point is a widget.
13. **Before any drag, assert no context menu is open** (`Remove App` or `Remove Widget` button present means one is).
14. **Multi-segment drags need W3C `/actions`.** One pointer sequence: down, pause, move, pause, move, up. The call blocks until the gesture ends, so nothing can be read mid-gesture.
15. **Edges flip pages almost at once.** About 1.5 s of hover at the screen edge turns one page. Four seconds turned two and ended in the App Library, where a drop silently cancels and the icon leaves the home screen.
16. **Do not drop near the screen edge.** A dock drop 15 pt from the edge did not register; 55 pt in worked.
17. **Approach a target cell through a gap.** Come in from below-right (or below-left near the right edge). A path that crosses or pauses over another icon merges into a folder.
18. **Only drop on a cell that is empty even if the previous step failed.** If a page flip did not happen, the same coordinates belong to an occupied cell on the wrong page.

## Layout behaviour

19. **Drops are free-placed.** An icon stays in the cell where it was dropped; iOS no longer packs to the top-left.
20. **Removal reflow is inconsistent.** A page with widgets closed the gap; a page without widgets left a hole. After any removal read positions again and compact the page if contiguity matters.
21. **Icon on icon makes a folder; icon on folder adds to it.** iOS names the folder from the apps' categories, or just "Folder". Rename through the folder's long-press menu > Rename, then set the single text field.
22. **A folder with one app left does not dissolve** until that app is carried to another page or removed.
23. **"Remove App" > "Remove from Home Screen" is tap-only and reliable** for icons, dock icons and folders ("Remove Folder"). Widgets use "Remove Widget" > "Remove". Assert the exact button label and tap nothing else: the same dialog offers "Delete App".
24. **Hiding pages is reversible and tap-only.** Edit mode > tap the page dots > tap the tick under a thumbnail > Done. The "−" badge on a thumbnail deletes the page; never tap it. The first hide shows a one-time dialog and switches new downloads to App Library only. Tell the owner.

## App Library

25. **A hidden page's apps do not offer "Add to Home Screen".** Drag them out of App Library search instead.
26. **Dragging out of App Library search: 750 ms press, then move.** 550 ms was flaky and 1100 ms opened the menu.
27. **The dragged icon lands on the last home page.** To target another page, hide the pages after it for the duration, or carry the icon one page with a short edge hover.
28. **The screen often stays on the search view after a successful drop.** Verify on the home page itself, never on whatever is on screen.
29. **An app that is already on a page, visible or hidden, gets a second icon when dragged out.** A blind retry therefore makes duplicates. Remove the old copy afterwards with the tap-only menu.
30. **Take the search result at the left edge.** The category pods behind the result list can match the same name.

## Tooling

31. **WDA streams MJPEG on port 9100, independent of the command channel.** Record it around a gesture and tile the frames into a contact sheet to see what a failed drag really did.
32. **Fetch the stream with `curl`.** OS local-network privacy can block other binaries from reaching the phone.
33. **Free-account signing lasts 7 days.** Check the last re-sign date before assuming a rebuild is needed.
34. **Stop the on-device runner when done.** Killing only the host process leaves the port open on the network.
35. **Per-device usage data may already be on the paired computer.** Look for synced Screen Time or app-focus records before guessing which apps matter, and read the phone's own Battery usage (per app, per day) as a cross-check.
