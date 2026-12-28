"""Normalise a country-list repository variable into the JSON list a workflow matrix needs (D64).

Accepts ["BR","PE"], [BR, PE], BR,PE, "BR PE" or BR: GitHub's fromJSON fails on anything but strict JSON,
and a failed fromJSON fails the whole run before any job starts. Unknown codes are dropped with a warning;
an empty result falls back to ["BR"]. EXTRA adds codes the workflow always runs (XW, the international section, D76)
whatever the variable says. Writes `lista=<json>` to $GITHUB_OUTPUT when set, else prints it.
"""
import json
import os
import re
import sys

KNOWN = ("BR", "PE", "BO", "AR", "XW")


def normalise(raw: str | None, extra: str | None = None) -> tuple[list[str], list[str]]:
    codes = [c.upper() for c in re.findall(r"[A-Za-z]{2,}", raw or "")]
    out, unknown = [], []
    for c in codes:
        if c in KNOWN:
            if c not in out:
                out.append(c)
        else:
            unknown.append(c)
    out = out or ["BR"]
    out += [c for c in (extra or "").upper().split() if c in KNOWN and c not in out]
    return out, unknown


if __name__ == "__main__":
    lista, unknown = normalise(os.environ.get("RAW", sys.argv[1] if len(sys.argv) > 1 else ""), os.environ.get("EXTRA"))
    for c in unknown:
        print(f"::warning title=País desconhecido::'{c}' ignorado; válidos: {', '.join(KNOWN)}")
    line = f"lista={json.dumps(lista)}"
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(line + "\n")
    print(line)
