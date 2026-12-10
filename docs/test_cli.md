# Runtime gameplay automation

The normal Exult executable includes developer automation, inactive unless explicitly
started with `--test-cli`. Build the ordinary Exult target using the existing build
workflow. There is no alternate engine configuration or CLI executable.

`tools/test_cli/driver.py` supplies the JSON Lines client using Python's standard
library. Its scenarios use this same binary and actual game resources. Detailed
commands, observation fields, errors and completion rules are in
[test_cli_protocol.md](test_cli_protocol.md).

## Local configuration

Configure these environment variables for your own installation:

| Variable | Meaning |
| --- | --- |
| EXULT_TEST_EXE | Normally built Exult executable; defaults to exult.exe at the source root. |
| EXULT_TEST_DATA_PATH | Required directory containing matching Exult .flx resources. |
| EXULT_TEST_BG_PATH | Required for BG: game directory containing static/usecode. |
| EXULT_TEST_SI_PATH | Required for SI: game directory containing static/usecode. |
| EXULT_TEST_MODS_PATH | Conventional mod directory containing Keyring.cfg or sifixes.cfg; defaults to the selected game's mods directory. |
| EXULT_TEST_RUNTIME_DIR | Optional directory of runtime DLLs to prepend to child PATH. |
| EXULT_TEST_OUTPUT | Optional artifact root. Defaults to exult-test-cli under the OS temporary directory. Each fresh session creates runs/<name> here. |

No workspace-specific game, mod, resource or build paths are embedded in the client.
For entrance investigations, `{"cmd":"teleport","x":1227,"y":2119,"z":0}`
performs explicit synthetic setup in the disposable run using native party
teleportation. Then walk through the original entrance and verify actual arrival;
teleport setup alone is not a traversal PASS. See the protocol for map selection,
egg activation, ownership restrictions and invalidated references.
Read-only game/mod resources can be outside the run; configuration, gamedat, saves
and screenshots stay inside a disposable run. Windows link/junction/hard-link
redirections are rejected. Isolation guards do not defend against hostile concurrent
filesystem changes by another process. A marker is a safety guard, not authentication.

Run from the source root after configuring your paths:

```powershell
python tools/test_cli/driver.py
python tools/test_cli/driver.py --script my-scenario.jsonl
python tools/test_cli/demonstrate.py bg --run my-bg-1
python tools/test_cli/demonstrate.py bg --mod Keyring --run my-keyring-1
python tools/test_cli/demonstrate.py si --run my-si-1
python tools/test_cli/demonstrate.py si --mod sifixes --run my-sifixes-1
python tools/test_cli/acceptance.py --run my-semantic-1
python tools/test_cli/navigation_checks.py --run my-navigation-1
python tools/test_cli/lifecycle_checks.py --prefix my-lifecycle-1
python tools/test_cli/review_checks.py --run my-path-checks-1
```

Use fresh names. Path checks require permission to create Windows hard-link/junction
fixtures inside the chosen test output directory. These are filesystem isolation
fixtures, not synthetic game-state fixtures. The current client/evidence helpers
are demonstrated on Windows; other engine build manifests are wired, but other
platform toolchains and the client's Windows desktop-evidence helpers still need
separate validation. Do not interpret untested platforms as passing.

## Short JSON example

```json
{"cmd":"init","game":"bg","run":"example-1"}
{"cmd":"inspect_world","radius":12,"limit":20}
{"cmd":"path_query","x":1081,"y":2214,"z":0}
{"cmd":"move_to","x":1081,"y":2214,"z":0}
{"cmd":"movement_status"}
{"cmd":"assert","state":{"video":"dummy","studio_listener_active":0}}
{"cmd":"save","slot":0}
{"cmd":"exit"}
```

A dispatched/handled action is not gameplay completion. Assert actual positions,
UI ownership and other engine state; inspect movement_status until reached, blocked,
interrupted or timed_out. A stopped actor alone does not prove arrival. Polling
wait/run_until is ordinary engine-time progression, not the native gameplay Wait
feature. No synthetic quest/control changes, arbitrary Usecode invocation, separate
pathfinder/combat rules, network server or desktop input injection are provided.

## BG fast-start caveat

The retained scenarios use the existing skip_intro=yes option for BG fast starts.
The accepted engine marks the first scene completed for this option. This bypasses
the natural first-scene conversations; initial Petre/Finnigan wait schedules may
remain while guards continue pacing. Such a fast start is not evidence of natural
BG opening completion. During review, the same binary with only skip_intro=no ran
the actual dialogue: Petre changed to tend_shop and Finnigan walked to the Avatar.
No flags or NPC actions were forced to obtain that result. SI opening scenarios
explicitly exercise genuine dialogue/scene progression.

To test the natural BG opening, prepare an isolated configuration with skip_intro=no
and launch the same binary's test mode against it; preserve the marker/path guards.
Do not edit an existing player's configuration or use a fast-start checkpoint to
claim that the initial story sequence completed naturally.

