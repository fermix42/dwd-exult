# Restoration engine prerequisites — implementation progress

Restoration's permanent owner objective is a standalone mod for official Exult.
This fork remains a development/reference host. The focused upstream audit in the
Restoration repository's `docs/OFFICIAL_EXULT_COMPATIBILITY.md` separates native
and ordinary-mod replacements from genuinely generic engine gaps. The working
candidate is preserved; no engine/resource change is made by this source audit.
Unmodified upstream runtime qualification is a required future gate, NOT TESTED.
Track the compatibility strategy in Restoration issue12; current DWD prerequisite
implementation status does not establish official-version support.

Owner-playtest regression11 is corrected in Restoration source
`4c1299970131a7921d96b21f07fbf363bdba7167`: storm/reunion callers explicitly bind
Map00 and original Dupre/Shamino Wait placeholders retain Map00. Engine schedule
defaults are unchanged. Native diagnostic/test source
`4a2c7abc8c02f215c80116f88f25de3e22c0b015` adds read-only actor flag/placement
observations and the natural reunion comparison. Original8/8 and corrected8/8
assertions pass; see `docs/validation/companion-reunion-correction.json` and the
Restoration repository's `docs/COMPANION_REUNION_REGRESSION.md` for the current
isolated candidate. The earlier shore-only opening check did not qualify reunion.

M1 and WP4/WP5 execution are owner-authorized. Preserve ordinary game/mod behavior,
one Release/x64 executable/build and isolated runtime configurations. No campaign,
release, WP7 detailed coastline or WP8 sailing acceptance is implied.

The integrated WP4/WP5 candidate is now installed in the private isolated
`test-output/restoration-installed-candidate-c` application root. Exact clean build
source `0d00ad3973165b49983bad3a0464445b4e07d4ab` and restoration conversion source
`6461ad868aa0f821e4a39a948bbcbf7c8f35bae4` are recorded in
`docs/validation/restoration-clean-build-execution.json`. The restoration
repository's `docs/INTEGRATED_CANDIDATE_HANDOFF.md` contains launch/conversion
instructions,59 structural checks,23 integrated native assertions,18 ordinary
regression assertions, local native visuals and remaining qualification limits.
The exact final executable adds eight native arrival/identity/save checks; earlier
evidence is retained for unchanged engine source. Stop for owner review before
full WP6 campaigns, WP7/WP8 or release.

## DWD issue5: owning-map IFIX dungeon metadata

`Map_chunk::setup_dungeon_levels` now directs receiver writes to the chunk's owning
map. The normal/snow roof classification, native footprint expansion, ice quadrant
bits and light recount algorithm remain native. This corrects inactive-map loading
without selecting a view map or moving the Avatar.

The explicitly activated CLI adds `inspect_map_tile`, a reusable metadata observation
on an explicit map. Default reads require loaded chunks. An explicit `load=true`
uses native superchunk loading while Usecode is idle. It reports original terrain,
dungeon lift, ice classification and light counts; it does not certify collision,
pathfinding, arrival, rendered fidelity or campaign progression.

`tools/test_cli/map_loading_checks.py` builds a private synthetic three-map IFIX
fixture from an existing local terrain patch and marked disposable checkpoint.
The native checks cover identical XY with distinct normal/snow roofs, owner-only
writes, unchanged active metadata/Avatar/control, reverse direction, repeated
reads and save/load reconstruction. A fixture missing its new map directory failed
saving; the fixture now supplies that normal initgame prerequisite. It is not
represented as a production map-loading defect or a passing run.

The focused successful run has11 assertions and normal cleanup. Full candidate
fixup integration, remote-view timing, cross-chunk edge/light combinations and
ordinary BG/SI broader regression remain separate checks; issue5 is not closed by
this focused result. Private native logs/fixtures remain outside Git.

## Current ordinary build paths

The checkout and ordinary build have moved from the historical C: paths in AGENTS.
Use the same `msvcstuff/vs2019/Exult.sln`, Release/x64/v143 targets `Exult;expack`,
existing `msvcstuff/vs2019/Release` object tree and `build-playable/Exult.exe` output.
Installed dependencies are in `msvcstuff/vs2019/vcpkg_installed/x64-windows/`
(which itself contains the triplet directory). Import the existing vcpkg
`scripts/buildsystems/msbuild/vcpkg.props` and `.targets` with
`DirectoryBuildPropsPath`/`DirectoryBuildTargetsPath`; disable manifest installation
and user-local vcpkg integration. Retain `/Z7 /DPORTABLE_EXULT_WIN32` and the local
winflexbison directory. This does not create another engine configuration/tree.

