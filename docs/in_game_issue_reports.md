# In-game issue reports (unpublished owner-test feature)

Press **F12** while playing, type a short description and press Enter or click
the checkmark. Escape cancels; an empty description keeps the prompt open.
Backspace edits and Ctrl-V pastes. The native prompt pauses the game while it
is open. Reports stay local in **reports/** beside Exult.exe. No account, internet
connection, saved game, mod change or automatic GitHub submission is involved.

Each unique UTC-named folder contains the native scene screenshot captured before
the prompt and an **issue.json** with the description, UTC timestamp, game/mod,
engine version, game clock, Avatar map/XYZ, camera actor/map/XYZ and view map,
scroll and dimensions. The captured scene can contain game artwork, dialogue and
other private context; batches stay local. Completed issue.json files identify
finished reports; cancellation removes only the newly created draft's known files.
A metadata write error does not create a completed report. No report overwrites
another report from the same second.

The normal key action is **REPORT_ISSUE**, remappable in Exult's key bindings.
F12 is supplied in memory only when unbound, including with older resource packs.
Existing custom F12 mappings and key files are preserved. Ordinary world play and
native conversation click/answer input support reporting; it returns to the same
conversation without consuming a dialogue acknowledgement. Nested modal menus
are excluded from this initial feature. The text field stores up to400 UTF-8
bytes. The original game font displays unsupported characters as question marks;
the saved UTF-8 description retains them.

Collect as many observations as useful, then ask for batch review. The reviewer
can read the local folders directly or use:

```
python tools/issue_reports.py PATH_TO_REPORTS --output PRIVATE_BATCH_INDEX.json
```

This reader validates the screenshot's local path, ignores uncommitted drafts,
and produces a private structured index. It does not submit reports, fetch links,
modify the game or implement fixes. Triage can group related reports and duplicates,
compare screenshots against native terrain/objects and validate proposed corrections.
Original reports remain evidence; resolutions belong in separate receipts.

This optional DWD convenience feature is independent of Restoration's conventional
mod compatibility. It adds no mandatory DWD dependency to Restoration. Owner-test
source starts from the installed monitor/inventory/victory-fix lineage763be87a8;
its earlier accepted executable remains preserved. No unrelated experiment is
integrated, and saves/settings/audio/mod resources are outside the update payload.
CLI-assisted tests use the existing ordinary executable and disposable sessions,
not the owner's desktop. CLI-only focused-text queue acknowledgements and global
flag observations remain inactive in normal gameplay.
