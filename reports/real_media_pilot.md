# Whisper transcripts and BLIP captions: pilot results

The 18 November 2026 run used 10 English clips (82.18 seconds, one speaker)
and 10 images from one biology textbook (five photos and five diagrams).
Each source has one published text and one unedited model output.
[Source files and licenses](../data/pilot/README.md) · [All 40 texts](../results/pilot/outputs.csv)

## Reviewed results

The [initial votes and final scores](../data/pilot/review_scores.csv) use one row
per fact or critical flag (suffix `-C`). The two reviewers agreed on 91/114 facts.
They both gave full credit 88 times and half credit three times. Neither used
zero. The high share of full marks explains why agreement beyond chance was low
(κ = 0.135). Both initially marked every critical flag as zero, so κ for that
question is undefined. [Agreement table](../results/review/agreement.csv)

The reviewers accepted AI-assisted recommendations on 23 disagreements,
38 shared fact ratings and five critical flags. For example, both initially
credited a caption about construction workers for describing exposed ribs.
The caption never mentions ribs. The revised scores are a consensus analysis,
not a second independent round.

| Text | Complete facts | Strict Q ± SD (%) | Partial Q ± SD (%) |
|---|---:|---:|---:|
| Published transcript | 26/27 | 95.00 ± 15.81 | 97.50 ± 7.91 |
| Whisper base.en | 24/27 | 89.17 ± 18.45 | 91.67 ± 13.61 |
| Published alt text | 18/30 | 60.00 ± 43.89 | 65.00 ± 38.05 |
| BLIP base | 0/30 | 0.00 ± 0.00 | 5.00 ± 8.05 |

On A09 the fact specifies classification boundaries, but the transcript only
says “these boundaries”. Both texts received half credit for that fact.
The published text is still the WER reference, not an independent comparator.

For images the published text scored higher on eight pairs with two ties
under [strict scoring](../results/review/image_sign_test.csv) (p = 0.0078125)
and nine pairs with one tie under [partial credit](../results/review/image_sign_test.csv)
(p = 0.00390625). These exploratory sign tests exclude ties. The zero-width
strict BLIP interval reflects ten observed zeros, not certainty about future images.

[Estimates and intervals for both modes](../results/review/summary.csv)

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
The [independent review](../docs/review.md) applies one rubric to both sources.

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
