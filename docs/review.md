# Scoring the two reviews

The current analysis uses the two complete exports: [reviewer 1](../data/pilot/rater_1.csv)
and [reviewer 2](../data/pilot/rater_2.csv). Run `python reproduce.py` to check
the IDs, texts, facts and scores and rebuild [the results](../results/review/).
The order differs between files. Each has 114 fact rows and one critical flag
per text (40 in total). A dash means the flag is recorded on another row.

## Rubric

Judge the fact against the **text**. Do not fill in missing details from the media.

- **1**: the text states the whole fact correctly. Synonyms count.
- **0.5**: part is correct but a required detail is missing.
- **0**: the fact is absent or contradicted.

For “Two students read at a desk”, “Two students read” earns 0.5 and
“Three students read at a desk” earns 0.

For the critical flag, compare the text with the **original media**. Mark 1
for a wrong main object, action, relation, identity, date or quantity. Mark 0
otherwise. An omission alone is not a critical error.

## Calculation

Strict scoring counts only 1. Partial scoring retains 0.5. Apply each rule
before averaging: votes of 1 and 0.5 give 50% strict and 75% partial for a fact.
Average facts within a text, then average the ten texts in each group.
Keep critical flags separate. No disagreement is replaced by a consensus vote.

Agreement uses paired IDs and unweighted Cohen's κ. Strict uses two categories,
partial uses three, and the critical check uses one pair of flags per text.
A blank κ means expected agreement was 100%. If both files have identical
answers, the program warns us to check the files and still calculates the scores.
A failed review moves its tables and plots to names ending in `.stale`. The
original responses stay in place. Correct the input problem and run again.

## Optional new review

Run `python src/review.py prepare --folder review/new` to generate two blank forms.
Each reviewer fills one file separately. Leave IDs and wording unchanged.
Run `python src/review.py score --folder review/new` to analyse that folder
without replacing the saved study.
