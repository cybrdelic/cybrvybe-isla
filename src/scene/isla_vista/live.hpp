#pragma once
#include "core/engine_config.hpp"
#include "scene/isla_vista/module.hpp"
#include "core/log.hpp"
#include <chrono>
#include <map>
#include <optional>
#include <string>
#include <utility>
#include <functional>
#include <cgltf.h>
#ifdef _WIN32
#include <windows.h>
#endif

namespace aether::isla_vista {
namespace fs = std::filesystem;
inline fs::path project() { return fs::path(AETHER_SHADER_DIR).parent_path(); }
inline fs::path directory(bool study) {
    return (study ? project() / "renders/6570/growth" : project()) / "assets/isla_vista";
}
inline bool isStudy(const fs::path& root) {
    std::error_code ec;
    return fs::equivalent(root, directory(true), ec);
}

// Only fixed actions in this Windows logon session and this build tree.
// No arguments, executable paths or arbitrary filenames cross process boundaries.
class Session {
public:
    enum { Main, Study, Capture, Upgrade, Reload, Loaded, Rejected, YieldIdle, Preparing, TestClose, ActionCount };
private:
#ifdef _WIN32
    HANDLE events[ActionCount]{};
    static std::wstring name(int action) {
        auto key = std::hash<std::wstring>{}(project().wstring());
        std::wstring prefix = L"Local\\Cybrvybe.IV.";
        if (GetEnvironmentVariableW(L"CYBRVYBE_LIVE_CHECK",nullptr,0)) {
            prefix += L"test.";
            // Unique task IDs isolate every command, including capture and reload.
            // Keep the legacy test namespace for older standalone checks.
            if (const auto id = aether::envCStr("CYBRVYBE_AGENT_SESSION"); id && *id)
                prefix += std::to_wstring(std::hash<std::string>{}(id)) + L".";
        }
        return prefix + std::to_wstring(key) + L"." + std::to_wstring(action);
    }
#endif
public:
    // The publisher serializes requests and keeps the shader files stable
    // until the owning renderer acknowledges this revision at a frame boundary.
    static int reload() {
#ifdef _WIN32
        HANDLE reply[2] = {OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,name(Loaded).c_str()),
                           OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,name(Rejected).c_str())};
        int rc=3;
        if(reply[0] && reply[1]){
            ResetEvent(reply[0]);
            ResetEvent(reply[1]);
            if(send(Reload)){
                DWORD result=WaitForMultipleObjects(2,reply,FALSE,420000);
                rc=result==WAIT_OBJECT_0?0:(result==WAIT_OBJECT_0+1?4:5);
            }
        }
        for(auto h:reply) if(h) CloseHandle(h);
        return rc;
#else
        return 3;
#endif
    }
    // Studio and offline previews can each fill most of a laptop GPU. Give
    // an in-progress launch priority, but never queue behind a running editor.
    void preparing(bool busy) const {
#ifdef _WIN32
        if (owner) {
            if (busy) SetEvent(events[Preparing]);
            else ResetEvent(events[Preparing]);
        }
#endif
    }
    static void beforeOfflineRender() {
#ifdef _WIN32
        send(YieldIdle);
        for (int i=0;i<900;i++) {
            auto h=OpenEventW(SYNCHRONIZE,FALSE,name(Preparing).c_str());
            if (!h) return;
            bool busy=WaitForSingleObject(h,0)==WAIT_OBJECT_0;
            CloseHandle(h);
            if (!busy) return;
            Sleep(100);
        }
#endif
    }
    bool owner = false;
    bool attach() {
#ifdef _WIN32
        if (owner) return true;
        for (int i = 0; i < ActionCount; ++i) {
            events[i] = CreateEventW(nullptr, i == Preparing, FALSE, name(i).c_str());
            if (!events[i] || (i == 0 && GetLastError() == ERROR_ALREADY_EXISTS)) {
                release();
                return false;
            }
        }
#endif
        owner = true;
        return true;
    }
    static bool send(int action, bool query = false) {
#ifdef _WIN32
        HANDLE h = OpenEventW(EVENT_MODIFY_STATE, FALSE, name(action).c_str());
        if (h) {
            bool ok = query || SetEvent(h);
            CloseHandle(h);
            return ok;
        }
#endif
        return false;
    }
    bool take(int action) const {
#ifdef _WIN32
        return owner && WaitForSingleObject(events[action], 0) == WAIT_OBJECT_0;
#else
        return false;
#endif
    }
    void release() {
#ifdef _WIN32
        for (auto& h : events) {
            if (h) CloseHandle(h);
            h = nullptr;
        }
#endif
        owner = false;
    }
    ~Session() { release(); }
};

