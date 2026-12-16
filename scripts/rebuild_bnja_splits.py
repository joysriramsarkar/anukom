#!/usr/bin/env python3
"""Rebuild all derived Bengali-Japanese good-quality splits from the v2 corpus.

Produces one coherent, paragraph/group-level disjoint split scheme:
  - paragraph-level train/dev/test JSONL
  - sentence-level train/heldout JSONL (heldout = dev + test)
  - tiny train/heldout sentence sets built from train only

Paragraph groups sharing a duplicate source or target sentence are merged into
one component so they can never land in different splits.
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import random
import re
import unicodedata
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else REPO_ROOT / path


def norm_text(text: str) -> str:
    """Normalize text for duplicate/leakage comparisons."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"\s+", "", text)
    return text.rstrip("。।?!！？.,、")


def para_group_id(item: dict) -> str:
    """Unique paragraph/group id.

    jp-bn.json reuses source_id 1..100 in two different source blocks, so the
    block suffix is required to make the paragraph id unique.
    """
    block = item.get("source_block")
    suffix = f"#b{block}" if block is not None else ""
    return f"{item['source_file']}#{item['source_id']}{suffix}"


def split_bn_sentences(text: str) -> list[str]:
    return [s.strip() + "।" for s in text.split("।") if s.strip()]


def split_ja_sentences(text: str) -> list[str]:
    return [s.strip() + "。" for s in text.split("。") if s.strip()]


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def add(self, key: str) -> None:
        self.parent.setdefault(key, key)

    def find(self, key: str) -> str:
        root = key
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[key] != key:
            parent = self.parent[key]
            self.parent[key] = root
            key = parent
        return root

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            if ra < rb:
                self.parent[rb] = ra
            else:
                self.parent[ra] = rb


def build_components(items: list[dict]) -> list[dict]:
    """Merge paragraph groups that share normalized sentences/text."""
    uf = UnionFind()
    for item in items:
        uf.add(para_group_id(item))

    for field, splitter in (("ja", split_ja_sentences), ("bn", split_bn_sentences)):
        seen: dict[str, str] = {}
        for item in items:
            gid = para_group_id(item)
            units = splitter(item[field]) or [item[field]]
            for unit in units:
                key = norm_text(unit)
                if not key:
                    continue
                other = seen.get(key)
                if other is not None and other != gid:
                    uf.union(other, gid)
                else:
                    seen[key] = gid

    grouped: dict[str, list[dict]] = collections.defaultdict(list)
    for item in items:
        grouped[uf.find(para_group_id(item))].append(item)

    components = []
    for root in sorted(grouped):
        members = sorted(grouped[root], key=lambda x: x["id"])
        components.append({
            "root": root,
            "gids": sorted({para_group_id(x) for x in members}),
            "items": members,
            "category": members[0]["category"],
        })
    return components


def proportional_quotas(counts: dict[str, int], target_total: int) -> dict[str, int]:
    total = sum(counts.values())
    raw = {cat: counts[cat] * target_total / total for cat in counts}
    quotas = {cat: int(math.floor(raw[cat])) for cat in counts}
    remainder = target_total - sum(quotas.values())
    order = sorted(counts, key=lambda cat: (-(raw[cat] - quotas[cat]), cat))
    for cat in order[:remainder]:
        quotas[cat] += 1
    return quotas


def take_components(
    pool: dict[str, list[dict]],
    quotas: dict[str, int],
    target_total: int,
    rng: random.Random,
    split_name: str,
) -> list[dict]:
    """Pick whole components per category, then top up globally to target."""
    picked: list[dict] = []
    used_items = 0
    for cat in sorted(quotas):
        comps = pool.get(cat, [])
        rng.shuffle(comps)
        quota = quotas[cat]
        rest: list[dict] = []
        used_cat = 0
        for comp in comps:
            size = len(comp["items"])
            if used_cat + size <= quota:
                picked.append(comp)
                used_cat += size
                used_items += size
            else:
                rest.append(comp)
        pool[cat] = rest

    shortfall = target_total - used_items
    if shortfall > 0:
        for cat in sorted(pool):
            if shortfall <= 0:
                break
            rest = pool[cat]
            keep: list[dict] = []
            for comp in rest:
                size = len(comp["items"])
                if size <= shortfall:
                    picked.append(comp)
                    shortfall -= size
                    used_items += size
                else:
                    keep.append(comp)
            pool[cat] = keep
    if used_items != target_total:
        raise RuntimeError(
            f"{split_name}: could only allocate {used_items}/{target_total} items "
            "without splitting a group"
        )
    return picked


