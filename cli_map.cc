// GPL-2.0-or-later. Explicit-map metadata observations for isolated CLI sessions.
#include "cli_world.h"
#include "actors.h"
#include "chunks.h"
#include "flags.h"
#include "gamemap.h"
#include "gamewin.h"
#include "objiter.h"
#include "schedule.h"
#include "ucmachine.h"
#include <stdexcept>

std::string cli_global_flags(int offset, int limit) {
    auto* uc=Game_window::get_instance()->get_usecode();
    const int total=static_cast<int>(uc->get_num_global_flags());
    if(offset<0 || offset>total || limit<1 || limit>256) throw std::runtime_error("invalid_flag_bounds");
    std::ostringstream out;
    out << "\"category\":\"inspection\",\"total\":" << total << ",\"offset\":" << offset << ",\"values\":[";
    for(int i=offset;i<std::min(offset+limit,total);++i) {
        if(i!=offset)out << ',';
        out << uc->get_global_flag_bool(i);
    }
    out << ']';return out.str();
}

std::string cli_view_state() {
	auto* w=Game_window::get_instance(); auto* camera=w->get_camera_actor(); auto* avatar=w->get_main_actor();
	std::ostringstream out;
	out << "\"category\":\"inspection\",\"view_map\":" << w->get_map()->get_num()
		<< ",\"avatar_map\":" << avatar->get_map_num() << ",\"camera_npc\":" << (camera ? camera->get_npc_num() : -1)
		<< ",\"camera_map\":" << (camera ? camera->get_map_num() : -1)
		<< ",\"dungeon_lift\":" << w->is_in_dungeon() << ",\"render_skip_lift\":" << w->get_render_skip_lift()
		<< ",\"scroll_x\":" << w->get_scrolltx() << ",\"scroll_y\":" << w->get_scrollty();
	return out.str();
}

std::string cli_npc_registry(int offset, int limit) {
	auto* w=Game_window::get_instance();
	if (offset<0 || offset>w->get_num_npcs() || limit<1 || limit>200) throw std::runtime_error("invalid_registry_bounds");
	std::ostringstream out;
	out << "\"category\":\"inspection\",\"total\":" << w->get_num_npcs() << ",\"offset\":" << offset << ",\"actors\":[";
	bool comma=false;
	for (int i=offset;i<std::min(offset+limit,w->get_num_npcs());++i) {
		auto* npc=w->get_npc(i); if (comma) out << ','; comma=true;
		const auto tile=npc->get_tile();
		out << "{\"npc\":" << i << ",\"map\":" << npc->get_map_num() << ",\"x\":" << tile.tx
			<< ",\"y\":" << tile.ty << ",\"z\":" << tile.tz << ",\"unused\":" << npc->is_unused()
			<< ",\"dead\":" << npc->is_dead() << ",\"schedule\":" << int(npc->get_schedule_type())
			<< ",\"in_party\":" << npc->is_in_party() << ",\"invisible\":" << npc->get_flag(Obj_flags::invisible)
			<< ",\"position_invalid\":" << npc->is_pos_invalid() << ",\"dont_move\":" << npc->get_flag(Obj_flags::dont_move)
			<< ",\"shape\":" << npc->get_shapenum() << ",\"inventory_count\":" << npc->count_objects(c_any_shapenum)
			<< ",\"pending_schedule_map\":" << -1 << ",\"old_schedule_map\":" << -1
			<< ",\"duties\":[";
		bool duty_comma=false;
		if (const auto* duties=npc->get_schedules()) for (const auto& duty:*duties) {
			if (duty_comma) out << ','; duty_comma=true;const auto pos=duty.get_pos();
			out << "{\"time\":" << duty.get_time() << ",\"type\":" << duty.get_type() << ",\"x\":" << pos.tx
				<< ",\"y\":" << pos.ty << ",\"z\":" << pos.tz << ",\"map\":" << -1 << '}';
		}
		out << "]}";
	}
	out << ']'; return out.str();
}

