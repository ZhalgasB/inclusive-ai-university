# Independent rating instructions

For a **new** review, run `python src/review.py prepare --folder review/new`.
To reproduce the completed review instead, run `python reproduce.py`.

Use your own CSV. Do not compare answers with the other reviewer until both
files are complete. The order of the 40 texts differs between files. The source
of each text is hidden, although its style may give it away.

1. Read the text and the fact on each row. Fill all 114 blank `score` cells.
   - **1**: the text states the whole fact correctly. Synonyms are fine.
   - **0.5**: it states part of the fact correctly, omits a required detail and
     does not contradict the fact.
   - **0**: the fact is absent, contradicted or wrong. Do not supply missing
     details yourself from the picture or audio.
2. Check the original media for each text. Fill `critical` **once per text**
   (40 blank cells). Leave the dashes alone. Use **1** for an explicit error
   that changes the main object, action, relation, identity, date or quantity.
   Use **0** for no such error. An omission alone is not critical.
3. Keep the IDs, text, fact and other columns unchanged. Save as UTF-8 CSV.
   A decimal point or comma is accepted.

Example: for “Two students are reading at a desk”, “Two students are reading”
gets 0.5, “Three students are reading at a desk” gets 0, and “A pair of students
read at a desk” gets 1. A misspelling is critical only if it changes or obscures
who is being discussed. Apply the same rule to every text.

## After both files are complete

Run `python src/review.py score --folder review/new`. It matches IDs even if rows have moved.
`agreement.csv` gives the agreement percentage and unweighted Cohen's κ for
complete facts (only 1 counts), the three-point scale, and critical flags.
A blank κ means both reviewers always used the same single category.

If `disagreements.csv` appears, discuss only those rows, fill `decision` and run
the same command again. Do not edit the first two files to force agreement.
The script writes the agreed facts to `consensus.csv` and recalculates both scores.
The `mode` column distinguishes strict from partial credit. The plots are `strict.png` and `partial.png`.
The original fact list does not change. Agreement on ratings does not establish
that the selected facts cover all important parts of a lesson.