def assign_splits(
    items: list[dict], dev_size: int, test_size: int, seed: int
) -> dict[str, list[dict]]:
    components = build_components(items)
    cat_counts = collections.Counter(x["category"] for x in items)

    pool: dict[str, list[dict]] = collections.defaultdict(list)
    for comp in components:
        pool[comp["category"]].append(comp)
    for cat in pool:
        pool[cat].sort(key=lambda c: c["root"])

    rng = random.Random(seed)
    dev_quotas = proportional_quotas(dict(cat_counts), dev_size)
    test_quotas = proportional_quotas(dict(cat_counts), test_size)

    dev_comps = take_components(pool, dev_quotas, dev_size, rng, "dev")
    test_comps = take_components(pool, test_quotas, test_size, rng, "test")
    train_comps = [comp for cat in sorted(pool) for comp in pool[cat]]

    assert len(dev_comps) + len(test_comps) + len(train_comps) == len(components)

    splits: dict[str, list[dict]] = {"train": [], "dev": [], "test": []}
    for name, comps in (("train", train_comps), ("dev", dev_comps), ("test", test_comps)):
        for comp in comps:
            splits[name].extend(comp["items"])
        splits[name].sort(key=lambda x: x["id"])
    return splits


def paragraph_rows(items: list[dict], split: str) -> list[dict]:
    rows = []
    for item in items:
        rows.append({
            "id": f"bn_ja_gq-{item['id']}",
            "src_lang": "ja",
            "tgt_lang": "bn",
            "source": item["ja"],
            "target": item["bn"],
            "domain": item["category"],
            "style": "paragraph",
            "provenance": f"good_quality:{item['source_file']}",
            "license": "unknown",
            "license_tier": "unknown",
            "split": split,
        })
    return rows


def sentence_rows(items: list[dict]) -> list[dict]:
    rows: list[dict] = []
    for item in items:
        bn_sentences = split_bn_sentences(item["bn"])
        ja_sentences = split_ja_sentences(item["ja"])
        if not bn_sentences or len(bn_sentences) != len(ja_sentences):
            continue
        for ja, bn in zip(ja_sentences, bn_sentences):
            if len(ja) > 90 or len(bn) > 170:
                continue
            rows.append({
                "id": para_group_id(item),
                "src_lang": "ja",
                "tgt_lang": "bn",
                "source": ja,
                "target": bn,
                "category": item["category"],
            })
    return rows


