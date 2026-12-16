# Whisper transcripts and BLIP captions: pilot results

The 18 November 2026 run used 10 English clips (82.18 seconds, one speaker)
and 10 images from one biology textbook (five photos and five diagrams).
Each source has one published text and one unedited model output.
[Source files and licenses](../data/pilot/README.md) · [All 40 texts](../results/pilot/outputs.csv)

## Results from the two reviewers

Both reviewers had seen the materials before. They rated all 40 texts again
in different orders. Only the new answers from [reviewer 1](../data/pilot/rater_1.csv)
and [reviewer 2](../data/pilot/rater_2.csv) enter this analysis. The source
labels were hidden, but style could reveal them.

| Scale | Matches | Observed | Expected by chance | Cohen’s κ |
|---|---:|---:|---:|---:|
| Strict (complete or not) | 86/114 | 75.44% | 50.20% | 0.507 |
| Partial (0, 0.5, 1) | 82/114 | 71.93% | 41.09% | 0.524 |
| Critical error | 33/40 | 82.50% | 68.00% | 0.453 |

Of 32 fact disagreements, 25 were between half and full credit. Only three
were between zero and full credit. We kept both answers. For each text we
applied the [scoring rule](../docs/review.md) to each reviewer's answers, then
averaged their two percentages. Each material has equal weight in its group.
[Agreement](../results/review/agreement.csv) · [Scores by text](../results/review/item_metrics.csv)

| Text | Strict Q ± SD (%) | Partial Q ± SD (%) | Critical flags R1 / R2 | Flagged by both |
|---|---:|---:|---:|---:|
| Published transcript | 88.33 ± 13.15 | 94.17 ± 6.57 | 0 / 0 | 0 |
| Whisper base.en | 94.17 ± 9.66 | 97.08 ± 4.83 | 0 / 0 | 0 |
| Published alt text | 40.00 ± 26.29 | 55.00 ± 28.38 | 2 / 0 | 0 |
| BLIP base | 8.33 ± 16.20 | 18.33 ± 18.76 | 9 / 4 | 4 |

The 95% intervals in the [summary](../results/review/summary.csv) resample
ten materials per group, keeping the two votes together (100,000 draws, seed 42).
They do not capture uncertainty from choosing other reviewers.

**Audio.** Whisper scored higher on average, but this does not establish
better transcription. On A06 the texts are identical. Reviewer 1 gave the same
fact 0.5 in T03-1 and 1 in T08-1. On A09 both texts say “these boundaries”
without specifying classification. Reviewer 1 gave both full credit and
reviewer 2 gave both half credit. The published transcript is the WER reference.

**Images.** Published captions scored higher on 7 pairs under strict scoring
(1 loss, 2 ties) and 8 under partial scoring (2 losses). The exploratory
[two-sided sign tests](../results/review/image_sign_test.csv) exclude ties
and give p = 0.0703 and p = 0.1094. Both reviewers flagged the same four BLIP
captions; reviewer 1 flagged another five. In the [leave-one-out analysis](../results/review/leave_one_out.csv),
dropping I02 lowers BLIP's strict mean from 8.33% to 3.70%. With ten images,
one example can change the mean by several percentage points.

## Original pilot before review

The remaining tables and examples describe the original, provisional scoring.

| Text | Facts kept | Mean Q ± sample SD (%) | 95% CI for mean Q (%) | Critical errors | Median generation (s) |
|---|---:|---:|---:|---:|---:|
| Published transcript | 27/27 | 100.00 ± 0.00 | 100–100 | 0/10 | Not measured |
| Whisper base.en | 25/27 | 94.17 ± 12.45 | 85.83–100 | 2/10 | 0.52 |
| Published alt text | 21/30 | 70.00 ± 33.15 | 50–90 | 0/10 | Not measured |
| BLIP base | 1/30 | 3.33 ± 10.54 | 0–10 | 3/10 | 1.18 |

