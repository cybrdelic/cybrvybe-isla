// Exercise the real Win32 mailbox, process handoff and camera serialization.
// The executable is built in a private temporary tree and never starts Vulkan.
#include <cstdlib>
#include <cmath>
#include <thread>
#include <string_view>
#define AETHER_SHADER_DIR std::getenv("IV_TEST_SHADER_PATH")
#include "scene/isla_vista/handoff.hpp"

using namespace aether;
using namespace aether::isla_vista;

int main(int argc, char** argv) {
    if (!std::getenv("IV_TEST_SHADER_PATH") || !std::getenv("CYBRVYBE_LIVE_CHECK")) return 1;
    Session session;
    PhysicalCamera view;
    float gain = 0, sensitivity = 0;
    bool invert = false;
    auto done = project()/"restored";
    if (argc > 1) {
        bool resume = false;
        for (int i=1; i<argc; ++i) resume |= std::string_view(argv[i])=="--isla-resume";
        if (!resume || fs::current_path() != project()/"renders/6570/growth") return 2;
        for (int i=0; i<500 && !session.attach(); ++i) Sleep(10);
        if (!session.owner || !restoreView(view,gain,sensitivity,invert)) return 3;
        if (view.position!=glm::vec3(85.1542f,1.3806f,19.6417f) || view.focalLengthMm!=44.5f ||
            view.mode!=CameraMode::Drone || gain!=.72f || sensitivity!=1.2f || !invert) return 4;
        session.release();
        std::ofstream(done) << "OK";
        return 0;
    }
    if (!session.attach() || !Session::send(Session::Upgrade) ||
        !session.take(Session::Upgrade) || session.take(Session::Upgrade)) return 5;
    Session other;
    if (other.attach()) return 6;
    view.position={85.1542f,1.3806f,19.6417f};
    view.mode=CameraMode::Drone;
    view.focalLengthMm=44.5f;
    std::ofstream(resumeFile()) << "IV1 0 999";
    if (restoreView(view,gain,sensitivity,invert) || view.position.x!=85.1542f) return 7;
    if (!saveView(view,.72f,1.2f,true) || !startReplacement(true,1280,960,1.f)) return 8;
    Sleep(200);
    if (fs::exists(done)) return 9;
    session.release();
    for (int i=0; i<600 && !fs::exists(done); ++i) Sleep(10);
    return fs::exists(done) ? 0 : 10;
}
