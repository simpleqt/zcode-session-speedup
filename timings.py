"""Summarize desktop timings locally. No prompts, paths or session IDs are emitted."""

import argparse
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def summary(lines):
    samples = defaultdict(list)
    counts = Counter()
    for line in lines:
        if "[renderer]" not in line or "{" not in line:
            continue
        try:
            d = json.loads(line[line.index("{") :])
        except ValueError:
            continue
        if not isinstance(d, dict):
            continue
        event = d.get("event")
        if event == "v4.local.open_time":
            if d.get("status") != "success":
                counts["unsuccessful"] += 1
                continue
            kind = d.get("openKind")
            if kind not in ("cold", "warm", "keep_warm"):
                kind = "other"
            for k in (
                "totalMs",
                "hostPrepareMs",
                "cliRequestMs",
                "initialFrameTransportMs",
                "rendererSnapshotApplyMs",
                "reactRenderMs",
                "paintToInteractiveMs",
            ):
                v = d.get(k)
                if type(v) in (int, float) and 0 <= v < 86400000:
                    samples[kind + "." + k].append(v)
        elif "conversation store connect completed" in line and d.get("mode") in (
            "snapshot",
            "resume",
        ):
            counts[d["mode"]] += 1
        elif event == "v4.session_data.acquire" and str(
            d.get("sessionId", "")
        ).startswith("sess_subagent_"):
            counts["child_leases"] += 1
    return {
        "counts": dict(counts),
        "ms": {
            k: {
                "n": len(v),
                "median": statistics.median(v),
                "p95": sorted(v)[math.ceil(len(v) * 0.95) - 1],
            }
            for k, v in sorted(samples.items())
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("log", type=Path)
    with p.parse_args().log.open(encoding="utf8", errors="replace") as f:
        print(json.dumps(summary(f), indent=2))
