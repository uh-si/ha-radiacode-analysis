import ast
import io
import os
import re
import sys
import tokenize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = re.compile(r"#\s*(noqa|type:\s*ignore|pragma)")


def py_problems(path):
    src = open(path, encoding="utf-8").read()
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT and not KEEP.search(tok.string):
            out.append(f"{tok.start[0]}: Kommentar {tok.string[:60]!r}")
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            b = node.body
            if b and isinstance(b[0], ast.Expr) and isinstance(b[0].value, ast.Constant) and isinstance(b[0].value.value, str):
                out.append(f"{b[0].lineno}: Docstring")
    return out


def js_strip(src):
    out, i, n, state = [], 0, len(src), None
    while i < n:
        c = src[i]
        if state is None:
            if src.startswith("/*", i):
                i = src.index("*/", i + 2) + 2
                continue
            if src.startswith("//", i):
                j = src.find("\n", i)
                i = n if j < 0 else j
                continue
            if c in "\"'`":
                state = c
            elif c == "/":
                k = len(out) - 1
                while k >= 0 and out[k] in " \t":
                    k -= 1
                p = out[k] if k >= 0 else ""
                if p in "(,=:[!&|?{};" or p == "\n" or "".join(out[-6:]).endswith("return"):
                    j, cls = i + 1, False
                    while j < n:
                        if src[j] == "\\":
                            j += 2
                            continue
                        if src[j] == "[":
                            cls = True
                        elif src[j] == "]":
                            cls = False
                        elif src[j] == "/" and not cls:
                            break
                        j += 1
                    out.append(src[i:j + 1])
                    i = j + 1
                    continue
            out.append(c)
            i += 1
            continue
        out.append(c)
        if c == "\\":
            out.append(src[i + 1])
            i += 2
            continue
        if c == state:
            state = None
        elif state == "`" and src.startswith("${", i):
            depth, j = 1, i + 2
            out.append("{")
            start = j
            while j < n and depth:
                if src[j] == "{":
                    depth += 1
                elif src[j] == "}":
                    depth -= 1
                j += 1
            out.append(js_strip(src[start:j - 1]))
            out.append("}")
            i = j
            continue
        i += 1
    return "".join(out)


def js_problems(path):
    src = open(path, encoding="utf-8").read()
    squash = lambda s: re.sub(r"\s+", "", s)  # noqa: E731
    return [] if squash(js_strip(src)) == squash(src) else ["Kommentar im JavaScript-Code"]


bad = 0
for base in ("custom_components", "test", "tools"):
    for dirpath, _, files in os.walk(os.path.join(ROOT, base)):
        if "__pycache__" in dirpath or os.path.join("frontend", "leaflet") in dirpath:
            continue
        for f in sorted(files):
            p = os.path.join(dirpath, f)
            probs = py_problems(p) if f.endswith(".py") else js_problems(p) if f.endswith(".js") else []
            for x in probs:
                print(f"{os.path.relpath(p, ROOT)}:{x}")
            bad += len(probs)
if bad:
    print(f"{bad} Kommentare gefunden")
    sys.exit(1)
print("Keine Kommentare im Code")
