"""Build the `wikidata-lexemes` lexical library pack: English senses from Wikidata Lexemes (CC0), in the same shape as
scripts/build_webster_library.py writes, loaded through the same collapse path.

Get the source (about 400 MB compressed; the file changes weekly, so record its sha256 with the build) and build:

  curl -LO https://dumps.wikimedia.org/wikidatawiki/entities/latest-lexemes.json.bz2
  python3 scripts/build_lexemes_library.py latest-lexemes.json.bz2 libraries/wikidata_lexemes/definitions/wikidata-lexemes.senses.json

Addresses: 12.<pos>.<sha16("wikidata-lexemes:" + sense_id)>, where sense_id is Wikidata's own sense ID (L1234-S1), so two
nodes building from the same dump agree on every address, and a newer dump keeps every unchanged sense where it was.

Wikidata's lexeme data is released CC0 (no conditions). Kept: English lexemes only (language Q1860): lemma, part of speech,
each sense's English gloss, and every written form (plurals, tenses). A lexeme with no English gloss still gives its forms
(sense with gloss None), so the word is known even when no meaning is written down. Nothing is reworded.
"""
import bz2, json, sys
from collections import Counter

ENGLISH = "Q1860"
POS = {"Q1084": "noun", "Q24905": "verb", "Q34698": "adjective", "Q380057": "adverb", "Q147276": "proper_noun",
       "Q36224": "function_word", "Q4833830": "function_word", "Q36484": "function_word", "Q576271": "function_word",
       "Q2247252": "function_word", "Q63116": "numeral", "Q83034": "interjection", "Q187931": "phrase", "Q184511": "phrase",
       "Q102786": "other", "Q17024": "other"}   # noun verb adj adv proper pronoun prep conj det article numeral interj phrase idiom abbrev ...


def val(d, lang="en"):
    if not d:
        return None
    for k in (lang, "en-us", "en-gb"):
        if k in d:
            return d[k]["value"]
    return None


def main(src, out):
    import os
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    senses, n_lex, by_pos = [], 0, Counter()
    with bz2.open(src, "rt", encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip().rstrip(",")
            if not ln.startswith("{"):
                continue
            e = json.loads(ln)
            if e.get("language") != ENGLISH:
                continue
            lemma = val(e.get("lemmas"))
            if not lemma:
                continue
            n_lex += 1
            pos = POS.get(e.get("lexicalCategory"), "other")
            forms = sorted({lemma} | {v for fm in e.get("forms", []) for v in [val(fm.get("representations"))] if v})
            ss = e.get("senses", []) or [{"id": e["id"] + "-S0", "glosses": {}}]
            for s in ss:
                senses.append({"sense_id": s["id"], "lexeme": e["id"], "lexical_category": e.get("lexicalCategory"),
                               "lemma": lemma, "pos": pos, "register": "proper_noun" if pos == "proper_noun" else "literal",
                               "domain": None, "gloss": val(s.get("glosses")), "forms": forms, "relations": []})
                by_pos[pos] += 1
    doc = {"id": "wikidata-lexemes.en", "type": "lexical_senses", "licence": "CC0-1.0",
           "source": "https://dumps.wikimedia.org/wikidatawiki/entities/latest-lexemes.json.bz2",
           "description": f"{len(senses)} English senses from {n_lex} Wikidata lexemes (CC0).", "content": {"senses": senses}}
    with open(out, "w") as fh:
        json.dump(doc, fh, ensure_ascii=False)
    print(f"wrote {len(senses)} senses from {n_lex} lexemes; by pos {dict(by_pos.most_common())}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
