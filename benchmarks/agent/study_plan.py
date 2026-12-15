"""Lock the local regression baseline before launching a model session."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import secrets
import subprocess
import study_development

from study import ROOT, REGRESSION, check_legacy, cohort, digest, stable

HERE = Path(__file__).resolve().parent
WWW = HERE / "tasks2/www"
ARM = "harness-host"
MODEL = "qwen4-35b-a3b-orca-abliterated"
SITE = "127.0.0.1:8899"
ENDPOINT = "http://127.0.0.1:8089/v1"
LIMITS = dict(uncached=80000, wall=420, calls=30)
# Only static toy samples and public/fixture document questions are in this run.
INCLUDED = frozenset(REGRESSION[i] for i in (0,1,2,9,10,11,12,13,18,19))
GUARD = dict(fileFocus=True, dailyFocus="legacy", listedReads="direct", readWorker=True,
             readFirst=True, compactCatalog=False, explicitSources=True, reviewSources="retry",
             textInput="paths", bareJson=True, sourceClause="records", verifyEdits=True,
             wordLimit=True, staticText="json", resumeScope=True)


def git(*args, cwd=ROOT):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def schedule(lane, arms, rounds, seed, *, release=False):
    if rounds < (5 if release or lane != "development" else 3):
        raise ValueError("Insufficient repeats")
    if len(arms) not in (1,2) or len(set(arms)) != len(arms):
        raise ValueError("One baseline or two distinct arms required")
    rng = random.Random(seed)
    items = []
    for r in range(1,rounds+1):
        order = list(cohort(lane))
        rng.shuffle(order)
        for case in order:
            pair = len(items)//len(arms)
            for arm in (arms if pair%2==0 else arms[::-1]):
                items.append(dict(index=len(items)+1, case=case, arm=arm, round=r, pair=pair+1))
    return items


def trace(nonce, row):
    # The first word encodes a matched sampling seed. The remaining words separate KV prefixes.
    pair = digest(stable([nonce,row["pair"]]))[:8]
    return pair + digest(stable([nonce,row]))[:24]


def files(e, task):
    base = Path(task.get("base") or e.FILES)
    result = {}
    for name in task["files"]:
        source = base/name
        for f in sorted(source.rglob("*")) if source.is_dir() else [source]:
            if f.is_symlink() or not f.resolve().is_relative_to(base.resolve()):
                raise ValueError("Unexpected input path")
            if not f.is_dir():
                result[f.relative_to(base).as_posix()] = sha(f)
    return result


def question(e, task):
    return task["prompt"].replace(e.REF_WWW,SITE) + e.SCOPE


def inputs(e):
    if tuple(t["id"] for t in e.TASKS)!=REGRESSION:
        raise ValueError("Frozen tasks changed")
    web = {f.name:sha(f) for f in sorted(WWW.glob("*.html")) if not f.is_symlink()}
    if not web:
        raise ValueError("Missing fixture pages")
    result = {}
    for task in e.TASKS:
        case = task["id"]
        probes = check_legacy(task, e.SELFTEST.get(case,(None,))[0])
        result[case] = dict(prompt=digest(question(e,task).encode()), files=files(e,task),
                            pages=web if e.REF_WWW in task["prompt"] else {},
                            probes=probes, eligible=case in INCLUDED, limits=LIMITS.copy())
    return result


def code():
    paths = ["harness", "scripts/proxy_metrics.py", "benchmarks/agent/*.py", "benchmarks/data/script_ban.json",
             "benchmarks/agent/overlay-*.yml", "benchmarks/text/quality/sec_tasks_hard.py"]
    names = git("ls-files","--",*paths).splitlines()
    data = {name:sha(ROOT/name) for name in names if name.endswith((".py",".mjs",".md",".yml",".json"))}
    ban = ROOT/"benchmarks/data/script_ban.json"
    if not json.loads(ban.read_bytes())["classes"]:
        raise ValueError("Missing script filter")
    data[ban.relative_to(ROOT).as_posix()] = sha(ban)
    for pattern in ("skills/*.md","guard/*.py","guard/*.mjs","tools/*.py","*.py"):
        for f in (ROOT/"harness").glob(pattern):
            data[f.relative_to(ROOT).as_posix()] = sha(f)
    return data


def inference(path, e):
    raw = json.loads(path.read_text(encoding="utf-8-sig"))
    args = raw["args"]
    opts = ("--expert-cache","--prefill","--max-context","--rope-scaling","--rope-scale",
            "--kv","--spec","--vram-reserve-mib","--conversation-cache-mib","--spec-min-p",
            "--ple-io","--kv-resident")
    flags = {k:args[args.index(k)+1] for k in opts if k in args}
    for v in flags.values():
        if any(c in v for c in ":/\\"):
            raise ValueError("Private inference argument")
    assets = {}
    for item in [raw["exe"], *args]:
        f = Path(raw["cwd"])/item
        if not item.startswith("-") and f.is_file():
            assets[f.name] = f.stat().st_size
    return dict(model=MODEL, context=524288, assets_bytes=assets, engine_sha256=sha(Path(raw["cwd"])/raw["exe"]),
                flags=flags, defaults={k:raw["sampling"][k] for k in ("temperature","top_p","top_k")},
                effort=raw["reasoning_effort"], seed_guaranteed=False,
                dsh=git("rev-parse","HEAD",cwd=e.DSH_DIR), python=platform.python_version(),
                node=subprocess.check_output(["node","--version"],text=True).strip(),
                guard=GUARD, profile="headless", compact_python="paths", local_title=True,
                proxy=["--lang-reminder","--usage-log","--isolate-prefix"])


def configure():
    os.environ.update(AGENT_TOOLS_MODE="host", AGENT_ADAPTIVE_CHECK="0", BENCH_PROXY_URL=ENDPOINT,
                      AGENT_TOOLS_HOST_WWW=SITE, BENCH_MODEL=MODEL, BENCH_CONTEXT="524288")
    import eval_run as e
    if e.ARM_LLM[ARM]!=ENDPOINT or e.www_of(ARM)!=SITE:
        raise ValueError("Endpoints changed")
    return e


def make(e, config, tag, seed, nonce, lane="regression"):
    # Some original generators shuffle sets. random.Random alone does not fix their order.
    if os.environ.get("PYTHONHASHSEED") != "31":
        raise ValueError("Start Python with PYTHONHASHSEED=31 before generating or checking inputs")
    rev = git("rev-parse", "--verify", "refs/tags/"+tag+"^{commit}")
    if git("status","--porcelain","--","harness","scripts/proxy_metrics.py","benchmarks/agent"):
        raise ValueError("Uncommitted inputs or runtime")
    if git("diff","--name-only",rev,"--","harness","scripts/proxy_metrics.py","benchmarks/agent"):
        raise ValueError("Source differs from tag")
    runtime=inference(config,e)
    if lane=="regression":
        tasks,rounds=inputs(e),5
        policy="null without independent evidence; legacy correctness graded separately"
    elif lane=="development":
        tasks,rounds=study_development.inputs(seed,e.SCOPE,LIMITS),3
        runtime["guard"]=dict(GUARD,trialTools=study_development.READ_ONLY)
        policy="exact public labels and references to the three source files"
    else:
        raise ValueError("Sealed evaluation requires a separate release claim")
    steps = schedule(lane,[ARM],rounds,seed)
    for item in steps:
        item["seed"] = 1 + int(trace(nonce,item)[:8],16)%2147483646
    return dict(version=1, lane=lane, tag=tag, commit=rev, seed=seed, nonce=nonce, rounds=rounds,
                python_hash_seed=31,
                order=steps, tasks=tasks, sources=code(), inference=runtime,
                cost="local", limits_policy="wall timeout; token and call ceilings checked after close",
                scope="static educational samples and document questions only" if lane=="regression"
                      else "offline synthetic CSV joins only",
                prefix="SHA256 of unique attempt id, first 16 hex characters, then LF",
                source_policy=policy)


def verify(plan, e, config):
    if stable(plan)!=stable(make(e,config,plan["tag"],plan["seed"],plan["nonce"],plan.get("lane","regression"))):
        raise ValueError("Plan, source or input drift")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("tag")
    parser.add_argument("config",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--seed",type=int,required=True)
    parser.add_argument("--lane",choices=("regression","development"),default="regression")
    args=parser.parse_args()
    locked=make(configure(),args.config,args.tag,args.seed,secrets.token_hex(16),args.lane)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x",encoding="utf8",newline="\n") as stream:
        print(json.dumps(locked,ensure_ascii=False,indent=2,sort_keys=True),file=stream)
    print(sha(args.output))