Failed linker attempts reported MSPDB140/LNK1103 with stale generated incremental
LTCG state. Invalidating only `Release/Exult/Exult.iobj` and `Exult.ipdb`, then
rebuilding in the same configuration resolved the failure. No source or game data
was removed. Ordinary MSBuild required execution outside the process sandbox.

## DWD issue2: opt-in partition compatibility

An explicit patch `sirpart.dat` enables a bounded compatibility preflight. The
marker identifies format, project, partition, original inputs, generator rules and
spatial Usecode ABI. Native FLEX, flat ZIP and level2 ZIP loads validate it before
extraction or working-data replacement. Missing, duplicate, malformed and
mismatched markers refuse loading independently of the IDENTITY override. Both
save Gumps display the refusal; incompatible startup exits without replacing the
working world or attempting an emergency save. Save writers preserve the existing
validated working marker and never synthesize it from the patch.

Unmarked games follow the existing path. This guard establishes identity
compatibility, not authenticity, cryptographic trust or gameplay correctness.
`tools/test_cli/partition_save_checks.py` exercises real native loads, all three
native writers, round trips, working-data resume, rejection preservation of files,
directories and Avatar position. The expanded dirty-source run passed47 checks;
an unmarked SI owning-map/save round trip also passed11 checks. Exact-source
receipts follow in separate commits. BG and integrated-candidate coverage remain
pending. Earlier negative-startup tests exposed an uncaught exception; the current
native compatibility exception has a dedicated orderly startup refusal path.

## DWD issue3: original actor map assignment

Fresh opt-in initgame archives containing original NPC bytes retain native
original-format fixups. Before the first Actor::read, bounded `sirnpc.map`
validation checks format, partition, original initgame SHA-256, exact original
NPC bytes, native count and complete original ID coverage. Each validated map is
selected before npcmap lookup, inventory reading or placement. Native unused
handling remains unchanged. Native Exult-format checkpoint patches retain their
own actor format; a declared original actor table with changed NPC bytes refuses.
Saved actor maps remain authoritative on load; the initial table is not reapplied.

The focused fixture overrides campaign functions with explicit no-ops, preserving
original actor records and native loading/saving. It is not opening/campaign
validation.20 native checks passed:356 unique registry IDs,267 active placements,
89 unused/unplaced actors, Avatar/companions on Map01, inventory counts, saved
Map00 override and roundtrip, plus13 malformed/missing/identity/count/ID/map/source
rejections. An empty usecode fixture hung in the existing native reader and was
replaced with valid no-op functions; that failed fixture is retained locally.

`inspect_npc_registry` is a bounded read-only global registry observation. It
reports native map/XYZ, unused/dead state, schedule, shape and recursive inventory
count without loading regions, moving actors or resolving screenshot identities.
The small generated metadata parser accepts bounded ASCII-token JSON objects,
arrays and nonnegative integers, rejects duplicate keys and limits nesting/nodes.
A portable SHA-256 implementation verifies the original local resource digest;
no new library, network service or executable is required.

Original schedule maps, runtime schedule persistence, BG/ordinary SI regression
and integrated restoration candidate validation remain separate work. No campaign
or release acceptance follows from these placement checks.

## DWD issue5: native map fixups

Native map-patch application now passes its loading owner to the existing nearby
search. Optional explicit search maps retain native matching/filtering/order and
leave existing callers' viewed-map default unchanged. A modify fixup retains the
object's original map while temporarily removing and re-adding it. This avoids
searching or moving objects on whichever map the player happens to view.

Restoration opt-in registers Skullcrusher's two instruments/spider egg and the
opening dock weather egg on Map01. Other SI fixups keep their existing registration.
The Silver Seed lever correction runs only on its owning map (Map01 for opt-in,
Map00 ordinarily), searches there explicitly and keeps that map on native move.
No original coordinates, filters, radius, order or hatch rules are rewritten.

Ten focused native checks passed with deliberately duplicated synthetic control
objects: remote instrument removals, unaffected Map00 controls, original lever
tile/lift and native corrected destination, unchanged Avatar/map/control and
save/load retention. This does not certify all13 original fixups in the integrated
candidate; remaining original target coverage belongs to integration validation.
`inspect_map_tile` also reports native objects anchored at the exact queried XY,
including shape/frame/quality/lift, for this direct observation.

## DWD issue6: authored native remote viewing

