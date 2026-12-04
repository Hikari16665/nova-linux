#include "rime-runtime.h"

#include <filesystem>
#include <iostream>

int main(int argc, char **argv) {
    if (argc != 2) {
        std::cerr << "Usage: nova-deploy DATA-DIRECTORY\n";
        return 2;
    }

    try {
        const auto data = std::filesystem::absolute(argv[1]);
        nova::RimeRuntime rime(data, data);
        auto &api = rime.api();
        if (!api.start_maintenance(True)) {
            std::cerr << "Failed to start deployment in " << data << '\n';
            return 1;
        }
        api.join_maintenance_thread();
        if (!std::filesystem::is_regular_file(data / "build/nova_wx.table.bin") ||
            !std::filesystem::is_regular_file(data / "build/nova.prism.bin")) {
            std::cerr << "Failed to compile the Nova dictionary in " << data << '\n';
            return 1;
        }
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
