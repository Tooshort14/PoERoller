"""Opens what tools/build_linux_mac.py made, the way a player does: unpack, start, look. Each version gets a fresh home folder and has to stay
open for a while without an error; a picture of the screen goes into the folder you name. Run: python tools/try_build.py pictures"""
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


def main(pictures):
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
    bad = []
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
        if not alive or crash:
            bad.append(name)
        shutil.rmtree(home, ignore_errors=True)
    for m in reversed(mine):
        m.terminate()
    if bad:
        sys.exit(f"Not right: {bad}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "pictures")
