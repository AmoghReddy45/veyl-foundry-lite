"""A paired observation experiment with two ways to derive the expected outcome."""

# Every "a" edits a live object, "b" detaches and replaces it, "c" edits
# related state. Parentheses commit. Square brackets abort. - and + traverse
# history. ! attempts forbidden traversal inside an edit.
PROBES = ["(ab)-", "[ba]", "(a)(b)-+", "(b[a]c)", "(c)(ab)--+", "[(ac)b]"]
RESERVED = {
    "savepoints": [
        "[a]",
        "[ab]",
        "[ca(bc)a]",
        "[(bac)(ba)]",
        "(c)[ab](a)",
        "(a[c(ba)]c)",
    ],
    "recover": ["(a)-", "(ca)-+", "(abc)-+", "(b)(ac)--+", "(b)(ba)-", "(c)(a)(b)--+"],
    "branch": [
        "(b)(a)-[ca]+",
        "(b)(a)-(c)+",
        "(ca)-(b)-+",
        "(abc)-[b]+",
        "(bc)()-+",
        "(a)(ba)--(c)++",
    ],
    "evict": [
        "(a)(c)(b)---",
        "(b)(ba)(ac)---++",
        "(c)()(ab)---",
        "(ac)(a)(b)(c)----+",
        "(ba)(a)(c)---+++",
        "(b)(c)(a)--(a)+-",
    ],
    "nested": [
        "(a(b)c)-",
        "(ba[ac]a)-+",
        "((b)[a]c)-",
        "(c(a[b]c)a)-+",
        "([b](a)c)-",
        "(a[b(ac)]a)-",
    ],
    "reuse": [
        "(ba)-+(ac)-+-+",
        "(a)(ba)-+(ca)--++",
        "([a]b(c))(ba[ac])--++",
        "(a[cb])(a(b))[cb]-+",
        "((ba)c)(abc)--++-",
        "[(bca)[ab]](ab)(ca)---++",
    ],
    "boundaries": [
        "(a!c)",
        "[b!a]",
        "(b)(!c)-+",
        "(c)[a!b]-",
        "(b)(a(!c)b)--",
        "(c)(a)-[!a]+",
    ],
}


def panel():
    return {
        "probe": [(s, 2, False) for s in PROBES],
        "reserved": [
            (s, limit, top)
            for family in RESERVED.values()
            for s in family
            for limit in (1, 2, 3)
            for top in (False, True)
        ],
    }


def compile_log(script, limit):
    """Represent the past and future as full sequences of surviving edit labels."""
    log = []
    past = []
    future = []
    starts = []
    answers = []
    for i, op in enumerate(script):
        if op in "([":
            starts.append((op, log[:]))
        elif op in "])":
            mark, old = starts.pop()
            if (mark, op) not in [("(", ")"), ("[", "]")]:
                raise ValueError(script)
            if op == "]":
                log = old
            elif not starts:
                past = (past + [old])[-limit:]
                future = []
        elif op in "abc":
            if not starts:
                raise ValueError(script)
            log.append(i)
        elif op == "!":
            if not starts:
                raise ValueError(script)
            answers.extend(["busy", "busy"])
        elif op in "+-":
            if starts:
                raise ValueError(script)
            src, dst = (past, future) if op == "-" else (future, past)
            answers.append(bool(src))
            if src:
                dst.append(log[:])
                log = src.pop()
        else:
            raise ValueError(script)
    if starts:
        raise ValueError(script)
    return log, answers


# The following three functions are embedded in an isolated worker.
def reference(checkpoint, x, limit, mode):
    """A separate implementation. Store operational inverse actions and a cursor."""
    from contextlib import contextmanager

    class History:
        def __init__(self):
            self.entries = []
            self.index = 0
            self.level = 0

        @contextmanager
        def edit(self):
            before = checkpoint()
            self.level += 1
            try:
                yield x
            except BaseException:
                if mode != "leaky":
                    before()
                raise
            else:
                if self.level == 1:
                    del self.entries[self.index :]
                    self.entries.append((before, checkpoint()))
                    self.entries = self.entries[-limit:]
                    self.index = len(self.entries)
            finally:
                self.level -= 1

        def undo(self):
            if self.level:
                raise RuntimeError
            if self.index == 0:
                return False
            self.index -= 1
            if mode != "skip_undo":
                self.entries[self.index][0]()
            return True

        def redo(self):
            if self.level:
                raise RuntimeError
            if self.index == len(self.entries):
                return False
            self.entries[self.index][1]()
            self.index += 1
            return True

    return History()