def build_tiny_sets(
    train_sentence_rows: list[dict],
    train_group_ids: set[str],
    dev_test_items: list[dict],
    heldout_sentence_rows: list[dict],
    seed: int,
) -> tuple[list[dict], list[dict]]:
    # Every source unit in dev/test (even unaligned paragraphs) is forbidden.
    heldout_norm = {norm_text(r["source"]) for r in heldout_sentence_rows}
    for item in dev_test_items:
        heldout_norm.add(norm_text(item["ja"]))
        heldout_norm.update(norm_text(s) for s in split_ja_sentences(item["ja"]))

    train_norm = {norm_text(r["source"]) for r in train_sentence_rows}
    leaked = train_norm & heldout_norm
    if leaked:
        raise RuntimeError(f"train/heldout source-sentence leakage: {len(leaked)}")

    # Deduplicate source sentences inside train before sampling tiny sets.
    seen: set[str] = set()
    by_cat: dict[str, list[dict]] = collections.defaultdict(list)
    for row in train_sentence_rows:
        key = norm_text(row["source"])
        if key in seen:
            continue
        seen.add(key)
        if row["id"] not in train_group_ids:
            raise RuntimeError(f"tiny candidate not from train paragraph: {row['id']}")
        by_cat[row["category"]].append(row)

    rng = random.Random(seed)
    categories = sorted(by_cat)
    for cat in categories:
        rng.shuffle(by_cat[cat])

    pool: list[dict] = []
    index = 0
    max_pool = min(400, sum(len(v) for v in by_cat.values()))
    while len(pool) < max_pool:
        progressed = False
        for cat in categories:
            if index < len(by_cat[cat]):
                pool.append(by_cat[cat][index])
                progressed = True
                if len(pool) >= max_pool:
                    break
        if not progressed:
            break
        index += 1

    if len(pool) < 120:
        raise RuntimeError(f"not enough train-only sentences for tiny sets: {len(pool)}")

    tiny_train_raw, tiny_heldout_raw = pool[:100], pool[100:120]
    tiny_keys = ("src_lang", "tgt_lang", "source", "target", "category")
    tiny_train = [{k: r[k] for k in tiny_keys} for r in tiny_train_raw]
    tiny_heldout = [{k: r[k] for k in tiny_keys} for r in tiny_heldout_raw]

    def norm_rows(rows: list[dict]) -> set[str]:
        return {norm_text(r["source"]) for r in rows}

    train_keys = norm_rows(tiny_train)
    held_keys = norm_rows(tiny_heldout)
    if len(train_keys) != len(tiny_train) or len(held_keys) != len(tiny_heldout):
        raise RuntimeError("duplicate source text inside tiny sets")
    if train_keys & held_keys:
        raise RuntimeError("tiny train and tiny heldout overlap")
    if (train_keys | held_keys) & heldout_norm:
        raise RuntimeError("tiny sets overlap dev/test source text")
    return tiny_train, tiny_heldout


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--corpus",
        default="data/good quality/bn_ja_all_by_category_v2.json",
        help="path to the v2 canonical corpus JSON",
    )
    parser.add_argument(
        "--train-out",
        default="data/interim/bn_ja_goodquality_train.jsonl",
    )
    parser.add_argument(
        "--dev-out",
        default="data/eval/bn_ja_goodquality_dev.jsonl",
    )
    parser.add_argument(
        "--test-out",
        default="data/eval/bn_ja_goodquality_test.jsonl",
    )
    parser.add_argument(
        "--train-sentences-out",
        default="data/interim/bnja_train_sentences.jsonl",
    )
    parser.add_argument(
        "--heldout-sentences-out",
        default="data/interim/bnja_heldout_sentences.jsonl",
    )
    parser.add_argument(
        "--tiny-train-out",
        default="data/interim/_tiny100_train.jsonl",
    )
    parser.add_argument(
        "--tiny-heldout-out",
        default="data/interim/_tiny20_heldout.jsonl",
    )
    parser.add_argument("--dev-size", type=int, default=118)
    parser.add_argument("--test-size", type=int, default=118)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    corpus_path = resolve_path(args.corpus)
    doc = json.loads(corpus_path.read_text(encoding="utf-8"))
    items = [x for v in doc["categories"].values() for x in v]
    items.sort(key=lambda x: x["id"])

    assert len(items) == 1482, f"expected 1482 pairs, got {len(items)}"
    assert [x["id"] for x in items] == list(range(1, 1483)), "ids must be 1..1482"
    gids = [para_group_id(x) for x in items]
    assert len(gids) == len(set(gids)), "paragraph/group ids are not unique"

    splits = assign_splits(items, args.dev_size, args.test_size, args.seed)
    dev_test_items = splits["dev"] + splits["test"]
    assert len(dev_test_items) == args.dev_size + args.test_size
    assert sum(len(v) for v in splits.values()) == len(items)

    train_gids = {para_group_id(x) for x in splits["train"]}
    dev_gids = {para_group_id(x) for x in splits["dev"]}
    test_gids = {para_group_id(x) for x in splits["test"]}
    group_overlaps = {
        "train∩dev": len(train_gids & dev_gids),
        "train∩test": len(train_gids & test_gids),
        "dev∩test": len(dev_gids & test_gids),
    }
    if any(group_overlaps.values()):
        raise RuntimeError(f"group leakage detected: {group_overlaps}")

    para_sources = {
        name: {norm_text(x["ja"]) for x in rows}
        for name, rows in splits.items()
    }
    para_source_overlaps = {
        "train∩dev": len(para_sources["train"] & para_sources["dev"]),
        "train∩test": len(para_sources["train"] & para_sources["test"]),
        "dev∩test": len(para_sources["dev"] & para_sources["test"]),
    }
    if any(para_source_overlaps.values()):
        raise RuntimeError(f"paragraph source overlap: {para_source_overlaps}")

    # Paragraph-level files.
    split_files = {
        "train": resolve_path(args.train_out),
        "dev": resolve_path(args.dev_out),
        "test": resolve_path(args.test_out),
    }
    for name in ("train", "dev", "test"):
        write_jsonl(split_files[name], paragraph_rows(splits[name], name))

    # Sentence-level files.
    train_sentences = sentence_rows(splits["train"])
    heldout_sentences = sentence_rows(dev_test_items)
    write_jsonl(resolve_path(args.train_sentences_out), train_sentences)
    write_jsonl(resolve_path(args.heldout_sentences_out), heldout_sentences)

    train_sent_gids = {r["id"] for r in train_sentences}
    held_sent_gids = {r["id"] for r in heldout_sentences}
    sent_gid_overlap = len(train_sent_gids & held_sent_gids)
    train_sent_sources = {norm_text(r["source"]) for r in train_sentences}
    held_sent_sources = {norm_text(r["source"]) for r in heldout_sentences}
    sent_source_overlap = len(train_sent_sources & held_sent_sources)
    if sent_gid_overlap or sent_source_overlap:
        raise RuntimeError(
            "sentence split leakage: "
            f"paragraph_ids={sent_gid_overlap}, sources={sent_source_overlap}"
        )

    # Tiny sets from train only.
    tiny_train, tiny_heldout = build_tiny_sets(
        train_sentences,
        train_gids,
        dev_test_items,
        heldout_sentences,
        args.seed,
    )
    write_jsonl(resolve_path(args.tiny_train_out), tiny_train)
    write_jsonl(resolve_path(args.tiny_heldout_out), tiny_heldout)

    tiny_train_keys = {norm_text(r["source"]) for r in tiny_train}
    tiny_held_keys = {norm_text(r["source"]) for r in tiny_heldout}
    heldout_all_norm = set(held_sent_sources)
    for item in dev_test_items:
        heldout_all_norm.add(norm_text(item["ja"]))
        heldout_all_norm.update(norm_text(s) for s in split_ja_sentences(item["ja"]))
    tiny_devtest_overlap = len((tiny_train_keys | tiny_held_keys) & heldout_all_norm)
    tiny_internal_overlap = len(tiny_train_keys & tiny_held_keys)
    empty_splits = [name for name, rows in splits.items() if not rows]
    if empty_splits:
        raise RuntimeError(f"empty splits: {empty_splits}")
    if tiny_devtest_overlap or tiny_internal_overlap:
        raise RuntimeError(
            "tiny set leakage: "
            f"dev/test={tiny_devtest_overlap}, internal={tiny_internal_overlap}"
        )

    # Summary.
    print("\nSPLIT SUMMARY")
    header = f"{'split':<14} {'pairs':>6} {'groups':>7} {'sentences':>10}"
    print(header)
    print("-" * len(header))
    print(f"{'train':<14} {len(splits['train']):>6} {len(train_gids):>7} {len(train_sentences):>10}")
    print(f"{'dev':<14} {len(splits['dev']):>6} {len(dev_gids):>7} {len(sentence_rows(splits['dev'])):>10}")
    print(f"{'test':<14} {len(splits['test']):>6} {len(test_gids):>7} {len(sentence_rows(splits['test'])):>10}")
    print("-" * len(header))
    all_groups = train_gids | dev_gids | test_gids
    print(f"{'total':<14} {sum(len(v) for v in splits.values()):>6} {len(all_groups):>7} {len(train_sentences) + len(heldout_sentences):>10}")
    print(f"{'tiny100_train':<14} {len(tiny_train):>6}")
    print(f"{'tiny20_heldout':<14} {len(tiny_heldout):>6}")

    print("\nOVERLAP CHECKS (all must be 0)")
    print(f"  group overlap train/dev             : {group_overlaps['train∩dev']}")
    print(f"  group overlap train/test            : {group_overlaps['train∩test']}")
    print(f"  group overlap dev/test              : {group_overlaps['dev∩test']}")
    print(f"  paragraph source overlap train/dev  : {para_source_overlaps['train∩dev']}")
    print(f"  paragraph source overlap train/test : {para_source_overlaps['train∩test']}")
    print(f"  paragraph source overlap dev/test   : {para_source_overlaps['dev∩test']}")
    print(f"  sentence paragraph-id overlap       : {sent_gid_overlap}")
    print(f"  sentence source overlap train/held  : {sent_source_overlap}")
    print(f"  tiny internal overlap train/heldout : {tiny_internal_overlap}")
    print(f"  tiny overlap with dev/test sources  : {tiny_devtest_overlap}")
    print(f"  canonical pairs accounted for       : {sum(len(v) for v in splits.values())}/{len(items)}")
    print(f"  verified/unverified pair tags       : "
          f"{sum(1 for x in items if x.get('verified') is True)}/"
          f"{sum(1 for x in items if x.get('verified') is False)}")


if __name__ == "__main__":
    main()
