#!/bin/bash
# Install Mates on the MPC at 192.168.1.155 with the SDK's mpc_remote.py.
# It only writes inside the drive's "VST2 Plugins" folder. Your password is asked for
# here and never saved. It replaces the older "ModularConcepts - VST - Mates" if the MPC has it
# (the earlier prototype, "leighty - VST - Mates", is a separate plugin and stays).
#
# Your Plaits Palette builds: put the configurations Palette saves (Save configuration,
# .plaits-palette.json files) in this folder's "palette" folder. They are copied into the
# plugin's Palette folder on the MPC (listed as WITH MATES in Mates' Builds panel); a new
# Mates starts on stock Plaits, built in. You don't need this script for a new build: Mates also finds
# builds in a "Plaits Palette" folder at the top of any of the MPC's drives (press Reload).
MPC_IP="192.168.1.155"
SDK="$HOME/Documents/mpc-plugin-builder-sdk-main"
HERE="$(cd "$(dirname "$0")" && pwd)"
# The built plugin folder (not the project: on a Mac the project's vst/ folder looks like VST/ to the tool).
PLUGIN="$HERE/build/ModConcepts - VST - Mates"
cd "$SDK" || { echo "SDK not found at $SDK"; read -r -p "Press Return to close." _; exit 1; }
[ -f "$PLUGIN/plugin.json" ] || { echo "Mates is not built yet: run ./build.sh in $HERE first."; read -r -p "Press Return to close." _; exit 1; }

# The Palette build(s), into the plugin folder.
rm -rf "$PLUGIN/Palette"
mkdir -p "$PLUGIN/Palette"
found=0
for f in "$HERE"/palette/*.plaits-palette.json; do
  [ -f "$f" ] || continue
  cp "$f" "$PLUGIN/Palette/"
  found=1
done
if [ $found -eq 0 ]; then
  echo "No .plaits-palette.json in $HERE/palette: Mates will play the build it was made with."
else
  # Which slots use engines Mates does not have (they stay silent).
  python3 - "$HERE" <<'PY'
import glob, json, os, re, sys
here = sys.argv[1]
src = open(os.path.join(here, "src", "palette", "palette_config.cc")).read()
known = set()
for a, b in re.findall(r'\{"([^"]*)", (NULL|"[^"]*"), "[^"]*"\}', src):
    known.add(a)
    if b != "NULL":
        known.add(b.strip('"'))
for a, b in re.findall(r'\{"([^"]*)", "([^"]*)"\}', src):   # more names Palette uses
    known.add(a)
files = sorted(glob.glob(os.path.join(here, "palette", "*.plaits-palette.json")))
for f in files:
    try:
        cfg = json.load(open(f))
        slots = cfg["recipe"]["slots"]
    except Exception as e:
        print("%s does not read as a Plaits Palette configuration (%s)." % (os.path.basename(f), e))
        continue
    print('Palette build "%s" (%s): %d slots.' % (cfg.get("name", "?"), os.path.basename(f), len(slots)))
    missing = [(i, s.get("engine", "?")) for i, s in enumerate(slots) if s and s.get("engine") not in known]
    for i, e in missing:
        print("  Slot %s%d: %s is not an engine Mates has. It will be silent." % ("GRAB"[i // 8], i % 8 + 1, e))
    if not missing:
        print("  Mates has every engine in it.")
PY
fi
echo

read -r -s -p "MPC password (press Return if it has none): " pw; echo
export MPC_SSH_PASSWORD="$pw"
# Mates was "ModularConcepts - VST - Mates" before the ModConcepts name: take that one off, so
# the MPC does not list two Mates (it asks first; nothing happens if it is not there).
if python3 tools/mpc_remote.py "$MPC_IP" list 2>/dev/null | grep -q "ModularConcepts - VST - Mates"; then
  echo "The MPC has the old ModularConcepts Mates. Replacing it with ModConcepts Mates."
  python3 tools/mpc_remote.py "$MPC_IP" remove "ModularConcepts - VST - Mates"
fi
python3 tools/mpc_remote.py "$MPC_IP" update "$PLUGIN" --yes 2>/dev/null || python3 tools/mpc_remote.py "$MPC_IP" add "$PLUGIN"
status=$?
echo
if [ $status -eq 0 ]; then
  echo "The MPC only finds new plugins when its app starts (Mates finds new builds with its Reload button)."
  read -r -p "Restart the MPC app now? Save your project on the MPC first: unsaved work is lost. [y/N] " a
  case "$a" in y|Y) python3 tools/mpc_remote.py "$MPC_IP" restart --yes ;; *) echo "Not restarted. Power the MPC off and on when you are ready." ;; esac
fi
unset MPC_SSH_PASSWORD pw
read -r -p "Done. Press Return to close." _
