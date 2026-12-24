# The pretend game of test_system.py: a real window that takes real clicks and copies items to the real clipboard, as Path of Exile does. An orb
# stack is at 200, 300 and a map at 700, 400. It writes what happened to the file it is told: python tests/pretend_game.py <file>
import json
import os
import sys
import tkinter as tk

notes = sys.argv[1]
root = tk.Tk(className="steam_app_238960")
root.title("Path of Exile")
root.geometry("900x700+0+40")
c = tk.Canvas(root, bg="#102030", width=900, height=700, highlightthickness=0)
c.pack()
c.create_rectangle(180, 280, 220, 320, fill="#aa8833")
c.create_rectangle(680, 380, 720, 420, fill="#3355aa")
st = {"orbs": 200, "used": 0, "lifted": 0, "hand": False, "clicks": 0, "copies": 0, "item": 0, "keys": 0}


def note():
    st["at"] = root.winfo_rootx(), root.winfo_rooty()
    with open(notes + ".new", "w", encoding="utf-8") as f:
        json.dump(st, f)
    os.replace(notes + ".new", notes)


def where():
    x, y = root.winfo_pointerx() - root.winfo_rootx(), root.winfo_pointery() - root.winfo_rooty()
    return "orb" if abs(x - 200) < 20 and abs(y - 300) < 20 else "map" if abs(x - 700) < 20 and abs(y - 400) < 20 else ""


def left(e):
    st["clicks"] += 1
    if where() and st["hand"]:
        st.update(hand=bool(e.state & 1), used=st["used"] + 1, orbs=st["orbs"] - 1, item=st["item"] + 1)
    elif where():
        st["lifted"] += 1                      # a click without an orb picks the item up: the thing that must never happen
    note()


def right(e):
    st["clicks"] += 1
    st["hand"] = where() == "orb"
    note()


def copy(e):
    st["copies"] += 1
    w = where()
    if w:
        root.clipboard_clear()
        root.clipboard_append(f"Item Class: Stackable Currency\r\nRarity: Currency\r\nChaos Orb\r\n--------\r\nStack Size: {st['orbs']}/20\r\n--------\r\n" if w == "orb" else
                              f"Item Class: Maps\r\nRarity: Rare\r\nDread {st['item']}\r\nCrypt Map\r\n--------\r\nRoll number {st['item']} — é\r\n--------\r\n")
    note()


c.bind("<ButtonPress-1>", left)
c.bind("<ButtonPress-3>", right)
c.bind("<ButtonPress-2>", right)                    # the right button on a Mac
for keys in ("<Control-c>", "<Control-C>", "<Control-Alt-c>", "<Control-Alt-C>"):
    root.bind(keys, copy)
for side in "LR":                              # with Shift the orb stays in the hand until it goes up
    root.bind(f"<KeyRelease-Shift_{side}>", lambda e: (st.update(hand=False), note()))
root.bind("<Key>", lambda e: st.update(keys=st["keys"] + 1), add="+")
root.after(500, note)
root.after(400000, root.destroy)
root.mainloop()
