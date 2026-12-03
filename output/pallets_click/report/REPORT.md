# Task Factory report: `pallets_click`

**Candidates:** 10 | **Shipped:** 8 | **Rejected:** 2 | **Yield:** 80% | **Harbor Verified:** 8/8

Mean mutation kill rate (shipped): 0.972 | Mean instruction diversity distance: 0.815 | Est. cost: $7.3710 (2,116,159 tokens)

## Gate results

| Task | Category | Strategy | G0 | G1 | G2 | G3 | G4 | G5 | G5b | G6 | Shipped |
|---|---|---|---|---|---|---|---|---|---|---|---|
| add-ema-smoothing-to-pro-c1-0003 | C1_business_rule | S2_rule_mutation | FAIL | skip | skip | skip | skip | skip | skip | skip | no |
| add-memoization-decorato-c10-0017 | C10_caching | S3_extension_point | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| add-step-validation-to-i-c2-0001 | C2_validation | S2_rule_mutation | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| enforce-a-maximum-limit--c2-0007 | C2_validation | S2_rule_mutation | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| limit-maximum-command-in-c6-0009 | C6_state_machine | S2_rule_mutation | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| limit-retries-for-confir-c8-0006 | C8_configuration | S2_rule_mutation | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| preserve-explicit-newlin-c4-0005 | C4_transformation | S2_rule_mutation | PASS | PASS | PASS | PASS | FAIL | PASS | skip | skip | no |
| refactor-type-conversion-c11-0018 | C11_architecture_refactor | S3_extension_point | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| support-dynamic-evaluati-c7-0008 | C7_permissions | S2_rule_mutation | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |
| support-unambiguous-part-c5-0002 | C5_search_filter_sort | S2_rule_mutation | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | YES |

## G6 Coding Agent Evaluation (Harbor 0.25)

| Agent / Model | Evaluated | Solved (1.0) | Partial | Failed (0.0) | Pass@1 | Mean Reward | By Difficulty |
|---|---|---|---|---|---|---|---|
| terminus-2 (vertex_ai/gemini-3.1-flash-lite) | 8 | 2 | 2 | 4 | 25% | 0.405 | easy: 0/3, medium: 2/4, hard: 0/1 |
| terminus-2 (vertex_ai/gemini-3.8-flash) | 8 | 8 | 0 | 0 | 100% | 1.000 | easy: 3/3, medium: 4/4, hard: 1/1 |

## Details

### add-ema-smoothing-to-pro-c1-0003: Add EMA smoothing to ProgressBar ETA calculation (REJECTED)
- **G0_structure** [FAIL] unsafe code in src/click/_termui_impl.py: reads secrets/env dumps
- **G1_starting_state** [skip] not run: an earlier gate failed
- **G2_reference** [skip] not run: an earlier gate failed
- **G3_mutation** [skip] not run: an earlier gate failed
- **G4_partial** [skip] not run: an earlier gate failed
- **G5_clarity** [skip] not run: an earlier gate failed
- **G5b_harbor** [skip] not run: an earlier gate failed
- **G6_agents** [skip] run separately with `taskfactory evaluate` (Harbor + agents)
- Rejection reasons: G0_structure: unsafe code in src/click/_termui_impl.py: reads secrets/env dumps; G1_starting_state: not run: an earlier gate failed; G2_reference: not run: an earlier gate failed; G3_mutation: not run: an earlier gate failed; G4_partial: required but skipped; G5_clarity: required but skipped

### add-memoization-decorato-c10-0017: Add memoization decorator for shell completion (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 1/1 feature tests fail before the change
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (8 fail_to_pass, 2434 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (1/1), threshold 80%
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=1.00 [SOLVED]

### add-step-validation-to-i-c2-0001: Add step validation to IntRange (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 11/12 feature tests fail before the change, 1 guard tests moved to pass_to_pass
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (11 fail_to_pass, 2435 pass_to_pass)
- **G3_mutation** [PASS] kill rate 92% (11/12), threshold 80%
  - surviving mutant line 768: constant False -> True
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=0.91 [PARTIAL]

### enforce-a-maximum-limit--c2-0007: Enforce a maximum limit on multiple options (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 13/13 feature tests fail before the change
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (13 fail_to_pass, 2434 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (9/9), threshold 80%
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=0.00 [FAILED]

### limit-maximum-command-in-c6-0009: Limit maximum command invocations per Context (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 6/6 feature tests fail before the change
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (6 fail_to_pass, 2434 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (6/6), threshold 80%
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=0.00 [FAILED]

### limit-retries-for-confir-c8-0006: Limit retries for confirmation prompts (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 9/10 feature tests fail before the change, 1 guard tests moved to pass_to_pass
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (9 fail_to_pass, 2435 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (5/5), threshold 80%
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=1.00 [SOLVED]

### preserve-explicit-newlin-c4-0005: Preserve explicit newlines when wrapping text (REJECTED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 10/10 feature tests fail before the change
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (10 fail_to_pass, 2434 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (1/1), threshold 80%
- **G4_partial** [FAIL] partial solutions pass tests: ['no_param']
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [skip] not run: an earlier gate failed
- **G6_agents** [skip] run separately with `taskfactory evaluate` (Harbor + agents)
- Rejection reasons: G4_partial: partial solutions pass tests: ['no_param']

### refactor-type-conversion-c11-0018: Refactor type conversion to use a pluggable registry (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 11/11 feature tests fail before the change
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (11 fail_to_pass, 2434 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (3/3), threshold 80%
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=0.00 [FAILED]

### support-dynamic-evaluati-c7-0008: Support dynamic evaluation of command visibility (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 4/6 feature tests fail before the change, 2 guard tests moved to pass_to_pass
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (4 fail_to_pass, 2436 pass_to_pass)
- **G3_mutation** [PASS] kill rate 100% (1/1), threshold 80%
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=0.00 [FAILED]

### support-unambiguous-part-c5-0002: Support unambiguous partial matches in Choice (SHIPPED)
- **G0_structure** [PASS] structure ok, no leaks, safety screen clean
- **G1_starting_state** [PASS] regression 2434 pass; 12/13 feature tests fail before the change, 1 guard tests moved to pass_to_pass
- **G2_reference** [PASS] reference passes all tests in 3/3 runs (12 fail_to_pass, 2435 pass_to_pass)
- **G3_mutation** [PASS] kill rate 86% (6/7), threshold 80%
  - surviving mutant line 485: compare `>` -> `>=`
- **G4_partial** [PASS] all 3 partial solutions caught
- **G5_clarity** [PASS] score 5/5, no unspecified tested behaviour, realistic
- **G5b_harbor** [PASS] Harbor 0.25 verified: nop=0.0, oracle=1.0
- **G6_agents** [PASS] terminus-2(vertex_ai/gemini-3.8-flash)=1.00 [SOLVED]; terminus-2(vertex_ai/gemini-3.1-flash-lite)=0.33 [PARTIAL]
