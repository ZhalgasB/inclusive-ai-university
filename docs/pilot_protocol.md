# Real-media archival pilot: protocol fixed before inference

Date: 2026-11-18 (Asia/Almaty). This is the preliminary test explicitly chosen
by the project owner. It is not the originally planned controlled manual study.

## Materials and sampling

Twenty real source files: ten public-domain LJ Speech recordings of Linda
Johnson reading nonfiction, and ten images from an archived CC BY 4.0 version
of OpenStax Biology 2e. Images comprise five photographs and five diagrams.
Selection is a purposive convenience sample, fixed before inference. Audio
contains history of printing and historical biology passages, in English, from
one speaker. The historical statements are evaluated for faithful transcription,
not endorsed as current scientific knowledge. The sample is not university
lecture audio and is not representative of all educational materials.

`data/pilot/materials.json` supplies source IDs, immutable revisions, exact URLs,
credits, licenses, file hashes and audio durations. Original file bytes are
retained. LJ Speech mirror revision and selected source rows are retained.
OpenStax source modules and the license at the selected commit are retained.

## Conditions

- `manual`: **published human-authored text**, not a participant in this study.
  Audio uses the dataset's normalized, manually aligned/checked transcript.
  Images use the original textbook alt text verbatim, including its limitations.
  No author preparation time is available: record null, never zero or an estimate.
- `ai`: one unedited local model result per material. Audio: Whisper base.en
  through faster-whisper, CPU int8, English, beam size 5, temperature 0, no VAD,
  no prior-text conditioning. Image: BLIP base, CPU float32, unconditional
  caption, deterministic 5-beam decoding, at most 80 new tokens. No retries
  chosen according to output quality, and no manual corrections.

Models receive only media via `blind_inputs.json`; no reference facts, human
text, filenames from the original datasets or textbook captions are prompts.
Model weights/revisions, parameters, library versions and raw outputs are saved.
BLIP is a compact generic captioning baseline, not a modern general assistant.
Results must be attributed to these particular models and settings.

## Reference lock and scoring

`reference_facts.json` is prepared and hashed before either model runs.
The lock records SHA-256 of the protocol, facts and media-only input manifest;
the manifest in turn binds every media file. The inference journal records this
lock hash. The fixed item list is never selected using model performance.

Reference facts and later binary ratings are authored by the Codex assistant.
They are **provisional AI-assisted annotations**, not independent human ratings.
The assistant has access to source texts during selection. This protocol is
not blinded human evaluation, and inter-rater reliability has not been measured.
For every condition/fact, preserve a 0/1 judgment and a short evidence note.
Score 1 only when the output states the whole fact correctly, allowing synonyms;
missing or incorrect content scores 0. Do not infer details absent from the text.

Audio references and the published baseline are the same normalized source
transcripts. Consequently baseline Q=100% and WER=0 are a **reference ceiling by
construction**, not measured human performance or an independent comparator.
Do not run or interpret a manual-versus-AI significance test on this ceiling.
For images the facts describe visible content, so published alt text can omit
facts. Reusing source metadata still biases the reference and must be disclosed.

Critical error: an explicit wrong central object/process, reversal of a stated
relation, or wrong named entity/date/quantity that changes the educational
claim. Omission alone is not a critical error. Incidental descriptive errors
remain documented in rating notes. Any empty result or generation exception is
a failure: retain it, score Q=0 and leave WER empty. Any failure rate or critical
error rate above zero fails the descriptive guardrail. Passing is not an
accessibility certification.

Use the existing `src/benchmark.py` formulas: per-item fact preservation Q,
macro-average Q by task/condition, pooled audio WER, critical errors and failures.
Report sample SD of Q and paired descriptive differences. No statistical
hypothesis decision is warranted by this convenience sample and rating method.
Do not confuse evaluator execution time with AI preparation time.

## Time boundaries and repeatability

For each AI item, time starts before media decoding and ends after the complete
decoded text is available, using `time.perf_counter()`. Model download/loading
is outside this interval and loading duration is reported separately. No warm-up
generation is performed; the first item may include one-time runtime overhead.
Run sequentially, audio then image, in ascending item ID. The machine is not
dedicated or resource-isolated; latency is descriptive for this run only.
No speed-up comparison against humans is possible because archival author times
were not measured. Source download time is not author preparation time.

Saved outputs and ratings can be rescored offline with the existing program.
Regeneration requires the separately listed model dependencies and weights;
new runs must use a new output directory and preserve failures. Neural inference
may differ across hardware/library versions despite deterministic decoding.

## Completion boundary

Publish real materials, frozen facts, source baseline, raw AI responses, ratings,
tables and limitations together. The original synthetic fixture remains useful
for software tests and must retain its label. This archival pilot does not
replace the planned prospective study with human participants and independent
raters. Move to ss11 only after the pilot artifacts are saved to GitHub.
