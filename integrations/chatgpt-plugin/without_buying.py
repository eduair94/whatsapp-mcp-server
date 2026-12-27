"""Removes the buying part from a copy of the skill: without_buying.py <skill folder>

The part is scripts/buy.py plus whatever stands between a "buy:start" and a
"buy:end" line of SKILL.md and scripts/whatsapp-data.py.
"""
import os
import re
import shutil
import sys

skill = sys.argv[1]
os.remove(os.path.join(skill, "scripts", "buy.py"))
shutil.rmtree(os.path.join(skill, "scripts", "__pycache__"), ignore_errors=True)
for name in ("SKILL.md", os.path.join("scripts", "whatsapp-data.py")):
    path = os.path.join(skill, name)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text, found = re.subn(r"^[^\n]*buy:start[^\n]*\n.*?^[^\n]*buy:end[^\n]*\n", "", text, flags=re.S | re.M)
    if found != 1:
        sys.exit("%s: expected exactly one buying part between its markers" % name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)

for folder, _, files in os.walk(skill):
    for name in files:
        with open(os.path.join(folder, name), encoding="utf-8", errors="replace") as fh:
            if re.search(r"buy\.py|buy:|who only pays|whatsapp-sub", fh.read()):
                sys.exit("%s still mentions buying" % name)
