# Command protocol

`driver.py` accepts one JSON object per line and emits a JSON record containing the
request and `response`. Engine-backed responses include `id`, `ok`, `category`, and
command-specific fields. `ok` means the command was accepted/handled; it is **not
arrival, damage, dialogue completion, or a test PASS**. A move's `movement` field
establishes its progress/outcome. A session needs executed assertions and ordinary
successful cleanup for PASS.

The public JSON interface is a client adapter for the same Exult binary's existing
local pipe protocol. Do not send public JSON straight to the private engine pipe.
No TCP service is exposed. Current English BG/SI resources were exercised; text
fields expose the engine's current stored text/glyph strings, not OCR. Sign/rune
font encodings may not be normal prose.

## Request fields

All requests require `cmd`. IDs/refs are positive integers. Boolean observations
are generally engine 0/1 values. Unknown observations use JSON null or the explicit
`unknown` classification. The frontend retains previous scripts and commands.

| cmd | Additional request fields | Category / response |
| --- | --- | --- |
| init | game: bg/si; mod optional: Keyring/sifixes; run: fresh alphanumeric/hyphen/underscore name | Lifecycle. Actual normal new-game/resource initialization, ready event, run path, resource hashes and executable hash. One game per process. |
| state, ui_state | none | Inspection. `state` object described below. |
| inspect_world, find_objects | radius 0..32 (default 12), limit 1..200 (50), offset >=0 (0, max 10000), shape optional (native any-shape default) | Inspection. map, avatar ref, total, offset, coverage=loaded_chunks_only, objects array. |
| find_actors | same query bounds | Inspection. Same object schema, restricted to actors. |
| inspect_object, inspect_actor | ref | Inspection. `object`; actor form refuses non-actor refs. |
| inspect_tile | x,y,z world tile | Inspection. tile, resolved_tile, blocked for Avatar footprint, obstacle ref (0 if none identified), terrain_shape/frame. |
| inspect_map_tile | x,y,map; optional load boolean | Native terrain and dungeon/ice/light metadata on the explicit map. Defaults to loaded chunks only. On the active map, also returns native swim/walk and loaded 12Ã—12 swim-footprint collision observations. Explicit load does not move Avatar or select camera/view map. Not a pathfinding or gameplay-arrival assertion. |
| path_query | x,y,z world tile | Inspection. found, blocked_destination, obstacle, steps, bounded_search, unknown_region_encountered. |
| move_to | x,y,z world tile; timeout seconds default 10, maximum 120, minimum .001 | Gameplay. movement and destination. Native pathfinding/walking; completion requires movement_status. |
| teleport | x,y; z optional (0); map optional (current); activate_eggs optional boolean (false) | Disposable test setup. Uses native party teleportation; reports requested/actual tile and map. Invalidates all object references and movement observations. Requires gameplay ownership with Gumps closed. |
| move_to_object | ref | Gameplay. Native path toward a **snapshot** of the target's anchor tile, stopping within one tile. Contained/nonlocal targets refused. Does not continuously chase a moving object. |
| movement_status | none | Inspection. movement: none/moving/reached/blocked/interrupted/timed_out, destination, actual. |
| interact_object | ref | Gameplay. Weak-ref resolution, player-control check, native reachability check, current on-screen hit-test verification, then ordinary double_clicked. Returns dispatched before potentially nested Usecode. |
| continue | none | Gameplay. Acknowledge an actual conversation/text input page. Refuses answer menus and unidentified input owners. |
| choose | exact text OR zero-based index (0..34) | Gameplay. Select a reported response through the normal Get_click choice key path. Refuses absent/invalid choices. |
| dismiss | none | Gameplay. Acknowledge current conversation page, native ESC-equivalent return for a supported book/sign input, or native Gump close/cancel control. Never silently chooses an answer. Unsupported/no-UI states refuse explicitly. |
| controls | none | Inspection. controls array: id, gump_id/index, action, available, shape, checkmark, game-view x/y. |
| control_at | x,y in game-view coordinates | Inspection. Action of the topmost native Gump button at that point, or empty string. No input is dispatched. |
| activate_control | id | Gameplay. Re-resolve current control by per-instance identity; use current native hit target and local SDL button down/up. Underlying controls are unavailable while a modal owns input. |
| quit_prompt | none | Gameplay. Ordinary ActionQuit: opens the real quit confirmation. Choose native cancel to return to play, or confirm to quit. |
| combat | none | Gameplay. Ordinary combat toggle. Target interactions still use native double_clicked combat behavior, with conservative semantic reachability guards. |
| save, load | slot 0..9 (default 0) | Lifecycle. Existing gamedat/archive APIs; refused in owned input/Usecode/incapacity contexts. Load invalidates all object refs. |
| wait, run_until | until optional flat state field/value object; timeout seconds, capped at 120 | Inspection/orchestration. Poll actual state while normal engine events run. No time acceleration or native gameplay Wait implementation. Without until, allow elapsed real time. |
| assert | state: flat expected field/value object; label optional | Inspection assertion against a fresh state snapshot. |
| screenshot | full optional boolean | Inspection. Renderer PNG in run/screenshot.png, overwriting earlier capture. `full: true` captures the complete renderer without the legacy guard-band crop. No desktop capture. |
| exit | none | Lifecycle. Idle request leads to normal Play cleanup and shutdown event. Nested unsupported exit/EOF explicitly cancels, exit 2, cleanup_complete=false. |
| move, interact, click | x,y in engine game-view coordinates | Preserved legacy gameplay commands. Prefer world refs/tiles and semantic controls. click requires a Gump. |

