"""Aggregate verified HoloBoxing scores by policy SHA and ordered red/blue pairing."""
import argparse
import json
import re
from collections import defaultdict, Counter
from pathlib import Path


def read_finalists(path):
    names = defaultdict(list)
    for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            key, label = raw.strip().split(None, 1)
        except ValueError:
            raise ValueError(f"{path}, line {number}: expected SHA and file") from None
        if not re.fullmatch(r"[a-fA-F0-9]{64}", key):
            raise ValueError(f"{path}, line {number}: invalid SHA-256")
        name = label.removeprefix("*")
        if name not in names[key.lower()]:
            names[key.lower()].append(name)
    if not names:
        raise ValueError("Empty finalist manifest")
    return dict(names)


def group_games(scores):
    groups = defaultdict(dict)
    for index, row in enumerate(scores):
        s = row.get("summary", row)
        ids = tuple(x.lower() for x in s["model_id"])
        if len(ids) != 2 or not all(re.fullmatch(r"[a-f0-9]{64}", x) for x in ids):
            raise ValueError(f"Invalid model_id at row {index}")
        outcome = {k: s[k] for k in ("final_score", "winner", "hit_count", "fall_count", "end_reason")}
        for key in ("ko_count", "knockdown_count"):
            if key in s:
                outcome[key] = s[key]
        if outcome["winner"] not in (0, 1, None) or outcome["end_reason"] == "INCOMPLETE":
            raise ValueError(f"Invalid outcome at row {index}")
        for key in ("final_score", "hit_count", "fall_count", "ko_count", "knockdown_count"):
            if key in outcome and (len(outcome[key]) != 2 or not all(type(x) is int and x >= 0 for x in outcome[key])):
                raise ValueError(f"Invalid {key} at row {index}")
        # Measured FPS and latency can vary between otherwise identical replays.
        signature = json.dumps(outcome, sort_keys=True)
        game = groups[ids].setdefault(signature, {"outcome": outcome, "sources": []})
        game["sources"].append({"row": index, "league": row["league"], "file": row["file"]})
    return groups


def counts(rows):
    tally = Counter(row["outcome"] for row in rows)
    return {"games": len(rows), "wins": tally["win"], "draws": tally["draw"], "losses": tally["loss"],
            **{k: sum(row[k] for row in rows) for k in
               ("hits_for", "hits_against", "score_for", "score_against", "falls_for", "falls_against")}}


def assemble(scores, finalists):
    groups = group_games(scores)
    conflicts, self_pairs, games = [], [], []
    by_model = defaultdict(list)
    for (red, blue), variants in sorted(groups.items()):
        pair = {"red": red, "blue": blue}
        if len(variants) > 1:
            conflicts.append({**pair, "variants": list(variants.values())})
            continue
        data = next(iter(variants.values()))
        if red == blue:
            self_pairs.append({**pair, **data})
            continue
        games.append({**pair, **data})
        result = data["outcome"]
        for seat, (candidate, opponent) in enumerate(((red, blue), (blue, red))):
            if candidate not in finalists:
                continue
            other = 1 - seat
            win = result["winner"]
            by_model[candidate].append({
                "opponent": opponent, "side": ("red", "blue")[seat],
                "outcome": "draw" if win is None else "win" if win == seat else "loss",
                "hits_for": result["hit_count"][seat], "hits_against": result["hit_count"][other],
                "falls_for": result["fall_count"][seat], "falls_against": result["fall_count"][other],
                "score_for": result["final_score"][seat], "score_against": result["final_score"][other],
            })
    candidates = []
    for sha, aliases in finalists.items():
        rows = by_model[sha]
        opponents = []
        for opponent in sorted({r["opponent"] for r in rows}):
            played = [r for r in rows if r["opponent"] == opponent]
            opponents.append({
                "sha256": opponent, "aliases": finalists.get(opponent, []),
                **counts(played), "both_colors": {r["side"] for r in played} == {"red", "blue"},
                "sides": {r["side"]: {k: v for k, v in r.items() if k not in ("opponent", "side")} for r in played},
            })
        candidates.append({
            "sha256": sha, "aliases": aliases, **counts(rows), "different_opponents": len(opponents),
            "opponents_hit": sum(r["hits_for"] > 0 for r in opponents),
            "opponents_positive_hit_diff": sum(r["hits_for"] > r["hits_against"] for r in opponents),
            "opponents_positive_score_diff": sum(r["score_for"] > r["score_against"] for r in opponents),
            "opponents_more_wins_than_losses": sum(r["wins"] > r["losses"] for r in opponents),
            "by_side": {side: counts([r for r in rows if r["side"] == side]) for side in ("red", "blue")},
            "by_opponent": opponents,
        })
    return {
        "input_rows": len(scores), "unique_ordered_pairs": len(groups),
        "clean_nonself_ordered_pairs": len(games), "excluded_conflicting_pairs": len(conflicts),
        "excluded_nonconflicting_self_pairs": len(self_pairs),
        "method": "Pool unique ordered red/blue pairs across leagues. Omit self-pairs and all inconsistent repeated pairs. Opponent-level net differences sum the available colors; both_colors identifies complete swaps. falls_for counts the candidate falling.",
        "candidates": candidates, "games": games, "conflicts": conflicts, "self_games": self_pairs,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scores", type=Path, help="verified-scores.json")
    ap.add_argument("finalists", type=Path, help="sha256sum-format finalist manifest")
    ap.add_argument("--out", type=Path, required=True, help="JSON output file")
    args = ap.parse_args()
    if args.out.resolve() in (args.scores.resolve(), args.finalists.resolve()):
        ap.error("Choose an output file different from either input")
    scores = json.loads(args.scores.read_text(encoding="utf-8-sig"))
    if not isinstance(scores, list):
        raise ValueError("Expected a list of verified score records")
    result = assemble(scores, read_finalists(args.finalists))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(scores)} rows; {result['clean_nonself_ordered_pairs']} clean nonself ordered pairs; "
          f"{result['excluded_conflicting_pairs']} conflicting pairs excluded.")
    for c in result["candidates"]:
        print(f"{c['aliases'][0]} | {c['wins']}W {c['draws']}D {c['losses']}L | "
              f"hits {c['hits_for']}-{c['hits_against']} | falls {c['falls_for']}-{c['falls_against']} | "
              f"hit opponents {c['opponents_hit']}/{c['different_opponents']} | "
              f"positive hit difference against {c['opponents_positive_hit_diff']}")


if __name__ == "__main__":
    main()
