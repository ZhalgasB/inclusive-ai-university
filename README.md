# How well do Whisper and BLIP preserve key facts?

Bissenbai Zhalgas and Zhussip Nurdaulet · [GitHub](https://github.com/ZhalgasB/inclusive-ai-university)

We compared Whisper base.en with published transcripts for 10 LJ Speech clips and
BLIP base with published alt text for 10 OpenStax Biology images. The question is
whether the texts preserve specific facts, not whether students learn better with AI.

## Run the pilot

Use Python 3.12 or 3.13. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python reproduce.py
```

After setup, `python reproduce.py` checks the media and saved outputs, then
rebuilds the original pilot and the reviewed scores. No model download is needed.

## Results from the two reviewers

| Text | Strict Q (95% CI) | Partial Q (95% CI) | Critical flags, R1 / R2 (out of 10 each) |
|---|---:|---:|---:|
| Published transcript | 88.33% (80–95.83) | 94.17% (90–97.92) | 0 / 0 |
| Whisper base.en | 94.17% (88.33–100) | 97.08% (94.17–100) | 0 / 0 |
| Published alt text | 40.00% (25–55) | 55.00% (38.33–71.67) | 2 / 0 |
| BLIP base | 8.33% (0–18.33) | 18.33% (8.33–30) | 9 / 4 |

[Reviewer 1](data/pilot/rater_1.csv) and [reviewer 2](data/pilot/rater_2.csv)
each rescored all 40 texts. They agreed on 82/114 fact scores (κ = 0.524)
and 33/40 critical flags (κ = 0.453). Strict scoring counts only complete facts;
partial scoring also gives half credit. Q averages the two scores for each text
and then the ten materials. No previous ratings enter these estimates.

The reviewers gave published captions higher average scores than BLIP.
The audio gap is less clear: even identical texts sometimes received different scores.

[Scoring rules](docs/review.md) · [Agreement](results/review/agreement.csv) · [Results](results/review/summary.csv) · [Analysis and limitations](reports/real_media_pilot.md)

[Strict plot](results/review/strict.png) · [Partial plot](results/review/partial.png)

## Other commands

- Tests: `python -m unittest discover -s tests`.
- [Notebook](notebooks/01_data_analysis.ipynb): choose the **.venv** kernel and run all cells.
  The last section checks a separate [synthetic timing exercise](reports/paper_section_4.md).
- [Rerun Whisper and BLIP](data/pilot/README.md#generate-a-new-model-run): separate environment and about 1.1 GB of weights.
- Docker alternative: `docker build -t inclusive-ai .`, then
  `docker run --rm -v "$(pwd):/app" inclusive-ai python reproduce.py`.
  [Docker dependency hashes](configs/docker.lock) are separate from the local installation.

[Code license: MIT](LICENSE) · [Source credits and media licenses](data/pilot/README.md)
