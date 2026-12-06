// GPL-2.0-or-later. Explicit generated-mod schedule-map state.
#pragma once
#include <string>
class Actor;
namespace Mod_schedule {
inline constexpr const char* state_file="<GAMEDAT>/sirsched.dat";
bool active();
void begin_read(int npc_count);
int duty_map(int npc,int row,int slot,bool original);
void restore_actor(Actor* actor);
void write_state();
void validate_state(const std::string& state, const std::string& schedules);
void validate_resume();
}
