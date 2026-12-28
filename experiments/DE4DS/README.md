# DE4DS image revision experiments

These experiments ask whether the detector reads the image identified by the new task and whether an earlier task can still retrieve its original image. The importer functions were tested at revision `a42fc91ea69c48021941a6434586518a5bf3486c`. Both source files at the research branch base have the same normalised SHA-256 values. The test harness checks them before loading selected functions.

## Reproduce the offline comparison

From the repository root, use Python 3.11 or later with assertions enabled. Only the standard library is needed. The scripts use temporary working copies, in-memory tasks and a probe that reads the prediction input. They do not contact university services or run inference.

```sh
cd experiments/DE4DS
python3 verify.py
python3 baseline/run_evidence.py
python3 revision_preservation/experiment_09.py
```

The first command compares 8 baseline rows and 6 storage trials with the recorded Mac results, exercises two staging failures and checks the exported YOLO CSV and JSON coordinates. The other commands save new trial evidence under ignored `runs/` directories. The baseline runner now compares against the supplied CSV so readers do not need the author's terminal logs. The original previous_log field records agreement with those logs.

| Second pass | Metadata tasks added | Detector tasks added | Probe |
|---|---:|---:|---|
| Unchanged or renamed copy | 0 | 0 | No call |
| Edited tag or XML whitespace | 1 | 1 | Current |
| Replacement at the same path | 1 | 1 | Previous |
| New file with missing, malformed or tag-free XMP | 0 | 1 | Current |

Experiment 9 repeats replacement with two small synthetic images and with two thesis diagrams. A denotes the original and B the replacement.

| Copy policy | Predictor | Earlier task | Later task | Files |
|---|---|---|---|---:|
| Copy if absent | A | A | A | 1 |
| Overwrite | B | B | B | 1 |
| Verify and store by digest | B | A | B | 2 |

The prototype assumes a trusted local directory and one writer. These tests establish a reproducible failure mode. Its frequency in production is unknown.

## Experiment 10 • Local Label Studio

Use an authorised copy of Julie Ricard’s [photograph](https://unsplash.com/photos/MX0erXb3Mms) in `private/148.jpg`. The photo is excluded. Its exact bytes matter, and a fresh download may differ. The three XMP files are illustrative. The local Mac demonstration used Label Studio Community 1.22.0 and Python 3.13. The portable replay uses the same importer functions with a local API adapter. Each invocation creates a new project. Use a disposable server, a separate environment and a local personal access token.

```sh
python3 -m pip install label-studio==1.22.0
mkdir -p runs/live
export LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED=true
export LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT="$PWD/runs/live"
label-studio start --host http://127.0.0.1:8098 --port 8098 --internal-host 127.0.0.1 --data-dir "$PWD/runs/db" --no-browser
```

Register locally. From a second terminal in this directory run `python3 label_studio/replay.py`. Enter the token at the hidden prompt. Expect cumulative counts 1, 2, 3, 3. For image display, add the printed annot_ready directory as Local Files source storage and choose Save without sync. Keep exports, accounts and local databases private.

## Experiments 11 and 12 • CPU inference

The Mac runs used Intel macOS 13.7.8, Python 3.11.0, PyTorch 2.2.2 and Ultralytics 8.3.40. The requirements give direct dependency pins for that environment. Use a separate environment. Load only trusted weights. Both scripts check the study photo and repository model against fixed digests before inference.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r yolo/requirements.txt
.venv/bin/python yolo/experiment_11.py
.venv/bin/python yolo/experiment_12.py
```

Both runs used 0.25 for inference. Experiment 11 returned five person proposals. Experiment 12 repeated inference and retained four person proposals with confidence at least 0.50 for display. Colours distinguish boxes within this frame. These scores do not measure accuracy. The wall times are single calls, unsuitable for estimating steady-state latency.

## Provenance

The Mac runs were performed by the researcher. AI assistance contributed to experimental design, scripting, the storage prototype and documentation. The results directory contains the supplied CSV, JSON and XMP files. The two original diagram fixtures come from the thesis supplement. The portable launchers adapt the original paths and omit unrelated server-log analysis. No university credentials, photographic dataset or model weights are included in this experiment directory.
