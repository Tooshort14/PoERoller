#!/bin/sh
# Writes page.md, the text of the download page, for the files in the folder $1, and says for which systems it is: without the lines about
# Macs when their files aren't there.
if [ -e "$1/RollsOfExile1-Mac-AppleChip.zip" ] && [ -e "$1/RollsOfExile1-Mac-Intel.zip" ]; then
  cp tools/linux_mac_page.md page.md
  echo "Linux and Mac"
else
  sed -e '/^| Mac with/d' -e '/^On a Mac/,/^$/d' -e 's/ and Mac\././' -e 's/ or a Mac yet/ yet/' tools/linux_mac_page.md > page.md
  echo "Linux"
fi
