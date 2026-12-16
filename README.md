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

After setup, **`python reproduce.py`** is the only command needed. It checks the
source files and saved model outputs, rebuilds the 40 texts with their ratings,
then writes [tables](results/pilot/) and a [paired plot](reports/figures/pilot_quality.png).
It does not download weights, run inference or overwrite the original ratings.

| Text | Facts kept | Mean Q | 95% interval | Texts with critical errors |
|---|---:|---:|---:|---:|
| Published transcript | 27/27 | 100% | 100–100% | 0/10 |
| Whisper base.en | 25/27 | 94.17% | 85.83–100% | 2/10 |
| Published alt text | 21/30 | 70.00% | 50–90% | 0/10 |
| BLIP base | 1/30 | 3.33% | 0–10% | 3/10 |

**Q** is the percentage of facts kept in one text. We average ten percentages per
row, so long transcripts do not get more weight. The audio facts came from the
published transcripts themselves. Their perfect score is a reference ceiling,
not a measurement of human performance. Image facts can be absent from the book's alt text.

The 57 facts and 114 original ratings came from Codex, with source information
visible. They are provisional. [Results and limitations](reports/real_media_pilot.md)
explain the two WER values, the image sign test and the disputed judgments.

## Independent review

```bash
python src/review.py prepare
# After both reviewers have filled in their own files:
python src/review.py score
```

Give each person only their own CSV in `review/`, the [media](data/pilot/materials/)
and the [scoring rules](docs/review.md). The script never overwrites a prepared
folder. It computes Cohen's κ before reconciliation and keeps the new results separate.

## Other commands

- Tests: `python -m unittest discover -s tests`.
- [Notebook](notebooks/01_data_analysis.ipynb): choose the **.venv** kernel and run all cells.
  The last section checks a separate [synthetic timing exercise](reports/paper_section_4.md).
- [Rerun Whisper and BLIP](data/pilot/README.md#generate-a-new-model-run): separate environment and about 1.1 GB of weights.
- Docker alternative: `docker build -t inclusive-ai .`, then
  `docker run --rm -v "$(pwd):/app" inclusive-ai python reproduce.py`.
  [Docker dependency hashes](configs/docker.lock) are separate from the local installation.

[Code license: MIT](LICENSE) · [Source credits and media licenses](data/pilot/README.md)
