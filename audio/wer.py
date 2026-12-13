"""Word error rate (stdlib). wer(ref, hyp) -> float. Numbers are spelled out on both sides (500 == five hundred)."""
import re

_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen " \
        "seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def spell(n):
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    if n < 1000:
        return _ONES[n // 100] + " hundred" + ("" if n % 100 == 0 else " " + spell(n % 100))
    return spell(n // 1000) + " thousand" + ("" if n % 1000 == 0 else " " + spell(n % 1000))   # ponytail: < 1e6 only


# Roblox slang: ASR mishearings -> canonical spelling (applied to ref and hyp). Owner-approved 2026-12-13.
SLANG = {"roebucks": "robux", "robucks": "robux", "robox": "robux", "roebux": "robux", "robuxs": "robux",
         "obby": "obby", "obbies": "obbies", "obi": "obby", "roblocks": "roblox", "noobs": "noobs", "newb": "noob",
         "nub": "noob", "lol": "lol", "brb": "brb", "afk": "afk", "op": "op", "oof": "oof", "uff": "oof"}


def norm(s):
    s = s.lower().replace("-", " ").replace(",", "")
    s = re.sub(r"\d+", lambda m: " " + spell(int(m.group())) + " ", s)
    s = re.sub(r"[^a-z' ]+", " ", s)
    return [SLANG.get(w, w) for w in s.replace("'", "").split()]


def wer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
    return d[len(h)] / max(len(r), 1)


if __name__ == "__main__":
    assert wer("Hello there, world!", "hello there world") == 0
    assert wer("a b c d", "a x c d") == 0.25
    assert wer("I have 3 cats", "i have three cats") == 0
    assert wer("five hundred Robux", "500 Robux") == 0
    assert wer("twenty one", "21") == 0 and spell(1205) == "one thousand two hundred five"
    assert wer("five hundred Robux", "500 roebucks") == 0 and wer("my obby", "my obi") == 0
    assert wer("robots", "robux") == 1.0                # a real mishearing still counts
    assert wer("a b", "") == 1.0
    print("wer OK")
