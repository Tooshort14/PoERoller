"""Opens what tools/build_linux_mac.py made, the way a player does: unpack, start, look. Each version gets a fresh home folder and has to stay
open for a while without an error. A picture of the screen goes into the folder you name, and with
--log also into the output, as text. A small program packed the same way tells whether they reach the internet. Run: python tools/try_build.py pictures [--log]"""
import base64
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import poe1_system as S

SECS = 25


def print_picture(path):
    small = path[:-4] + ".jpg"
    subprocess.run(["sips", "-Z", "1200", "-s", "format", "jpeg", "-s", "formatOptions", "55", path, "--out", small] if S.MAC else
                   ["convert", path, "-resize", "1200x", "-quality", "60", small], stdout=subprocess.DEVNULL, check=True)
    with open(small, "rb") as f:
        text = base64.b64encode(f.read()).decode()
    print(f"PICTURE {os.path.basename(small)}")
    for i in range(0, len(text), 4000):
        print("PIC " + text[i:i + 4000])


def online():
    """Packs tests/online_check.py (once, on the computer that builds) and runs it."""
    dist, app = os.path.join(ROOT, "dist"), os.path.join(ROOT, "dist", "online_check")
    if not os.path.exists(app):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--name", "online_check", "--paths", ROOT, "--hidden-import", "certifi",
                            "--collect-data", "certifi", "--distpath", dist, "--workpath", tmp, "--specpath", tmp, os.path.join(ROOT, "tests", "online_check.py")],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = subprocess.run([app], stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace")
    print(out, end="")
    return out.rstrip().endswith("with: True")


def main(pictures, log=False):
    os.makedirs(pictures, exist_ok=True)
    mine = []
    env = dict(os.environ)
    if S.LINUX:
        env["DISPLAY"] = ":77"
        env.pop("WAYLAND_DISPLAY", None)
        quiet = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
        mine.append(subprocess.Popen(["Xvfb", ":77", "-screen", "0", "1600x1000x24"], **quiet))
        time.sleep(2)
        mine.append(subprocess.Popen(["openbox"], **quiet))
    bad = [] if online() else ["no internet"]
    for safe in (False, True):
        home = tempfile.mkdtemp(prefix="roe1-try-")
        path = os.path.join(ROOT, "dist", S.asset_name(safe))
        subprocess.run(["ditto", "-x", "-k", path, home] if S.MAC else ["tar", "xzf", path, "-C", home], check=True)
        name = "RollsOfExile1" + ("-Safe" if safe else "")
        app = os.path.join(home, name, name)
        if S.MAC:
            subprocess.run(["codesign", "--verify", "--deep", "--strict", app + ".app"], check=True)
            app = os.path.join(app + ".app", "Contents", "MacOS", name)
        started = time.time()
        p = subprocess.Popen([app], env=dict(env, HOME=home, CFFIXED_USER_HOME=home, XDG_DATA_HOME=os.path.join(home, "data")), cwd=home, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        while p.poll() is None and time.time() - started < SECS:
            time.sleep(0.5)
        alive = p.poll() is None
        shot = os.path.join(pictures, f"{S.asset_name(safe).split('.')[0]}.png")
        subprocess.run(["screencapture", "-x", shot] if S.MAC else ["import", "-window", "root", shot], env=env)
        p.terminate()
        try:
            out = p.communicate(timeout=10)[0].decode("utf-8", "replace")
        except subprocess.TimeoutExpired:
            p.kill()
            out = p.communicate()[0].decode("utf-8", "replace")
        files = [f for f in glob.glob(os.path.join(home, "**", "*"), recursive=True) if "RollsOfExile1" + os.sep in f and os.path.isfile(f) and ".app" not in f]
        crash = [f for f in files if "crash" in os.path.basename(f).lower()]
        print(f"{name}: {'open after' if alive else 'CLOSED after'} {time.time() - started:.0f} s; its files: {sorted(os.path.relpath(f, home) for f in files)}")
        for f in crash:
            print(open(f, encoding="utf-8", errors="replace").read()[-3000:])
        if out.strip():
            print(out[-2000:])
        if log:
            print_picture(shot)
        if not alive or crash:
            bad.append(name)
        shutil.rmtree(home, ignore_errors=True)
    for m in reversed(mine):
        m.terminate()
    if bad:
        sys.exit(f"Not right: {bad}")


if __name__ == "__main__":
    main(next((x for x in sys.argv[1:] if x != "--log"), "pictures"), "--log" in sys.argv)
