#!/usr/bin/env python3
"""Check a pinned proof, its catalogue target, and the independent review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import subprocess as sp
import time
from urllib.request import Request, urlopen



ROOT = Path(__file__).resolve().parent
PROJECT = {"number":1152,"mathlib":"56a005855ea17e0b0958f73ec801ae140b0a1679",
           "lean_commit":"eb6cafb7290e8bd5f2937522d8d804f58f02bafc",
           "fc_commit":"cb7ce829bfba29dc3254fc8d616ea4e2d39a493a",
           "repo":"wiesenthal/erdos-1152","commit":"3f992d22abc058d8f2df15e5d6f47717364e092a"}
N = PROJECT["number"]
REVIEW = f"Review{N}"
STANDARD = {"propext", "Classical.choice", "Quot.sound"}


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def run(cwd, *args, capture=False):
    return sp.run(args, cwd=cwd, check=True, text=True,
                  stdout=sp.PIPE if capture else None).stdout


def git(cwd, *args):
    return run(cwd, "git", "--no-optional-locks", "-c", "pack.threads=1",
               "-c", "index.threads=1", *args, capture=True).strip()


def retry(action):
    for attempt in range(3):
        try:
            return action()
        except (sp.CalledProcessError, OSError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def checkout(path, url, revision, folder=""):
    path.mkdir(parents=True, exist_ok=True)
    require(url.startswith("https://github.com/") and re.fullmatch("[0-9a-f]{40}", revision),
            "Only pinned public GitHub sources are expected")
    git(path, "init", "-q")
    git(path, "remote", "add", "origin", url)
    if folder:
        git(path, "sparse-checkout", "init", "--no-cone" if folder[0] == "/*" else "--cone")
        git(path, "sparse-checkout", "set", *folder)
    retry(lambda: git(path, "fetch", "-q", "--depth=1", "--no-tags",
                      *(["--filter=blob:none"] if folder else []), "origin", revision))
    retry(lambda: git(path, "checkout", "-q", "--detach", revision))
    require(git(path, "rev-parse", "HEAD") == revision, f"Revision mismatch in {path.name}")
    require(not git(path, "status", "--porcelain"), f"Dirty checkout: {path.name}")
    print("Verified", path.name, revision)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def screen(text, name):
    # This additional check does not replace the kernel checks below.
    code = re.sub(r"--[^\n]*", "", re.sub(r"/-.*?-/", "", text, flags=re.S))
    forbidden = r"\b(?:sorry|admit|axiom|unsafe|native_decide|sorryAx|run_cmd)\b"
    require(not re.search(forbidden, code), f"Unexpected token in {name}")
    require(not re.search(r"\bimport\s+Question\b", code), "Statement-only import")


def download(url, expected):
    def fetch():
        with urlopen(Request(url, headers={"User-Agent": "Lean-source-review"}), timeout=80) as r:
            return r.read()
    data = retry(fetch)
    require(digest(data) == expected, f"Source mismatch at {url}")
    return data


def reports(text, expected):
    rows = re.findall(r"'([^']+)' (?:depends on axioms:\s*\[([^\]]*)\]|does not depend on any axioms)", text)
    require([name for name, _ in rows] == expected and len(set(expected)) == len(expected),
            "Missing, duplicate or unexpected axiom report")
    for name, value in rows:
        actual = {v.strip() for v in value.split(",")} if value else set()
        require(actual <= STANDARD, f"Unexpected dependency for {name}: {actual}")


def libraries(work, modules):
    math = work / "mathlib"
    checkout(math, "https://github.com/leanprover-community/mathlib4", PROJECT["mathlib"])
    require((math / "lean-toolchain").read_bytes() == (ROOT / "lean-toolchain").read_bytes(),
            "Toolchain mismatch")
    folders = [math]
    for lib in json.loads((math / "lake-manifest.json").read_bytes())["packages"]:
        name = lib["name"]
        require(re.fullmatch(r"\w+", name), name)
        dest = math / ".lake/packages" / name
        checkout(dest, lib["url"], lib["rev"])
        folders.append(dest)
    require(len(folders) == 9 and len(modules) == 14, "Incomplete import set")
    cache = work / "cache"
    os.environ["MATHLIB_CACHE_DIR"] = str(cache)
    retry(lambda: run(math, "lake", "exe", "cache", "get", *modules))
    for folder in folders:
        require(not git(folder, "status", "--porcelain", "--untracked-files=no"), "Edited dependency")
    return [p / ".lake/build/lib/lean" for p in folders]


def prepare(work, local):
    files = [
        ("Solution.lean", PROJECT["repo"] + "/" + PROJECT["commit"] + "/Solution.lean",
         "8445bc147e69ba0470cdeebc51ec4475187b2858e39159cc6ceaf622e67da8c1"),
        ("FC1152.lean", "google-deepmind/formal-conjectures/" + PROJECT["fc_commit"] +
         "/FormalConjectures/ErdosProblems/1152.lean",
         "8d8b55a9a14fc62745d853da90297c02ba9d77b538fecedc01832d3176a8eb2e")]
    texts = []
    for name, path, sha in files:
        b = (Path(local) / name).read_bytes() if local else download(
            "https://raw.githubusercontent.com/" + path, sha)
        require(digest(b) == sha, name)
        texts.append(b.decode("utf8"))
    sol, fc = texts
    review = (ROOT / "Review1152.lean").read_text()
    screen(sol, "Solution")
    screen(review, REVIEW)
    def header(code, theorem):
        target = "theorem " + theorem + " :"
        require(code.count(target) == 1, theorem)
        return code.split(target)[1].split(":=")[0].strip()
    goal = header(fc, "erdos_1152")
    require(goal == header(sol, "erdos_1152") == header(sol, "published_statement")
            == header(review, "catalogue"), "Statement changed")
    mods = re.findall(r"^public import (Mathlib\.[\w.]+)$", sol, re.M)
    require(len(set(mods)) == 14 and len(mods) == len(re.findall(r"^.*\bimport\s+", sol, re.M)),
            "Import inventory")
    require(len(re.findall(r"^#print axioms ", sol, re.M)) == 42, "Upstream reports")
    require(re.findall(r"^import (\S+)", review, re.M) == ["Solution"], "Review imports")
    print("PASS exact upstream and Formal Conjectures bytes, four statement bodies, 14 imports")
    (work / "Solution.lean").write_text(sol)
    (work / "Review1152.lean").write_text(review)
    return mods, review


def prove(work, libs, review):
    os.environ["LEAN_PATH"] = os.pathsep.join(map(str, [work, *libs]))
    cmd = ["lean", "-j1", "-s65520", "-E", "hasSorry", "-Dformat.width=1000000"]
    for name in ("Solution", REVIEW):
        check = sp.run(cmd + ["-o", name + ".olean", name + ".lean"], cwd=work, text=True,
                       stdout=sp.PIPE, stderr=sp.STDOUT)
        print(check.stdout)
        require(check.returncode == 0, "Compilation failure in " + name)
        if name == "Solution":
            rows = re.findall(r"'([^']+)' (?:depends on axioms:|does not depend on any axioms)", check.stdout)
            require(len(rows) == 42 and "Erdos1152.erdos_1152" in rows, "Upstream report count")
            reports(check.stdout, rows)
        else:
            reports(check.stdout, ["Review1152.catalogue"])
    print("PASS all 42 upstream reports and catalogue review")
    for src, dst in [("1 ≤ n →", "2 ≤ n →"),
                     ("< (1 + ε n) * n", "≤ (1 + ε n) * n"),
                     ("(p n).eval x = f x", "(p n).eval x = f x + 1"),
                     ("¬ Tendsto", "Tendsto")]:
        require(review.count(src) == 1, src)
        (work / "Altered.lean").write_text(review.replace(src, dst))
        bad = sp.run(cmd + ["Altered.lean"], cwd=work, text=True, stdout=sp.PIPE, stderr=sp.STDOUT)
        require(bad.returncode and "type mismatch" in bad.stdout.lower(), bad.stdout[:1000])
        print("PASS type mismatch for", src)
    run(work, "leanchecker", "--fresh", "-v", REVIEW)
    print("PASS fresh kernel replay")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources-only", action="store_true")
    parser.add_argument("--source-dir", type=Path, help="Local copy of the two hash-pinned sources")
    opt = parser.parse_args()
    os.environ.pop("LEAN_PATH", None)
    os.environ.update(LEAN_NUM_THREADS="1", MATHLIB_NO_CACHE_ON_UPDATE="1", OMP_NUM_THREADS="1")
    with TemporaryDirectory(prefix="replay1152-") as tmp:
        work = Path(tmp)
        modules, review = prepare(work, opt.source_dir)
        if not opt.sources_only:
            version = run(ROOT, "lean", "--version", capture=True)
            require(PROJECT["lean_commit"] in version and "version 4.35.0," in version, "Lean version")
            print(version)
            prove(work, libraries(work, modules), review)
