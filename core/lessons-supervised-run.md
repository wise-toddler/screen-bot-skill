# Lessons from a supervised run that needed too many corrections

The job was simple to state: arrange the apps and widgets on the owner's phone. It finished correctly, but the owner had to step in more than twenty times in about four hours. Almost all of those were avoidable. This is what went wrong, what each correction taught, and what to do from the first minute next time.

## What went wrong

| # | What happened | Root cause |
|---|---|---|
| 1 | The first layout was built from a guess about "daily apps". It was wrong and had to be rebuilt. | Planned before looking for usage data. |
| 2 | A check reported "failed" when the move had worked, the script retried, and four apps were duplicated. | The check read whatever screen was showing, not the page the icon went to. |
| 3 | Three accidental folders. | Drop paths crossed other icons; one drop targeted a cell that was only empty if an earlier step had worked. |
| 4 | Settings opened by a stray tap during navigation. | Swiped blindly past page 1 into a widget view to "reset" position. |
| 5 | A page count was written down as fact and the verifier then read the wrong page. | The checker depended on an assumption instead of a measurement. |
| 6 | A new page could not be created; two attempts overshot. | Guessed gesture timing instead of watching the gesture. |
| 7 | A context menu opened instead of a drag, and the finger slid over its items. | Lifted icons from normal mode. |
| 8 | The owner's typing collided with the bot's drags. | Took the phone without checking it was idle. |
| 9 | A page was left with holes after removals. | Verified the list of names, not the arrangement the owner would see. |
| 10 | The owner asked "what is going on?" and "progress?" several times. | Long silent runs; the pinned note was not kept current. |
| 11 | A precondition assumed "I am on page 1" and a long-press landed on a widget menu. | State assumed across a pause instead of read. |

## What the owner's corrections taught

- **"Every action needs an assertion."** Check after each action, not each batch, and check the exact state: right target, right place, nothing else moved, nothing new appeared.
- **"Double-check the assertion scripts."** A check that cannot fail proves nothing. Feed it known-bad cases (a duplicate, a missing item, a moved item, an unexpected folder) and watch it fail.
- **"Make unit scripts first, then scale."** One small action with its own check, proven once with a before/after, then looped.
- **"Record a video, you will see your mistake."** One recording explained in seconds what three blind retries had not.
- **"What logic are you using?" / "Look at usage."** A plan without data and reasons gets sent back. Find the data, then give a reason for every placement.
- **"Research what a good one looks like."** Spend a few minutes on what is known before proposing, and say which parts are evidence and which are taste.
- **"The last page is badly arranged."** Judge the result as the person who will look at it, not as the script that produced it.
- **"Turn on Do Not Disturb, or a notification will open something."** Think through interference before the first action.

## Do this from the start

### Before touching the device
1. **Find the data.** Usage, history, existing notes. Plan from it and state the reason for each choice.
2. **Pre-mortem.** List how it can go wrong: duplicates, wrong target, stray taps, notifications, the owner using the device, lost state, side effects on settings. Add a guard for each.
3. **Say what you will change besides the task** (focus mode, hidden pages, a setting iOS flips for you), and undo or confirm each at the end.
4. **Read-only first.** Inventory the current state and get the plan approved before the first change.

### Building the actions
5. **One primitive, one check, one proof.** Show the before/after for a single item. Only then loop.
6. **Use the cheapest reliable signal.** A state indicator or a find-by-name beats a screenshot or a full dump. Keep the slow full read for the end of each batch.
7. **No retry without knowing the state.** On a failed check: stop, look, fix the cause. After two failures hand the item to the owner as a manual step.
8. **Make failure safe by construction.** Choose drop points, tap targets and waits so that if the previous step silently failed, this step does nothing harmful.
9. **Assert exact labels before destructive-adjacent taps.** "Remove from Home Screen" and "Delete App" share a dialog.
10. **Read state, never carry it.** Re-read the page and positions after any pause, any removal and any hand-back from the owner.

### Debugging
11. **Record new gestures.** Wrap the first run of each gesture in a recording and keep the contact sheet on failure.
12. **Look at one screenshot when a check fails**, not a screenshot after every step.

### Working with the owner
13. **Wait for the device to be idle.** Start only when the home screen has been frontmost for a couple of checks; never pull the phone out of an app they are using.
14. **Keep a pinned status current**: done, running, left, time estimate, and what they must not touch. Update it at every milestone.
15. **Batch decisions.** Bring a recommendation with reasons; ask only for what is theirs to decide (taste, privacy, habits).
16. **Check the result as a viewer.** Gaps, order and grouping matter even when every name is on the right page.
17. **Tooling serves the task.** Build the helper the next step needs and no more; do not polish while the device sits idle.

## What worked and is worth keeping

- Hiding the later pages so that every pulled app lands on the page being built. This removed cross-page carries entirely.
- Tap-only removal through the long-press menu: every one succeeded on the first try.
- The page indicator plus find-by-name: about 25 s per verified pull, down from about 85 s with full dumps.
- A single-run lock file, so two scripts never drive the phone at once.
- A waiter that starts the batch when the phone goes idle.
- Stopping at the first failed check: every stop left the phone in a known, clean state.
