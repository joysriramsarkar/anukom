# Anukom — Data download list

_Updated: 2026-12-09_

## Priority summary

| Priority | Sources | Total archive size |
|---|---:|---:|
| P0 | 18 | 2.4 GB |
| P1 | 4 | 133.9 GB |
| P2 | 2 | 7.8 GB |

## Catalog

| ID | Name | Kind | Langs | Pairs | Archive | License | Tier | Priority | Status | Local |
|---|---|---|---|---:|---:|---|---|---|---|---|
| `flores_plus` | FLORES+ | eval | en, zh, ja, ko, bn | 1,012 | 4.8 MB | CC-BY-SA-4.0 | sharealike | P0 | downloaded | `data/eval/flores` |
| `in22_gen` | IN22-Gen | eval | en, bn | 1,024 | 7.7 MB | AI4Bharat terms (verify) | unknown | P0 | downloaded | `data/eval/in22_gen` |
| `in22_conv` | IN22-Conv | eval | en, bn | 1,503 | 5.4 MB | AI4Bharat terms (verify) | unknown | P0 | downloaded | `data/eval/in22_conv` |
| `opus_alt` | ALT (Asian Language Treebank) | parallel | en, bn, ja, zh | 18,088 | 2.4 MB | CC-BY-4.0 | attribution | P0 | downloaded | `data/raw/opus/ALT` |
| `opus_wikimatrix` | WikiMatrix en-bn | parallel | en, bn | 816,000 | 31.1 MB | CC-BY-SA-4.0 | sharealike | P0 | downloaded | `data/raw/opus/WikiMatrix-en-bn` |
| `opus_opensubtitles` | OpenSubtitles en-bn | parallel | en, bn | 8,931,628 | 219.0 MB | unknown / source-dependent | unknown | P0 | downloaded | `data/raw/opus/OpenSubtitles-en-bn` |
| `opus_ted2020` | TED2020 en-bn | parallel | en, bn | 10,519 | 0.9 MB | CC-BY-NC-ND-4.0 | nc | P0 | downloaded | `data/raw/opus/TED2020-en-bn` |
| `opus_tatoeba` | Tatoeba en-bn | parallel | en, bn | 5,744 | 0.1 MB | CC-BY-2.0-FR | attribution | P0 | downloaded | `data/raw/opus/Tatoeba-en-bn` |
| `opus_globalvoices` | GlobalVoices en-bn | parallel | en, bn | 147,385 | 15.2 MB | CC-BY-NC-SA | nc | P0 | downloaded | `data/raw/opus/GlobalVoices-en-bn` |
| `opus_gnome` | GNOME en-bn | parallel | en, bn | 132,481 | 2.8 MB | GPL/LGPL (verify) | sharealike | P0 | downloaded | `data/raw/opus/GNOME-en-bn` |
| `opus_kde4` | KDE4 en-bn | parallel | en, bn | 36,381 | 0.8 MB | GPL (verify) | sharealike | P0 | downloaded | `data/raw/opus/KDE4-en-bn` |
| `opus_ubuntu` | Ubuntu en-bn | parallel | en, bn | 36,000 | 0.2 MB | GPL (verify) | sharealike | P0 | downloaded | `data/raw/opus/Ubuntu-en-bn` |
| `opus_qed` | QED en-bn | parallel | en, bn | 2,043 | 1.0 MB | CC-BY (verify) | attribution | P0 | downloaded | `data/raw/opus/QED-en-bn` |
| `opus_anuvaad` | Anuvaad en-bn | parallel | en, bn | 1,001,740 | 74.3 MB | CC-BY-4.0 (verify) | attribution | P0 | downloaded | `data/raw/opus/Anuvaad-en-bn` |
| `opus_ccaligned` | CCAligned en-bn | parallel | en, bn | 3,517,663 | 299.9 MB | unknown / web-mined | unknown | P0 | downloaded | `data/raw/opus/CCAligned-en-bn` |
| `opus_cjk` | OPUS zh/ja/ko–bn (20 corpora) | parallel | zh, ja, ko, bn | 12,000,000 | 520.0 MB | mixed: web-mined / CC-BY / NC | unknown | P0 | downloaded | `data/raw/opus_cjk` |
| `opus_ccmatrix` | CCMatrix en-bn | parallel | en, bn | 10,074,620 | 591.6 MB | unknown / web-mined | unknown | P1 | planned | `data/raw/opus/CCMatrix-en-bn` |
| `opus_nllb` | NLLB mined en-bn | parallel | en, bn | 62,006,746 | 3.2 GB | CC-BY-NC (verify) | nc | P1 | planned | `data/raw/opus/NLLB-en-bn` |
| `samanantar_bn` | Samanantar bn | parallel | en, bn | 8,604,580 | 1.2 GB | CC-BY-NC-4.0 | nc | P0 | downloaded | `data/raw/samanantar` |
| `bpcc` | BPCC (Bharat Parallel Corpus Collection) | parallel | en, bn | 2,200,000 | 129.6 GB | CC0/CC-BY-4.0 packaging; source text varies | unknown | P1 | sampled | `data/raw/bpcc` |
| `wikipedia_bn` | Bengali Wikipedia dump | monolingual | bn | — | 529.0 MB | CC-BY-SA-4.0 | sharealike | P1 | downloaded | `data/raw/mono/bnwiki` |
| `culturax_bn` | CulturaX bn | monolingual | bn | — | 4.9 GB | mixed / check shard | unknown | P2 | planned | `data/raw/mono/culturax` |
| `oscar_bn` | OSCAR 23.01 bn | monolingual | bn | — | 2.9 GB | CC-BY-4.0 (verify) | attribution | P2 | planned | `data/raw/mono/oscar` |
| `gold_4b` | Anukom Gold-4B | gold | en, zh, ja, ko, bn | 20,000 | 50.0 MB | own / CC-BY-4.0 | open | P0 | planned | `data/gold` |

