# Do Unedited Whisper Transcripts and BLIP Captions Preserve Key Facts?

Code and data for the paper *Do Unedited Whisper Transcripts and BLIP Captions
Preserve Key Facts? A 20-Item Pilot for Accessible Course Materials*.

**Bissenbai Zhalgas and Zhussip Nurdaulet** · Digital Engineering · Research Methods

**Research question:** How many key facts do Whisper transcripts and BLIP image
captions preserve compared with the published texts for the same materials?

We used ten English [LJ Speech clips](data/pilot/materials/audio/) (82.18 seconds,
one speaker) and ten [OpenStax Biology 2e images](data/pilot/materials/image/)
(five photos and five diagrams). Whisper base.en transcribed the clips.
BLIP base generated captions without a text prompt. Each material has two
texts: a published version (`manual`) and an unedited model output (`ai`).

## Main results

Each of us rated all 40 texts again in a different order. We kept both sets
of answers. For each text we calculated the percentage of facts preserved
according to each reviewer. We averaged the two percentages, then took the
mean across the ten materials in each group.

| Text | Strict Q, % (95% CI) | Partial Q, % (95% CI) | Critical flags out of 10 (R1 / R2) |
|---|---:|---:|---:|
| Published transcript | 88.33% (80–95.83) | 94.17% (90–97.92) | 0 / 0 |
| Whisper base.en | 94.17% (88.33–100) | 97.08% (94.17–100) | 0 / 0 |
| Published alt text | 40.00% (25–55) | 55.00% (38.33–71.67) | 2 / 0 |
| BLIP base | 8.33% (0–18.33) | 18.33% (8.33–30) | 9 / 4 |

- **Strict** counts complete facts. **Partial** also gives half a point for an
  incomplete fact. The intervals resample whole materials 100,000 times.
