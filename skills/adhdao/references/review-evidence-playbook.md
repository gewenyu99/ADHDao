# Evidence and release · Playbook

Constructive workflows for async UI lifecycles, honest benchmarks, controlled agent evaluations, staged rollouts, region recovery and pinned builds backing [Evidence and release](review-evidence.md) and [Evidence and release cases](review-evidence-guide.md).

## Async lifecycles, claims and controlled evaluations

1. **Prevent async races and illegal state transitions ([E01](review-evidence-guide.md#e01), [E02](review-evidence-guide.md#e02)):**
   - Stamp every superseding client request with a monotonic `request_id` (or `AbortController`) and ignore completions from older IDs so an earlier response cannot overwrite newer data or clear a newer loading state.
   - Model complex lifecycles as an explicit transition table `(state, event, guard, next_state, effect, visible_outcome, owner)` giving every non-terminal state an exit and rejecting late events after terminal states (`cancelled`, `completed`).
2. **Prove performance claims and agent changes honestly ([E03](review-evidence-guide.md#e03)–[E06](review-evidence-guide.md#e06)):**
   - Verify caller-owned inputs remain unmutated when claiming equivalence, and benchmark baseline vs. candidate on identical inputs, work done and resource limits ([E03](review-evidence-guide.md#e03), [E04](review-evidence-guide.md#e04)).
   - For prompt, rule, tool or installer changes, test fresh sessions on both a clean fixture and a configured control, inspect the real action trace, and hold out unseen projects outside prompt tuning under equal tools and budgets ([E05](review-evidence-guide.md#e05), [E06](review-evidence-guide.md#e06)).
   - For [agent evaluations](agent-evaluations.md), compare the baseline and candidate from a fresh caller. Give the judge read-only access to relevant history when a changed line can affect an untouched path. Record missing evidence separately from passes.

## Staged rollouts, regional rejoin and pinned build inputs

- **Canary comparison and safe flag disable ([E07](review-evidence-guide.md#e07), [E08](review-evidence-guide.md#e08)):** Compare canary and control cohorts over matched traffic and time windows, holding expansion when sample size is insufficient. Before rollout, rehearse flag `on`, flag `off`, and flag-lookup failure while new rows and pending jobs exist so disabling a flag never strands or corrupts in-flight work.
- **Active-active regional rejoin ([E09](review-evidence-guide.md#e09)):** Before claiming multi-region resilience, simulate network isolation where both sites accept operations, reconnect them, and reconcile every operation ID deterministically with zero silent drops or duplicate external effects.
- **Reproducible pinned inputs and update drills ([E10](review-evidence-guide.md#e10), [E11](review-evidence-guide.md#e11)):** Pin executable build, CI and installer inputs by immutable digest/commit SHA with checksum verification that fails closed on drift, and rehearse both a routine pin bump and an urgent security hotfix end-to-end.

## Prior art

- **David Harel (Science of Computer Programming 1987):** *"Statecharts: A visual formalism for complex systems"* — hierarchical guarded state-transition tables eliminating implicit flags and illegal late-callback transitions.
- **Netflix & Google — Kayenta (Automated Canary Analysis):** Statistical cohort comparison of canary vs. baseline metrics over matched time windows with automated hold/rollback gates.
- **OpenSSF SLSA (Supply-chain Levels for Software Artifacts) & Reproducible Builds:** Immutable digest pinning, clean-cache rebuild verification and tamper-evident artifact provenance.
- **Betsy Beyer et al. (O'Reilly 2016):** *Site Reliability Engineering* — progressive rollout budgets, rollback criteria and blast-radius limiting under real production telemetry.
