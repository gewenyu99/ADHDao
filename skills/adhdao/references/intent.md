# Verify the problem

1. Identify the affected user, symptom, expected result and cost of doing nothing.
2. Compare a failing example with a control. Contain active harm first.
3. Measure frequency and severity by cohort. Include rejected attempts and timeouts.
4. Test a competing cause. Name the result that would rule out the proposed fix.
5. Define the outcome, population, window, minimum improvement and stop condition.
6. Record unknowns and owners. Revisit dependent work when the evidence changes.

## Slow membership page

Before copying organization names, separate connection wait, SQL time and response time under matched load.
Check whether another field still needs the [join](relational-design-guide.md#d20).
Count [correct loads by deadline](capacity-guide.md#c02) across all attempts. Test [concurrent renames](relational-design-guide.md#d25) for stale names.
