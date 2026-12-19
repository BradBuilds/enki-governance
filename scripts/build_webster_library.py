#!/usr/bin/env python3
"""Build the `webster` lexical library pack from Webster's Revised Unabridged 1913.

The public-domain replacement for the `wordnet` synset layer, in the same shape as
`build_wordnet_library.py` and loaded through the same `collapse_library_bulk` path,
so addressing stays `12.<pos>.<sha16(library_id:sense_id)>` and two nodes building
from the same source text land every sense at the same address.

**Provenance — read this before changing the output.** Project Gutenberg #673 is NOT
flatly public domain, and the plan's table said it was. Its own header states:

    "This is a COPYRIGHTED Project Gutenberg Etext ... Copyright (C) 1996 by
     MICRA, Inc. The field marks "<...>" in this version are copyrighted, the
     actual dictionary entries are in the Public Domain"

So the 1913 dictionary content is public domain and MICRA's SGML field marks are not.
The same header expressly invites removing them: *"You are welcome to strip all the
markup information."* This converter takes that invitation literally — the field
marks are read as parse structure and **never emitted**. Every string in the output
is 1913 dictionary text with all markup, entities and pronunciation marks removed.
Nothing licensed reaches the pack, the grid or the signed spine.

**What this source carries that WordNet did not:**

  - 17,265 verb entries against WordNet's 13,836 verb concepts.
  - Part of speech inline on every entry. The plan recorded the POS prior as
    "absent entirely" and scheduled Moby POS (#3203) to supply it; Webster's
    supplies it here, which closes that gap without a second source.
  - 40,171 subject-field labels, 1,617 of them `(Law)`. The `domain` axis is inert
    today because the legal pack holds 14 entries; this populates it in bulk.
  - Irregular inflections ("Held, imp. & p. p. of Hold"), emitted separately as the
    replacement for the `language` pack's WordNet-derived verb.exc.

**What it does NOT carry: relations.** Webster's cross-references point at headwords,
not senses, and are not cleanly hypernym/hyponym/meronym/holonym — so this converter
emits none rather than inventing an ontology. Roget's 1911 and Moby Thesaurus supply
the relation layer. That is a real gap to measure and not a safe assumption: the
`collocation` axis reads relation neighbours, though measured against WordNet's own
ontology that axis already fires on 786 statements and separates on none.

**Known quality limits, stated because they bound the measurement.** The etext is
self-described as "version 0.4 ... NOT up to Project Gutenberg standards" with "MANY
errors", much of it hand-typed by non-native speakers, and it carries CP1252 escape
damage (`Zo\\'94l.` for `Zoöl.`) which this converter repairs where it can and drops
where it cannot. 1913 English also has no *internet*, *fentanyl* or *cryptocurrency*.

Get the source (public domain text, about 28 MB unzipped) and build:

  curl -LO https://www.gutenberg.org/files/673/673.zip && unzip 673.zip
  python3 scripts/build_webster_library.py 673.txt libraries/webster/definitions/webster.senses.json

The output is deterministic: the same 673.txt gives the same file, byte for byte, so every node lands every sense at the same
address (12.<pos>.<sha16("webster:" + sense_id)>).
"""
from __future__ import annotations

import html
import json
import re
import sys
import unicodedata

# Entry-level markup. Read to locate content; never emitted.
RE_BLOCK = re.compile(r"<h1>", re.I)
RE_HW = re.compile(r"<hw>(.*?)</hw>", re.I | re.S)
RE_DEF = re.compile(r"<def>(.*?)</def>", re.I | re.S)
RE_TT = re.compile(r"<tt>(.*?)</tt>", re.I | re.S)
RE_FLD = re.compile(r"<fld>\((.*?)\)</fld>", re.I | re.S)
RE_ASP = re.compile(r"<asp>(.*?)</asp>", re.I | re.S)
RE_WF = re.compile(r"<wordforms>(.*?)</wordforms>", re.I | re.S)
RE_ER = re.compile(r"<er>(.*?)</er>", re.I | re.S)
RE_TAG = re.compile(r"<[^>]*>")
RE_CP = re.compile(r"\\'([0-9a-fA-F]{2})")
RE_WS = re.compile(r"\s+")
RE_OF = re.compile(r"\bof\s+([A-Za-z][A-Za-z'-]*)", re.I)
# Inside <wordforms>, each <tt>mark</tt> governs the <er>forms</er> that follow it.
RE_WF_PAIR = re.compile(r"<tt>(.*?)</tt>|<er>(.*?)</er>", re.I | re.S)

# The etext escapes high-bit characters as \'XX in CODE PAGE 437, not CP1252 and not
# Mac Roman. Verified on the source: \'ab and \'ac render "at Antwerp 36½, at Hamburg
# 38¼", and \'94 renders "Zoöl." Decoding as CP1252 silently yields "Zo”l" — a domain
# label that then fails every equality comparison the domain axis makes.
SRC_ENCODING = "cp437"

# Webster's part-of-speech abbreviations -> the grid's canonical_subtype.
POS = {
    "n.": "noun", "n": "noun", "n. pl.": "noun", "pl.": "noun",
    "a.": "adjective", "superl.": "adjective", "compar.": "adjective",
    "adv.": "adverb",
    "v. t.": "verb", "v. i.": "verb", "v.": "verb",
    "v. t. & i.": "verb", "v. i. & t.": "verb", "v. t. or i.": "verb",
}
# Marks identifying an entry that IS an inflected form of another word.
INFLECT = {"imp.", "p. p.", "imp. & p. p.", "imp. & p.p.", "p. pr. & vb. n.",
           "p.pr. & vb.n.", "p. pr.", "vb. n."}


