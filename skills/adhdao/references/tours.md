# Build a private tour

Build only on request. Work outside the repository. Keep the patch and feedback local. Leave the source untouched.

1. Pin base and head. Capture full UTF-8 hunks without color, external diffs or text conversion. Check paths and totals independently. Flag binary or metadata gaps.
2. Save diff.patch and tour.json. Include sha256, title, summary, base, head, chapters and notes. List each path once. Explain allowLarge above eight notes, five chapters or 400 lines.
3. Cover every changed line once, including blanks. Split at context. Set file, side, line, end, title, body and checked. Use a short title and one direct instruction. Keep evidence in checked.
4. Test each claim. Break one condition at a time in a disposable copy. Report untested claims and missed defects.
5. Use Node 20+ and a trusted local prtour install. Set PRTOUR to its bin/prtour.mjs and run from the skill folder.

```sh
node scripts/pr_tour.mjs self-test
node scripts/pr_tour.mjs check DIR
node scripts/pr_tour.mjs render DIR
```

Open DIR/index.html offline. Verify anchors and J/K. Click a line number, save a comment and test Copy feedback.
Keep each revision separate. Regenerate after edits. If rendering fails, review the exact hunks and flag the gap.