## Review and usage discipline

Run only tests relevant to a change; retain previous assertion-backed evidence rather
than repeating every game/mod scenario automatically. Read-only semantic inspection
is the default for timers/Usecode, combat/navigation and UI tests. Screenshots are
optional visual evidence, never the source of object identity, collision or choices.
Human testing is for visual/auditory/subjective behavior. The infrastructure is shared
across projects. Native Wait uses the service described in game_time_events.md. Combat/audio
implementation is unchanged.

Normal idle exit reports full engine cleanup. Unsupported nested exit is explicit
cancellation, nonzero and never PASS. Cancel a supported modal through its native
control, wait for gameplay ownership, then exit normally. Zero assertions still
cannot yield a passing gameplay session. Detailed evidence belongs in the configured
output root, never in the source commit.

For Native Wait regression commands, supported compatibility and known limits,
see game_time_events.md and test_cli_protocol.md.
All commands use the ordinary Exult binary; no separate CLI engine exists.

### Disposable resume and native save formats

The `init` frontend accepts `save_compression` (0 FLEX,1 flat ZIP,2 level2 ZIP;
default1) and `gamedat_fixture`. The latter copies working data only from another
marked disposable `runs/<name>/gamedat` beneath the configured output root into a
fresh run, rejecting symbolic links. It does not permit player gamedat or saves as
working-directory inputs. These options support native persistence checks;
resuming a synthetic fixture does not establish campaign progress.

### Targeted Restoration qualification fixtures

Use the existing authorized pre-Restoration compatibility host and separate marked
run roots. These clients exercise native actions; they add no production behavior:

- `stock_seed_lift_checks.py --run NAME --patch PATCH --gamedat COPY --original-gamedat ORIGINAL_COPY`
  compares all four Silver Seed lift branches, physical party arrival and save/load.
  Prepare access flag767 in disposable inputs; the client does not complete quests.
- `stock_resurrection_map_checks.py` takes the same arguments plus
  `--restoration-source SOURCE --engine-source OFFICIAL_SOURCE`. It creates local
  fixture-only controls for native death, corpse transport and original96B revival,
  with physical chunk/map/inventory/persistence assertions. The original callback
  leaves party rejoining pending. Never install its fixture patch.
- `stock_transport_stress_checks.py --run NAME --patch PATCH --gamedat COPY`
  repeats native Fawn crossings, save/load and subsequent north-road trigger-region
  traversal. Synthetic initial approach is disclosed; cache-pointer evidence is a
  separate prior observation, not inferred from clean exit.

Use unique run names. Raw results, fixture patches and game state remain in the
ignored output root. The consolidated Restoration WP6 receipt distinguishes these
bounded checks from campaign fidelity and official-executable acceptance.

`stock_cold_metadata_checks.py` uses the same fixture/source arguments as the
resurrection client. It compares initially unloaded IFIX regions after native
creation, NPC movement, camera selection and Avatar entry, then save/load. Its two
diagnostic negative controls intentionally use foreign `inspect_map_tile load:true`;
their expected corruption is not a normal-gameplay failure. Use a fresh run.
`stock_cold_viewer_checks.py` adds `--original-usecode` and exercises the actual
original3A6 viewer with cold-target checks and original same-target readback.
`stock_spatial_scene_checks.py --cold-metadata` asserts the original scene region
was unloaded before activation. Nonloading observations must use `load:false`.

