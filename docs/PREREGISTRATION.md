# Pre-registration

Written and committed **before** the holdout period (2026) was evaluated for the
first time. Nothing below was chosen after seeing a holdout number.

## Frozen artefacts
- Label definition: `src/labels.py`, `LABEL_VERSION = 70e75a42dff7`
- Challenger coefficients: `data/frozen_model.json`, `sha256 a7f6f36c00394277`
- Train/holdout boundary: `src/split.py`, `TRAIN_END = 2025-12-31`

## The decision rule

> **C1 counts as beating B1 only if its event recall at budget 1,000 is higher
> AND the Wilson intervals do not overlap; otherwise the result is a tie.**

A tie is a publishable result. If C1 ties or loses, that is the finding and the
model is not adjusted, re-fitted, re-featurised or re-thresholded in response.

## What is being measured
- Primary: event-level recall at matched flag budgets (250 / 1,000 / 3,000).
- Secondary: cluster-level recall, with onsets within 3 days merged, so the
  April 2026 contagion counts once rather than twelve times.
- Split by episode kind: grind vs shock, from pre-onset dynamics only.
- Lead time: for each caught onset, how many days before it the method first
  flagged. A flag on the onset day itself is excluded by construction and does
  not count as a warning.
- Every rate carries a Wilson 95% interval.

## Declared in advance
- The contagion feature is **excluded** from C1. It had zero training signal and
  its motivating example lies in the holdout, so any holdout result for it is
  exploratory and cannot count as validation.
- A robustness table repeats the headline under the flat 98% label definition,
  to show the labelling choice does not drive the conclusion.
- The holdout is evaluated **once**.

## Expected outcome, stated before the run
Based on training, C1 is expected to tie B1. The regression placed a
standardised coefficient of +2.82 on raw utilization and little on anything
else, so it is close to a re-derivation of the baseline. The honest expected
headline is that a one-line rule is as good as the model.
