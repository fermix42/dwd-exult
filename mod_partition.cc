// GPL-2.0-or-later. Bounded, read-only save preflight for an explicit mod opt-in.
#ifdef HAVE_CONFIG_H
#include <config.h>
#endif
#include "mod_partition.h"
#include "mod_schedule.h"
#include "game.h"
#include "fnames.h"
#include "databuf.h"
#include "utils.h"
#ifdef HAVE_ZIP_SUPPORT
#include "files/zip/unzip.h"
#endif
#include <algorithm>
#include <array>
#include <cctype>
#include <limits>
#include <map>
#include <memory>
#include <vector>

namespace Mod_partition {
namespace {
constexpr size_t max_marker = 1024*1024;
using Fields = std::map<std::string, std::string>;

// This marker schema contains only ASCII tokens and nonnegative integers.
// Reject duplicate keys, escapes, nested values and trailing input rather than
// accepting an ambiguous identity. UTF-8 canonical generated JSON is a subset.
class Marker_parser {
	const std::string& text;
	size_t pos = 0;
	void space() {
		while (pos < text.size() && (text[pos] == ' ' || text[pos] == '\n' || text[pos] == '\r' || text[pos] == '\t')) ++pos;
	}
	void expect(char ch) {
		space();
		if (pos >= text.size() || text[pos++] != ch) throw Compatibility_error("malformed manifest");
	}
	std::string string() {
		expect('"');
		std::string result;
		while (pos < text.size() && text[pos] != '"') {
			const unsigned char ch = text[pos++];
			if (ch < 32 || ch > 126 || ch == '\\') throw Compatibility_error("noncanonical manifest string");
			result.push_back(ch);
		}
		expect('"');
		return result;
	}
public:
	explicit Marker_parser(const std::string& data) : text(data) {}
	Fields parse() {
		Fields result;
		expect('{');
		for (;;) {
			const std::string key = string();
			expect(':');
			space();
			std::string value;
			if (pos < text.size() && text[pos] == '"') {
				value = "s:" + string();
			} else {
				const size_t start = pos;
				while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') ++pos;
				if (start == pos || pos - start > 9 || (pos - start > 1 && text[start] == '0'))
					throw Compatibility_error("invalid manifest integer");
				value = "i:" + text.substr(start, pos - start);
			}
			if (!result.emplace(key, value).second) throw Compatibility_error("duplicate manifest field");
			space();
			if (pos < text.size() && text[pos] == '}') { ++pos; break; }
			expect(',');
			if (result.size() >= 6) throw Compatibility_error("unexpected manifest fields");
		}
		space();
		if (text.size()>4096 || pos != text.size() || result.size() != 6) throw Compatibility_error("incomplete manifest");
		if (result["format_version"] != "i:1" || result["project"] != "s:serpent-isle-restoration")
			throw Compatibility_error("unsupported manifest format/project");
		const auto abi = result.find("usecode_abi");
		if (abi == result.end() || abi->second.compare(0,2,"i:") || abi->second == "i:0")
			throw Compatibility_error("invalid spatial-state ABI");
		if (abi->second!="i:1" && abi->second!="i:2") throw Compatibility_error("unsupported spatial-state ABI");
		for (const char* key : {"partition_sha256", "inputs_sha256", "generator_rules_sha256"}) {
			const auto it = result.find(key);
			if (it == result.end() || it->second.size() != 66 || it->second.compare(0,2,"s:")
				|| !std::all_of(it->second.begin()+2,it->second.end(),[](char c){ return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'); }))
				throw Compatibility_error("invalid manifest fingerprint");
		}
		return result;
	}
};

std::string read_marker(const char* name) {
	IFileDataSource source(name);
	const size_t length = source.getSize();
	if (!source.good() || !length || length > 4096) throw Compatibility_error("missing/oversized manifest");
	std::string result(length, '\0');
	source.read(result.data(), length);
	if (!source.good()) throw Compatibility_error("truncated manifest");
	return result;
}

std::string folded(std::string name) {
	for (char& c : name) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
	while (!name.empty() && (name.back()=='.' || name.back()==' ')) name.pop_back();
	return name;
}

void record_marker(std::vector<std::string>& markers, std::string value) {
	if (!markers.empty()) throw Compatibility_error("duplicate archive manifest");
	if (value.empty() || value.size() > max_marker) throw Compatibility_error("oversized archive manifest");
	markers.push_back(std::move(value));
}

bool flex_marker(IDataSource& source, std::vector<std::string>& markers, const std::string& desired) {
	if (source.getSize() < 128) return false;
	source.seek(80);
	if (source.read4() != 0xffff1a00U) return false;
	const uint32 count = source.read4();
	if (count > (source.getSize() - 128) / 8) throw Compatibility_error("truncated FLEX directory");
	for (uint32 i=0; i<count; ++i) {
		source.seek(128 + size_t(i)*8);
		const uint32 offset=source.read4(), length=source.read4();
		if (!length) continue;
		if (offset < 128+size_t(count)*8 || offset > source.getSize() || length > source.getSize()-offset || length < 13)
			throw Compatibility_error("invalid FLEX member");
		source.seek(offset);
		char name[14] = {};
		source.read(name,13);
		if (folded(name) != desired) continue;
		if (length-13 > max_marker) throw Compatibility_error("oversized archive manifest");
		std::string value(length-13,'\0');
		source.read(value.data(),value.size());
		if (!source.good()) throw Compatibility_error("truncated FLEX manifest");
		record_marker(markers,std::move(value));
	}
	return true;
}

#ifdef HAVE_ZIP_SUPPORT
void zip_read(unz_s* zip, void* target, size_t length) {
	auto* ptr = static_cast<char*>(target);
	while (length) {
		const int got=unzReadCurrentFile(zip,ptr,static_cast<unsigned>(std::min<size_t>(length,65536)));
		if (got <= 0) throw Compatibility_error("truncated ZIP member");
		ptr+=got; length-=got;
	}
}
void zip_skip(unz_s* zip, size_t length) {
	std::array<char,8192> discard;
	while (length) {
		const size_t size=std::min(length,discard.size());
		zip_read(zip,discard.data(),size); length-=size;
	}
}
void level2_marker(unz_s* zip, size_t size, std::vector<std::string>& markers, const std::string& desired) {
	bool ended=false;
	while (size >= 12) {
		char name[13]={}; zip_read(zip,name,12); size-=12;
		if (!name[0]) { ended=true; break; }
		if (size < 4) throw Compatibility_error("truncated level2 header");
		unsigned char bytes[4]; zip_read(zip,bytes,4); size-=4;
		const uint32 length=uint32(bytes[0])|(uint32(bytes[1])<<8)|(uint32(bytes[2])<<16)|(uint32(bytes[3])<<24);
		if (length > size) throw Compatibility_error("invalid level2 member");
		if (folded(name) == desired) {
			if (length > max_marker) throw Compatibility_error("oversized archive manifest");
			std::string value(length,'\0'); zip_read(zip,value.data(),length);
			record_marker(markers,std::move(value));
		} else zip_skip(zip,length);
		size-=length;
	}
	if (!ended || size) throw Compatibility_error("invalid level2 terminator");
}
void zip_marker(IDataSource& source, std::vector<std::string>& markers, const std::string& desired) {
	source.seek(0);
	unzFile zip = unzOpen(&source);
	if (!zip || unzGoToFirstFile(zip) != UNZ_OK) throw Compatibility_error("unsupported save archive");
	int next = UNZ_OK;
	do {
		unz_file_info info;
		std::string name;
		if (unzGetCurrentFileInfo(zip,&info,name,nullptr,0,nullptr,0) != UNZ_OK)
			throw Compatibility_error("unreadable ZIP directory");
		while (!name.empty() && !name.back()) name.pop_back();
		name=folded(name);
		if (name != desired && name != "gamedat") continue;
		if (info.uncompressed_size > 512U*1024U*1024U) throw Compatibility_error("oversized ZIP gamedat");
		if (unzOpenCurrentFile(zip) != UNZ_OK) throw Compatibility_error("unreadable ZIP manifest");
		try {
			if (name == "gamedat") level2_marker(zip,info.uncompressed_size,markers,desired);
			else {
				if (info.uncompressed_size > max_marker) throw Compatibility_error("oversized archive manifest");
				std::string value(info.uncompressed_size,'\0'); zip_read(zip,value.data(),value.size());
				record_marker(markers,std::move(value));
			}
		} catch (...) { unzCloseCurrentFile(zip); throw; }
		if (unzCloseCurrentFile(zip) != UNZ_OK) throw Compatibility_error("ZIP manifest CRC mismatch");
	} while ((next=unzGoToNextFile(zip)) == UNZ_OK);
	if (next != UNZ_END_OF_LIST_OF_FILE) throw Compatibility_error("invalid ZIP directory");
}
#endif
} // namespace

bool active() {
	return is_system_path_defined("<PATCH>") && U7exists(patch_marker);
}

void validate_archive(const char* filename) {
	if (!active()) return;
	const Fields expected=Marker_parser(read_marker(patch_marker)).parse();
	auto member=[&](const std::string& desired) {
 IFileDataSource source(filename);
 if (!source.good()) throw Compatibility_error("unreadable save archive");
 std::vector<std::string> markers;
 if (!flex_marker(source,markers,desired)) {
#ifdef HAVE_ZIP_SUPPORT
  zip_marker(source,markers,desired);
#else
  throw Compatibility_error("unsupported save archive");
#endif
 }
 if (markers.size()!=1) throw Compatibility_error("missing/duplicate archive metadata: "+desired);
 return markers.front();
 };
 std::vector<std::string> markers{member("sirpart.dat")};
	if (markers.size() != 1 || Marker_parser(markers.front()).parse() != expected)
		throw Compatibility_error("save belongs to a different or unmarked partition");
 if (Mod_schedule::active() && !(Game::is_new_game() && std::string(filename)==PATCH_INITGAME))
  Mod_schedule::validate_state(member("sirsched.dat"),member("schedule.dat"));
}

void validate_working() {
	if (!active()) return;
	if (!U7exists(working_marker) || Marker_parser(read_marker(working_marker)).parse() != Marker_parser(read_marker(patch_marker)).parse())
		throw Compatibility_error("working gamedat belongs to a different or unmarked partition");
}
} // namespace Mod_partition
