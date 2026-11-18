# Real-media archival pilot — 18 November 2026

**Completed scope:** 10 real audio clips + 10 real educational images, 20 published
human texts + 20 actual unedited local-model attempts, and 114 provisional
fact-level judgments against 57 facts fixed before model inference.
This is an archival preliminary experiment, not a prospective human study.

## Results

| Task | Condition | n | Q, mean ± SD (%) | Pooled WER (%) | Median time (s) | Critical errors (%) | Failures (%) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Audio | Published transcript (reference ceiling) | 10 | 100.00 ± 0.00 | 0.00 | Not measured | 0.00 | 0.00 |
| Audio | Whisper base.en | 10 | 94.17 ± 12.45 | 3.37 | 0.52 | 20.00 | 0.00 |
| Image | Published textbook alt text | 10 | 70.00 ± 33.15 | N/A | Not measured | 0.00 | 0.00 |
| Image | BLIP base | 10 | 3.33 ± 10.54 | N/A | 1.18 | 30.00 | 0.00 |

Source: [summary.csv](../results/pilot/summary.csv). Q uses the same frozen facts
for both conditions and gives each material equal weight. SD is the sample
standard deviation across ten materials. WER pools edit counts and reference
words across successful audio outputs. Image WER is undefined. Time for published
authors is unknown, not zero; no human/AI speed-up is estimated. AI times measure
local media decoding, preprocessing, generation and text decoding, excluding
model loading and downloading. Raw timings are preserved at full precision.

![Paired key-fact scores](figures/pilot_quality.png)

The lines link material IDs, not a time series. All ten observations per task are
shown; no confidence interval, population claim or significance decision is made.
[Vector figure](figures/pilot_quality.pdf).

## Execution history: failures are retained

Before inference, one model-loading attempt stopped because vocabulary.txt was
missing; no material was processed in that setup attempt. The next full run
produced ten image captions but all ten audio attempts failed in decoding:
PyAV 19.0.2 rejected a keyword used by faster-whisper 1.2.1. This was an
infrastructure incompatibility, not an empty speech-recognition hypothesis.

The initial [20-attempt journal](../data/pilot/ai_run_initial/outputs.jsonl),
original environment, runner snapshot and error details are preserved. A
[timestamped repair decision](../data/pilot/environment_repair.json) was recorded
before rerunning. After pinning PyAV 16.0.1, the complete set was rerun once with
the same media, frozen facts, model weights and generation settings. No answer
was selected according to its quality. The main table describes the repaired
run only; failures from the earlier environment are not silently recoded as
successes. [Execution-history table](../results/pilot/execution_history.csv)
reports initial, repaired and combined failure counts. Repeated attempts are
not additional independent research materials.

## What the experiment can and cannot establish

The audio baseline is the published normalized transcript used as the WER
reference. Its Q=100% and WER=0 are therefore a reference ceiling **by construction**.
These numbers do not measure how well a person transcribes audio unaided.
Published image alt text is a different archival task from a newly timed
participant description, and it can omit visually present facts.

The evaluated models are Whisper base.en and BLIP base under the saved settings.
BLIP is a generic compact captioner, not a modern general-purpose vision assistant
or a model specialized for scientific diagrams. Weak results on diagrams must not
be generalized to all AI tools. Audio comprises 82.177 seconds from one narrator,
with excerpts from historical nonfiction; images comprise five photos and five
diagrams from one textbook. This convenience sample does not represent all
university course materials or the experience of students with disabilities.
Training overlap with these public sources has not been ruled out.

References and fact ratings were prepared by the Codex assistant. Ratings are
provisional, unblinded, and not independently checked by human raters. Every
judgment is accompanied by an evidence note. Before using these values as final
research evidence, obtain independent human review and retain any disagreements
and adjudications. This run does not confirm or reject the project's H0/H1.

The binary rubric awards no partial credit for a multi-component fact. For example, `image_03` says a black-and-white bird is flying but omits the spread-wing detail, wing tag and patch pattern; it receives Q=0 despite partly correct generic content. Therefore low Q here measures preservation of these specific complete facts, not the proportion of all caption words that are correct.

The existing WER normalization lowercases Unicode words and removes punctuation;
it does not normalize numbers, spelling variants or abbreviations. Such lexical
mismatches can increase WER even when a key fact is preserved.

## Complete paired table

