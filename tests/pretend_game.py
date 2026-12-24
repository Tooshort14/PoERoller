# The pretend game of test_system.py: a real window that takes real clicks and copies items to the real clipboard, as Path of Exile does. An orb
# stack is at 200, 300 and a map at 700, 400; with the orb stack at 200, 500 it is Alterations on a ring at 700, 600. It writes what happened to the file it is told: python tests/pretend_game.py <file>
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
c.create_rectangle(180, 480, 220, 520, fill="#5588cc")
c.create_rectangle(680, 580, 720, 620, fill="#cc4444")
st = {"orbs": 200, "used": 0, "lifted": 0, "hand": False, "clicks": 0, "copies": 0, "item": 0, "keys": 0, "ring": 0, "alts": 200, "wrong": 0, "in_hand": ""}


def note():
    st["at"] = root.winfo_rootx(), root.winfo_rooty()
    with open(notes + ".new", "w", encoding="utf-8") as f:
        json.dump(st, f)
    os.replace(notes + ".new", notes)


def where():
    x, y = root.winfo_pointerx() - root.winfo_rootx(), root.winfo_pointery() - root.winfo_rooty()
    for name, (a, b) in {"orb": (200, 300), "map": (700, 400), "alt": (200, 500), "ring": (700, 600)}.items():
        if abs(x - a) < 20 and abs(y - b) < 20:
            return name
    return ""


def left(e):
    st["clicks"] += 1
    w = where()
    if st["hand"] and (w, st["in_hand"]) == ("map", "orb"):
        st.update(hand=bool(e.state & 1), used=st["used"] + 1, orbs=st["orbs"] - 1, item=st["item"] + 1)
    elif st["hand"] and (w, st["in_hand"]) == ("ring", "alt"):
        st.update(hand=bool(e.state & 1), used=st["used"] + 1, alts=st["alts"] - 1, ring=st["ring"] + 1)
    elif st["hand"]:
        st.update(hand=False, wrong=st["wrong"] + 1)
    elif w:
        st["lifted"] += 1                      # a click without an orb picks the item up: the thing that must never happen
    note()


def right(e):
    st["clicks"] += 1
    st.update(hand=where() in ("orb", "alt"), in_hand=where())
    note()


def copy(e, alt=False):
    """Ctrl+C, or Ctrl+Alt+C: only that one names the modifiers."""
    st["copies"] += 1
    stack = "Item Class: Stackable Currency\r\nRarity: Currency\r\n{}\r\n--------\r\nStack Size: {}/20\r\n--------\r\n"
    head = '{ Prefix Modifier "Healthy" (Tier: 7) \u2014 Life }\r\n' if alt else ""
    text = {"orb": stack.format("Chaos Orb", st["orbs"]), "alt": stack.format("Orb of Alteration", st["alts"]),
            "map": f"Item Class: Maps\r\nRarity: Rare\r\nDread {st['item']}\r\nCrypt Map\r\n--------\r\nRoll number {st['item']} \u2014 \u00e9\r\n--------\r\n",
            "ring": f"Item Class: Rings\r\nRarity: Magic\r\nHealthy Ruby Ring\r\n--------\r\nItem Level: 84\r\n--------\r\n{head}+{10 + st['ring']}(10-39) to maximum Life\r\n"}.get(where())
    if text:
        root.clipboard_clear()
        root.clipboard_append(text)
    note()


c.bind("<ButtonPress-1>", left)
c.bind("<ButtonPress-3>", right)
c.bind("<ButtonPress-2>", right)                    # the right button on a Mac
for keys in ("<Control-c>", "<Control-C>"):
    root.bind(keys, copy)
for keys in ("<Control-Alt-c>", "<Control-Alt-C>") + (("<Control-Option-Key>",) if sys.platform == "darwin" else ()):      # a Mac makes another letter of Alt + C
    root.bind(keys, lambda e: copy(e, alt=True))
for side in "LR":                              # with Shift the orb stays in the hand until it goes up
    root.bind(f"<KeyRelease-Shift_{side}>", lambda e: (st.update(hand=False), note()))
root.bind("<Key>", lambda e: st.update(keys=st["keys"] + 1), add="+")
root.after(500, note)
root.after(400000, root.destroy)
root.mainloop()