World destinations must be valid world coordinates/lift, within 32 tiles of the
Avatar, and in already loaded geometry. An unloaded destination returns
`world_region_not_loaded`; observations do not load a scenario to make an answer
appear known. The native A* client is reused with an observation-only loaded/local
domain check. `found:0` means no route was found in that bounded native search,
not a global proof of permanent unreachability. An encountered unknown region is
reported. `blocked` movement includes a route the bounded native query could not
establish. There is no Python route solver.

`reached` is measured from the actual Avatar tile (or the documented one-tile
object-snapshot tolerance). `blocked` means no native path was started.
`interrupted` means the native movement stopped short. `timed_out` means its
observation deadline elapsed; it does not forcibly stop/replace a live engine
action. The engine may subsequently finish that action. Dynamic obstacles can
change after a query; inspect actual progress. No action is declared complete
merely because it was dispatched.

## Observation schemas

Object fields: ref, shape, frame, class_id (native shape class), type
(actor/door/container/unknown), authoritative resource name, tile {x,y,z}, map,
chunk_x/y, owner ref (0 if none), quantity, quality, solid, height, footprint
{x,y,w,h}, closed_door, reachable, hit_test_target, interactable, distance.
`interactable` means the conservative ordinary hit-test/reachability path is
available; it does not promise that the object's Usecode will produce a result.
An object can impose further native distance/quest/context rules. Unknown classes
are not assigned invented capabilities. A contained object's location is not a
world placement; use its owner/outer map and the explicit interaction refusal.

Actor additions: strength, dexterity, intelligence, food, npc number, health, schedule type, action RTTI name or none,
effective alignment, hostile_to_avatar from the engine's alignment predicate,
target ref, combat_schedule, weapon_ref/shape, native effective_range,
straight_path_to_avatar, line_of_fire_to_avatar (the same native straight-path
predicate used by combat), method label, target_validity=null, conditions as
Obj_flags IDs 0..38, and equipment [{slot,ref,shape}]. This does not decide hits,
damage, target selection, or override a combat implementation. Complete target
validity depends on native combat context; it is not invented here.

State preserves original Avatar/clock/map/combat/control/movement fields and adds
studio_listener_active, dialogue_text, speaker_face (portrait resource ID, -1 if
unknown), input_owner, text_page, legal_actions, and Gump identities/types/modal
status. It also exposes actual choices/choices_active, nearby schedules, relevant
inventory/equipment, flags, Usecode/script counts, timed queue types/deadlines and
pause depth, resource/save paths. `input_owner` is gameplay/gump/modal,
acknowledgement/answer_menu/text, or unsupported_input. Legal actions identify
supported command families; a control action still needs a current available ID.
Speaker face is not falsely equated to an NPC number.

