# Isolated CLI teleport candidate

The native `teleport` setup adapter is an unpublished development enhancement.
It uses the ordinary executable and `Game_window::teleport_party`; normal gameplay
automation remains inactive. No game maps, Usecode or NPC data are changed.

The implementation validates isolated CLI activation, input ownership, coordinate
and map bounds; reports requested/actual location as synthetic setup; invalidates
old references; and skips the native destination-egg activation pass by default.
That activation pass retains the engine's ordinary teleport-egg exclusion.

Retained Release/x64 disposable SI evidence:18 assertions,0 failures,normal clean
shutdown. Coverage includes native companion arrival, inventory preservation,
stale references, invalid coordinates/lift/map, Gump ownership and real entrance
walking after setup. Version startup passed; bare CLI startup was refused without
an isolated configuration. This is not campaign or future multi-map certification.

Run `tools/test_cli/teleport_checks.py --run UNIQUE --checkpoint DISPOSABLE_SAVE`
with the documented environment and an existing marked disposable checkpoint
containing Shamino. No private fixture or proprietary resource is distributed.
The existing ordinary build/output tree was reused; no second engine build exists.
