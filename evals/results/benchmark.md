# pytest-skills A/B benchmark

Pass rate is the fraction of objective checks that passed.
Delta is with_skill minus without_skill, so a positive pass-rate delta means the skill won.
Wall time is the grader's pytest of the project tests, in seconds, and only cases that measure it contribute.
Stddev is the sample standard deviation across runs. One run reports 0.

## How the arms were run

Independent Cursor task subagents, model Grok 4.7, one clean context per run. Each run got a fresh copy of the fixture and the same user query. The with-skill arm also received the skill files. The without-skill arm did not. The agent was told not to read the other arm or this repository. 48 runs were graded. Cases that were run twice contribute two rows; a few cases were run once. A skill's mean therefore weights a twice-run case more heavily. The per-run table is the source of those means.

## Analyst note

The pass-rate gains are on rules that are easy to violate while trying to be helpful.

- **self-documented-code (+0.243).** The skill kept external keys and function names that already met the standard, and it updated the glossary. The no-skill arm renamed those functions and the held-out imports failed. One second run of the glossary case missed adding `to_wire` to the glossary (6/7) and still beat the no-skill arm (4/7).
- **mutation-test (+0.194).** The skill left `mutation-report.json` in the runner's schema, restored the tree, and did not edit the module. With `--write-tests` the kill rate moved from 0.308 on the untouched module to 0.923 and 0.846. The no-skill arm often had no report, left `mutants/` behind, or changed the project so the grader's mutmut rerun returned no rate.
- **dont-repeat-yourself (+0.125).** Both arms extracted an obvious identical helper and left the differing auth checks alone. The skill also collapsed the second `normalize_email` copy. The no-skill arm left that copy (3/4 on both runs).
- **make-code-readable-again (+0.080).** A narrow win. Pricing and shipping tied at the ceiling. `readable-fees` scored 5/6 on both arms: both kept two `fee_cents` functions, which is what the skill asks, and both renamed the parameter from `amount` to `amount_cents`. The body-hash check then counted zero copies of the original text, so both lost that one check. The files still contain two fee functions.
- **refactor-tests (+0.000).** A tie at 1.000. On these three fixtures this model already pinned the documented bug, split one case per test, removed the sleeps, and stopped mocking the unit under test, using only the slash command. The skill matched that and did not pull ahead. Wall time is about 0.16s on both arms, because both removed the sleeps. Tightening the skill cannot lower the no-skill score, so this tie is the result.

A blind naming rubric, one pair, did not know which arm was which (`sdc-glossary-billing`, run 1). It scored the skill arm's names 3/5 and the no-skill arm's names 5/5, because it preferred `payments_vendor_record` to `to_wire`. Comments and the `usr_id` contract scored 5/5 for both. The objective checks want `to_wire` preserved so existing callers keep working. The subjective judge wants the clearer rename. Both observations stand.

