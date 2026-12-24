# Evaluation Report

## Current evidence

The repository contains a reproducible StressBench/evaluation framework and historical simulated benchmark reports. Those results use `heuristic_test_only` or mock execution and must not be interpreted as Patram 1.5 performance.

This run did not create new real-model metrics because real Patram inference is blocked. No universal zero-silent-error claim is made.

## Required separation

Future benchmark artifacts must label at least: simulated heuristic, mock model, real Patram, and human-reviewed results. Threshold calibration must remain on development data and must not use the held-out test split.

## Remaining measurement gap

Browser E2E, real-model latency/resource measurements, OCR quality metrics, public-dataset licensing/access verification and a fresh real-model benchmark remain outstanding.
