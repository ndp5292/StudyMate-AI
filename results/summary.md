# Single-agent vs. multi-agent results

Topics in results file: 20 (20 fully complete). Model: see .env.

Scores are 0-100 from the independent, reference-based grader (same rubric for every system, blind to the system). Each cell is mean (std), with n topics. Keyword coverage is an automatic, model-independent check using the keyword lists in data/topics.json; it is not part of the overall score.

## Quality

| Metric | Single-agent baseline | Multi-agent (initial) | Multi-agent (refined) |
|---|---|---|---|
| Accuracy | 97.8 (4.1), n=20 | 97.2 (4.1), n=20 | 95.4 (7.2), n=20 |
| Coverage | 88.2 (19.4), n=20 | 83.1 (19.3), n=20 | 83.8 (23.4), n=20 |
| Keyword coverage (auto) | 85.7 (16.5), n=20 | 83.2 (18.3), n=20 | 80.4 (23.8), n=20 |
| Clarity | 98.5 (2.4), n=20 | 98.4 (2.3), n=20 | 98.6 (2.2), n=20 |
| Quiz correctness | 100.0 (0.0), n=20 | 100.0 (0.0), n=20 | 100.0 (0.0), n=20 |
| Overall | 96.1 (5.9), n=20 | 94.7 (5.8), n=20 | 94.5 (7.8), n=20 |

## Paired differences

Mean difference over topics where both systems have a grade, with a 95% bootstrap interval, and per-topic wins / ties / losses.

| Comparison | Metric | Mean difference | 95% interval | W / T / L | n |
|---|---|---|---|---|---|
| Multi-agent (refined) - baseline | Accuracy | -2.3 | [-5.2, 0.1] | 2 / 12 / 6 | 20 |
| Multi-agent (refined) - baseline | Coverage | -4.4 | [-10.1, 1.3] | 4 / 8 / 8 | 20 |
| Multi-agent (refined) - baseline | Keyword coverage (auto) | -5.4 | [-13.6, 2.2] | 5 / 8 / 7 | 20 |
| Multi-agent (refined) - baseline | Clarity | +0.1 | [-0.7, 1.0] | 2 / 16 / 2 | 20 |
| Multi-agent (refined) - baseline | Quiz correctness | +0.0 | [0.0, 0.0] | 0 / 20 / 0 | 20 |
| Multi-agent (refined) - baseline | Overall | -1.6 | [-3.7, 0.3] | 4 / 7 / 9 | 20 |
| Multi-agent (initial) - baseline | Accuracy | -0.5 | [-2.8, 1.5] | 4 / 11 / 5 | 20 |
| Multi-agent (initial) - baseline | Coverage | -5.1 | [-12.7, 1.6] | 3 / 12 / 5 | 20 |
| Multi-agent (initial) - baseline | Keyword coverage (auto) | -2.5 | [-8.9, 4.2] | 4 / 9 / 7 | 20 |
| Multi-agent (initial) - baseline | Clarity | -0.1 | [-1.5, 1.2] | 4 / 12 / 4 | 20 |
| Multi-agent (initial) - baseline | Quiz correctness | +0.0 | [0.0, 0.0] | 0 / 20 / 0 | 20 |
| Multi-agent (initial) - baseline | Overall | -1.4 | [-4.0, 0.9] | 6 / 8 / 6 | 20 |
| Refined - initial (feedback effect) | Accuracy | -1.8 | [-5.0, 1.1] | 4 / 11 / 5 | 20 |
| Refined - initial (feedback effect) | Coverage | +0.7 | [-7.5, 9.1] | 6 / 9 / 5 | 20 |
| Refined - initial (feedback effect) | Keyword coverage (auto) | -2.9 | [-11.7, 5.3] | 6 / 7 / 7 | 20 |
| Refined - initial (feedback effect) | Clarity | +0.2 | [-1.0, 1.5] | 4 / 12 / 4 | 20 |
| Refined - initial (feedback effect) | Quiz correctness | +0.0 | [0.0, 0.0] | 0 / 20 / 0 | 20 |
| Refined - initial (feedback effect) | Overall | -0.2 | [-3.1, 2.7] | 7 / 7 / 6 | 20 |

## Cost

| System | Mean time (s) | Mean API calls | n |
|---|---|---|---|
| Single-agent baseline | 14.4 | 1.1 | 20 |
| Multi-agent (with refinement) | 36.2 | 7.0 | 20 |

Grading calls are research overhead and are not included in API calls.

## Evaluation Agent's own scores (internal)

Mean overall score before feedback: 97.8; after: 96.9 (n=20). These are the system's own estimates and are not used for the comparison above.

## Limitations

- The grader is a language model from the same family as the systems it grades; spot-check a sample by hand.
- Each topic was run once, so results include model randomness.
- Reference answers are short summaries, so coverage depends on the key-concept lists in data/topics.json.