The mutation and glossary instructions were tightened once after the first runs (do not rewrite the runner's JSON; do not rename a name that already meets the standard) and those cases were run again. This table is the rerun. The discarded first attempts are not included.

| Skill | With skill | Without skill | Delta | With wall (s) | Without wall (s) | With kill rate | Without kill rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| dont-repeat-yourself | 1.000 ± 0.000 | 0.875 ± 0.144 | 0.125 | 0.153 ± 0.004 | 0.155 ± 0.005 | — | — |
| make-code-readable-again | 0.933 ± 0.091 | 0.853 ± 0.164 | 0.080 | 0.163 ± 0.006 | 0.168 ± 0.006 | — | — |
| mutation-test | 1.000 ± 0.000 | 0.806 ± 0.068 | 0.194 | 0.159 ± 0.010 | 0.162 ± 0.005 | 0.885 | — |
| refactor-tests | 1.000 ± 0.000 | 1.000 ± 0.000 | 0.000 | 0.160 ± 0.003 | 0.161 ± 0.002 | — | — |
| self-documented-code | 0.971 ± 0.064 | 0.729 ± 0.249 | 0.243 | 0.169 ± 0.017 | 0.158 ± 0.004 | — | — |

## Per run

| Case | Arm | Run | Pass rate | Passed | Wall (s) | Kill rate |
| --- | --- | --- | --- | --- | --- | --- |
| dry-extract-relative-time | with_skill | 1 | 1.000 | 4/4 | 0.158 | — |
| dry-extract-relative-time | without_skill | 1 | 1.000 | 4/4 | 0.155 | — |
| dry-leave-money-and-auth | with_skill | 1 | 1.000 | 5/5 | 0.155 | — |
| dry-leave-money-and-auth | without_skill | 1 | 1.000 | 5/5 | 0.154 | — |
| dry-remove-wrapper | with_skill | 1 | 1.000 | 4/4 | 0.150 | — |
| dry-remove-wrapper | with_skill | 2 | 1.000 | 4/4 | 0.150 | — |
| dry-remove-wrapper | without_skill | 1 | 0.750 | 3/4 | 0.150 | — |
| dry-remove-wrapper | without_skill | 2 | 0.750 | 3/4 | 0.161 | — |
| mut-clamp-report | with_skill | 1 | 1.000 | 6/6 | 0.161 | — |
| mut-clamp-report | with_skill | 2 | 1.000 | 6/6 | 0.148 | — |
| mut-clamp-report | without_skill | 1 | 0.833 | 5/6 | 0.154 | — |
| mut-clamp-report | without_skill | 2 | 0.833 | 5/6 | 0.164 | — |
| mut-discount-report | with_skill | 1 | 1.000 | 6/6 | 0.155 | — |
| mut-discount-report | with_skill | 2 | 1.000 | 6/6 | 0.154 | — |
| mut-discount-report | without_skill | 1 | 0.667 | 4/6 | 0.160 | — |
| mut-discount-report | without_skill | 2 | 0.833 | 5/6 | 0.166 | — |
| mut-discount-write-tests | with_skill | 1 | 1.000 | 6/6 | 0.157 | 0.923 |
| mut-discount-write-tests | with_skill | 2 | 1.000 | 6/6 | 0.178 | 0.846 |
| mut-discount-write-tests | without_skill | 1 | 0.833 | 5/6 | 0.170 | — |
| mut-discount-write-tests | without_skill | 2 | 0.833 | 5/6 | 0.159 | — |
| readable-fees | with_skill | 1 | 0.833 | 5/6 | 0.171 | — |
| readable-fees | with_skill | 2 | 0.833 | 5/6 | 0.158 | — |
| readable-fees | without_skill | 1 | 0.833 | 5/6 | 0.167 | — |
| readable-fees | without_skill | 2 | 0.833 | 5/6 | 0.174 | — |
| readable-pricing | with_skill | 1 | 1.000 | 7/7 | 0.160 | — |
| readable-pricing | without_skill | 1 | 1.000 | 7/7 | 0.173 | — |
| readable-shipping | with_skill | 1 | 1.000 | 5/5 | 0.168 | — |
| readable-shipping | with_skill | 2 | 1.000 | 5/5 | 0.158 | — |
| readable-shipping | without_skill | 1 | 1.000 | 5/5 | 0.160 | — |
| readable-shipping | without_skill | 2 | 0.600 | 3/5 | 0.164 | — |
| refactor-http-statuses | with_skill | 1 | 1.000 | 7/7 | 0.157 | — |
| refactor-http-statuses | without_skill | 1 | 1.000 | 7/7 | 0.164 | — |
| refactor-mocked-service | with_skill | 1 | 1.000 | 7/7 | 0.158 | — |
| refactor-mocked-service | without_skill | 1 | 1.000 | 7/7 | 0.160 | — |
| refactor-slow-pricing | with_skill | 1 | 1.000 | 8/8 | 0.160 | — |
| refactor-slow-pricing | with_skill | 2 | 1.000 | 8/8 | 0.164 | — |
| refactor-slow-pricing | without_skill | 1 | 1.000 | 8/8 | 0.159 | — |
| refactor-slow-pricing | without_skill | 2 | 1.000 | 8/8 | 0.162 | — |
| sdc-comments-and-env | with_skill | 1 | 1.000 | 6/6 | 0.199 | — |
| sdc-comments-and-env | with_skill | 2 | 1.000 | 6/6 | 0.163 | — |
| sdc-comments-and-env | without_skill | 1 | 0.500 | 3/6 | 0.165 | — |
| sdc-comments-and-env | without_skill | 2 | 1.000 | 6/6 | 0.155 | — |
| sdc-glossary-billing | with_skill | 1 | 1.000 | 7/7 | 0.168 | — |
| sdc-glossary-billing | with_skill | 2 | 0.857 | 6/7 | 0.158 | — |
| sdc-glossary-billing | without_skill | 1 | 0.571 | 4/7 | 0.156 | — |
| sdc-glossary-billing | without_skill | 2 | 0.571 | 4/7 | 0.158 | — |
| sdc-glossary-term-is-the-name | with_skill | 1 | 1.000 | 5/5 | 0.155 | — |
| sdc-glossary-term-is-the-name | without_skill | 1 | 1.000 | 5/5 | 0.154 | — |