`teleport` is explicitly synthetic setup, not evidence of a traversed entrance or
quest progress. It is exempt from the local 32-tile observation/navigation limit;
X/Y must be inside the world, lift must be 0..255, and the destination map must
exist in the selected game's resources. As with the cheat menu, it can place the
Avatar inside an obstacle: inspect the resulting position and terrain. Native
party eligibility/nearby placement still applies; verify companion arrival.
By default it skips the native destination-egg activation pass, allowing a later
ordinary walk to test the entrance. Normal loading, schedules and subsequent
engine progression still run. Set `activate_eggs:true` only when intentionally
testing the native teleport's activation pass. That pass deliberately excludes
ordinary teleport eggs, as it does during normal cheat-menu teleportation; use
actual walking to test those entrances. Reacquire references afterward,
even for a same-map teleport. No saves, quest flags or inventory are supplied by
this command; explicitly save only into the disposable run if needed.

Numeric `Slider_gump` entries additionally expose `value`, `minimum`, `maximum`,
and `increment`. Existing `key` left/right/enter/escape use the native slider
handlers; Escape only cancels sliders that normally permit cancellation.
`inspect_usecode` takes `function` (numeric function ID) in the Python client,
or one integer in the wire protocol. It returns the effective function body as
hexadecimal `bytes`, its `length`, and `has_original`. This is read-only; it does
not invoke functions, set flags, or alter quest progress.

Object refs are weak and monotonic within a process. Save/load and current-map
changes clear the reference registry; deleted/off-world objects refuse resolution.
The driver keeps no unsafe raw object pointers across those boundaries. Requery
objects after load. Gump/control IDs belong to each native instance and are not
recycled when a Gump closes. Expired controls refuse without altering the session.
Pagination reflects live observations; moving actors can change pages between
requests. Query limits do not imply a snapshot of the entire world.

## Errors and termination

A native refusal contains category=error, operation, input_owner, and error. The
frontend emits ok=false/category=command_error with that structured detail.
Transport/timeouts have harness_error where applicable. Unknown commands, stale
refs, unavailable controls, owned player control, unreachable/occluded objects,
invalid bounds, inappropriate choices/dismissals, and unloaded regions are explicit
refusals. Interactive sessions can continue after a refusal. Script mode stops on
failure and exits nonzero; acceptance scripts can explicitly expect refusals.

Initialization has a 30-second ready bound; replies have a 5-second bound; polling
and shutdown are bounded. Logs and result.json survive failure. Ordinary idle exit
reports shutdown, cleanup_complete=true, cancelled=false, exit 0. Nested exit/EOF
reports cancelled, cleanup_complete=false, exit 2 and session FAIL. A client watchdog
kill is labelled termination=forced and FAIL. Normal nonzero/unknown termination
is failed. A completed save is independent evidence and is never inferred from an
exit status. Normal native modal cancellation is supported: cancel its control,
wait for gameplay ownership, then exit idle for full cleanup.

## Native Wait gameplay service

`native_wait` with `minutes` invokes the actual `Native_wait::advance` service;
`wait_eligibility` is read-only. Typed native calendar events advance; arbitrary
Usecode stays pending. Executable party-owned sequences and scripted schedule
boundaries refuse or interrupt. Existing `wait`/`run_until` still poll ordinary
real engine time. See `game_time_events.md` for the scheduling contract.

Responses include requested/completed minutes, reason, exact initial/final calendar
minutes, phase_unchanged and queue_unchanged. Dispatch success does not imply a
complete wait. Invalid duration (including zero) changes nothing. The service
accepts 1..1440 minutes; the native UI selects 1..24 hours.

`inspect_inventory` (`ref` optional, default Avatar) returns existing party-owned
contents with weak refs. `interact_inventory` requires the item to be hit-testable
inside its visible native Gump. `ready_inventory` (`ref`, `slot` 0..17) requires an
unreadied nearby party-owned item, its visible inventory Gump, and an empty destination;
it invokes normal engine fit/readied callbacks. It cannot force a slot or create
items. Inspect the resulting equipment and item state to establish completion.

Native close/cancel/confirm controls now revalidate the unoccluded hit region and
invoke the control's existing activate method on the engine thread. Other controls
retain their original local SDL path. This avoids an outstanding synthetic mouse
gesture between semantic commands, while preserving the native control callback.

`test_temporary_effect` (`effect`: protection or might) is an explicit CLI-only
synthetic condition fixture. It invokes existing Actor::set_flag and its randomized
timer; it is not natural spellcasting. It cannot mutate quest/control flags, set
arbitrary durations or replace an existing effect. Normal gameplay exposes none of
these test commands. Read-only state additionally exposes clock_phase, food,
temperature and Protection/Might remaining_ms (-1 = no owned temporary timer).
Object observations expose per-receiver scheduled executable/nohalt/due_in_ms.


