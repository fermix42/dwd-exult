// GPL-2.0-or-later. Bounded generated-mod metadata, never general configuration.
#pragma once
#include "mod_partition.h"
#include "databuf.h"
#include <cstdint>
#include <map>
#include <string>
#include <vector>

namespace Mod_metadata {
struct Json {
	enum Kind { object, array, text, integer } kind = object;
	std::map<std::string, Json> fields;
	std::vector<Json> items;
	std::string value;
	const Json& at(const std::string& key) const {
		auto it = fields.find(key);
		if (kind != object || it == fields.end()) throw Mod_partition::Compatibility_error("missing metadata field: " + key);
		return it->second;
	}
	int number() const {
		if (kind != integer) throw Mod_partition::Compatibility_error("metadata integer required");
		return std::stoi(value);
	}
	std::string string() const {
		if (kind != text) throw Mod_partition::Compatibility_error("metadata string required");
		return value;
	}
};

class Parser {
	const std::string& data;
	size_t pos = 0, nodes = 0;
	void space() {
		while (pos < data.size() && (data[pos]==' ' || data[pos]=='\t' || data[pos]=='\r' || data[pos]=='\n')) ++pos;
	}
	char peek() { space(); return pos < data.size() ? data[pos] : '\0'; }
	void expect(char ch) {
		if (peek()!=ch) throw Mod_partition::Compatibility_error("malformed generated metadata");
		++pos;
	}
	std::string token() {
		expect('"'); std::string result;
		while (pos < data.size() && data[pos]!='"') {
			unsigned char ch = data[pos++];
			if (ch < 32 || ch > 126 || ch=='\\' || result.size() >= 128)
				throw Mod_partition::Compatibility_error("invalid metadata token");
			result.push_back(ch);
		}
		expect('"'); return result;
	}
	Json read(int depth) {
		if (depth > 6 || ++nodes > 16384) throw Mod_partition::Compatibility_error("metadata complexity limit");
		Json result;
		char ch = peek();
		if (ch=='{' || ch=='[') {
			++pos; result.kind = ch=='{' ? Json::object : Json::array;
			char end = ch=='{' ? '}' : ']';
			if (peek()!=end) for (;;) {
				if (ch=='{') {
					auto key=token(); expect(':');
					if (!result.fields.emplace(key,read(depth+1)).second)
						throw Mod_partition::Compatibility_error("duplicate metadata field");
				} else result.items.push_back(read(depth+1));
				if (peek()==end) break;
				expect(',');
			}
			expect(end);
		} else if (ch=='"') { result.kind=Json::text; result.value=token(); }
		else {
			result.kind=Json::integer;
			while (pos < data.size() && data[pos]>='0' && data[pos]<='9') result.value.push_back(data[pos++]);
			if (result.value.empty() || result.value.size()>9 || (result.value.size()>1 && result.value[0]=='0'))
				throw Mod_partition::Compatibility_error("invalid metadata integer");
		}
		return result;
	}
public:
	explicit Parser(const std::string& input) : data(input) {}
	Json parse() {
		auto result=read(0);
		if (peek()) throw Mod_partition::Compatibility_error("trailing metadata content");
		return result;
	}
};

inline std::string file(const char* path, size_t limit) {
	IFileDataSource source(path);
	if (!source.good() || !source.getSize() || source.getSize()>limit)
		throw Mod_partition::Compatibility_error("missing/oversized metadata input");
	std::string result(source.getSize(),'\0'); source.read(result.data(),result.size());
	if (!source.good()) throw Mod_partition::Compatibility_error("truncated metadata input");
	return result;
}

// SHA-256 on bounded local resource bytes. Uses unsigned arithmetic throughout.
inline std::string sha256(const std::string& input) {
	static constexpr uint32_t k[64] = {
		0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
		0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
		0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
		0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
		0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
		0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
		0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
		0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
	uint32_t h[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};
	std::string data=input; data.push_back(char(0x80));
	while (data.size()%64!=56) data.push_back(0);
	uint64_t bits=uint64_t(input.size())*8;
	for (int i=7;i>=0;--i) data.push_back(char(bits>>(i*8)));
	auto rotr=[](uint32_t x,int n){return (x>>n)|(x<<(32-n));};
	for (size_t pos=0;pos<data.size();pos+=64) {
		uint32_t w[64];
		for (int i=0;i<16;++i) { w[i]=0; for (int j=0;j<4;++j) w[i]=(w[i]<<8)|uint8_t(data[pos+i*4+j]); }
		for (int i=16;i<64;++i) {
			auto a=w[i-15], b=w[i-2];
			w[i]=w[i-16]+(rotr(a,7)^rotr(a,18)^(a>>3))+w[i-7]+(rotr(b,17)^rotr(b,19)^(b>>10));
		}
		uint32_t a=h[0],b=h[1],c=h[2],d=h[3],e=h[4],f=h[5],g=h[6],z=h[7];
		for (int i=0;i<64;++i) {
			auto t1=z+(rotr(e,6)^rotr(e,11)^rotr(e,25))+((e&f)^(~e&g))+k[i]+w[i];
			auto t2=(rotr(a,2)^rotr(a,13)^rotr(a,22))+((a&b)^(a&c)^(b&c));
			z=g;g=f;f=e;e=d+t1;d=c;c=b;b=a;a=t1+t2;
		}
		h[0]+=a;h[1]+=b;h[2]+=c;h[3]+=d;h[4]+=e;h[5]+=f;h[6]+=g;h[7]+=z;
	}
	std::string result; const char* hex="0123456789abcdef";
	for (auto word:h) for (int i=7;i>=0;--i) result.push_back(hex[(word>>(i*4))&15]);
	return result;
}
}
