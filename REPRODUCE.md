# Reproduction guide

Use the repository root and a fresh output directory for each example. Compare the archive digest with an independently trusted record before running any code.

## CPU workload

The measured setup used 64-bit Linux, CPython 3.14.10 and Qt, PySide6 Essentials and shiboken6 6.11.2. The pinned wheels target glibc 2.34 or newer on x86-64. The runtime needs Qt's offscreen plugin, GL and EGL loaders, GLib, XKB, D-Bus libraries, fontconfig, X11 and XCB libraries, and a font such as DejaVu Sans. No display server is used. See [the image recipe](modal_cpu.py) for the Debian package names. Use synthetic data only.

Start with the [README setup](README.md#run-the-tests) and keep the virtual environment active. Each case checks two traces against the run ID from the generator. Any failed subprocess stops the batch with a nonzero exit. With `--keep` the directory for the failing case remains. Without it, temporary files are removed.

~~~bash
set -eu
mkdir -p runs
python -B tools/cpu.py --start 0 --count 240 --keep runs/matrix > runs/matrix.json
python -B tools/cpu.py --start 137 --count 1 --keep runs/single > runs/single.json
~~~

Each block of ten indices uses one of the 24 permutations of the sorted slot coordinates. The join point goes from 6 to 10, with both writer orders at each point. Order alternates between P1 first and P2 first. Every case uses the same Meadow text. The 240 scenarios exercise routing and verifier consistency, with no claim of independent user diversity.

For a full matrix, compare `archive_sha256`, `workload_sha256`, counts and backend with [the reference](results/cpu.json). The workload digest covers the ordered lowercase SHA-256 digests of the scenario files, each followed by LF. The reference also binds the exact runner. Run IDs and timings vary. CPU seconds sum process and child CPU time. Wall time includes unpacking, creating cases, starting fresh processes, rendering, checking and cleanup. Per-trial percentiles measure dispatch to observed edits inside that instrumented process. None of these timings estimate cloud billing.

### Inspect one case independently

Use the first example from the [benchmarks page](docs/benchmarks.md#would-you-retry-the-last-two-letters). This block only extracts the Qt benchmark into a fresh directory.

~~~bash
set -eu
mkdir runs/source
tar -xf artifacts/desktop-receiver-bench.tar -C runs/source
case_dir="$PWD/runs/first/case-000"
trial=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))[0]["run"])' "$case_dir/results.json")
cd runs/source/desktop-receiver-bench
python -B verify_3506.py --scenario "$case_dir/scenario.json" --backend qt-offscreen --run-id "$trial" "$case_dir/run/typing.jsonl"
python -B verify_2194.py --backend qt-offscreen --run-id "$trial" "$case_dir/run/cursor.jsonl"
~~~

The verifiers must independently exit zero. The primary editor should contain 142 characters and the primary sentinel should stay empty. The later grant writes `open gate`. In the lost-acknowledgement cases, P2's second field contains `a` despite no confirmed prefix and P3's contains `wxy` despite confirmation of only `wx`. The duplicate attempts must add nothing. Read the extracted `VERIFY.md` for the event contract. The original suite runs with `bash ci.sh` from the extracted benchmark root. Its 55 checks include expected negative results.

### Optional Modal batch

The same CPU runner can run as one short-lived function. The image recipe includes the benchmark tar, the CPU runner and pinned Python wheels. It excludes the recordings and local runs. The function requests one CPU and 1,024 MiB, limits concurrency to one container, blocks network access during execution and has a 900-second timeout. Image setup requires package access. No GPU is requested.

To check the SDK wrapper locally in the active virtual environment, run the following.

~~~bash
python -m pip install --only-binary=:all: modal==1.7.0
python -B -c 'from modal_cpu import measure; print(measure.local(0, 2))'
~~~

Only a separate operator with an authorized account, a reviewed copy and an approved budget should invoke the remote command. It uploads code and data and may incur charges. The reference result is from local Linux. Hosted execution remains unchecked.

~~~bash
modal run modal_cpu.py --start 0 --count 2
~~~

Review the small run and actual resource use before considering `--count 240`. See [Modal image construction](https://modal.com/docs/guide/images) and [CPU and memory settings](https://modal.com/docs/guide/resources).

## Release checks

Use a fresh checkout, the virtual environment from the CPU setup and an unused package destination. These commands exercise only the local parts of the workflows.

~~~bash
set -eu
python -m pip install --only-binary=:all: -r requirements-check.txt
python -B tools/scorecard.py --check
python -B -m unittest discover -s tests -v
python -B tools/pack.py dist/check
(cd dist/check && sha256sum --strict -c SHA256SUMS)
~~~

Run `python -B tools/scorecard.py` to rebuild the HTML from the pinned numeric observations. The [JSON schema](tests/receipts.schema.json) restricts the fields and types. Each common press array lists U, P1, P2 and P3. Shared-client busy counts list the two ownership orders. The last-primary offset is signed relative to a fresh grant. Negative means the last primary key came earlier.

The [Pages workflow](.github/workflows/pages.yml) requires a manual run on the default branch and GitHub Pages configured for Actions. Only the two files in `docs/` are staged. [GitHub's Pages documentation](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) describes the environment and permissions. Workflow syntax and local commands do not establish hosted deployment.
