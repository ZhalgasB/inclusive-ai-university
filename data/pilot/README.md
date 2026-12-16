# Real media and saved model runs

This directory contains **10 real audio recordings and 10 real educational
images**, not generated source media. The source files total about 5.6 MB.
English is used in both conditions. See the [fixed protocol](../../docs/pilot_protocol.md).

Here `manual` means **published human text**, not a timed writing session.
The published transcript is the WER reference, so its WER is zero. Its fact
score can be below 100% because reviewers compare it with the list of facts.

The [two-reviewer analysis](../../docs/review.md) uses only the two full CSV
exports below. The original provisional Codex ratings are kept separately to
reproduce the archival pilot; they do not enter the reviewers' Q or κ.

## Files

| File/directory | Purpose |
| --- | --- |
| `materials/` | Original WAV and image bytes; 10 of each. |
| `materials.json` | Exact source URLs/revisions, licenses, credits, hashes, durations and published text. |
| `source_texts/` | Unedited published text, selected LJ Speech metadata, original OpenStax XML modules. |
| `reference_facts.json` | Key facts fixed before model generation. |
| `reference_lock.json` | Timestamped hashes of reference facts, protocol and manifests. |
| `blind_inputs.json` | Media-only inputs used by both local models; no reference answers. |
| `ai_run/outputs.jsonl` | Repaired full run: one actual, unedited model attempt per material, with timing and raw output. |
| `ai_run_initial/` | Entire initial run, including all ten audio decoding failures, its environment and runner snapshot. |
| `environment_repair.json` | Timestamped decision to fix PyAV compatibility and repeat the complete set once. |
| `setup_failure_01/` | Earlier missing-vocabulary setup error; zero per-material attempts. |
| `ai_run/run_metadata.json` | Exact model revisions, weight hashes, settings, versions and loading times. |
| [rater_1.csv](rater_1.csv), [rater_2.csv](rater_2.csv) | Each contains 114 fact scores and 40 critical flags. Match by ID, not row order. |
| `ratings.jsonl` | Original binary ratings and explanations, linked to output hashes. |
| `annotations.jsonl` | Forty rows for the original benchmark. |

## Sources and rights

**Audio:** [LJ Speech 1.1](https://keithito.com/LJ-Speech-Dataset/), recordings by
Linda Johnson (LibriVox), alignment and annotation by Keith Ito. The upstream
author declares text, recordings and annotations public domain. The publisher
describes manual text/audio alignment and a QA pass. Downloaded from the
[flexthink mirror](https://huggingface.co/datasets/flexthink/ljspeech) at revision
`7367bcc33648be329bbef057cc97d0b83cadee11`; only ten selected, unchanged WAV files
are redistributed. The file manifest contains the full immutable download URLs.
Five excerpts concern printing history and five historical biology; they are
read nonfiction, not recordings of a university classroom. The words of old
biology texts are transcription targets, not contemporary scientific guidance.

**Images and original alt text:** OpenStax, *Biology 2e*, senior contributing
authors Mary Ann Clark, Matthew Douglas and Jung Choi, Rice University.
Source version: [commit d2779c2edf](https://github.com/openstax/osbooks-biology-bundle/tree/d2779c2edfb435e75047325434fe2fe93d5aa120).
This version is [CC BY 4.0](OPENSTAX_LICENSE.txt); its license is retained here.
No changes were made to image bytes or published alt text. Later versions may
carry different terms. Original figure credits are copied verbatim into the
manifest and source modules. Five original OpenStax diagrams are included;
the five photographic credits are NASA/GSFC/NOAA/USGS, Eric Erbe and Christopher
Pooley (USDA), U.S. Fish and Wildlife Service, United States Army CID, and
Bill Faulkner (NPS). OpenStax and the original creators do not endorse this work.

The original code's MIT license does not relicense third-party materials.
Reference fact annotations derived from the OpenStax images/text are distributed
under CC BY 4.0 with the above attribution; their changes consist of extracting
short evaluation facts and recording provisional ratings. Model outputs are
separately labeled, with their model provenance, and are not published author text.

## Reproduce without model downloads

From the repository root:

```bash
python reproduce.py
```

This checks the source hashes and rebuilds the [two-reviewer results](../../results/review/)
and the [original pilot](../../results/pilot/) separately.
To score the existing annotations alone, use `python src/benchmark.py --config configs/pilot.json`.
To restore missing media, use `python src/download.py materials`.

## Generate a new model run

Use a separate Python 3.12 environment. The [generation dependencies](../../configs/models.in)
are enough to run the models. The [full original environment](ai_run/environment.lock.txt)
is also archived. Model weights are about 1.1 GB and are not in Git.

```bash
python -m pip install -r configs/models.in
python src/download.py models --directory models/pilot
python src/run_pilot_models.py --audio-model-dir models/pilot/audio --image-model-dir models/pilot/image --output-dir results/runs/new
```

Choose a new output directory for each run. The runner reads device, precision,
thread counts and prompt settings from [the model config](../../configs/pilot_models.json).
It saves every attempt and reports successful, failed and unattempted items.
A setup error or any failed generation returns a nonzero exit code.

The archived [outputs](ai_run/outputs.jsonl) keep their original
[metadata](ai_run/run_metadata.json). The recorded runner hash refers to the
[version used for the saved run](https://github.com/ZhalgasB/inclusive-ai-university/blob/314b4659b6aa6012217445dc99ba7f03ad9a2eff/src/run_pilot_models.py).
A new generation run needs its own review. It never replaces the published run.