## Calendar observations and isolated fixtures

`native_wait` also returns completed_ticks (25 per minute), initial/final calendar
ticks and native_events_unchanged. Check actual duration/reason, not dispatch ok.
State exposes time_rate, game_time_tick, game_time_events, metadata validity and
pending schedule reconciliation. Objects expose their native events and legacy
script executable/nohalt/due observations. Actor inspection exposes effective and
calendar schedule types. These are semantic observations, not admission controls.

CLI-only unit fixtures: test_time_rate (1..20); test_calendar (day/hour/minute/phase);
test_legacy_clock (existing increment path); test_stale_event_metadata (corrupts an
in-memory serialization of an already registered event to verify rejection);
test_equipment (BG protection/SI invisibility ring); test_exposure (SI environment);
test_stall (1..1500ms real engine-thread delay). None registers a fuel event.
The stale fixture also verifies unsafe exhaustion shape/actor receiver rejection.
Fixtures are labelled synthetic in the retained scenarios. test_temporary_effect
remains Protection/Might only. No arbitrary quest flag or callback invocation exists.

Driver init optionally accepts checkpoint (existing .sav, copied to the observed
fresh run save_path; then use native load) and patch_path (read-only conventional
Usecode patch with resource hash). The legacy-light timing fixture uses patch_path
only to compare original SDL-delay cadence in the same executable. It is not a
required feature mod and is never used for principal fuel acceptance.


## Native item drop

`drop_item` takes ref,x,y,z (world tile). It requires a visible nearby party-owned item,
player control and an unoccluded target within eight tiles. It revalidates a native
source hit and uses the existing start_dragging/drag/drop_dragged path, including
normal unready/fit/reach/drop handling. It returns dispatched; inspect actual owner,
position and event afterward. No item is created, placed forcibly or deleted.
This addition supports real ground-light rest and persistence checks. Read-only inventory inspection additionally accepts actual party actors and their
containers. The same native inventory mutation paths now support awake nearby
party owners, as detailed below.


## Native Wait interface validation

`key` takes key w/escape/enter/left/right/up/down/home/end and optional shift.
It queues engine-local SDL key down/up events through the normal input paths,
never Windows input. Dispatch is not proof of opening or selection. Observe the
actual Gump, hours, current_minutes, result_minutes/result_text and balanced pause.
Native control actions increase/decrease/confirm/cancel activate the same revalidated
buttons as normal gameplay. `init` optionally takes scale1..4 and a read-only
keys_path for isolated layout/custom-binding tests; default configuration is unchanged.

`test_remove_fuel_receiver` is explicitly a CLI-only receiver-lifetime unit fixture,
requiring an existing registered local ground item. It calls ordinary remove_this,
drops its own shared reference and verifies weak expiry and queue pruning. It does
not register fuel or alter actors/quest/control state. This is not natural deletion
acceptance. All these CLI capabilities remain inactive without --test-cli.


`test_light_item` (SI-only, kind1 torch or kind2 sconce) is an explicitly synthetic
item fixture, initialized with controlled fuel and no registration. Tests then use
normal inventory/readied/world interactions and original game Usecode. It is not
natural acquisition evidence and never substitutes for that requirement. The real
materialization/activation contract must produce the event; the fixture cannot.


Party inventory actions use the same adapters as Avatar inventory: read-only
inspect_inventory accepts actual party actors/containers; ready_inventory infers
the existing owning party actor, requires an empty native slot and visible inventory,
and calls that actor's normal fit/readied path. interact_inventory and drop_item
require an awake, nearby party owner and a current visible hit. Foreign NPC
inventories remain refused. Keys1..8 use the standard native party inventory actions.
This extension supports the natural SI torch found in Iolo's original backpack.

## Orb chart verification adapters

`test_orb_chart_item` supplies only the ordinary physical chart to party inventory.
It does not grant an Orb, change plot flags or move actors; it is not evidence of
Lord British acquisition. `state` exposes `orb_chart_layout` (0 unsupported,
1 original BG, 2 supported Keyring), `orb_given`, `orb_left_trinsic`,
`orb_sphere_broken`, `orb_timelord_repaired` and `target_intercept_pending`.
These are read-only observations.

