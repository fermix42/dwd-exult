# Monitor inventory and SI victory music corrections

Unpublished owner-test candidate, December 6, 2026 (America/Phoenix).
These are general DWD host fixes, separately authorized by the owner. Restoration
remains a standalone conventional mod; its resources have not changed.

## Inventory

Upstream Exult `d7c0835e91e9953fa4cc98d2a27f4fa05e445a30` made displaced hand
items fall to the floor when they remained unreadied in the actor's inventory.
For non-party NPCs that loose inventory is normal. Monitor's original spawn
function 0x729 equips pikemen and sets their pace schedule; readying the halberd
therefore spilled carried items and played the normal drop sound.

This candidate uses the exact six-line correction from upstream Exult
[c280e76db3333e2d86a74495acc2ab28d3374f36](https://github.com/exult/exult/commit/c280e76db3333e2d86a74495acc2ab28d3374f36),
by lucky-git-repo, rather than an independent workaround. Its author and original
message are retained in the backport commit. No unrelated upstream changes were
imported. The Avatar and party still use the existing overflow/drop path.

A pre-fix CLI trace captured a non-party pikeman dropping food (shape 377) at
Map00 852,2522,Z12 in clear weather. Both original SI and Restoration reproduced
the equipment spill path. Equipment RNG changes the displaced shapes. Gold-specific
dropping was not independently captured; the broken handler is item-agnostic.
This evidence identifies a weapon-swap spill, not a lightning-storm trigger.

## Music

Background cleanup used literal BG music IDs 4..7/52. SI victory is native track6
(logical track15), so that cleanup stopped it at the next background tick. The
correction uses the existing `Game_window::is_background_track` predicate and
excludes the no-track sentinel. That predicate already converts each logical
ambient ID with `Audio::game_music`. Synthesis, track data and selected audio
settings are unchanged. Official Exult 1.12.1 has the older literal6/7 mismatch;
this general correction is independent of Restoration.

## Focused validation and limits

`tools/test_cli/monitor_inventory_music_checks.py` uses the existing integrated
CLI with disposable copies of original SI and Restoration fixtures. Only the
relevant superchunk dynamic files were reset from each matching initial game
resource to exercise fresh guard spawning. Geographic relocation is synthetic;
subsequent walking, egg usecode, equipment, music and save/load run normally.
The test checks a real armed tower guard with unreadied items, retains those
items after save/load, and observes no new dynamic-NPC weapon-swap spills.
Movement outcomes are inspected; the initial guard activation can interrupt a
waypoint; bounded native retries are allowed, while arrival at both waypoints is
required.

Enhanced OPL3 Stereo and Original OPL2 playback checks observe native SI track6
surviving background ticks and completing naturally, with the requested track
retained after native MIDI playback ends, or a CLI stop trace proving that the
sequence was already inactive before cleanup cleared that ID. No active victory
sequence may be stopped. Pre-fix playback stopped after about
0.8..3.3 seconds; fixed sequences finish around5 seconds. Tests use SDL dummy
audio, not the owner's desktop/audio device. Actual combat wins and audible
listening are not certified by this focused playback test. MT-32/OGG playback,
full campaign fidelity and every schedule are not retested. Avatar/party overflow
is preserved by the exact upstream branch and covered by upstream's reported
experiments; it is not claimed as a newly executed local test.

The validation receipt records exact test/binary provenance and installation
preservation separately. Existing ground items are not removed from any save.
The existing offscreen speech correction remains in the source ancestry. No
release, tag or default-branch merge is implied.

## Installed candidate receipt

[Exact-build and preservation receipt](validation/monitor_inventory_victory.json):
40 focused checks and6 installed-executable checks pass. Build source is
`05684d4b2b3a35ed2a96f0ad402edfb3f4189175`; later receipt/documentation commits
do not change that executable. All3,124 other pre-existing installed files are
byte-identical. Only Exult.exe and local-build.json changed; their originals are
backed up. Installed smoke checks use disposable fresh/mod and copied-owner state.