using File = std::pair<fs::file_time_type, std::uintmax_t>;
struct Revision {
    File scene{}, buffer{}, cameras{}, lamps{};
    std::map<fs::path, File> maps;
    bool operator==(const Revision&) const = default;
};

inline std::optional<Revision> inspect(const fs::path& root) {
    try {
        if (fs::exists(root / ".publishing")) return {};
        auto stat = [](const fs::path& p) -> File { return {fs::last_write_time(p), fs::file_size(p)}; };
        Revision r;
        r.scene = stat(root / "block.gltf");
        r.buffer = stat(root / "block.bin");
        r.cameras = stat(root / "cameras.txt");
        r.lamps = stat(root / "interior.txt");
        if (!r.scene.second || !r.buffer.second || !r.cameras.second) return {};
        for (const auto& it : fs::directory_iterator(root / "maps")) {
            auto ext = it.path().extension();
            if (ext == ".png" || ext == ".jpg" || ext == ".jpeg" || ext == ".hdr")
                r.maps.emplace(it.path().filename(), File{it.last_write_time(), it.file_size()});
        }
        if (!r.maps.count("coastal.hdr") || fs::exists(root / ".publishing")) return {};
        return r;
    } catch (const fs::filesystem_error&) { return {}; }
}

inline bool complete(const fs::path& root, const Revision& revision) {
    cgltf_options opts{};
    cgltf_data* data = nullptr;
    if (cgltf_parse_file(&opts, (root / "block.gltf").string().c_str(), &data) != cgltf_result_success) return false;
    bool ok = data->meshes_count && data->buffers_count == 1 &&
              data->buffers[0].size == revision.buffer.second && cgltf_validate(data) == cgltf_result_success;
    for (cgltf_size i = 0; ok && i < data->images_count; ++i) {
        auto uri = data->images[i].uri;
        if (!uri) { ok = false; break; }
        auto found = revision.maps.find(fs::path(uri).filename());
        ok = found != revision.maps.end() && found->second.second != 0;
    }
    cgltf_free(data);
    return ok;
}

class Watch {
    using Time = std::chrono::steady_clock;
    Time::time_point next{};
    std::optional<Revision> active, candidate;
    fs::path pending;
public:
    bool enabled = false;
    bool failed = false;
    bool changing = false;
    bool textures = false;
    fs::path root;
    Revision revision;
    void begin() {
        enabled = true;
        failed = false;
        root = assetRoot();
        active = inspect(root);
        candidate.reset();
        pending.clear();
        liveStatus = isStudy(root) ? "Palm study" : "Del Playa";
    }
    void request(bool study) {
        auto wanted = directory(study);
        pending = wanted == root ? fs::path{} : wanted;
        next = {};
    }
    bool poll(bool busy) {
        auto now = Time::now();
        if (now < next) return false;
        next = now + std::chrono::milliseconds(650);
        changing = !pending.empty();
        if (!changing && !liveEnabled) return false;
        auto folder = changing ? pending : root;
        auto current = inspect(folder);
        if (!current) {
            candidate.reset();
            liveStatus = "Waiting for export";
            return false;
        }
        if (!changing && current == active) {
            candidate.reset();
            liveStatus = failed ? "Invalid export" : (isStudy(root) ? "Palm study" : "Del Playa");
            return false;
        }
        if (busy) { liveStatus = "Pending edits or play"; return false; }
        if (candidate != current) {
            candidate = current;
            liveStatus = "Checking files";
            return false;
        }
        revision = *current;
        textures = !changing && (!active || revision.maps != active->maps);
        return true;
    }
    fs::path target() const { return changing ? pending : root; }
    void finish(bool ok) {
        failed = !ok;
        if (ok) {
            root = target();
            active = revision;
        } else if (!changing) {
            // A malformed revision is retried after the next write, never every frame.
            active = revision;
        }
        liveStatus = ok ? "Reloaded" : "Invalid export";
        candidate.reset();
        pending.clear();
    }
};
} // namespace aether::isla_vista
