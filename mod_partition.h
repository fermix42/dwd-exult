// GPL-2.0-or-later. Explicit opt-in partition compatibility for generated mods.
#pragma once
#include "exceptions.h"
#include <string>

namespace Mod_partition {
inline constexpr const char* patch_marker = "<PATCH>/sirpart.dat";
inline constexpr const char* working_marker = "<GAMEDAT>/sirpart.dat";

class Compatibility_error : public exult_exception {
public:
	explicit Compatibility_error(const std::string& reason)
			: exult_exception("Restoration partition compatibility: " + reason) {}
};

bool active();
// No extraction, directory creation, file replacement or world mutation.
void validate_archive(const char* filename);
void validate_working();
// Fresh opt-in initgame containing original NPC bytes needs native original-format
// fixups. Validation completes before the first Actor::read or inventory placement.
bool original_actor_source();
void prepare_actor_maps(int count);
int initial_actor_map(int npc, int native_map);
}