`target_object` (`ref`) and `target_tile` (`x,y,z`) dispatch a normal local SDL
button release only while the native green-selection Get_click owns input
(`input_owner: target`). Object targets must be currently visible and unobscured;
empty tile targets must be visible, unoccupied, and within eight tiles. These
commands never install an intercept or call Usecode directly. Escape retains its
ordinary cancellation path.

`transfer_item` (`ref`, `destination`) uses the normal drag/drop machinery from a
visible local world object or party inventory to a visible nearby party container
or actor. It respects normal fit, weight and native interaction checks. Dispatch
is not success: verify the resulting owner with inventory/object observations.

An optional `x,y` pair selects a destination-gump-local drop point (requires that
container's gump to be open). Otherwise an open destination gump is preferred to
its inventory icon. `move_gump` (`ref,x,y`) requests a real native background drag
of an open owner's gump toward a position; observe its returned coordinates.
Zero/sub-threshold motion uses the native click/raise path, not a completed move.
`interact_object` may use an exposed pixel inside the observed sprite bounds when
the centre is covered; it still requires native visibility and reachability.

## Physical case Stage A fixtures

`test_virtue_case` requires idle BG gameplay and no existing party case. It supplies
one empty native case and a normally held backpack with nine real, pre-marked
Virtue Stones (one duplicate) and a coin. Target x/y/z and map 0/1 values are
explicit synthetic unit fixtures: this is neither acquisition nor spell evidence.
Insertion, removal, relocation and persistence checks must use actual engine
drag/drop and save/load after setup. The result is `category: test_setup` with
`synthetic_physical_case_fixture`, `case` and `source_bag` object observations.

`test_jawbone_items` requires idle SI gameplay, a backpack and no existing party
jawbone. It supplies an original Jawbone and one real tooth through ordinary
container insertion. Its `synthetic_jawbone_items` marker distinguishes this
native-gump regression fixture from late-game acquisition evidence.

Object observations include `gump_tx/gump_ty`; real Virtue Stones also expose
read-only `stone_target: {x,y,z}` and `stone_target_map`. References become stale
after world replacement as before. None of these test commands is active in
normal gameplay.

### Native case label visual trial

`test_virtue_case_labels` (zero arguments) explicitly fills the first owned native
case's eight notes with synthetic sample strings. It returns
`synthetic_label_preview:true`; these are real object-owned notes and now persist
if the disposable run is saved. This fixture never runs in normal gameplay.
Use `tools/virtue_case/presentation.py --labels` only with a disposable checkpoint.

### Case spell integration checks

`test_case_spell_setup scenario` (BG, idle) provides explicit synthetic spellbook,
level/mana and reagent conditions without altering quest flags or spell effects.
Scenarios: 0 normal, 1 zero mana, 2 missing mandrake, 3 spells absent,
4 no spellbook, 5 insufficient level, 6 original magic-storm weather.
`case_spell_state` reads actual mana, reagent counts and case request state.
`target_object ref` also supports visible inventory objects using native gump
opaque masks; `target_at x y` releases the existing targeting cursor at game
coordinates for invalid/empty target tests. These dispatch normal native target
input, never a forced intrinsic. `state` includes case_casting/case_targeting.


### Native case notes and focused input

`inspect_object` exposes `case_labels` for a native case. `state` includes
`case_editing` (-1 or compartment 0..7), `case_cast_attempts` (physical button
callback completion counter), `case_casting` and `case_targeting`. Controls expose
`edit_label_0` through `edit_label_7` as well as `mark`, `recall`, and `close`.
`test_case_extra` supplies a second empty case in an explicitly synthetic fixture.

`text_character codepoint` requires a focused nonmodal case label editor and
pushes an SDL_EVENT_TEXT_INPUT event with SDL_PushEvent. Client `type_text` sends
these one character at a time. `key` sends SDL key-down/key-up pairs; while the
case editor owns focus this includes Backspace, Enter and Escape.

For case-editor text and keys, the response is delayed until the ordinary main
loop has drained SDL_PollEvent through its existing Handle_event and the real
focused gump keyboard handler. `status: queue_drained` means event processing
finished, not that an edit succeeded: assert committed case_labels, editor focus,
and save/load results. The CLI retains the borrowed text buffer until that point.
No label setter or direct editor call is used. Other gameplay key commands retain
their existing dispatch semantics. This is scoped input for the case tests, not a
general UI automation API; modal/targeting text entry is unsupported.

Use this CLI path for future Virtue Stone Case keyboard tests. Do not use computer
control, GUI automation, or simulated desktop input. It tests SDL queue/handler
behavior; physical keyboard layout, IME and OS text generation remain human checks.

`aim_object ref` positions only the engine cursor on a visible object's opaque
mask without clicking (renderer evidence). `spellbook_cast ref spell` requires
an actual open spellbook gump and invokes its normal casting method. No command
bypasses spell rules, sets a stone destination, or teleports the Avatar.


### Private Virtue Stone Case commission fixtures

`case_commission_state` observes quest stage, requirement bits, absolute game-minute
construction deadline, active delivery phase, original NPCs/schedules and party food.
It does not advance quest state except recognizing an expired construction deadline.
`test_case_commission_start` places only the Avatar at the owner-approved disposable
Minoc starting position (1605,405). It does not move either quest NPC or change flags.
`test_case_commission_items scenario=N` supplies explicit inventory conditions for
this quest's isolated tests; it never accepts a commission or completes requirements.
`test_case_commission_food` supplies ordinary mutton. Food must still be used through
original gameplay targeting; hunger and spell requirements remain enabled.
These fixture commands require explicitly activated test CLI mode. They are not
ordinary gameplay grants and do not establish travel or quest progress evidence.


### Private companion breadcrumb observations and fixtures

`case_breadcrumbs_state` is read-only. It reports `breadcrumbs` (pending/completed
flags, current distinct colors, `loose_colors` excluding case ancestors, valid
distinct marked-object count, current `case_owned`, saved cooldown, transient
`natural_due` pacing, and last speaker/text/delivery count) plus descriptions of Iolo (1),
Shamino (3), and Dupre (4). Inspection does not qualify or deliver a breadcrumb.

`test_case_breadcrumb_items scenario=N` supplies explicitly synthetic real objects:
0 replaces party stones with two unmarked colors; 2 supplies two separate unmarked
objects of one color; 1 creates a third color in the nearby world; 3 creates a
world stone duplicating an existing color. Pickup, insertion, MARK and removal
must still use ordinary gameplay. It never sets destinations or breadcrumb flags.

`test_case_companion_start npc=1|3|4` places only the Avatar near the original NPC
in a disposable run. The owner explicitly approved these starting fixtures.
It changes no NPC position, recruitment, schedule, quest or breadcrumb flags.
Recruitment/dismissal still uses original conversations; sleeping NPCs require
normal waiting. Fixture starts are not evidence of travel. All provisioning is
available only in explicitly activated CLI tests, never ordinary gameplay.


### Overhead speech rendering observations

`text_effects` reads the most recently painted production `Text_effect` layout:
original normalized `text`, actual `item` ref, `viewport`, projected sprite `anchor`,
and `destination` in display pixels; logical font-layer `width`, `height`,
`line_height`, measured `line_widths`, all wrapped `lines`, and `scale`, `page`,
`pages`, `lines_per_page`. It does not lay out a parallel test model or generate
speech. Call normal `screenshot full=true` when associating layout with a rendered
frame. `visible` reports whether the actual text layer is visible. World anchors
outside both the view and applicable nearby/directed-call allowance have an empty
destination and no visible layer. Layout is
empty until the normal renderer has painted the effect.

`test_overhead ref scenario edge` is an explicitly synthetic rendering fixture.
It replays fixed original/accepted speech samples through the normal object `say`
entry point and moves only the camera around a real actor. No actor is moved or
rescheduled; no party, quest or game-clock state is assigned. Scenarios 0..4 are
original short chatter and the four accepted companion lines; 5 explicit breaks,
6 an oversized word, 7 a multi-page message, 8 empty text. Scenario -1 changes
only the camera, retaining the same effect for scrolling checks; -2 clears effects
and restores the camera to the Avatar. Edges 0..7 are center, left, right, top,
bottom, a small scroll, top-left and bottom-right. Edges 8..11 place the speaker
well outside the left, right, top and bottom via camera movement only (beyond the
ten-tile ambient margin). Edges 12..15 put the speaker just outside those edges
inside the nearby allowance. No actor is moved by either set.
Commands exist only in the
explicit ordinary-engine test CLI. They are not gameplay options or a general
input automation framework.


### Global overhead speech preference verification

`controls` additionally reports a native text-button `label`. The top modal is
hit-tested through its actual `on_button` path, as native modal input does; this
includes procedural Options buttons which have no shape hit mask. Underlying
controls remain unavailable. `activate_control` still sends engine-local SDL
mouse events for ordinary Options buttons. The existing `key` path sends native
Left/Right/Enter/Escape events; no desktop input or preference setter is added.

`state` reports `overhead_text_duration` (validated percent). `text_effects` includes
read-only `lifetime_ticks` and `elapsed_ticks` for each real effect.

`test_text_lifetime kind=N` is a bounded disposable lifecycle fixture: 0 uses
character `say`, 1 direct actor notification/damage-style text, 2 centered
notification, 3 actor Usecode `item_say`, 4 the original Avatar bad-feeling bark.
It creates the genuine effect at the current preference, paints its native layer,
temporarily suspends unrelated queue entries, and dispatches the effect's real
entries through `Time_queue::activate_next`. It returns `limit`, `duration_percent`
and per-update `samples` (step, alive, entries), including normal destruction.
The untouched world queue is restored, including on exceptions. It never directly
calls the timer handler, advances calendar/quest progress, assigns the preference,
or installs another timing service. The command is unavailable in normal gameplay.
Use the real Options controls to change duration. Existing renderer fixtures and
ordinary natural companion gameplay separately verify actual visible speech.

`init` also accepts optional frontend fields `save_compression` (integer0..2,
default1) and `gamedat_fixture` (an existing marked disposable run's `gamedat`
directory under the same output root). The frontend copies it into the fresh run
before native startup; it never resumes in place. See test_cli.md for isolation.

`inspect_global_flags` accepts `offset` (default0) and `limit` (default256,1..256).
It returns `total`, `offset` and a `values` array of native global flag booleans.
This is read-only observation, available during owned scenes as well as gameplay;
there is no paired flag-writing command. Full flag fixtures stay local/private.

`inspect_npc_registry` accepts `offset` (default0) and `limit` (default50,1..200).
It observes the global registry, including inactive-map and unused actors, and
returns `total`, `offset`, and `actors` with NPC ID, map/XYZ, unused/dead state,
native schedule type, shape and recursive inventory count. It does not load chunks,
select a camera, move actors or certify reachability. An unused unplaced actor can
report map-1; it is not a missing canonical NPC.

`inspect_map_tile` includes `anchored_objects`, the loaded native chunk objects
whose anchor has exactly the requested XY, with shape, frame, quality and lift.
This is not footprint intersection, a search-radius result or hidden-region census.

`view_state` reports `view_map`, `avatar_map`, `camera_npc`, `camera_map`,
`scroll_x`, `scroll_y` from native runtime state. It is read-only and available
while text input owns control, to observe authored scripted remote views. It does
not change the view or the Avatar and does not certify scene/campaign fidelity.

`inspect_npc_registry` also exposes each actor's `pending_schedule_map`,
`old_schedule_map` and `duties` (time, type, XYZ and destination map). Map-1 means
native current-owner semantics or no pending target; it is not a guessed map.
These observations do not invoke a schedule or advance game time.

The frontend accepts configured conventional mod titles containing ASCII letters,
digits, hyphen or underscore (maximum64 characters). It verifies the selected
`<mods>/<title>.cfg`; native Exult loads the mod through its normal `--mod` path.
The existing Keyring/BG and SI Fixes/SI pairing checks remain. A `gamedat_fixture`
must belong to a marked disposable run; for a selected mod it is copied into that
fresh run's native `saves/mods/<title>/gamedat` rather than the base-game directory.
No player configuration or save path is used.

`inspect_npc_registry` additionally reports read-only `in_party`, `invisible`,
`position_invalid` and `dont_move` for each global NPC. These distinguish a placed
actor on another map from an invisible actor or an intentionally removed actor.
They do not alter flags, placement, schedules or party membership.

### Controlled native flag fixtures

`stock_fixture_flags.py --gamedat <marked disposable gamedat> --run <fresh name> --flag 240=1` copies an existing CLI fixture and edits only the copied native `flaginit`. It records assigned flags and source/output hashes. This requires explicit task authorization for controlled setup; it is not natural quest progression evidence. Existing saves and source fixture bytes remain unchanged. Mechanism tests must still execute real native interactions and assert outcomes.

The owner-authorized `--edrin-actionable` fixture option gives zero-health NPC16 one health only in the copy, records both hashes and validates the native actor header. This isolates patrol/camera behavior; it is not a production fix or progression proof.

The original `start_speech` portrait Get_click now reports `speech_acknowledgement` with legal action `continue`. A scoped CLI-only context tag identifies that exact wait; ordinary acknowledgement dispatch supplies the same native space/return path. It does not acknowledge arbitrary unknown input. `dismiss`/`choose` are refused for this owner. Normal non-CLI speech behavior is unchanged.

`drop_item` preserves the native inventory grab offset when aiming the sprite hotspot at the requested world tile. Native fit/lift/container rules still determine the actual outcome; inspect ownership and placement after dispatch.

### Physical remote-actor observations

Compatibility baseline `76c1b1ea9` extends `inspect_map_tile.anchored_objects`
with `map` and, for actors, `npc`, `health`, `schedule`, `npc_id`, `dead` and
`invisible`. Temporary actors can have NPC number -1; a canonical registry search
alone cannot prove their presence. Actor ID is emitted as an integer, not an
unsigned character. These are read-only CLI fields and do not enable normal-play
automation or add a Restoration engine dependency.

`stock_spatial_scene_checks.py` compares controlled Cantra, default, reverse-origin
and Banes vision contexts. It discloses fixture flags; Banes camera actor264 receives
health1 only in the copy because the original opening snapshot has health0.
`stock_spatial_placement_checks.py` exercises actual native placement/constructor
emitters with synthetic controls. Both use the existing driver and disposable run
contract. Source identity closure and dialogue do not replace actual map, physical
actor, animation, control-return and persistence assertions.


### Loaded active-map collision observations

`inspect_map_tile` includes `native_swim_blocked` (1×1, height4, lift0,
MOVE_SWIM) and `native_walk_blocked` (1×1, height3, lift0, MOVE_WALK), with
max_drop/max_rise0. These call the ordinary native collision implementation.
They are emitted only when the queried map is the active map; foreign-map
queries do not run collision diagnostics or change active context.

`native_raft12_blocked` uses a12×12 footprint ending at the queried southeast
anchor, height4, lift0, MOVE_SWIM and zero rise/drop. It is `null` if any owning
chunk is unloaded or the footprint would cross the world origin. The diagnostic
does not load regions to make this observation. Use normal owning-map entry in
a disposable fixture to prepare missing regions. Null is NOT TESTED, not clear.

The observer/party and all current world objects participate in native collision;
park observers outside every tested footprint. These are static placement/height
observations, not boat control, native travel, world-wrap or voyage completion.
The adapter is CLI-only and adds no normal-gameplay behavior.


### Native vessel steering (CLI-only adapter)

`steer x y` starts ordinary right-button steering through
`Game_window::start_actor`; `stop_steering` releases it through `stop_actor`.
They require an active native barge and unowned player control. Coordinates are
logical viewport pixels, bounded by state `view_width` and `view_height`, not
scaled screenshot dimensions. These commands do not teleport, pathfind on behalf
of a vessel, force collision or change native gameplay. `move_to` remains the
walking/path action and does not steer a barge.

State `barge` is null or reports actual anchor XYZ/map, center XY, dimensions,
`moving` and `frame_time`. An active barge advertises steering in `legal_actions`.
Dispatch is not arrival: poll native barge movement and assert physical vessel,
passenger positions and map. Avatar `moving` can be false while carried. Reacquire
object references after load. Native stop/save may retain vessel activation while
stopping motion; do not require a saved steering destination.

Static full-footprint collision queries include the current raft and passengers.
A query overlapping the raft is not a voyage obstruction: actual barge stepping
checks newly entered edges. Never use an overlapping placement diagnostic as
proof of native steering failure.


`walk x y` and `stop_walking` expose the same ordinary right-button start/release
on foot, requiring no active barge. Walking is directional, not an arrival
promise. Poll physical Avatar/party positions and release control explicitly.
`move_to` is a direct actor-path fixture action; it does not invoke the normal
mouse-control follower setup/release. It cannot by itself qualify companion
disembarkation. `move` is native double-right-click pathfinding and keeps the
current destination lift; use directional walking for a normal step down from a
raft to lower shore. These adapters add no normal-gameplay code path.