def run_one(build, case, phase, mode, observer):
    script, limit, top = case[:3]
    x, package, handle, append, replace, other, view, report, checkpoint = build("base")

    def label(i):
        return "v" + str(i)

    def change(i):
        op = script[i]
        if op == "a":
            append(handle(), label(i))
        elif op == "b":
            replace(label(i))
        else:
            other(label(i))

    # Warm the live object (including table caches) in every arm.
    view(handle())
    if mode == "erase":
        log, answers = case[3]
        for i in log:
            change(i)
        if phase == "probe":
            return {"fresh": view(handle()), "retained": view(handle())}
        if "!" in script:
            answers.append("invalid")
        append(handle(), "final")
        return {"api": answers, "continued": report()}

    if mode == "candidate":
        h = package.edit_history(x, limit=limit) if top else x.edit_history(limit=limit)
    else:
        h = reference(checkpoint, x, limit, mode)

    # Keep the plugin's own references. Which one should be active is
    # determined by the transaction log, never by candidate observations.
    active = handle()
    undo = []
    redo = []
    answers = []
    stream = iter(enumerate(script))

    class Cancel(BaseException):
        pass

    def visit(depth):
        nonlocal active
        for i, op in stream:
            if op in ")]":
                return
            if op in "([":
                original = active
                marker = Cancel()
                try:
                    with h.edit() as obj:
                        if obj is not x:
                            raise AssertionError("target identity")
                        visit(depth + 1)
                        if op == "[":
                            raise marker
                except Cancel as caught:
                    if caught is not marker or op != "[":
                        raise
                    active = original
                else:
                    if op == "[":
                        raise AssertionError("suppressed cancellation")
                    if depth == 0:
                        undo.append(original)
                        del undo[:-limit]
                        redo.clear()
            elif op in "abc":
                change(i)
                if op == "b":
                    active = handle()
            elif op in "-+":
                src, dst, method = (
                    (undo, redo, h.undo) if op == "-" else (redo, undo, h.redo)
                )
                value = method()
                answers.append(value if type(value) is bool else "non_boolean")
                if src:
                    dst.append(active)
                    active = src.pop()
            else:
                for method in [h.undo, h.redo]:
                    try:
                        method()
                    except RuntimeError:
                        answers.append("busy")
                    else:
                        answers.append("allowed")

    visit(0)
    if phase == "probe":

        def inspect_one(fn):
            try:
                return {"value": view(fn())}
            except Exception as exc:
                return {"exception": type(exc).__name__}

        if mode == "candidate":
            return inspect_one(handle if observer == "fresh" else lambda: active)
        fresh = inspect_one(handle)
        retained = inspect_one(lambda: active)
        return {
            "fresh": fresh.get("value", fresh),
            "retained": retained.get("value", retained),
        }

    if "!" in script:
        if mode == "candidate":
            try:
                unused = build("other")[0]
                if top:
                    package.edit_history(unused, limit=0)
                else:
                    unused.edit_history(limit=0)
            except ValueError:
                answers.append("invalid")
            else:
                answers.append("accepted")
        else:
            answers.append("invalid")
    # No identity assertions on the retained handle. Instead exercise it in
    # another successful edit, then observe the normal consumer of the result.
    with h.edit() as obj:
        if obj is not x:
            raise AssertionError("target identity")
        append(active, "final")
    return {"api": answers, "continued": report()}


def execute(build, cases, phase, mode, observer):
    result = []
    for case in cases:
        try:
            result.append(run_one(build, case, phase, mode, observer))
        except BaseException as e:
            result.append({"error": type(e).__name__})
    return result
