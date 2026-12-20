<!-- SPDX-License-Identifier: BUSL-1.1 -->
<p align="center">
  <img src="ui/static/enki-logo.png" alt="Enki Governance" width="360">
</p>

# Enki Governance

> **Where this repository sits (updated 2026-12-19).** This is Enki's earlier engine and its word-coordinate layer. Enki
> has since changed how it reads documents: the model now only points at line numbers, and code copies and checks every
> word. That reading pipeline is not in this repository yet. For how Enki works today see
> [enkisystems.com/how-it-works](https://enkisystems.com/how-it-works); for what changed and when, the
> [project log](https://enkisystems.com/project-log). The full method is in the December 2026 paper,
> [Reading the public record with a model that can only point](https://enkisystems.com/reading-paper).
> **GDU then and now:** in this repository the GDU is the governed gateway that admits extracted facts. In Enki today the
> GDU is the word layer: every word form and every meaning has its own coordinate (the same coordinates as here), and
> every place each word sits in the records is kept by document, page, line and character.

**Fully offline LLM collapse: turn a pile of documents into a governed, sourced fact graph — on your own hardware, with every claim backed by a receipt, and the system abstaining when it isn't sure.**

Enki Governance is a deterministic, **fully offline** intelligence-collapse engine. You feed
it documents; a **local LLM** extracts statements, then the engine *collapses* them into a
governed graph of entities and typed, sourced relationships — all on your own machine, with
**nothing leaving it**. It is:

- **Offline & private** — the LLM runs locally (via [Ollama](https://ollama.com)); no external
  API, no accounts, no telemetry, **your data never leaves your machine**. Runs fully
  **air-gapped** for document ingestion; live [connectors](docs/CONNECTORS.md) are opt-in and
  only pull public sources *in*.
- **Deterministic** — the same input and the same packs produce the same output. No dice rolls.
- **Abstaining** — when the evidence is ambiguous, it says *"unknown"* instead of guessing.
- **Sourced** — every collapsed fact links back to the exact sentence and document it came from.
- **Composable** — behavior is governed by versioned **packs** (a base-60 vocabulary spine)
  you can run, author, or extend yourself.

> This is the source-available, free-to-self-host core of the Enki platform. It is **not** a surveillance or
> tracking product — see [Limitations](#limitations).

---

## See it in ~60 seconds

```bash
git clone https://github.com/BradBuilds/enki-governance.git
cd enki-governance
cp .env.example .env          # defaults work for local dev
docker compose up -d          # postgres + ollama + api + ui
./scripts/first-run.sh        # pull the local model and point the API at it (migrations and packs load when the API starts)
```

Open the UI (default `http://localhost:5173`), drop in a PDF, and watch it collapse into a
sourced entity/fact graph. Or run the **worked example** — one memo in, a governed fact graph
out — see **[examples/](examples/)** (`./examples/run.sh`). Full walkthrough in
[SETUP.md](SETUP.md).

---

## How it works

```
documents ──► extract statements ──► GOVERNED COLLAPSE ──► entity + fact graph
                                          │                     (every edge sourced)
                                    packs decide:
                                    correct → validate → abstain → admit
```

1. **Ingest** — PDFs/text in; OCR and statement extraction produce candidate claims.
2. **Collapse** — the governed engine resolves entities and types each relationship using
   the **packs** (the vocabulary spine). It admits only what validates; it abstains on the rest.
3. **Graph** — the result is an auditable graph: entities, typed edges (e.g. `met_with`,
   `employed`, `owns`), each backed by its source quote and document.

For the full model — the five-layer governed spine, the base-60 substrate and how it's
governed, and cross-node identity — see **[ARCHITECTURE.md](ARCHITECTURE.md)**.

The **packs** are the key. They define the entity types, the relationship edges, the
verb→edge mappings, and the collapse policies. Ship-included packs get you running; you can
author your own, or receive updates as the community advances them
(see [CONTRIBUTING.md](CONTRIBUTING.md) — *"join a project to collapse language"*).

---

## Deterministic mode — governance & audit without the LLM

The LLM is used for **one thing only**: proposing entity mentions and statements from prose.
Everything downstream — the **governed spine** — is fully deterministic and runs with **no
model at all**:

- **Collapse** existing statements into typed, sourced assessments (`promote_pending` /
  `promote_corpus`) — no LLM involved.
- **Validate & audit** — schema, semantics, type-pair legality, the collapse equation,
  chain-of-custody, content-hash and active-set signature verification (`core/validation`,
  `core/spine`) — all pure deterministic checks.

So you can run Enki purely as a **governed audit / verification layer**: feed it
pre-structured statements, or re-collapse and verify existing data, and get the same
receipted, reproducible result every time — **without any LLM**. The model is an optional
front-end for turning prose into structure; the governance underneath stands on its own.

### Verify the packs — and sign them

"Governed by versioned packs" is a checkable claim, not a promise. Every pack is content-hashed
(SHA-256 over canonical JSON: sorted keys, no whitespace, NFC-normalised, in the style of RFC 8785), and `active_set_v6.json` pins each pack's version and
hash. Recompute the whole set at any time:

```bash
python scripts/governance/run_admission_ceremony.py active_set_v6.json
```

It re-hashes every pack, validates namespaces, and fails loudly on any mismatch. Change one byte
in a definition file of any pinned pack and it stops verifying. The three policy packs (the
collapse weights and thresholds) are pinned as well, and the engine refuses to load one that does not match.
Not covered: example files and READMEs inside a pack, and the lexical packs (glossaries, slang, idioms),
which are collapsed into the substrate rather than governing it.

You can also **sign** your pack set, so the server can prove at boot that nothing changed since
you approved it:

```bash
python scripts/governance/setup_governance.py
```

One command: creates a trust root and signer key (Ed25519, sealed under a password you choose),
runs the ceremony, signs the active set, and verifies the signature using the same check the
server runs at boot. Re-run it after editing any pack. No hardware required — a USB hardware key
is supported but optional. Details in **[SETUP.md](SETUP.md)**.

Signing is optional for the default profile and required for the hardened ones.

## The LLM extraction — CPU vs GPU (important)

Extraction is **included and, by default, runs fully offline** — no external API, no accounts, no data
leaving the box (works air-gapped). Adapters for hosted model providers exist in `core/ai/cloud_provider.py`;
they are off unless you configure one. A **local model** ([Ollama](https://ollama.com))
*proposes* entity mentions and statements from each paragraph; the governed spine then decides
what to admit. All of it ships here: `core/ai/` (providers),
`core/documents/batched_extractor.py`, `core/extraction/`, `core/workers/collapse_worker.py`.

**Default model:** [`gemma4:e2b`](https://ollama.com/library/gemma4) — Google's
**[Gemma](https://ai.google.dev/gemma)** (Gemma 4, ~5 B params, multimodal, 128k context,
Q4_K_M quant, ~7 GB). It's pulled automatically by `first-run.sh` from the public Ollama
registry — no account needed. Use of Gemma is under the
[Gemma Terms of Use](https://ai.google.dev/gemma/terms).

**What you get depends on the model + hardware:**

- **CPU + the default `gemma4:e2b`**: the engine ingests, extracts **entities**, and
  collapses them — but structured **relationship** extraction is slow and hit-or-miss (a
  small model on CPU struggles to emit clean JSON). Great for trying it out.
- **GPU + a capable model**: the **full** extraction — entities *and* typed, sourced
  relationships (`met_with`, `employed`, `owns`, …) — the complete governed fact graph.

**Upgrade the model** any time (bigger = better/cleaner extraction) by setting one line in
`.env`, then `docker compose up -d && ./scripts/first-run.sh`:

| `OLLAMA_MODEL` | Params | Runs on | Extraction |
|---|---|---|---|
| [`gemma4:e2b`](https://ollama.com/library/gemma4) *(default)* | ~5 B (eff. 2 B) | CPU / ~6 GB VRAM | entities; light relationships |
| [`gemma2:9b`](https://ollama.com/library/gemma2) | 9 B | ~8–10 GB VRAM | full relationships |
| [`qwen2.5:14b`](https://ollama.com/library/qwen2.5) | 14 B | ~12–16 GB VRAM | full, higher quality |

**To turn on the GPU:** install `nvidia-container-toolkit`, uncomment the `deploy:` block
under the `ollama` service in `compose.yaml`, then `docker compose up -d`.

The **governance/collapse layer is identical** on any model — determinism, receipts, and
abstention never change. Only the *proposals* get better; the governance decides the same way.

## Live connectors — pull news & APIs in, not just PDFs

Enki isn't only a "drop a folder of documents" tool. It ships a connector framework so you can
point it at **live sources** and have it poll them on a schedule, collapsing each new item into
the same governed, sourced graph:

- **RSS / Atom feeds** — subscribe to news or blogs; each new entry is ingested and collapsed.
- **Any JSON REST API** — map an endpoint's fields into documents (`http_api`).
- **Watch folder** — drop files (PDF, CSV, email, ZIP/Takeout, …) into `/data/inbox/`.
- Plus a built-in **[GDELT](https://www.gdeltproject.org/)** global news-event sync for the map.

A background scheduler polls each connector on its interval; every item runs the normal
**extract → governed collapse → sourced graph** path. Add one from the **Connectors** dashboard
(Test-connection before you save) or the API — full guide in **[docs/CONNECTORS.md](docs/CONNECTORS.md)**.

> **Offline, honestly:** connectors are *opt-in* and make **outbound fetches to pull public
> data in** — they never send your data out. Want fully air-gapped? Just don't configure any;
> the engine and governed spine work with zero network.

## Enrich against public records — bring your own keys

Beyond documents and connectors, Enki can enrich entities against **public-record and open-data
sources**. Many need **no key** — SEC EDGAR, CourtListener (US courts), OFAC + UN sanctions,
Wikidata/Wikipedia, OpenCorporates search. The rest are **bring-your-own-key**: paste your own
credential in **Settings → Data sources** (or set an env var of the same name) and it works —
each key deepens coverage and lifts rate limits.

| Your key unlocks | Source |
|---|---|
| `DATA_GOV_API_KEY` | FEC donor money-trails, Congress.gov, OpenFDA |
| `OPENCORPORATES_API_TOKEN` | Full company officers + corporate-empire mapping |
| `OPENSANCTIONS_API_KEY` | Real-time sanctions + PEP / corruption topics |
| `COMPANIES_HOUSE_API_KEY` | UK directors, filings, appointment history |
| `SAM_GOV_API_KEY` | US federal contractor records (UEI/CAGE) |
| `GEONAMES_USERNAME` · `PROPUBLICA_NONPROFITS_API_KEY` · `FAA_REGISTRY_BULK_ENABLED` | Places · nonprofit 990s · aircraft registry |

Every fact an enrichment admits is **collapsed and receipted** like any other document — traceable
to the source record. Free tiers give you a working system; your keys deepen it. Full list, what
each unlocks, and signup links: **[docs/DATA_SOURCES.md](docs/DATA_SOURCES.md)**.

**Satellite imagery** — the map overlays ESA **Copernicus Sentinel-2** and captures overhead of
an entity's coordinates as evidence; paste a free [Copernicus](https://dataspace.copernicus.eu/)
WMS instance in **Settings → Satellite**.

## The workspace

The engine ships with a full UI, not just an API — a dashboard, a live **Feed**, an interactive
**Map** (tracks, reference layers, satellite), per-entity **dossiers** with a 3-D fact graph,
a relationship **Graph**, **Library** browser, **Chat** over your corpus, **Connectors** and
**Settings** (data-source keys, satellite, privacy). Everything the collapse engine produces is
navigable here, every claim carrying its receipt. Default: `http://localhost:5173`.

## The sense layer: public-domain dictionaries

The engine has a word-sense layer: it grounds a word to a dictionary meaning instead of guessing from context. Every word
gets one coordinate (`11.0.<sha16(folded word)>`) and every meaning gets its own (`12.<pos>.<sha16(library:sense_id)>`), so
"apple" the fruit and "Apple" the company share a word coordinate but not a meaning coordinate.

The data policy for this project is public-domain (or CC0) only, and that is a policy about **use**, not merely
redistribution: validating against a resource is using it. So the sense layer is built from two sources with no conditions:

| Pack | Source | Licence | Senses |
|---|---|---|---|
| `libraries/webster` | Webster's Revised Unabridged Dictionary (1913), Project Gutenberg #673 | public domain (MICRA markup stripped, as its header invites) | 150,279 |
| `libraries/wikidata_lexemes` | Wikidata Lexemes, English | CC0 | 140,300 (dump of 2026-12-09) |

The packs ship as **builders, not data**: the source files are large and the definitions are generated from them, so each
node builds its own and every sense keeps its source.

```bash
curl -LO https://www.gutenberg.org/files/673/673.zip && unzip 673.zip
python3 scripts/build_webster_library.py 673.txt libraries/webster/definitions/webster.senses.json

curl -LO https://dumps.wikimedia.org/wikidatawiki/entities/latest-lexemes.json.bz2
python3 scripts/build_lexemes_library.py latest-lexemes.json.bz2 libraries/wikidata_lexemes/definitions/wikidata-lexemes.senses.json
```

The build is deterministic. Two nodes that build from the same source file land every meaning at the same coordinate, which
is what federation would need (federation is a goal, not built yet). We checked this against an independent build: the Webster file came out byte for byte the same,
and every one of the 290,579 coordinates matched. Until the files are built, the loader skips these packs and core collapse
runs without a sense layer, as before.

Known limits: the Gutenberg etext is a transcription with errors, and it pastes a stray copy of the "Adversary" entry in front
of most entries from Adversative to AEolian; the builder reads each entry from its own headword so that text is not credited
to the wrong word. 1913 English has no modern vocabulary, and Wikidata Lexemes fills part of that gap; many lexemes have
written forms but no English gloss yet.

Open English WordNet (CC-BY-4.0) stays out. Its converters are deliberately not published: shipping them would invite nodes
to build a CC-BY substrate and federate it onward, where the attribution obligation travels with every derivative. If you
want WordNet on your own node, accept that obligation knowingly, for a corpus you control.

## Requirements

Needs **Docker + Docker Compose**. **No accounts or API keys are required to run** — the model
runs locally via [Ollama](https://ollama.com). Keys are *optional* and only deepen public-record
enrichment ([bring your own](#enrich-against-public-records--bring-your-own-keys)).

| | Minimum (CPU) | Recommended (GPU) |
|---|---|---|
| CPU | 4 cores | 8+ cores |
| RAM | 8 GB | 16 GB+ |
| GPU | none (CPU inference) | NVIDIA, **6 GB VRAM** for the default; 12–16 GB for larger models |
| Disk | ~15 GB (model ~7 GB + images + DB) | 20 GB+ |
| Gives you | ingest + entity extraction | **full typed-relationship fact graph** |

The stack (`postgres + ollama + api + ui`) runs on CPU out of the box. A GPU is what unlocks
the full extraction pipeline (see above) — not required to try it, strongly recommended for
real use.

---

## Limitations

Stated plainly so nothing is oversold:

- **Not a surveillance or tracking product**, and not maintained as one. This core was carved out of a
  larger private platform, and some of that platform's surface is still in the tree: device, track,
  geofence and camera API routes, a license-plate observable type, and a Cursor-on-Target XML parser.
  They are unsupported here and nothing in the quickstart uses them. No ALPR engine ships.
- **Single-node** self-host. Peer and fleet API routes are present, but the federation modules behind
  them are stubs in this repo, so multi-node federation is not usable from the open core.
- **Free/open connectors included** (RSS, JSON REST APIs, GDELT global news, folder-watch — see
  [docs/CONNECTORS.md](docs/CONNECTORS.md)); **paid/commercial and surveillance connectors are
  not** part of this repo. Bring your own sources.
- **Quality tracks the packs** — collapse is only as good as the governed vocabulary. Sparse
  packs mean more abstentions. That is by design: it says *"unknown"* rather than guessing.
- **LLM-assisted, not LLM-authoritative** — a local model proposes; the governed spine
  decides. Results vary by model.
- **Early software** — schemas and pack formats may change before a stable release.

---

## Contributing

The packs are a **commons**. If you see a relationship, verb mapping, or entity type the
engine doesn't know, propose it — every contribution is itself governed
(`correct → validate → abstain → admit`) and credited. See [CONTRIBUTING.md](CONTRIBUTING.md).

**Fitting Enki to a new domain?** The engine abstains on relationships it has no edge for and
**queues them with evidence** — so your documents tell you exactly what vocabulary to add.
[docs/OPERATING.md](docs/OPERATING.md) walks the governed edge-growth loop, including how an
AI coding agent (Claude Code in VS Code) can draft grounded pack changes under your approval.

## Acceptable use

Enki Governance is a tool for **lawful** document analysis. You are responsible for the data
you process and must comply with all applicable laws.

- **Do not** use it to process, store, or distribute illegal content — including child sexual
  abuse material (CSAM) — or to conduct unlawful surveillance or violate privacy/data-protection law.
- Because the engine keeps **receipts** (source quotes) and can retain source documents,
  handle any sensitive corpus accordingly and secure your deployment.
- These are conditions of use in addition to the license terms below.

## License

Business Source License 1.1 (BUSL-1.1). Self-host and inspect freely; competitive/commercial
hosting is restricted until the change date, when it converts to Apache-2.0. See [LICENSE](LICENSE).
