"""Removes the buying part from a copy of the skill: without_buying.py <skill folder>"""
import os
import re
import sys

skill = sys.argv[1]
os.remove(os.path.join(skill, "scripts", "buy.py"))
path = os.path.join(skill, "SKILL.md")
with open(path, encoding="utf-8") as fh:
    text = fh.read()
text, found = re.subn(r"\n<!-- buy:start -->\n.*?<!-- buy:end -->\n", "", text, flags=re.S)
if found != 1 or "buy.py" in text:
    sys.exit("SKILL.md: expected exactly one buying section between its markers")
with open(path, "w", encoding="utf-8", newline="\n") as fh:
    fh.write(text)