`view_state` additionally reports read-only `dungeon_lift` (the current view's
dungeon classification) and `render_skip_lift` (the renderer's roof cutoff).
Foreign `inspect_map_tile load:true` initializes native scenery while a different
map is active. It can corrupt derived metadata/cache state and must not be used
as preflight in a gameplay-fidelity run. Native object placement alone does not
read IFIX. Use active native entry/view selection or a separate disposable
negative-control session when investigating loading behavior.

`stock_coastline_checks.py --run NAME --base ACCEPTED --candidate COASTLINE
--gamedat DISPOSABLE_COPY --owner-save READ_ONLY_ARCHIVE` compares changed native
ground/collision, explicit archive restoration and terrain visibility after native
save/load. `--installed-mod sirnative01 --basic-observations` exercises the registered
ordinary mod on an existing host without newer registry/flag diagnostics. The full
registry/quest checks remain separate baseline evidence. Never use player working
data as the CLI run directory. No sailing or campaign qualification is inferred.
# Approved geographic cleanup qualification

`tools/test_cli/stock_geographic_cleanup_checks.py` reuses the ordinary Driver for
Restoration's reviewed geographic cleanup. Supply fresh `--run`, `--candidate`,
`--proposal`, `--restoration-source` and a read-only `--owner-save`. It creates
disposable copies, verifies exact missile-trap owner migration, physical objects
on both maps, terrain/collision, actor/quest preservation and native save/load.
Use the authorized compatibility baseline and isolated CLI environment. It does
not install a mod, overwrite owner saves or certify natural campaign progression.

Native proposal imagery can use `export_restoration_maps.py --map 0 --layer roofed`
to limit a fresh read-only render to the relevant map/layer. Omitting those
options retains the existing two-map/two-layer export. Render-only proposal
fixtures are not installable/approved gameplay candidates.

`stock_raft_opening_checks.py` qualifies the approved terrain-only enclosure
opening using two disposable copies of the same read-only save. It verifies
barrier removal, retained shore/natural ice, all ten raft pieces, actor/quest
preservation and native save/load, without boarding or sailing automation.
Supply fresh `--run`, `--base`, `--candidate`, `--owner-save`, `--selected-roots`,
`--junctions` and `--natural-ice`; use the authorized CLI compatibility baseline.


`stock_native_raft_checks.py --run NAME --owner-save READ_ONLY_SAME_MOD_SAVE`
qualifies native SI raft boarding, ordinary steering, physical passenger
translation, original berth/assembly, afloat/ashore save/load, normal mouse-walk
disembarkation, companions, quest flags and reboarding. Optional `--route` takes a
private JSON list of short visible native raft-center XY waypoints returning to
the original berth; no voyage teleport is performed. The default is a short
control regression, not proof of leaving the former enclosure. Longer private
voyage/collision receipts must distinguish actual travel and terrain observations.
Use the authorized pre-Restoration compatibility worktree with CLI-only native
movement adapters, not a production engine patch. See protocol for logical pixel
coordinates, native barge state and the distinction between path and mouse control.

Add `--collision` to exercise retained native ice west of the original berth: assert actual stop and a blocked new leading edge, then recover through normal steering. Waypoints remain subject to real creatures and scenery; an obstructed route is not evidence of an artificial sailing fence. The WP8 qualified wider route is retained privately.


`stock_iceberg_integrity_checks.py --run NAME --base BASE --prior PRE_CLEANUP
--candidate CANDIDATE --owner-save READ_ONLY_SAVE` compares demonstrated water
cores, original native floor reference and the corrected candidate. It verifies
all affected tiles, original collision, perimeter raft clearance, physical cap
and retained ice,2048 flags,356 actor identities/ownership/inventories, native
save/load and runtime captures. Setup entry/parking teleports are disclosed and
never voyage evidence. `stock_native_raft_checks.py --patch CANDIDATE_PATCH`
adds pre-install conventional-patch selection to the existing native raft check.

### Maritime artwork batch qualification

`tools/test_cli/stock_maritime_artwork_checks.py --run FRESH --base PRIVATE_BASE --candidate PRIVATE_CANDIDATE --owner-save READ_ONLY_SAME_MOD_SAVE` compares physical cliff infill, original iceberg pieces, representative water terrain/collision, surrounding vessel clearance and decorative roof dispositions. It checks all quest flags and actor identity/map/inventory/duty summaries, then repeats scene assertions after native save/load. `--installed` qualifies the registered `sirnative01` installation. Inputs and captures stay private. Scene entry/parking teleports are disclosed setup; park the party away from collision samples. Actual native raft lifecycle/collision remains in `stock_native_raft_checks.py`.

### Native ice-floe seam checks

`stock_ice_floe_checks.py --run FRESH --base PRIVATE_BASE --candidate PRIVATE_CANDIDATE --owner-save READ_ONLY_SAME_MOD_SAVE` checks stratified edited water cells, native swim/walk/raft-sized collision, original solid iceberg pieces, all quest flags and actor summaries, original raft sections and native save/load. `--installed` checks registered `sirnative01`. Native map exports feed the Restoration visible-seam audit; repeat the exact-cell repair/export/audit until no matching long cut edge remains. Fixtures and native imagery stay private.


## Native SI ship qualification (Restoration WP8)

`tools/test_cli/stock_native_ship_checks.py` reuses Driver and normal native
controls for ship boarding, sailing/turning, companion transport, dock return,
repeated gangplank use, original hold access and afloat/docked persistence.
Supply a private marked disposable `--gamedat` fixture with the existing wreck
and party prerequisites. `--patch` selects a conventional preinstall candidate;
`--registered` selects installed `sirnative01`. `--extended` adds a longer native
open-ocean round trip. The test parks the Avatar at the entrance, then verifies
physical arrivals and passengers rather than treating dispatch as success.

`--game bg` compares the original southern BG ship using a separately disclosed
private matching-deed fixture. It covers native sailing/turning, passengers and
afloat persistence; SI-specific dock/migration checks are not claimed for BG.
Original resources, screenshots, saves, cargo/obstacle fixtures and traces remain
private. Direct `move_to` does not reproduce ordinary follower setup; the ship
suite uses native walking/stop controls where that distinction matters.
