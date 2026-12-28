# Checking the existing solution of Erdős #1152

Fix any triangular array of distinct interpolation nodes in $[-1,1]$ (distinct within each row) and any positive $\varepsilon_n\to0$. One continuous function on that interval defeats every sequence of interpolants of degree strictly below $(1+\varepsilon_n)n$. For each sequence, convergence to that function fails almost everywhere. The exceptional set can depend on the sequence.

## Credit and scope

* [The September manuscript](https://doi.org/10.5281/zenodo.22549777) gives the earlier solution. Its current DataCite entry says Anonymous. The public [award submission 1035](https://github.com/TheJustinSunPrize/awards/pull/1035) attributes the argument to Qiyuan Gu.
* [peilinliu66-dev](https://github.com/peilinliu66-dev/jsp957-erdos1152-formalization/tree/5f77404a2c8869efa1797a93862d5da170925977) reported a complete Lean formalization in an integer-excess formulation. See [award submission 4561](https://github.com/TheJustinSunPrize/awards/pull/4561).
* The proof tested here is [Miles Wiesenthal's separate argument and formalization](https://github.com/wiesenthal/erdos-1152/tree/3f992d22abc058d8f2df15e5d6f47717364e092a). Wiesenthal describes AI assistance in his README. His source has an [existing build](https://github.com/wiesenthal/erdos-1152/actions/runs/50758214449).
* Javi Lopez directed this reproducibility check with OpenAI Codex. The contribution here is the comparison and verification procedure. All mathematical and formalization credit stays with the authors above. We make no claim to a first solution or to adjudicate priority.

## What the public run checks

1. Download the two hash-pinned text files. Check the [catalogue](https://github.com/google-deepmind/formal-conjectures/blob/cb7ce829bfba29dc3254fc8d616ea4e2d39a493a/FormalConjectures/ErdosProblems/1152.lean), Wiesenthal's main result and restatement, and [the new comparison](Review1152.lean) for agreement of their statement text. Only the proof and the comparison are compiled. Neither imports the question file.
2. Fetch the exact Mathlib revision and its eight locked dependencies. Use the cache for the fourteen imported Mathlib modules and their dependencies. Build the two local modules from source under Lean 4.35.0 using one worker.
3. Check all 42 axiom reports in the proof and the report for the independent target. Permit only `propext`, `Classical.choice` and `Quot.sound`.
4. Require the same direct assignment to fail by type mismatch on four altered targets. The changes concern the first index, strictness of the degree bound, interpolation values and convergence. These controls check sensitivity to the target text. They make no mathematical assertion about the truth of the altered statements.
5. Run `leanchecker --fresh -v Review1152`. This checks the Lean declarations with the indicated dependencies. It cannot certify the historical attribution, the prose argument or the choice of problem statement.

## Reproduce

On Linux with Python 3, Git and the Lean version in [lean-toolchain](lean-toolchain) on the path, run from the repository root.

```sh
sha256sum --strict -c SHA256SUMS
python3 -uIB verify.py
```

[The workflow](.github/workflows/verify.yml) also pins the Linux distribution of Lean by hash. [The verifier](verify.py) downloads dependencies into a temporary directory. To check only the input digests, declarations and imports, append `--sources-only`. Add `--source-dir DIR` to supply local copies named `Solution.lean` and `FC1152.lean`. Local copies must have the same hashes.
