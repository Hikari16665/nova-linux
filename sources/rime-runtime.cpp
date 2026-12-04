#include "rime-runtime.h"

void rime_require_module_lua();
void rime_require_module_nova_lm();

namespace nova {

RimeRuntime::RimeRuntime(const std::filesystem::path &sharedData,
                         const std::filesystem::path &userData,
                         const std::filesystem::path &prebuilt)
    : api_(rime_get_api()) {
    // Force the static linker to retain each module's registration object.
    rime_require_module_lua();
    rime_require_module_nova_lm();
    std::filesystem::create_directories(userData);
    RIME_STRUCT(RimeTraits, traits);
    traits.shared_data_dir = sharedData.c_str();
    traits.user_data_dir = userData.c_str();
    traits.distribution_name = "Nova 星语";
    traits.distribution_code_name = "nova-linux";
    traits.distribution_version = NOVA_VERSION;
    traits.app_name = "rime.nova-linux";
    const auto staging = userData / "aux-staging" / prebuilt.filename();
    if (!prebuilt.empty()) {
        traits.prebuilt_data_dir = prebuilt.c_str();
        traits.staging_dir = staging.c_str();
    }
    api_->setup(&traits);
    api_->initialize(&traits);
}

RimeRuntime::~RimeRuntime() { api_->finalize(); }

} // namespace nova