| Material | Published Q (%) | AI Q (%) | AI − published (pp) | AI WER (%) | AI time (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| audio_01 | 100.00 | 100.00 | +0.00 | 4.00 | 0.63 |
| audio_02 | 100.00 | 100.00 | +0.00 | 0.00 | 0.52 |
| audio_03 | 100.00 | 75.00 | -25.00 | 21.74 | 0.56 |
| audio_04 | 100.00 | 100.00 | +0.00 | 0.00 | 0.55 |
| audio_05 | 100.00 | 100.00 | +0.00 | 0.00 | 0.50 |
| audio_06 | 100.00 | 100.00 | +0.00 | 0.00 | 0.44 |
| audio_07 | 100.00 | 66.67 | -33.33 | 4.00 | 0.57 |
| audio_08 | 100.00 | 100.00 | +0.00 | 0.00 | 0.52 |
| audio_09 | 100.00 | 100.00 | +0.00 | 0.00 | 0.49 |
| audio_10 | 100.00 | 100.00 | +0.00 | 0.00 | 0.52 |
| image_01 | 33.33 | 33.33 | +0.00 | N/A | 1.82 |
| image_02 | 33.33 | 0.00 | -33.33 | N/A | 2.12 |
| image_03 | 66.67 | 0.00 | -66.67 | N/A | 1.09 |
| image_04 | 33.33 | 0.00 | -33.33 | N/A | 0.77 |
| image_05 | 33.33 | 0.00 | -33.33 | N/A | 0.98 |
| image_06 | 100.00 | 0.00 | -100.00 | N/A | 1.12 |
| image_07 | 100.00 | 0.00 | -100.00 | N/A | 1.39 |
| image_08 | 100.00 | 0.00 | -100.00 | N/A | 1.06 |
| image_09 | 100.00 | 0.00 | -100.00 | N/A | 1.25 |
| image_10 | 100.00 | 0.00 | -100.00 | N/A | 1.61 |

Machine-readable: [20 paired comparisons](../results/pilot/paired_comparison.csv),
[40 per-output scores](../results/pilot/item_metrics.csv),
[all original/generated texts](../results/pilot/outputs.csv),
[114 fact judgments and evidence](../results/pilot/fact_ratings.csv).

## Critical-error review

- **audio_03 / ai:** The named historical printer Udalric Gering is incorrectly transcribed as Udo Ric Garring.
- **audio_07 / ai:** The scientist Haeckel is rendered as Hekel; under the strict named-entity rubric this is a critical transcription error. This provisional classification needs human review.
- **image_05 / ai:** Misidentifies excavation of a skeleton as work on a construction site, changing the central activity.
- **image_09 / ai:** Presents an electron-shell diagram as showing the number of protons in the nucleus; misidentifies the central information.
- **image_10 / ai:** Misidentifies the product/process as formation of hydrogens instead of formation of water from hydrogen and oxygen atoms.

Omission alone is not a critical error. Critical errors are explicit wrong
central objects, named entities, quantities, or relations that change the
educational claim. These flags are also provisional assistant judgments; passing
or failing the guardrail is not an accessibility certification.

## Provenance and reproducibility

The [protocol](../docs/pilot_protocol.md) and [57 reference facts](../data/pilot/reference_facts.json)
were frozen before inference; [reference_lock.json](../data/pilot/reference_lock.json)
binds them and all material hashes. Models receive the separate media-only
manifest and no reference facts or published outputs. The [journal](../data/pilot/ai_run/outputs.jsonl)
contains one attempt per material, its timestamps, duration, raw tokens/segments,
model identifier and revision. Failed attempts are retained by the runner.

- Audio: `Systran/faster-whisper-base.en` at `3d3d5dee26484f91867d81cb899cfcf72b96be6c`.
- Images: `Salesforce/blip-image-captioning-base` at `82a37760796d32b1411fe092ab5d4e227313294b`.
- Hardware/software: `macOS-26.6-arm64-arm-64bit`, Python `3.12.6`, CPU inference.
- Run start (UTC): `2026-11-18T16:57:40.692784+00:00`.
- Run end (UTC): `2026-11-18T16:58:02.936439+00:00`.
- Model loading: audio 0.401 s; image 1.897 s, excluded from per-item times.

Full versions, weight hashes and exact parameters are in
[model metadata](../data/pilot/ai_run/run_metadata.json);
[input/config/scorer hashes](../results/pilot/run_metadata.json) and
[dataset audit](../results/pilot/audit.json) bind the scoring run.
The full generation environment is frozen in `requirements-pilot.lock.txt`.

```bash
python src/build_pilot_dataset.py
python src/benchmark.py --config configs/pilot.json
python src/plot_pilot.py
python -m unittest discover -s tests -v
```

The first command checks source hashes, verifies that the reference lock predates
inference, checks rating/output hashes and exact paired coverage, then invokes
the existing scoring program. The second independently reproduces the main
numeric tables. Neither requires model weights or an online AI service.
New model runs use a new output directory; see the [data guide](../data/pilot/README.md).

## Source attribution

Audio: [LJ Speech 1.1](https://keithito.com/LJ-Speech-Dataset/), Linda Johnson and
Keith Ito, public-domain source recordings and aligned transcripts. The upstream
page documents manual alignment and quality checks. Files were downloaded from a
fixed revision of the flexthink Hugging Face mirror; all IDs and original
transcripts are retained.

Images and original alt text: OpenStax *Biology 2e*, Mary Ann Clark, Matthew Douglas,
Jung Choi and contributors, Rice University, archived
[CC BY 4.0 source version](https://github.com/openstax/osbooks-biology-bundle/tree/d2779c2edfb435e75047325434fe2fe93d5aa120).
Individual credits are retained in [the manifest](../data/pilot/materials.json)
and original XML. Image bytes and published alt text were not edited.
See [data credits and license details](../data/pilot/README.md).
