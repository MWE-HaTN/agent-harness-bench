"""Gate 3. Two blocks of three fresh greedy completions, with one field varied."""
import hashlib
import json
from pathlib import Path
import sys
import time

import arm_watch
import sampler_grid as grid
from strata_probe import MODEL


PROMPT = ("Continue this pattern for another 12 pairs, using only the words in the pattern. "
          "Output the continuation on one line, no punctuation.\n" + "blue green " * 16 + "blue green")


def run(folder, value):
    arm = {1: "neutral", 3: "strong"}[value]
    body = dict(model=MODEL, messages=[dict(role="user", content=PROMPT)], temperature=0,
                seed=20261216, repetition_penalty=value, penalty_last_n=4096,
                frequency_penalty=0, presence_penalty=0, min_p=0, max_tokens=64,
                chat_template_kwargs=dict(enable_thinking=False, preserve_thinking=True),
                stream=True, stream_options=dict(include_usage=True))
    with (folder / "outputs.jsonl").open("x", encoding="utf8") as log:
        for i in range(3):
            arm_watch.check(folder, arm)
            start = time.perf_counter()
            answer, calls, usage, ttft, reason = grid.completion(body, start, start + 90)
            row = dict(arm=arm, n=i+1, penalty=value, output=answer, ttft=ttft, finish=reason,
                       sha256=hashlib.sha256(answer.encode("utf8")).hexdigest(),
                       tokens=usage["completion_tokens"])
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
            print(json.dumps(row), flush=True)
            arm_watch.record(folder, arm, ttft)
            arm_watch.check(folder, arm)
            if calls or not answer or reason not in ("stop", "length"):
                raise RuntimeError("Invalid completion")


if __name__ == "__main__":
    run(Path(sys.argv[1]), float(sys.argv[2]))
