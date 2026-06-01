# Test corpus

Ground-truth `input → expected SIN frame` pairs. Drives MVP acceptance criteria 1, 2, 9, and 10 (see SIN MVP Spec §8).

## Coverage target (per MVP §8)

| Category | Count | Status |
|---|---|---|
| Clean task with explicit intent | 20 | 2 written |
| Task with implicit target | 15 | 1 written |
| Task with ambiguous scope | 15 | 1 written |
| Task with hedging | 10 | 1 written |
| Irreversible action | 10 | 1 written |
| Compound task | 10 | 1 written |
| Not-task phatic | 5 | 1 written |
| Not-task meta | 5 | 1 written |
| Not-task off-topic | 5 | 0 |
| Edge cases | 5 | 0 |
| **Total** | **100** | **9 written** |

## Schema

```yaml
id: <unique-string>
category: <category-from-table-above>
input: "<natural-language input>"

# For task inputs:
expected:
  task: <predicate or compound>
  target: {type, value, candidates?}
  constraints: [{key, value}, ...]
  modality: command | suggestion | query | prohibit
  certainty: high | med | low
  ambiguity: [...]
  risk: {level, description, requires}?
expected_ambiguity_count: <int>

# For not-task inputs:
expected: null
expected_not_task_reason: phatic | meta-question | off-topic | ambiguous

# Required for all cases:
ground_truth:
  should_surface_ambiguity: <bool>
  rationale: "<why>"
```

The `ground_truth` block is the human-labeled answer used by Acceptance Criterion 10 (SIN vs baseline benchmark). It records what *should* happen on this input, independent of what the normalizer produces.

## Adding a case

1. Pick a category from the table
2. Copy the closest existing YAML
3. Update id, input, and expected fields
4. Add ground_truth block
5. Increment the category count above