Q gives equal weight to each material. For example, Whisper preserved 3 of 4
facts on A03 and 2 of 3 on A07. The other eight clips scored 100%.
The mean is (75 + 66.67 + 8 × 100) / 10 = 94.17%, not 25 / 27.
[Summary](../results/pilot/summary.csv) · [Per-text scores](../results/pilot/item_metrics.csv)

![Each line connects the two scores for one material. Circles are published texts and diamonds are model outputs.](figures/pilot_quality.png)

A diamond inside a circle marks equal scores. A01–A10 are audio clips and
I01–I10 are images. [Paired values](../results/pilot/paired_comparison.csv)

## Additional checks after the original run

- **Uncertainty.** We resampled ten whole materials with replacement 100,000 times
  per group (seed 42). The 2.5th and 97.5th percentiles of the means give the
  intervals above. They describe this sample, not uncertainty in the ratings.
- **Influence of individual clips.** Whisper's mean increases to 96.30% without
  A03 or 97.22% without A07. BLIP's only preserved fact is on I01.
  [All leave-one-out results](../results/pilot/leave_one_out.csv)
- **Images only.** Published captions scored higher on nine images, BLIP on
  none. Excluding one tie, the exploratory exact two-sided sign test gives
  2 × (1/2)⁹ = 0.00390625. It compares directions, not the size of the gaps.
  The audio reference is the published transcript, so we did not test it
  against Whisper. [Sign test](../results/pilot/image_sign_test.csv)
- **Word error rate (WER).** The original tokenizer ignores case and punctuation:
  7 edits / 208 reference words = **3.37%**. Whisper's English normalizer gives
  10 / 201 = **4.98%**. It matches “fifteenth” with “15th” on A01 and
  “fourteen seventy” with “1470” on A03. On A07 it removes the parenthetical
  “meaning the first of all life” from the reference but leaves the same
  spoken words in the prediction. Neither WER measures factual accuracy.

## Limitations of the original ratings

Codex selected 57 facts before inference and scored both texts for each fact
with the source visible. The exact assistant version and prompts were not
recorded in the saved run. The [original judgments](../results/pilot/fact_ratings.csv)
are not independent human evidence.

On I03, “bird flying” did not earn credit for spread wings. On I04, “working
in the lab” earned credit for working at a laboratory bench. Both omit a detail.
Changing just the latter from 1 to 0 would reduce the published image mean
from 70.00% to 66.67%. This is a sensitivity example, not a corrected rating.
The [repeat review](../docs/review.md) applies one rubric to both sources.

The original flags treat “Udo Ric Garring” for Udalric Gering and “Hekel” for
Haeckel as critical because the names identify the people credited with the
work. Whether a spelling prevents identification is a judgment for reviewers.
BLIP changed the activity on I05 and the processes on I09 and I10.
[Five flagged texts and reasons](../results/pilot/critical_errors.csv)

## Scope and reproducibility

These findings concern only Whisper base.en and unprompted BLIP base under
the [saved settings](../configs/pilot_models.json). Generic captions were
compared with detailed science facts. The results do not describe newer
instruction-following models, learning outcomes or accessibility for students.
Published author times are unknown. Model times exclude loading and downloads.

The [original protocol](../docs/pilot_protocol.md) is part of the pre-inference
[hash lock](../data/pilot/reference_lock.json). It predates the additional checks.
A missing vocabulary file stopped setup before any items ran. The next run
failed on all ten clips due to a PyAV incompatibility. After the
[recorded repair](../data/pilot/environment_repair.json), all 20 items ran
again with no failures. The main table uses that complete run only.
[Execution history](../results/pilot/execution_history.csv) · [Model metadata](../data/pilot/ai_run/run_metadata.json)

Run `python reproduce.py` from the repository root. The [audit](../results/pilot/audit.json)
and [scoring metadata](../results/pilot/run_metadata.json) identify the saved inputs and analysis.