## Notes

- **flores_plus** — Selected dev/devtest files for en/zh/ja/ko/bn (10 files). Full repo is 365 MB.
- **in22_gen** — HF gated auto. En→Indic benchmark.
- **in22_conv** — HF gated auto. Conversational benchmark.
- **opus_alt** — bn/ja/zh present, ko absent. Some treebank subsets may be NC-SA.
- **opus_wikimatrix** — Wikipedia-derived; informative register.
- **opus_opensubtitles** — Huge, noisy, conversational. Strict filtering required.
- **opus_ted2020** — NC — research/eval only for the open release.
- **opus_tatoeba** — Small, clean; useful for smoke tests.
- **opus_globalvoices** — News/blog register; NC.
- **opus_gnome** — UI strings; good technical terminology.
- **opus_kde4** — UI strings.
- **opus_ubuntu** — UI strings; pair count approximate.
- **opus_qed** — Educational subtitles.
- **opus_anuvaad** — Large, mixed-domain; filter hard.
- **opus_ccaligned** — Web-mined; strict filtering.
- **opus_cjk** — Direct CJK→bn: CCMatrix, MultiCCAligned, OpenSubtitles, XLEnt, WikiMatrix, ALT, TED2020, KDE4. Strict filtering.
- **opus_ccmatrix** — Volume only; quality low. Use after baseline.
- **opus_nllb** — 62M pairs, 3.2 GB compressed. NC — research only.
- **samanantar_bn** — Public (not gated). 8.6M pairs, 1.2 GB download. NC — research only.
- **bpcc** — 132.7 GB total all languages; do NOT download whole. Stream/sample en-bn config only after token.
- **wikipedia_bn** — 529 MB compressed; for backtranslation/style/continued pretraining.
- **culturax_bn** — 20 TB total; bn shard estimate ~5 GB. Sample 1-2M sentences only.
- **oscar_bn** — 4 TB total; bn shard estimate 2-3 GB. Manual gated.
- **gold_4b** — 20-50k human-verified simple-Bangla pairs; 4 languages x 8 domains.
