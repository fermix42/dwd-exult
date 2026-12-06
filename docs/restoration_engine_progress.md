# Restoration engine prerequisites — implementation progress

M1 and WP4/WP5 execution are owner-authorized. Preserve ordinary game/mod behavior,
one Release/x64 executable/build and isolated runtime configurations. No campaign,
release, WP7 detailed coastline or WP8 sailing acceptance is implied.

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
