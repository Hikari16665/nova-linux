#include "rime-runtime.h"

#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <thread>

namespace {

using namespace std::chrono_literals;

void compose(RimeApi &api, RimeSessionId session) {
    api.clear_composition(session);
    api.process_key(session, 'n', 0);
    api.process_key(session, 'i', 0);
    RIME_STRUCT(RimeContext, context);
    if (api.get_context(session, &context)) {
        api.free_context(&context);
    }
}

void verify(const std::filesystem::path &shared, const std::filesystem::path &user) {
    const auto model = shared / "nova_lm/gpt2.gguf";
    const auto replacement = user / "replacement.gguf";
    const auto logDir = user / "nova_lm";
    std::filesystem::create_directories(logDir);
    std::ofstream(logDir / "debug.on").close();
    std::filesystem::create_symlink(model, replacement);
    {
        nova::RimeRuntime runtime(shared, user);
        auto &api = runtime.api();
        const auto session = api.create_session();
        if (!session || !api.select_schema(session, "nova")) {
            throw std::runtime_error("Could not initialize the Nova schema");
        }
        api.set_property(session, "nova_lm_reranker", model.c_str());
        bool ready = false;
        for (int attempt = 0; attempt < 120; ++attempt) {
            compose(api, session);
            char status[4]{};
            if (api.get_property(session, "nova_lm_reranker_ready", status, sizeof(status)) &&
                std::string_view(status) == "1") {
                ready = true;
                break;
            }
            std::this_thread::sleep_for(50ms);
        }
        if (!ready) {
            throw std::runtime_error("The reranker did not reach the ready state");
        }
        // Start a new load and finalize without waiting on the session.
        api.set_property(session, "nova_lm_reranker", replacement.c_str());
        compose(api, session);
    }

    std::ifstream log(logDir / "debug.log");
    const auto expected = "reranker load ok " + replacement.string() + " ";
    for (std::string line; std::getline(log, line);) {
        if (line.find(expected) != std::string::npos && line.find("backend=CPU gpu=0") != std::string::npos) {
            return;
        }
    }
    throw std::runtime_error("Rime finalized before the replacement CPU reranker finished loading");
}

} // namespace

int main(int argc, char **argv) {
    if (argc != 3) {
        std::cerr << "Usage: nova-model-lifecycle SHARED_DATA TEMP_USER_DATA\n";
        return 2;
    }
    try {
        verify(std::filesystem::absolute(argv[1]), std::filesystem::absolute(argv[2]));
        std::cout << "Rime joined the CPU reranker loader while finalizing.\n";
        return 0;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
