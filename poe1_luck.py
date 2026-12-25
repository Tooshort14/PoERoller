"""
Craft luck card (no window): how lucky a finished craft was compared with the estimate, as a short card the player can paste on Discord.

At a chance p per try, (1 - p) ** n of all crafters need more than n tries. The chance rests on the app's roll weights, which are
community estimates (the game hides the real ones), so every figure is labelled an estimate. Nothing here touches the game.
"""

APP_LINE = "Rolls of Exile 1 \u00b7 github.com/Tooshort14/PoERoller"


def shares(p, n):
    """(share of crafters who need more than n tries, share who need fewer) at a chance p per try; None without an estimate."""
    if not p or not 0 < p < 1 or not n or n < 1:
        return None
    return (1 - p) ** n, 1 - (1 - p) ** (n - 1)


def luck_text(p, n):
    """(lucky?, "luckier than 82% of crafts like it"), or None without an estimate."""
    got = shares(p, n)
    if not got:
        return None
    more, fewer = got
    if max(more, fewer) < 0.005:                       # it nearly always works at the first try: no luck in that
        return None
    if more >= fewer:
        return True, f"luckier than {min(99, round(more * 100))}% of crafts like it"
    return False, f"unluckier than {min(99, round(fewer * 100))}% of crafts like it"


def card(title, headline, sub="", p=None, n=0):
    """The card's content: what was crafted, the result line, the estimate line, and the luck (if there is an estimate)."""
    luck = luck_text(p, n)
    return {"title": title, "headline": headline, "sub": sub, "good": bool(luck and luck[0]),
            "luck": f"{luck[1][0].upper()}{luck[1][1:]} (estimate)" if luck else ""}


def discord_text(c):
    """The card as a few lines to paste on Discord."""
    lines = [f"**{c['headline']}**" + (f"  \u00b7  {c['title']}" if c.get("title") else "")]
    lines += [x for x in (c.get("luck"), c.get("sub")) if x]
    return "\n".join(lines + [f"-# {APP_LINE}"])
