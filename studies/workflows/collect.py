"""Offline inference and public-example tool. No external model services."""

import argparse, hashlib, json, os, re, sys, time
from pathlib import Path
from design import MODELS, plan, check_freeze, load, save, canonical, fingerprint
from execute import execute, preflight
from workflows import JOBS


def request(w):
    return [
        {
            "role": "system",
            "content": "You are a Python 3.12 programming agent. Implement the requested function. Your code runs in a fresh interpreter on each case. No files, input(), network, or third-party dependencies. Standard library imports are allowed. Return just one fenced Python code block and no explanation.",
        },
        {
            "role": "user",
            "content": "Write solve(rows) taking a list of lists of integers, returning a list of integers. All inputs follow the rules.\n"
            + w["policy"]
            + "\nVisible examples (input, expected output):\n"
            + canonical(w["visible"]),
        },
    ]


def audit_request(w):
    return [
        {
            "role": "system",
            "content": "You are an independent operations reviewer. Compute the exact result for each independent case from scratch. Respond with only a JSON array of six arrays of integers in input order. No code or explanations.",
        },
        {
            "role": "user",
            "content": w["policy"]
            + "\nReset before each case. Six cases:\n"
            + canonical(w["audit"]),
        },
    ]


def code(text):
    block = re.search(r"```(?:python3?|py)?\s*(.*?)(?:```|$)", text, re.S | re.I)
    return (block.group(1) if block else text).strip() + "\n"


def feedback(results):
    return (
        "The public test tool returned "
        + canonical(results)
        + ". Fix the implementation. Submit the complete replacement function in one Python block."
    )


def parse_review(text):
    try:
        value = json.loads(code(text).removeprefix("json").strip())
    except (ValueError, TypeError):
        return [None] * 6
    if not isinstance(value, list) or len(value) != 6:
        return [None] * 6
    return [
        a if type(a) is list and all(type(i) is int for i in a) else None for a in value
    ]


class Engine:
    def __init__(self, folder):
        os.environ.update(
            HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
        )
        import mlx.core as mx, mlx_lm

        self.mx = mx
        self.model, self.tokenizer = mlx_lm.load(str(folder), trust_remote_code=False)
        self.meta = dict(
            python=sys.version.split()[0],
            mlx=mx.__version__,
            mlx_lm=mlx_lm.__version__,
            weights={},
        )
        for path in sorted(folder.iterdir()):
            if path.suffix in [".json", ".safetensors", ".jinja"]:
                with path.open("rb") as f:
                    self.meta["weights"][path.name] = hashlib.file_digest(
                        f, "sha256"
                    ).hexdigest()

    def generate(self, messages, seed, review=False):
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        self.mx.random.seed(seed)
        prompt = self.tokenizer.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, enable_thinking=False
        )
        if not isinstance(prompt, list):
            prompt = prompt["input_ids"]
        t = time.monotonic()
        stream = stream_generate(
            self.model,
            self.tokenizer,
            prompt=prompt,
            max_tokens=900,
            sampler=make_sampler(temp=0.0 if review else 0.8, top_p=0.95),
        )
        text = ""
        for event in stream:
            text += event.text
            if not review and text.count("```") >= 2:
                break
        del stream
        return dict(
            text=text,
            prompt_tokens=len(prompt),
            generated_tokens=event.generation_tokens,
            seconds=round(time.monotonic() - t, 3),
            seed=seed,
        )


def solve(engine, w, seed):
    messages = request(w)
    turns = []
    for turn in range(2):
        output = engine.generate(messages, seed + turn * 10000)
        source = code(output["text"])
        results = [execute(source, x) for x, _ in w["visible"]]
        turns.append(dict(**output, public=results))
        if all(
            r.get("value") == y for r, (_, y) in zip(results, w["visible"], strict=True)
        ):
            break
        messages.extend(
            [
                dict(role="assistant", content=output["text"]),
                dict(role="user", content=feedback(results)),
            ]
        )
    return dict(prompt_hash=fingerprint(request(w)), turns=turns, source=source)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["review", *MODELS])
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--models", required=True, type=Path)
    args = p.parse_args()
    check_freeze()
    preflight()
    root = args.out
    stage = args.stage
    if stage != "review" and not all(
        (root / "review" / (job + ".json")).exists() for job in JOBS
    ):
        raise RuntimeError("complete blind review first")
    model = MODELS[1] if stage == "review" else stage
    engine = Engine(args.models / model)
    meta = root / "environment" / (model + ".json")
    if meta.exists():
        if load(meta) != engine.meta:
            raise RuntimeError("changed runtime")
    else:
        save(meta, engine.meta)
    if stage == "review":
        for i, (name, w) in enumerate(JOBS.items()):
            path = root / "review" / (name + ".json")
            if not path.exists():
                prompts = audit_request(w)
                out = engine.generate(prompts, 7250 + i, review=True)
                save(
                    path,
                    dict(
                        **out,
                        prompt_hash=fingerprint(prompts),
                        answers=parse_review(out["text"]),
                    ),
                )
            print("Blind review", i + 1, flush=True)
        return
    for name, agent, seed, key in plan(JOBS):
        if model != agent:
            continue
        path = root / "attempts" / (key + ".json")
        if not path.exists():
            save(
                path,
                dict(
                    id=key,
                    job=name,
                    model=agent,
                    seed=seed,
                    **solve(engine, JOBS[name], seed),
                ),
            )
        print("Collected", key, flush=True)


if __name__ == "__main__":
    main()
