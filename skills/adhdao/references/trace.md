# Trace one action

Choose a safe input. Find the entry point, fixtures, reset command and logs. Compare a failing run with a control.

Mark waits, commits, visible results and recovery. Verify each handoff. Label inferred calls. Highlight the first divergence.

| Need | View |
| --- | --- |
| Boundaries and ownership | Context, container or deployment diagram |
| One operation through several services | Sequence diagram including delayed effects and errors |
| Lifecycle and recovery | State diagram with guards, terminal states and retries |
| Races or time budgets | Interleaving timeline or latency waterfall |
| Data movement and identity | Data flow or entity relationship diagram |
| RFC and safe change | Before and after views, coexistence and rollback |

Link each observed step to a verified file, line, symbol and trace. Mark asynchronous continuations. Offer clickable locations when supported.
