"""
eval_identity.py

Evaluates the vehicle-identity decoder (app.services.vehicle_identity.decoder.decode)
against the hand-checked gold corpus in tests/corpus/titles.jsonl.

For every row it decodes title + item specifics + make hint and compares field by
field with the gold labels (a null gold field is skipped: it was not determinable
from the text). Gold rows may carry "<field>_alt" lists of other acceptable slugs
(e.g. generation "e90" with alt "e92"; trim "st" with alt "st-3"). Engine size is
compared at 0.1 L resolution (1968 cc == 2.0 L == 1984 cc).

Reports:
- per-field accuracy, per-make accuracy, top confusions (gold -> decoded),
- "critical" accuracy: make, model, perf_badge and (when gold is not null)
  generation all right — the fields that decide which comparables are valid,
- "dangerous" errors: perf_badge wrong where gold or decoded is a hot/super car
  (a Golf R valued as an R-Line, or the reverse).

Usage (from the repo root):
    python3 tests/corpus/eval_identity.py [--limit 40] [--tag replica] [--make bmw]
                                          [--field trim] [--json] [--min 0.9]
Exit code 1 when critical accuracy is below --min, 2 when the decoder is missing.
"""
import argparse
import importlib
import json
import logging
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "titles.jsonl")
BACKEND = os.path.join(HERE, "..", "..", "backend")

FIELDS = ("make", "model", "generation", "trim", "perf_badge", "performance", "fuel", "engine_cc", "transmission",
          "year", "variant")
HOT = ("hot", "super")

logger = logging.getLogger("eval_identity")


class DecoderMissing(Exception):
    """The decoder module (or its decode function) does not exist yet."""


def load_corpus(path=CORPUS):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_decoder():
    if BACKEND not in sys.path:
        sys.path.insert(0, BACKEND)
    try:
        module = importlib.import_module("app.services.vehicle_identity.decoder")
    except ModuleNotFoundError as exc:
        if "decoder" in str(exc) or "vehicle_identity" in str(exc):
            raise DecoderMissing("app.services.vehicle_identity.decoder is not there yet") from exc
        raise
    decode = getattr(module, "decode", None)
    if decode is None:
        raise DecoderMissing("app.services.vehicle_identity.decoder has no decode()")
    return decode


def _as_dict(identity):
    if identity is None:
        return {}
    if isinstance(identity, dict):
        return identity
    if hasattr(identity, "as_dict"):
        return identity.as_dict()
    return dict(vars(identity))


def _norm(value):
    if isinstance(value, str):
        return value.strip().lower()
    return value


def field_ok(field, gold, got):
    """True when the decoded value matches the gold label (or one of its alternatives)."""
    want = gold.get(field)
    if field == "engine_cc":
        if got is None:
            return False
        try:
            return round(int(want) / 100) == round(int(got) / 100)
        except (TypeError, ValueError):
            return False
    accepted = {_norm(want)} | {_norm(a) for a in gold.get(f"{field}_alt", []) or []}
    return _norm(got) in accepted


def perf_ok(gold, got):
    """perf_badge comparison; a null gold is a real label here (the car is NOT a perf model)."""
    want, have = gold.get("perf_badge"), _norm(got.get("perf_badge"))
    if want is None:
        return have is None or have in {_norm(a) for a in gold.get("perf_badge_alt", []) or []}
    return field_ok("perf_badge", gold, have)


def evaluate_row(row, decode):
    gold = row["gold"]
    got = _as_dict(decode(row["title"], row.get("specifics"), row.get("make_hint")))
    checks = {}
    for field in FIELDS:
        if field == "perf_badge":
            continue
        if gold.get(field) is None:
            continue
        if field not in got and field == "variant":
            continue                       # the decoder does not report a variant
        checks[field] = field_ok(field, gold, got.get(field))
    checks["perf_badge"] = perf_ok(gold, got)
    critical = checks.get("make", False) and checks.get("model", False) and checks["perf_badge"] and \
        checks.get("generation", True)
    gold_hot = gold.get("performance") in HOT and gold.get("perf_badge") is not None
    got_hot = _norm(got.get("performance")) in HOT and got.get("perf_badge") is not None
    dangerous = (not checks["perf_badge"]) and (gold_hot or got_hot)
    return {"title": row["title"], "tags": row.get("tags", []), "make": gold.get("make"), "gold": gold,
            "got": {k: got.get(k) for k in FIELDS if k in got}, "checks": checks, "critical": critical,
            "dangerous": dangerous}


def evaluate(rows, decode):
    return [evaluate_row(r, decode) for r in rows]