std::string cli_map_tile(int x, int y, std::istringstream& in, bool input) {
        auto* w = Game_window::get_instance();
        int mapnum = -1, load = 0;
        in >> mapnum >> load;
        if (x < 0 || x >= c_num_tiles || y < 0 || y >= c_num_tiles || mapnum < 0 || mapnum > 255
            || (load != 0 && load != 1)) {
            throw std::runtime_error("invalid_map_tile_query");
        }
        if (load && (input || w->get_usecode()->in_usecode())) {
            throw std::runtime_error("map_load_requires_idle_usecode");
        }
		Game_map* map = nullptr;
		for (auto* candidate : w->get_maps()) {
			if (candidate && candidate->get_num() == mapnum) {
				map = candidate;
				break;
			}
		}
		if (load) {
			map = w->get_map(mapnum);
			map->ensure_chunk_read(x / c_tiles_per_chunk, y / c_tiles_per_chunk);
		}
		if (!map || !map->is_chunk_read(x / c_tiles_per_chunk, y / c_tiles_per_chunk)) {
			throw std::runtime_error("world_region_not_loaded");
		}
		auto* chunk = map->get_chunk(x / c_tiles_per_chunk, y / c_tiles_per_chunk);
		const int tx = x % c_tiles_per_chunk, ty = y % c_tiles_per_chunk;
		const auto flat = chunk->get_flat(tx, ty);
		std::ostringstream out;
		out << "\"category\":\"inspection\",\"map\":" << mapnum << ",\"active_map\":" << w->get_map()->get_num()
			<< ",\"x\":" << x << ",\"y\":" << y << ",\"terrain_shape\":" << flat.get_shapenum()
			<< ",\"terrain_frame\":" << flat.get_framenum()
			<< ",\"dungeon_lift\":" << (chunk->has_dungeon() ? chunk->is_dungeon(tx, ty) : 0)
			<< ",\"ice_dungeon\":" << chunk->is_ice_dungeon(tx, ty)
			<< ",\"dungeon_lights\":" << chunk->get_dungeon_lights().size()
			<< ",\"outside_lights\":" << chunk->get_non_dungeon_lights().size()
			<< ",\"anchored_objects\":[";
		Object_iterator objects(chunk->get_objects()); bool comma=false;
		while (auto* object=objects.get_next()) {
			const auto pos=object->get_tile();
			if (pos.tx!=x || pos.ty!=y) continue;
			if (comma) out << ','; comma=true;
			out << "{\"shape\":" << object->get_shapenum() << ",\"frame\":" << object->get_framenum()
				<< ",\"quality\":" << object->get_quality() << ",\"z\":" << pos.tz
				<< ",\"map\":" << object->get_map_num();
			if (auto* actor = object->as_actor()) {
				out << ",\"npc\":" << actor->get_npc_num()
					<< ",\"health\":" << actor->get_property(Actor::health)
					<< ",\"schedule\":" << int(actor->get_schedule_type())
					<< ",\"npc_id\":" << int(actor->get_ident())
					<< ",\"dead\":" << actor->is_dead()
					<< ",\"invisible\":" << actor->get_flag(Obj_flags::invisible);
			}
			out << '}';
		}
		out << ']';
		// Explicit CLI-only collision observation. Never load foreign-map
		// regions or change the active map to satisfy a diagnostic query.
		if (map == w->get_map()) {
			int resolved_lift = 0;
			const bool swim = Map_chunk::is_blocked(4, 0, x, y, 1, 1, resolved_lift, MOVE_SWIM, 0, 0);
			out << ",\"native_swim_blocked\":" << swim;
			resolved_lift = 0;
			out << ",\"native_walk_blocked\":"
				<< Map_chunk::is_blocked(3, 0, x, y, 1, 1, resolved_lift, MOVE_WALK, 0, 0);
			bool footprint_loaded = x >= 11 && y >= 11;
			if (footprint_loaded) {
				for (int cy = (y-11)/16; cy <= y/16; ++cy)
					for (int cx = (x-11)/16; cx <= x/16; ++cx)
						footprint_loaded = footprint_loaded && map->is_chunk_read(cx, cy);
			}
			out << ",\"native_raft12_blocked\":";
			if (footprint_loaded) {
				resolved_lift = 0;
				out << Map_chunk::is_blocked(4, 0, x-11, y-11, 12, 12, resolved_lift, MOVE_SWIM, 0, 0);
			} else {
				out << "null";
			}
		}
		return out.str();
	}
