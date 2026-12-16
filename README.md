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

## Results after review

| Text | Strict Q (95% CI) | Partial Q (95% CI) | Critical errors |
|---|---:|---:|---:|
| Published transcript | 95.00% (85–100) | 97.50% (92.5–100) | 0/10 |
| Whisper base.en | 89.17% (77.5–100) | 91.67% (83.33–100) | 2/10 |
| Published alt text | 60.00% (33.33–86.67) | 65.00% (41.67–86.67) | 0/10 |
| BLIP base | 0.00% (0–0) | 5.00% (0–10) | 3/10 |

Q is the percentage of facts preserved per text, averaged over ten materials.
[Results by mode](results/review/summary.csv): `strict` counts complete facts only; `partial` gives half credit for incomplete facts.
For example, BLIP described a bird in flight but did not say its wings were spread.

[Strict plot](results/review/strict.png) · [Partial plot](results/review/partial.png) · [Analysis and limitations](reports/real_media_pilot.md)

## How ratings were used

The [rating table](data/pilot/review_scores.csv) contains 114 fact judgments and
40 critical flags. The two initial ratings agreed on 91 facts (79.82%, κ = 0.135).
Neither reviewer used 0 for facts. The reviewers accepted AI-assisted corrections
to disagreements and to some shared mistakes. Only the final column determines Q.
[Agreement](results/review/agreement.csv) uses the initial columns, not the consensus.

The [original Codex ratings](results/pilot/fact_ratings.csv) remain separate.
See the [scoring rules](docs/review.md) for running a new review.

## Other commands

- Tests: `python -m unittest discover -s tests`.
- [Notebook](notebooks/01_data_analysis.ipynb): choose the **.venv** kernel and run all cells.
  The last section checks a separate [synthetic timing exercise](reports/paper_section_4.md).
- [Rerun Whisper and BLIP](data/pilot/README.md#generate-a-new-model-run): separate environment and about 1.1 GB of weights.
- Docker alternative: `docker build -t inclusive-ai .`, then
  `docker run --rm -v "$(pwd):/app" inclusive-ai python reproduce.py`.
  [Docker dependency hashes](configs/docker.lock) are separate from the local installation.

[Code license: MIT](LICENSE) · [Source credits and media licenses](data/pilot/README.md)