- **Agreement:** we matched on 82 of 114 three-level scores (Cohen's κ = 0.524),
  86 of 114 strict scores (κ = 0.507) and 33 of 40 critical flags (κ = 0.453).
- **Word error rate:** Whisper made 7 edits in 208 reference words (3.37%).
  English text normalization changed this to 10 in 201 (4.98%).

Published captions scored higher on seven images under strict scoring and eight
with partial credit. The two-sided sign tests gave p = 0.0703 and 0.1094.
The audio comparison needs care: on clip A06 even identical texts received
different scores. The published transcript also serves as the WER reference.

### Where each number in the paper comes from

| Paper | File produced by `python reproduce.py` |
|---|---|
| Table II (mean Q, 95% intervals, flags) | [results/review/summary.csv](results/review/summary.csv) |
| Cohen's κ (Sec. III-A, III-D) | [results/review/agreement.csv](results/review/agreement.csv) |
| Paired differences, Table III, Table V | [results/review/item_metrics.csv](results/review/item_metrics.csv), [paired_comparison.csv](results/review/paired_comparison.csv) |
| Sign tests (Sec. III-C) | [results/review/image_sign_test.csv](results/review/image_sign_test.csv) |
| Leave-one-out checks (A03, A07, I02) | [results/review/leave_one_out.csv](results/review/leave_one_out.csv) |
| Fig. 2 | [results/review/strict.png](results/review/strict.png) |
| WER 3.37% and 4.98% | [results/pilot/summary.csv](results/pilot/summary.csv) |
| Original Codex ratings | [results/pilot/fact_ratings.csv](results/pilot/fact_ratings.csv) |

### Model weights and raw outputs

| Model | Weights (exact revision) | Raw outputs |
|---|---|---|
| Whisper base.en (CTranslate2, int8) | [Systran/faster-whisper-base.en @ 3d3d5de](https://huggingface.co/Systran/faster-whisper-base.en/tree/3d3d5dee26484f91867d81cb899cfcf72b96be6c) | [ai_run/outputs.jsonl](data/pilot/ai_run/outputs.jsonl) |
| BLIP base | [Salesforce/blip-image-captioning-base @ 82a3776](https://huggingface.co/Salesforce/blip-image-captioning-base/tree/82a37760796d32b1411fe092ab5d4e227313294b) | [ai_run/outputs.jsonl](data/pilot/ai_run/outputs.jsonl) |

Weight hashes, settings and loading times are in [run_metadata.json](data/pilot/ai_run/run_metadata.json).
Reproducing the paper does not download the weights; they are needed only to
[generate a new model run](data/pilot/README.md#generate-a-new-model-run).

[Summary](results/review/summary.csv) · [Agreement](results/review/agreement.csv) ·
[Strict plot](results/review/strict.png) · [Partial plot](results/review/partial.png) ·
[Sign tests](results/review/image_sign_test.csv) · [Leave-one-out estimates](results/review/leave_one_out.csv)

### Scope and data sources

Codex selected 57 reference facts with access to the source texts and gave the
[original provisional ratings](results/pilot/fact_ratings.csv). We had seen
the materials and earlier suggestions before the full repeat review. Only
[reviewer 1](data/pilot/rater_1.csv) and [reviewer 2](data/pilot/rater_2.csv)
supply scores for the table above. The [scoring guide](docs/review.md) explains
the two scales and critical flags.

This small sample covers one speaker and one textbook. We measured text content.
We did not test learning outcomes or accessibility with students. The time
spent writing the published texts is unknown.

## Run the study

Use Python 3.12 or 3.13 from the repository root. On macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python reproduce.py
python -m unittest discover -s tests
jupyter execute notebooks/01_data_analysis.ipynb --inplace
```

The first script verifies SHA-256 hashes, matches the saved texts to the facts,
and rebuilds the original pilot and both review scales. The
[notebook](notebooks/01_data_analysis.ipynb) can also run from the first cell.
It rebuilds the study and checks the earlier timing experiment. No model
download or API key is needed for these steps.

With Docker, the following runs from a clean image without saved results:

```bash
docker build -t inclusive-ai .
docker run --rm inclusive-ai sh -c 'python reproduce.py && python -m unittest discover -s tests && jupyter execute notebooks/01_data_analysis.ipynb'
```

The container keeps its output only during this check. Use the local commands
above to save results in the checkout. See the [Docker lock](configs/docker.lock)
and [optional model setup](data/pilot/README.md#generate-a-new-model-run)
for pinned packages, model revisions and weight downloads.

## Repository and earlier semester work

| Location | Contents |
|---|---|
| [src](src/) and [configs](configs/) | Scoring, model generation, logging, statistics, plots and settings |
| [data/pilot](data/pilot/README.md) | Media, credits, licenses, [raw outputs](data/pilot/ai_run/outputs.jsonl), run history and ratings |
| [results/review](results/review/) | Two-reviewer results used above |
| [results/pilot](results/pilot/) | Original scoring and [failed attempts](results/pilot/execution_history.csv) |
| [results/smoke_test](results/smoke_test/) | Synthetic smoke-test output from the earlier semester work (not research data) |
| [docs](docs/) and [reports](reports/) | [Fixed protocol](docs/pilot_protocol.md), [formulas](docs/domain_model.md) and [pilot report](reports/real_media_pilot.md) |
| [notebooks](notebooks/) and [tests](tests/) | Executed analysis and automated checks |

We first tested scoring on [eight synthetic examples](data/sample/DATA_GUIDE.txt);
their outputs are kept apart in [results/smoke_test](results/smoke_test/) and are not research findings.
Then we [timed the same scorer](reports/paper_section_4.md) on batches of 8, 40
and 80 records. The [raw logs](data/raw/), [processed tables](data/processed/)
and [figures](reports/figures/) are separate from model generation times.

To repeat the earlier steps without changing saved logs or figures:

```bash
python src/inspect_annotations.py
python src/benchmark.py --config configs/config.json
python src/process_data.py --input data/raw/load_run.jsonl --output-dir tmp/timing
python src/visualize.py --summary tmp/timing/metrics_summary.csv --measurements tmp/timing/measurements.csv --output-dir tmp/figures
```

For new measurements, use `python src/collector.py --log-path tmp/timing.jsonl`
or `python src/collect_load.py --log-path tmp/load.jsonl`. The first command
appends a run. The second needs a new filename.

[Code license](LICENSE) · [Data sources and rights](data/pilot/README.md#sources-and-rights)