Restoration opt-in camera actors select their actual owner map before native
scroll/loading/rendering. Avatar return includes map identity in the existing
cache boundary comparison, including equal chunk coordinates on different maps.
Object-centered set_camera/center_view similarly select the outermost target's
map before existing cached activation. Legacy view_tile arrays keep their meaning;
a restoration-only four-element `[x,y,z,map]` location selects an explicit map
(the existing native view remains XY-centered). No Avatar transfer or alternate
renderer is involved. Ordinary unmarked behavior remains unchanged.

Thirteen focused assertions passed via real native item activation of authored
synthetic Usecode, with normal text input holding the remote view for observation.
They cover set_camera, center_view, explicit mapped view_tile, live Avatar map/XYZ
preservation, return, equalXYZ/differentMap, and native load's Avatar camera reset.
Native offscreen images are retained locally and one remote capture was inspected.
The fixture uses no-op campaign overrides; original Moon Eye branches/timing,
interruption and integrated scenes remain integration checks, not claimed PASS.
The read-only `view_state` observation reports native viewed/Avatar/camera maps,
camera NPC ID and scroll coordinates, independently of proximity searches.

## DWD issue4: map-aware original/runtime duties and native persistence

Original `sirsch.map` rows validate against the original schedule resource digest,
native offsets, exact581-row coverage and NPC associations before Actor::read.
Native duties carry explicit map targets separately from unchanged original/native
schedule record bytes. Restoration actor schedule restoration is deferred until
validated duties and saved target maps have been attached; unused, party, dead and
native schedule eligibility checks remain native. Inactive actors remain dormant
under their owning-map schedule state instead of running against a viewed map.

The optional sixth set_new_schedules argument supplies one map per replacement
duty (scalar for scalar time, exact array cardinality for array time); bad maps or
cardinality return before mutation. Legacy calls retain existing behavior; opt-in
same-owner replacements capture the actual actor map. An explicit fourth
modify_schedule location element supplies a map with atomic duty/location update.
Type-only changes preserve existing target maps. Revert reloads original duties
and validated original maps together. Existing intrinsic IDs and guards remain.

Pending, old/restored and busy/unchanged target comparisons include map identity.
Native offscreen schedule relocation, walk/retry/fallback and arrival handling use
the explicit destination map. No portal walker, continuous geographic seam,
pursuit/combat system or quest-flag override is added. Focused tests observe actual
native arrival, including equalXYZ/differentMap and save/load during a pending
visible route; they do not establish original visible-route campaign fidelity.

Versioned partition-bound `sirsched.dat` stores live duty maps and pending/old
maps for the global actor registry. Native actor/schedule bytes still carry XYZ
and existing control/type state. FLEX and both ZIP writers include the sidecar;
loads validate actor/count/map coverage against native schedule offsets before
extraction. Working resume validates the sidecar before fallback/world reading.
Missing/malformed/incompatible runtime state cannot reset to initial duties.
Spatial ABI2 requires schedule metadata even if a table is missing; ABI1 remains
available for earlier isolated engine fixtures. Completed candidates use ABI2.

The expanded ABI2 authored fixture passed36 assertions including cleanup and
missing-table/working-resume protection:581 original duties including77 Map01, three replacement duties on Map01,
atomic bad-cardinality refusal, native arrival on both maps, replacement/revert,
all three archive modes, nine no-replacement refusal cases, pending-map save/load
and subsequent actual arrival/duty execution. Full campaign/Wait/combat/party/story
combinations and original replacement branches remain integrated/WP6 checks.
# Explicit-map nearby search prerequisite

Validated partition mods may supply `find_nearby(origin, shape, distance, mask,
map)` with map0 or1. Existing four-argument calls and non-partition callers retain
their native behavior. This implements the concrete72B/shared7B2 source-scene
query requirement; optional nearest/find_object APIs remain unimplemented because
this unit does not establish their necessity.

The map parameter is separate from all original3/4/5-element origin arrays.
Native shape/mask/quality/frame filtering and reverse sorting remain unchanged.
Object origins retain outermost-owner coordinates. Explicit queries load target
superchunks through ordinary `ensure_chunk_read` and pass the map to the existing
nearby backend; they do not switch the active map or camera. Invalid map arguments
return an empty native array with a diagnostic. No coordinate capture or gameplay
state is fabricated to obtain a result.

The ordinary Release/x64 build and17 focused native checks pass. These cover an
initially unloaded remote target, sameXYZ targets on both maps, all three native
origin-array forms, quality/frame exclusion, object origins and omitted-map
compatibility, plus Avatar/view preservation. Synthetic fixtures are not campaign
qualification; broader ordinary regressions remain at the integrated checkpoint.
See `docs/validation/restoration-query-map-execution.json`.
