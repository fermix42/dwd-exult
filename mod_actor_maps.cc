// GPL-2.0-or-later. Initial placement only; saved actor maps stay authoritative.
#ifdef HAVE_CONFIG_H
#include <config.h>
#endif
#include "mod_metadata.h"
#include "fnames.h"
#include "game.h"
#include <algorithm>
#include <cctype>

namespace Mod_partition {
namespace {
std::vector<int> initial_maps;

std::string npc_member(const char* filename) {
	IFileDataSource source(filename);
	if (!source.good() || source.getSize()<128) throw Compatibility_error("missing native initgame");
	source.seek(80);
	if (source.read4()!=0xffff1a00U) throw Compatibility_error("initial actor source is not native FLEX");
	auto count=source.read4();
	if (count>(source.getSize()-128)/8) throw Compatibility_error("truncated initgame index");
	std::string result;
	for (uint32 i=0;i<count;++i) {
		source.seek(128+size_t(i)*8); auto offset=source.read4(), length=source.read4();
		if (!length) continue;
		if (length<13 || offset<128+size_t(count)*8 || offset>source.getSize() || length>source.getSize()-offset)
			throw Compatibility_error("invalid initgame actor member");
		source.seek(offset); char name[14]={}; source.read(name,13);
		std::string key=name;
		std::transform(key.begin(),key.end(),key.begin(),[](unsigned char c){return char(std::tolower(c));});
		while (!key.empty() && key.back()=='.') key.pop_back();
		if (key!="npc.dat") continue;
		if (!result.empty() || length-13>16*1024*1024) throw Compatibility_error("duplicate/oversized initial actors");
		result.resize(length-13); source.read(result.data(),result.size());
		if (!source.good()) throw Compatibility_error("truncated initial actors");
	}
	if (result.empty()) throw Compatibility_error("missing initial actors");
	return result;
}
}

bool original_actor_source() {
	if (!active()) return false;
	const bool original=npc_member(PATCH_INITGAME)==npc_member(INITGAME);
	if (!original && U7exists("<PATCH>/sirnpc.map")) throw Compatibility_error("declared original actor bytes changed");
	if (original && !U7exists("<PATCH>/sirnpc.map")) throw Compatibility_error("missing original actor map table");
	return original;
}

void prepare_actor_maps(int count) {
	initial_maps.clear();
	if (!active() || !Game::is_new_game()) return;
	using namespace Mod_metadata;
	auto raw=file("<PATCH>/sirnpc.map",128*1024);
	auto meta=Parser(raw).parse();
	auto marker_raw=file(patch_marker,4096); auto marker=Parser(marker_raw).parse();
	if (meta.kind!=Json::object || meta.fields.size()!=5 || meta.at("format_version").number()!=1
		|| meta.at("partition_sha256").string()!=marker.at("partition_sha256").string()
		|| meta.at("source_initgame_sha256").string()!=sha256(file(INITGAME,64*1024*1024))
		|| meta.at("npc_record_count").number()!=count || count<1 || count>4096)
		throw Compatibility_error("initial actor metadata identity/count mismatch");
	if (file(NPC_DAT,16*1024*1024)!=npc_member(INITGAME))
		throw Compatibility_error("initial actor bytes do not match original source");
	const auto& maps=meta.at("npc_maps");
	if (maps.kind!=Json::object || maps.fields.size()!=size_t(count)) throw Compatibility_error("initial actor ID coverage mismatch");
	std::vector<int> validated; validated.reserve(count);
	for (int i=0;i<count;++i) {
		const int map=maps.at(std::to_string(i)).number();
		if (map<0 || map>1) throw Compatibility_error("invalid initial actor destination map");
		validated.push_back(map);
	}
	initial_maps=std::move(validated);
}

int initial_actor_map(int npc,int native_map) {
	if (!active() || !Game::is_new_game() || npc<0) return native_map;
	if (size_t(npc)>=initial_maps.size()) throw Compatibility_error("unvalidated initial actor ID");
	return initial_maps[npc];
}
}
