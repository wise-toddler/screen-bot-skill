#!/usr/bin/env python3
"""Record WDA's MJPEG stream around an action and keep a contact sheet only when the action fails."""

import contextlib
import os
import subprocess
import time

MJPEG_URL = os.environ.get("WDA_MJPEG_URL", "http://127.0.0.1:9100")
RUN_DIR = os.environ.get("SCREEN_BOT_RUN_DIR", ".")


def contact_sheet(mjpeg_path, out_path, fps=2, cols=8, rows=3, width=220):
    """Tile frames of a recording into one image so a whole gesture can be read at a glance."""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "mjpeg", "-i", mjpeg_path, "-vf",
                    f"fps={fps},scale={width}:-1,tile={cols}x{rows}", "-frames:v", "1", out_path], check=True)
    return out_path


@contextlib.contextmanager
def recording(label, keep_always=False):
    """Record while the body runs; on an exception (or keep_always) leave <label>_sheet.jpg in the run folder."""
    os.makedirs(RUN_DIR, exist_ok=True)
    raw = os.path.join(RUN_DIR, f"{label}.mjpeg")
    # curl does the network read: some OS privacy settings block other binaries from the local network
    proc = subprocess.Popen(["curl", "-s", MJPEG_URL, "-o", raw])
    time.sleep(0.5)
    failed = False
    try:
        yield
    except BaseException:
        failed = True
        raise
    finally:
        time.sleep(1.0)
        proc.terminate()
        proc.wait()
        if (failed or keep_always) and os.path.exists(raw) and os.path.getsize(raw) > 0:
            try:
                print("recording:", contact_sheet(raw, os.path.join(RUN_DIR, f"{label}_sheet.jpg")), flush=True)
            except Exception as exc:
                print("contact sheet failed:", exc, flush=True)
        if os.path.exists(raw):
            os.remove(raw)