def summarise(results):
    per_field = defaultdict(lambda: [0, 0])
    per_make = defaultdict(lambda: [0, 0])
    per_tag = defaultdict(lambda: [0, 0])
    confusions = defaultdict(Counter)
    for res in results:
        for field, ok in res["checks"].items():
            per_field[field][0] += ok
            per_field[field][1] += 1
            if not ok and field in ("model", "generation", "trim", "perf_badge", "performance"):
                confusions[field][(str(res["gold"].get(field)), str(res["got"].get(field)))] += 1
        per_make[res["make"]][0] += res["critical"]
        per_make[res["make"]][1] += 1
        for tag in res["tags"]:
            per_tag[tag][0] += res["critical"]
            per_tag[tag][1] += 1
    n = len(results) or 1
    return {
        "rows": len(results),
        "critical_accuracy": sum(r["critical"] for r in results) / n,
        "dangerous": sum(r["dangerous"] for r in results),
        "per_field": {f: {"ok": v[0], "n": v[1], "acc": v[0] / v[1]} for f, v in sorted(per_field.items())},
        "per_make": {m: {"ok": v[0], "n": v[1], "acc": v[0] / v[1]} for m, v in sorted(per_make.items())},
        "per_tag": {t: {"ok": v[0], "n": v[1], "acc": v[0] / v[1]} for t, v in sorted(per_tag.items())},
        "confusions": {f: [{"gold": g, "got": d, "count": c} for (g, d), c in cnt.most_common(15)]
                       for f, cnt in confusions.items()},
    }


def filter_rows(rows, tag=None, make=None):
    out = rows
    if tag:
        out = [r for r in out if tag in r.get("tags", [])]
    if make:
        out = [r for r in out if r["gold"].get("make") == make]
    return out


def _print_report(summary, results, limit, field):
    out = sys.stdout.write
    out(f"rows: {summary['rows']}\n")
    out(f"CRITICAL accuracy (make+model+perf_badge+generation): {summary['critical_accuracy']:.3f}\n")
    out(f"DANGEROUS perf-badge errors (hot/super involved): {summary['dangerous']}\n\n")
    out("per-field accuracy:\n")
    for f, v in summary["per_field"].items():
        out(f"  {f:<13} {v['acc']:.3f}  ({v['ok']}/{v['n']})\n")
    out("\nper-make critical accuracy:\n")
    for m, v in sorted(summary["per_make"].items(), key=lambda kv: kv[1]["acc"]):
        out(f"  {str(m):<15} {v['acc']:.3f}  ({v['ok']}/{v['n']})\n")
    out("\nper-tag critical accuracy:\n")
    for t, v in sorted(summary["per_tag"].items(), key=lambda kv: kv[1]["acc"]):
        out(f"  {t:<20} {v['acc']:.3f}  ({v['ok']}/{v['n']})\n")
    out("\ntop confusions (gold -> decoded):\n")
    for f, items in summary["confusions"].items():
        out(f"  {f}:\n")
        for c in items[:10]:
            out(f"    {c['gold']} -> {c['got']}  x{c['count']}\n")
    failures = [r for r in results if r["dangerous"]] + [r for r in results if not r["critical"] and not r["dangerous"]]
    if field:
        failures = [r for r in results if r["checks"].get(field) is False]
    out(f"\nfailures (showing {min(limit, len(failures))} of {len(failures)}; dangerous first):\n")
    for r in failures[:limit]:
        bad = [f for f, ok in r["checks"].items() if not ok]
        flag = "DANGEROUS " if r["dangerous"] else ""
        out(f"- {flag}{r['title']}\n")
        for f in bad:
            out(f"    {f}: gold={r['gold'].get(f)!r} got={r['got'].get(f)!r}\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate the vehicle identity decoder against the gold corpus.")
    parser.add_argument("--corpus", default=CORPUS)
    parser.add_argument("--limit", type=int, default=40, help="max failures to list")
    parser.add_argument("--tag", help="only rows carrying this tag (e.g. replica, glued, badge-borrow)")
    parser.add_argument("--make", help="only rows of this make slug")
    parser.add_argument("--field", help="list failures of this field only")
    parser.add_argument("--json", action="store_true", help="print the summary (and failures) as JSON")
    parser.add_argument("--min", type=float, default=0.0, help="exit 1 when critical accuracy is below this")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.WARNING)
    try:
        decode = load_decoder()
    except DecoderMissing as exc:
        sys.stderr.write(f"decoder not available: {exc}\n")
        return 2
    rows = filter_rows(load_corpus(args.corpus), args.tag, args.make)
    results = evaluate(rows, decode)
    summary = summarise(results)
    if args.json:
        summary["failures"] = [r for r in results if not r["critical"] or r["dangerous"]][:args.limit]
        sys.stdout.write(json.dumps(summary, indent=2, default=str) + "\n")
    else:
        _print_report(summary, results, args.limit, args.field)
    return 1 if summary["critical_accuracy"] < args.min else 0


if __name__ == "__main__":
    sys.exit(main())
