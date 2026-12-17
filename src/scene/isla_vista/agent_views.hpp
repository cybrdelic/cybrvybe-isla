#pragma once
#include "core/engine_config.hpp"
#include "scene/isla_vista/agent_control.hpp"
#include "scene/isla_vista/live.hpp"
#include "renderer/renderer.hpp"
#include "gameplay/camera.hpp"
#include "scene/scene.hpp"
#include <fstream>
#include <sstream>

#ifdef _WIN32
namespace aether::isla_vista {

// One owner per Studio session. A request is an atomic file, never a command
// or an output path. A new process cannot pick up requests for a prior host.
class AgentViews {
    using Clock = std::chrono::steady_clock;
    fs::path root, jobs, active;
    std::string epoch;
    Clock::time_point heartbeat{}, poll{}, nextSample{};
    PhysicalCamera view;
    u32 sample{}, samples{}, strip{}, strips{};
    int preset{};
    bool registered{};

    static bool token(const std::string& s) {
        return s.size() == 32 && s.find_first_not_of("0123456789abcdef") == std::string::npos;
    }
    static bool plain(const fs::path& p) {
        auto flags = GetFileAttributesW(p.c_str());
        return flags != INVALID_FILE_ATTRIBUTES && !(flags & FILE_ATTRIBUTE_REPARSE_POINT);
    }
    void complete(const char* error) {
        if (active.empty()) return;
        agentControl.release();
        std::error_code ec;
        auto result = active;
        result.replace_extension(".part");
        if (error) {
            AETHER_INFO("Agent", "Rejected %s (%s)", active.stem().string().c_str(), error);
            result.replace_extension(".reason");
            std::ofstream(result) << error;
        }
        auto final = active;
        final.replace_extension(error ? ".error" : ".png");
        if (fs::remove(active, ec)) fs::rename(result, final, ec);
        active.clear();
    }
    void accept(const Scene& scene, const PhysicalCamera& live, bool check) {
        std::error_code ec;
        agentControl.queued = 0;
        auto oldest = fs::file_time_type::max();
        for (const auto& item : fs::directory_iterator(jobs)) {
            auto p = item.path();
            if (p.extension() != ".request" || !token(p.stem().string()) || !plain(p) ||
                !item.is_regular_file(ec)) continue;
            ++agentControl.queued;
            auto stamp = item.last_write_time(ec);
            if (ec || stamp >= oldest) continue;
            oldest = stamp;
            active = p;
        }
        if (active.empty()) return;
        if (!check && !agentControl.acquire()) { active.clear(); return; }
        --agentControl.queued;
        agentControl.current = active.stem().string().substr(0,10);
        if (fs::file_time_type::clock::now() - oldest > std::chrono::minutes(10) || fs::file_size(active) > 256)
            return complete("Expired or oversized request");
        std::string line;
        { std::ifstream input(active); std::getline(input, line, '\0'); }
        std::istringstream fields(line);
        const auto& presets = scene.environment().cameraPresets;
        if (!(fields >> preset >> samples) || preset < 0 || size_t(preset) >= presets.size() ||
            samples < 1 || samples > 256) return complete("Invalid preset or samples");
        auto pose = presets[preset];
        fields >> std::ws;
        if (!fields.eof()) {
            float xyz[7]{};
            for (float& f : xyz) {
                if (!(fields >> f) || !std::isfinite(f) || std::abs(f) > 100000.f)
                    return complete("Invalid camera");
            }
            fields >> std::ws;
            pose.position = {xyz[0], xyz[1], xyz[2]};
            pose.target = {xyz[3], xyz[4], xyz[5]};
            pose.focalMm = xyz[6];
            pose.focusDist = glm::length(pose.target - pose.position);
            if (!fields.eof() || pose.focalMm < 10 || pose.focalMm > 300 || pose.focusDist < .12f)
                return complete("Invalid lens or target");
        }
        view = live;
        view.applyCameraPreset(pose);
        sample = 0;
        strip = 0;
        AETHER_INFO("Agent", "Request %s preset %d samples %u camera %.4f %.4f %.4f",
                    active.stem().string().c_str(), preset, samples, view.position.x, view.position.y, view.position.z);
    }

public:
    void serviceGate(Renderer& renderer, bool parked) {
        auto& gate = agentControl;
        gate.setParked(parked);
        if (!gate.draining) return;
        if (!renderer.drainAgentView()) return;
        // Keep the request on disk. Sample one will overwrite the full image.
        active.clear();
        gate.release();
        gate.draining = gate.targets = gate.compiling = false;
        poll = {};
    }
    void suspend() {
        agentControl.queued = 0;
        if (agentControl.targets || agentControl.compiling) agentControl.draining = true;
        std::error_code ec;
        if (registered) fs::remove(root/"ready", ec);
        registered = false;
        if (!active.empty()) {
            try { complete("Scene or renderer changed"); } catch (...) { active.clear(); }
        }
    }
    ~AgentViews() { suspend(); }

