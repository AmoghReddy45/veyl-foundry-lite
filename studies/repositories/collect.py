"""Paired response limits with exact shared prefixes and public-tool-only feedback."""

from pathlib import Path
import argparse, hashlib, json, os, time, sys
from patching import HERE, messages, digest, store, read
from development import DEV
from runtime import public

MODEL = "Qwen3.5-27B-4bit"
LOW = 900
DEV_MAX = 4096
SEEDS = 6


class Engine:
    def __init__(self, folder):
        os.environ.update(
            HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false"
        )
        import mlx.core as mx, mlx_lm

        self.mx = mx
        self.model, self.tokenizer = mlx_lm.load(str(folder), trust_remote_code=False)
        hashes = {}
        for path in sorted(folder.iterdir()):
            if path.suffix in {".json", ".safetensors", ".jinja"}:
                with path.open("rb") as f:
                    hashes[path.name] = hashlib.file_digest(f, "sha256").hexdigest()
        self.env = dict(
            model=MODEL,
            mlx=mx.__version__,
            mlx_lm=mlx_lm.__version__,
            python=sys.version.split()[0],
            sha256=hashes,
        )

    def generate(self, conversation, seed, cap):
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        self.mx.random.seed(seed)
        tok = self.tokenizer
        tokens = tok.apply_chat_template(
            conversation,
            tokenize=True,
            add_generation_prompt=True,
            enable_thinking=False,
        )
        if not isinstance(tokens, list):
            tokens = tokens["input_ids"]
        start = time.monotonic()
        events = stream_generate(
            self.model,
            tok,
            prompt=tokens,
            max_tokens=cap,
            sampler=make_sampler(temp=0.5, top_p=0.95),
        )
        answer = ""
        prefix = None
        for ev in events:
            answer += ev.text
            if ev.generation_tokens == LOW:
                prefix = answer
            if answer.rstrip().endswith("@@ END"):
                break
        del events
        return dict(
            text=answer,
            prefix=prefix,
            generated=ev.generation_tokens,
            input=len(tokens),
            seconds=round(time.monotonic() - start, 3),
            seed=seed,
            max_tokens=cap,
            prompt=digest(conversation),
        )


def next_messages(prompt, turn):
    note = json.dumps(turn["outcome"]["detail"], ensure_ascii=False)[:750]
    return prompt + [
        dict(role="assistant", content=turn["text"]),
        dict(
            role="user",
            content="Public tool feedback: "
            + note
            + "\nRetry from the ORIGINAL numbered source. Include the full set of replacements in @@ format, ending with @@ END. Only code edits. Keep it concise.",
        ),
    ]


def trial(work, engine, name, job, seed, cap):
    prompt = messages(work / "trees" / name / "parent", job)
    streams = []

    def sample(convo, round_no, limit):
        streams.append(engine.generate(convo, seed + round_no * 100000, limit))
        return len(streams) - 1

    def expose(index, limit):
        event = streams[index]
        text = event["prefix"] if event["generated"] > limit else event["text"]
        if text is None:
            raise ValueError("prefix unavailable")
        return dict(
            stream=index,
            text=text,
            tokens=min(limit, event["generated"]),
            outcome=public(work, name, job, text),
        )

    sample(prompt, 0, cap)
    low, high = [expose(0, limit) for limit in (LOW, cap)]
    arms = {"short": [low], "extended": [high]}
    if high["outcome"]["status"] != "pass":
        arms["extended"].append(
            expose(sample(next_messages(prompt, high), 1, cap), cap)
        )
    if low["outcome"]["status"] != "pass":
        if high == low:
            idx = 1
        else:
            idx = sample(next_messages(prompt, low), 1, LOW)
        arms["short"].append(expose(idx, LOW))
    for turns in arms.values():
        for turn in turns:
            del turn["text"]
    return dict(job=name, seed=seed, streams=streams, arms=arms)


def ceiling(dev):
    largest = max(e["generated"] for row in dev for e in row["streams"])
    return next((cap for cap in [2048, 3072, 4096] if 1.5 * largest <= cap), 4096)


def schedule(jobs, development):
    for rep in range(2 if development else SEEDS):
        for idx, (name, job) in enumerate(jobs.items()):
            yield name, job, (8100 if development else 15000) + 100 * idx + rep


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("models", type=Path)
    p.add_argument("--dev", action="store_true")
    a = p.parse_args()
    work = a.work.resolve()
    folder = work / "records"
    group = "development" if a.dev else "evaluation"
    if a.dev:
        jobs, cap = DEV, DEV_MAX
    else:
        from study import jobs, check_lock

        check_lock()
        cap = read(HERE / "lock.json")["cap"]
    engine = Engine(a.models / MODEL)
    env = folder / "model.json"
    if env.exists():
        if engine.env != read(env):
            raise ValueError("model environment changed")
    else:
        store(env, engine.env)
    finished = []
    for name, job, seed in schedule(jobs, a.dev):
        outfile = folder / group / f"{name}-{seed}.json"
        if not outfile.exists():
            store(outfile, trial(work, engine, name, job, seed, cap))
        finished.append(read(outfile))
        print(group, len(finished), name, seed, flush=True)
    if a.dev:
        print("Chosen response limit", ceiling(finished), flush=True)


if __name__ == "__main__":
    main()
