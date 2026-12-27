"""Asks Wikipedia (no AI) whether every article of the everyday stories exists and is long enough for a long video."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import agents  # noqa: E402
import story_seeds  # noqa: E402

for angles, brand, topic, wiki in story_seeds.SEEDS:
    if "EVERYDAY" in angles:
        p = agents._wiki({"action": "query", "prop": "extracts", "explaintext": 1, "titles": wiki, "redirects": 1})["query"]["pages"][0]
        text = p.get("extract") or ""
        print(f"{len(text):6d} {'MISSING' if p.get('missing') else p.get('title')} | {brand} | {topic} | {' '.join(text[:150].split())}")
