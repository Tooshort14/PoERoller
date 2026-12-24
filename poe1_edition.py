"""Which version this copy is.

full  everything, including the pages that click and type in the game (at the player's own risk).
safe  the same program without any automation: it never presses a key, clicks, moves the mouse or takes a picture of the
      screen. It reads what the player copied, once per key press, and the game's log file. The Safe download replaces
      this file with one line: EDITION = "safe".

POEROLLER_EDITION lets the tests start the full source as the Safe version."""
import os

EDITION = "safe" if os.environ.get("POEROLLER_EDITION", "").lower() == "safe" else "full"
