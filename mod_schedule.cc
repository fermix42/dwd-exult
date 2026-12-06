// GPL-2.0-or-later. Maps supplement native duties/targets; no quest state.
#ifdef HAVE_CONFIG_H
#include <config.h>
#endif
#include "mod_schedule.h"
#include "mod_metadata.h"
#include "actors.h"
#include "fnames.h"
#include "game.h"
#include "gamewin.h"
#include "schedule.h"
#include <sstream>

namespace Mod_schedule {
namespace {
struct State { int pending=-1, old=-1; std::vector<int> duties; };
std::vector<State> saved;
std::vector<int> original_maps, original_npcs;
int decode(const Mod_metadata::Json& value) {
	int map=value.number();
	if (map<0 || map>256) throw Mod_partition::Compatibility_error("invalid saved schedule map");
	return map==256 ? -1 : map;
}
int encoded(int map) { return map<0 ? 256 : map; }
std::string partition() {
	auto raw=Mod_metadata::file(Mod_partition::patch_marker,4096);
	return Mod_metadata::Parser(raw).parse().at("partition_sha256").string();
}
unsigned word(const std::string& data,size_t pos,int size) {
	if (pos+size>data.size()) throw Mod_partition::Compatibility_error("truncated schedule offsets");
	unsigned result=0; for (int i=size-1;i>=0;--i) result=(result<<8)|static_cast<unsigned char>(data[pos+i]);
	return result;
}
std::vector<int> counts(const std::string& data,int expected,bool source) {
	unsigned num=word(data,0,4); size_t start=4; int entry_size=4;
	if (num==0xffffffffU || num==0xfffffffeU) {
		if (source) throw Mod_partition::Compatibility_error("original schedule source has changed format");
		start=num==0xfffffffeU ? 10 : 8; num=word(data,4,4); entry_size=8;
	}
	if (!num || num>4096 || num>unsigned(expected) || data.size()<start+2*num)
		throw Mod_partition::Compatibility_error("schedule NPC coverage mismatch");
	std::vector<int> result(expected,0); unsigned previous=word(data,start,2);
	if (previous) throw Mod_partition::Compatibility_error("invalid first schedule offset");
	for (unsigned i=1;i<num;++i) {
		unsigned next=word(data,start+2*i,2);
		if (next<previous || next>32767) throw Mod_partition::Compatibility_error("invalid schedule offset order");
		result[i]=next-previous;previous=next;
	}
	if (start+2*num+size_t(previous)*entry_size>data.size()) throw Mod_partition::Compatibility_error("truncated schedule duties");
	return result;
}
std::vector<State> parse_state(const std::string& runtime_raw,const std::string& schedule_bytes,int npc_count) {
 using namespace Mod_metadata;
 std::vector<State> result(npc_count);
	auto runtime=Parser(runtime_raw).parse();
	if (runtime.kind!=Json::object || runtime.fields.size()!=4 || runtime.at("format_version").number()!=1
		|| runtime.at("partition_sha256").string()!=partition() || runtime.at("npc_count").number()!=npc_count)
		throw Mod_partition::Compatibility_error("saved schedule metadata identity/count mismatch");
	const auto& actors=runtime.at("actors");
	if (actors.kind!=Json::array || actors.items.size()!=size_t(npc_count)) throw Mod_partition::Compatibility_error("saved schedule actor coverage mismatch");
	const auto current_sizes=counts(schedule_bytes,npc_count,false);
	for (int i=0;i<npc_count;++i) {
		const auto& actor=actors.items[i];auto& state=result[i];
		if (actor.kind!=Json::object || actor.fields.size()!=4 || actor.at("npc").number()!=i)
			throw Mod_partition::Compatibility_error("saved schedule actor ID mismatch");
		state.pending=decode(actor.at("pending"));state.old=decode(actor.at("old"));
		const auto& duties=actor.at("duties");
		if (duties.kind!=Json::array || duties.items.size()!=size_t(current_sizes[i]))
			throw Mod_partition::Compatibility_error("saved duty map count mismatch");
		for (const auto& value:duties.items) state.duties.push_back(decode(value));
	}
 return result;
}

}

bool active() {
	if (!Mod_partition::active()) return false;
	if (U7exists("<PATCH>/sirsch.map")) return true;
	// Completed candidates require spatial ABI2 even if an installed table is
	// accidentally missing. ABI1 also supports earlier isolated engine fixtures.
	auto raw=Mod_metadata::file(Mod_partition::patch_marker,4096);
	return Mod_metadata::Parser(raw).parse().at("usecode_abi").number()>=2;
}

void begin_read(int npc_count) {
	saved.clear();original_maps.clear();original_npcs.clear();
	if (!active()) return;
	using namespace Mod_metadata;
	auto raw=file("<PATCH>/sirsch.map",256*1024);auto meta=Parser(raw).parse();
	auto original=file(SCHEDULE_DAT,1024*1024);
	if (meta.kind!=Json::object || meta.fields.size()!=5 || meta.at("format_version").number()!=1
		|| meta.at("partition_sha256").string()!=partition()
		|| meta.at("source_schedule_sha256").string()!=sha256(original))
		throw Mod_partition::Compatibility_error("original schedule metadata identity mismatch");
	const auto sizes=counts(original,npc_count,true);
	const auto& rows=meta.at("rows");
	if (rows.kind!=Json::array || rows.items.size()!=size_t(meta.at("schedule_row_count").number()))
		throw Mod_partition::Compatibility_error("original schedule row count mismatch");
	size_t row=0;
	for (int npc=0;npc<npc_count;++npc) for (int i=0;i<sizes[npc];++i,++row) {
		if (row>=rows.items.size()) throw Mod_partition::Compatibility_error("missing original schedule row");
		const auto& value=rows.items[row]; int map=value.at("map").number();
		if (value.kind!=Json::object || value.fields.size()!=3 || value.at("row").number()!=int(row)
			|| value.at("npc").number()!=npc || map<0 || map>1)
			throw Mod_partition::Compatibility_error("original schedule row/NPC/map mismatch");
		original_maps.push_back(map);original_npcs.push_back(npc);
	}
	if (row!=rows.items.size()) throw Mod_partition::Compatibility_error("extra original schedule rows");
	saved.resize(npc_count);
	if (Game::is_new_game()) return;
	saved=parse_state(file(state_file,1024*1024),file(GSCHEDULE,1024*1024),npc_count);
}

int duty_map(int npc,int row,int slot,bool original) {
	if (!active()) return -1;
	if (original) {
		if (row<0 || size_t(row)>=original_maps.size() || original_npcs[row]!=npc)
			throw Mod_partition::Compatibility_error("unvalidated original schedule row");
		return original_maps[row];
	}
	if (npc<0 || size_t(npc)>=saved.size() || slot<0 || size_t(slot)>=saved[npc].duties.size())
		throw Mod_partition::Compatibility_error("unvalidated saved duty map");
	return saved[npc].duties[slot];
}

void restore_actor(Actor* actor) {
	if (!active() || Game::is_new_game()) return;
	int npc=actor->get_npc_num();
	if (npc<0 || size_t(npc)>=saved.size()) throw Mod_partition::Compatibility_error("unvalidated saved actor target");
	actor->restore_schedule_maps(saved[npc].pending,saved[npc].old);
}

void validate_state(const std::string& state,const std::string& schedules) {
 if (!active()) return;
 auto raw=Mod_metadata::file("<PATCH>/sirnpc.map",128*1024);
 auto npc=Mod_metadata::Parser(raw).parse();int count=npc.at("npc_record_count").number();
 if (count<1 || count>4096 || npc.at("partition_sha256").string()!=partition())
  throw Mod_partition::Compatibility_error("saved schedule expected NPC identity mismatch");
 parse_state(state,schedules,count);
}

void validate_resume() {
 if (active()) validate_state(Mod_metadata::file(state_file,1024*1024),Mod_metadata::file(GSCHEDULE,1024*1024));
}

void write_state() {
	if (!active()) return;
	auto* window=Game_window::get_instance();std::ostringstream out;
	out << "{\"format_version\":1,\"partition_sha256\":\"" << partition() << "\",\"npc_count\":" << window->get_num_npcs() << ",\"actors\":[";
	for (int i=0;i<window->get_num_npcs();++i) {
		auto* actor=window->get_npc(i); if (i) out << ',';
		out << "{\"npc\":" << i << ",\"pending\":" << encoded(actor->get_pending_schedule_map())
			<< ",\"old\":" << encoded(actor->get_old_schedule_map()) << ",\"duties\":[";
		bool comma=false;
		if (const auto* duties=actor->get_schedules()) for (const auto& duty:*duties) {
			if (comma) out << ',';comma=true;out << encoded(duty.get_map());
		}
		out << "]}";
	}
	out << "]}\n";const auto value=out.str();OFileDataSource target(state_file);target.write(value.data(),value.size());target.flush();
	if (!target.good()) throw file_write_exception(state_file);
}
}
