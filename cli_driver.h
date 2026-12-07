#pragma once
#include <string>
extern bool        cli_enabled;
extern std::string cli_run_dir;
void               cli_start();
int                cli_poll(bool input, void* unused);
// Acknowledge case-editor input only after the ordinary SDL queue is drained.
void               cli_case_input_complete();
bool               cli_validate_paths();
void               cli_require_write_path(const std::string&);
bool               cli_config_isolated(const std::string&);
void               cli_cleanup_complete(bool cancelled);
extern void*       cli_input_paint;
extern bool        cli_speech_ack;

// Only the native start_speech portrait's Get_click owns this acknowledgement.
struct Cli_speech_scope {
    bool saved;
    Cli_speech_scope() : saved(cli_speech_ack) {
        if (cli_enabled) cli_speech_ack=true;
    }
    ~Cli_speech_scope() {
        if (cli_enabled) cli_speech_ack=saved;
    }
};

struct Cli_input_scope {
	void* saved;

	explicit Cli_input_scope(void* p) : saved(cli_input_paint) {
		if (cli_enabled) {
			cli_input_paint = p;
		}
	}

	~Cli_input_scope() {
		if (cli_enabled) {
			cli_input_paint = saved;
		}
	}
};