def clean(s: str) -> str:
    """1913 text with every trace of the markup layer removed."""
    s = RE_CP.sub(lambda m: bytes([int(m.group(1), 16)]).decode(SRC_ENCODING, "ignore"), s)
    # The etext marks a character it could not transcribe as `<?/` — no closing
    # bracket, so the tag pattern slides straight past it and it lands in the
    # gloss. It is a hole in the source, not content.
    s = s.replace("<?/", " ")
    s = RE_TAG.sub(" ", s)
    s = html.unescape(s)
    s = s.replace(" ", " ")
    return RE_WS.sub(" ", s).strip()


def headword(s: str) -> str:
    """Strip syllable and stress marks: `Aard"-vark`` -> `aard-vark`."""
    s = clean(s)
    s = s.replace('"', "").replace("`", "").replace("*", "")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return RE_WS.sub(" ", s).strip().lower()


def parse(text: str):
    senses, inflections = [], []
    seen: dict = {}
    for block in RE_BLOCK.split(text)[1:]:
        # FIX: the etext pastes a stray copy of the "Adversary" entry in front of most entries from Adversative to
        # AEolian (and maybe elsewhere). The block's own <h1> title names the real entry: drop anything before that entry's
        # first <hw>, so the stray text is not credited to the wrong word. Blocks without a matching <hw> are left as they are.
        title = headword(block.split("</h1>", 1)[0])
        for m in RE_HW.finditer(block):
            if headword(m.group(1)) == title:
                block = block[m.start():]
                break
        hws = [headword(h) for h in RE_HW.findall(block)]
        hws = [h for h in hws if h and all(c.isalpha() or c in " -'" for c in h)]
        if not hws:
            continue
        lemma = hws[0]

        marks = [clean(t) for t in RE_TT.findall(block)]
        pos = next((POS[m] for m in marks if m in POS), None)

        # (a) the base entry lists its own irregular forms:
        #     "Abhor, v. t. [imp. & p. p. Abhorred; p. pr. & vb. n. Abhorring.]"
        #     This is the richer of the two sources and is what verb.exc holds.
        for wf in RE_WF.findall(block):
            mark = None
            for m in RE_WF_PAIR.finditer(wf):
                if m.group(1) is not None:
                    mark = clean(m.group(1))
                elif mark in INFLECT:
                    form = headword(m.group(2))
                    if form and form != lemma:
                        inflections.append({"form": form, "lemma": lemma,
                                            "mark": mark})

        # (b) the inflected form has its own entry, with the mark inside the
        #     definition: "Held (?), <def>imp. & p. p. of Hold.</def>"
        if any(m in INFLECT for m in marks):
            for d in RE_DEF.findall(block):
                cd = clean(d)
                if not any(cd.startswith(m) for m in INFLECT):
                    continue
                m = RE_OF.search(cd)
                if m:
                    base = headword(m.group(1))
                    if base and base != lemma:
                        inflections.append({"form": lemma, "lemma": base,
                                            "mark": cd.split(" of ")[0]})
                break
        if not pos:
            continue

        forms = sorted({f for f in hws + [headword(a) for a in RE_ASP.findall(block)]
                        if f})
        domain = None
        for d in RE_FLD.findall(block):
            cand = clean(d).rstrip(".").lower().strip()
            # subject labels are short and alphabetic ("law", "zoöl", "chem");
            # anything else is a nested-paren or transcription artefact
            if cand and len(cand) <= 24 and all(
                    c.isalpha() or c in " &." for c in cand):
                domain = cand
                break

        for gloss in RE_DEF.findall(block):
            g = clean(gloss)
            if len(g) < 3:
                continue
            n = seen[(lemma, pos)] = seen.get((lemma, pos), 0) + 1
            senses.append({
                "sense_id": f"webster-{lemma.replace(' ', '_')}-{pos}-{n}",
                "lemma": lemma,
                "pos": pos,
                "register": "literal",
                "domain": domain,
                "gloss": g[:500],
                "forms": forms,
                "relations": [],
            })
    return senses, inflections


def main() -> int:
    src = sys.argv[1] if len(sys.argv) > 1 else "673.txt"
    out = sys.argv[2] if len(sys.argv) > 2 else "libraries/webster/definitions/webster.senses.json"
    import os
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    with open(src, encoding="utf-8", errors="replace") as f:
        senses, inflections = parse(f.read())

    doc = {
        "id": "webster.senses",
        "type": "lexical_senses",
        "version": "1913-pg673",
        "description": (
            f"Webster's Revised Unabridged Dictionary (1913) as lexical senses. "
            f"{len(senses)} senses from Project Gutenberg #673. The 1913 entries are "
            f"public domain; MICRA's SGML field marks are not, and are stripped by "
            f"scripts/build_webster_library.py rather than emitted. No relation edges "
            f"— Roget's and Moby supply those."),
        "content": {"senses": senses, "inflections": inflections},
    }
    with open(out, "w") as f:
        json.dump(doc, f)

    from collections import Counter
    by_pos = Counter(s["pos"] for s in senses)
    dom = Counter(s["domain"] for s in senses if s["domain"])
    print(f"wrote {len(senses)} senses to {out}")
    print(f"  by pos      {dict(by_pos.most_common())}")
    print(f"  lemmas      {len({s['lemma'] for s in senses})}")
    print(f"  with domain {sum(1 for s in senses if s['domain'])} "
          f"({len(dom)} distinct; top {dom.most_common(5)})")
    print(f"  inflections {len(inflections)} (verb.exc replacement)")
    print(f"  avg gloss   {sum(len(s['gloss']) for s in senses)//max(len(senses),1)} chars")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
