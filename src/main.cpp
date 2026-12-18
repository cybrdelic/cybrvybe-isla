#include "app_entry.hpp"
#include "isla_vista/module.hpp"

#include <string>
#include <string_view>
#include <vector>

int main(int argc, char** argv) {
    aether::isla_vista::registerWorldModule();

    // Translate legacy --isla-* session shortcuts to world-agnostic engine --world-* flags
    // while keeping --isla-cook/prime/status/capture/reload/upgrade/test-park intact for IslaVistaLiveHost.
    std::vector<std::string> storage;
    storage.reserve(static_cast<std::size_t>(argc) + 2u);
    bool hasTarget = false;
    for (int i = 0; i < argc; ++i) {
        std::string_view arg(argv[i]);
        if (i > 0) {
            if (arg == "--isla-resume") {
                storage.emplace_back("--world-resume");
                continue;
            }
            if (arg == "--isla-ready") {
                storage.emplace_back("--world-ready");
                continue;
            }
            if (arg == "--isla-avatar") {
                storage.emplace_back("--world-avatar");
                continue;
            }
            if (arg == "--scene" || arg == "--gltf" || arg == "--scene-pack" ||
                arg == "--self-test" || arg == "--studio-tour" || arg == "--headless-physics" ||
                arg.starts_with("--isla-")) {
                hasTarget = true;
            }
        }
        storage.emplace_back(arg);
    }

    if (!hasTarget) {
        storage.emplace_back("--scene");
        storage.emplace_back("isla-vista");
    }

    std::vector<char*> args;
    args.reserve(storage.size());
    for (auto& s : storage) args.push_back(s.data());
    return aether::runAetherApp(static_cast<int>(args.size()), args.data());
}
