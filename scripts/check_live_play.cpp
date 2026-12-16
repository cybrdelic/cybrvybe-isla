// Standalone host for live swaps. No Vulkan, SDL or player process needed.
#include "gameplay/live_play.hpp"
#include "gameplay/live_rules.cpp"
#include <thread>
#include <fstream>
#include <iostream>

int main(int argc, char** argv) {
    if (argc != 2) return 2;
    namespace fs = std::filesystem;
    fs::path root = fs::absolute(argv[1]);
    const auto path = root / "build-fast/gameplay/isla_play.dll";
    aether::play::LivePlay live;
    aether::play::Frame input{1.f,1.f,0.f,0.f};
    input.pressed = aether::play::View;
    auto evaluate = [&] {
        live.poll(root,false);
        const auto f = live.evaluate(input,islaPlay);
        if (std::abs(f.right-.70710678f)>.00001f || f.actions!=aether::play::View) std::exit(3);
        return f.arm;
    };
    if (evaluate()!=3.55f) return 4;
    for (const auto& [name, expected] : {std::pair{"a",4.f},{"bad",4.f},{"b",5.f}}) {
        fs::copy_file(root / (std::string(name)+".dll"), path, fs::copy_options::overwrite_existing);
        fs::last_write_time(path,fs::file_time_type::clock::now());
        std::this_thread::sleep_for(std::chrono::milliseconds(450));
        if (evaluate()!=expected) return 5;
        std::cout << "revision " << name << " arm " << expected << '\n';
    }
}
