#pragma once

#include <filesystem>
#include <rime_api.h>

namespace nova {

class RimeRuntime {
public:
    RimeRuntime(const std::filesystem::path &sharedData,
                const std::filesystem::path &userData,
                const std::filesystem::path &prebuilt = {});
    ~RimeRuntime();
    RimeRuntime(const RimeRuntime &) = delete;
    RimeRuntime &operator=(const RimeRuntime &) = delete;

    RimeApi &api() const { return *api_; }

private:
    RimeApi *api_;
};

} // namespace nova