    void tick(Renderer& renderer, const Scene& scene, const PhysicalCamera& live, bool parked, bool check) {
        const auto now = Clock::now();
        if (now < poll && active.empty()) return;
        poll = now + std::chrono::milliseconds(120);
        try {
            if (!registered) {
                const char* id = aether::envCStr("CYBRVYBE_AGENT_SESSION");
                if (check && (!id || !token(id))) return;
                root = project()/"out"/"agents"/".shared"/(check ? id : "desktop");
                epoch = std::to_string(GetCurrentProcessId()) + "-" + std::to_string(now.time_since_epoch().count());
                jobs = root/epoch;
                fs::create_directories(jobs);
                if (!plain(root) || !plain(jobs)) return;
                const auto temp = jobs/"publish";
                { std::ofstream out(temp); out << epoch << '\n'; if (!out.flush()) return; }
                fs::rename(temp, root/"ready");
                registered = true;
                heartbeat = now;
                AETHER_INFO("Agent", "Shared renderer %s ready", epoch.c_str());
            }
            if (now >= heartbeat) {
                fs::last_write_time(root/"ready", fs::file_time_type::clock::now());
                heartbeat = now + std::chrono::seconds(2);
            }
            // Keep the mailbox alive in Play, but never compile or submit a
            // sample until the desktop is parked. Wake drains the last strip.
            if (!check && (!parked || !agentControl.enabled || agentControl.draining)) return;
            if (active.empty()) accept(scene, live, check);
            if (active.empty() || now < nextSample) return;
            if (!fs::exists(active)) {
                active.clear();
                if (agentControl.compiling) agentControl.draining = true;
                else agentControl.release();
                return;
            }
            auto output = active;
            output.replace_extension(".part");
            // Each strip is fenced before checking the shortcut again.
            if (!strip) strips = check ? 2 : 8;
            const bool last = sample + 1 == samples && strip + 1 == strips;
            if (last && fs::exists(output)) return complete("Output collision");
            auto result = renderer.sampleAgentView(view, sample + 1, strip, strips, last ? output.string() : std::string{});
            agentControl.compiling = result == Renderer::ViewResult::Compiling;
            if (agentControl.compiling) return;
            agentControl.targets = true;
            if (result == Renderer::ViewResult::Failed) return complete("Shared render failed");
            if (++strip == strips) { strip = 0; ++sample; }
            nextSample = Clock::now() + std::chrono::milliseconds(parked || check ? 0 : 25);
            if (last) {
                AETHER_INFO("Agent", "Finished %s desktop camera %.4f %.4f %.4f", active.stem().string().c_str(),
                            live.position.x, live.position.y, live.position.z);
                complete(nullptr);
            }
        } catch (const std::exception& e) {
            AETHER_INFO("Agent", "Shared request unavailable (%s)", e.what());
            suspend();
            poll = now + std::chrono::seconds(2);
        }
    }
};
} // namespace aether::isla_vista
#endif
