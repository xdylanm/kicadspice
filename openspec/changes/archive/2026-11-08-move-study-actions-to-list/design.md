## Context

`app.js` renders the study list entry as checkbox, status, label, then a run arrow (`op`) or type badge (other). The config panel ends with a "Study" group (`<h3>Study</h3>` plus "Delete study" and "Run" buttons). `deleteStudy(target)` already calls `confirm()` before removing the study and fixing up selection, checked set, statuses and results.

## Decisions

- **Reuse `deleteStudy`.** It already confirms and cleans up; the list button calls it with `@click.stop` (as the run arrow does) so the row's select handler does not fire.
- **Delete is shown for every study, including non-`op`.** Today the panel offers delete for any selected study, so removing a read-only study stays possible after the group is removed. Assumption; run remains `op`-only.
- **Button disabled while `running`**, like the run arrow, to avoid removing a study mid-run.
- **Glyph:** a `&times;`/trash-style text button with `title` and `aria-label` "Delete <id>", styled alongside `.run-one`.
- **Deleting the selected study:** existing behavior (select a neighbour) is kept; deleting a non-selected study leaves selection unchanged. `deleteStudy` currently always reselects, so it is adjusted to reselect only when the deleted study was selected.

## Risks / Trade-offs

- A delete control next to a run arrow invites mis-clicks; the confirmation dialog mitigates, and the delete is only an unsaved edit until saved.
