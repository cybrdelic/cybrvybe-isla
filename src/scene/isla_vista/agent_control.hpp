#pragma once
#ifdef _WIN32
#include <windows.h>
#include <filesystem>
#include <string>
#include <thread>
#include <cstdlib>

namespace aether::isla_vista {

inline std::wstring renderEvent(const std::filesystem::path& build, const wchar_t* kind) {
    auto key = build.generic_wstring();
    CharLowerBuffW(key.data(), DWORD(key.size()));
    for (auto& ch : key) if (ch == L'/') ch = L'|';
    return std::wstring(L"Local\\IV.Render.") + kind + L"." + key;
}

// A private renderer can be loading a mesh or waiting inside a driver call
// when the desktop wakes. The disposable child owns this watch. It never
// targets the desktop, its launcher, or another process by PID.
inline std::jthread watchPrivateRender(const std::filesystem::path& build) {
    const auto foreground=renderEvent(build,L"foreground");
    const auto lease=renderEvent(build,L"private");
    auto active=[](const std::wstring& name) {
        HANDLE h=OpenEventW(SYNCHRONIZE,FALSE,name.c_str());
        if (!h) return false;
        const bool set=WaitForSingleObject(h,0)==WAIT_OBJECT_0;
        CloseHandle(h);
        return set;
    };
    if (active(foreground)) std::_Exit(75);
    const bool managed=active(lease);
    return std::jthread([=](std::stop_token stop) {
        while (!stop.stop_requested()) {
            if (active(foreground) || (managed && !active(lease))) std::_Exit(75);
            Sleep(25);
        }
    });
}

// Only the desktop owns these events. Absence is equivalent to off. The
// file lease uses the same byte as studio_queue.py and older offline tools.
struct AgentControl {
    std::filesystem::path build;
    HANDLE allow{}, standby{}, foreground{}, released{}, lease{INVALID_HANDLE_VALUE};
    std::wstring request;
    bool enabled{}, parked{}, draining{}, targets{}, compiling{};
    std::string current;
    unsigned queued{};

    void start(const std::filesystem::path& directory) {
        if (allow) return;
        build = directory;
        auto make=[&](const wchar_t* kind) {
            return CreateEventW(nullptr,TRUE,FALSE,renderEvent(build,kind).c_str());
        };
        allow=make(L"allow");
        standby=make(L"parked");
        foreground=make(L"foreground");
        released=make(L"released");
        request=renderEvent(build,L"private");
        if (foreground) SetEvent(foreground);
        if (released) ResetEvent(released);
        if (allow) ResetEvent(allow);
        if (standby) ResetEvent(standby);
    }
    void toggle(bool on) {
        if (!allow) return;
        enabled = on && SetEvent(allow);
        if (!enabled) {
            ResetEvent(allow);
            draining = targets || compiling || !current.empty();
        }
    }
    void setParked(bool on) {
        if (!standby || parked == on) return;
        parked = on;
        if (on) {
            if (foreground) ResetEvent(foreground);
            SetEvent(standby);
        } else {
            if (foreground) SetEvent(foreground);
            ResetEvent(standby);
            if (released) ResetEvent(released);
            draining = targets || compiling || !current.empty();
        }
    }
    bool wantsPrivate() const {
        if (!enabled || !parked || !released) return false;
        HANDLE h=OpenEventW(SYNCHRONIZE,FALSE,request.c_str());
        if (!h) return false;
        bool active=WaitForSingleObject(h,0)==WAIT_OBJECT_0;
        CloseHandle(h);
        return active;
    }
    bool acquire() {
        if (!enabled || !parked) return false;
        if (lease != INVALID_HANDLE_VALUE) return true;
        HANDLE file = CreateFileW((build/L"frontage-gpu.lock").c_str(),
            GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr,
            OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
        if (file == INVALID_HANDLE_VALUE) return false;
        OVERLAPPED offset{};
        if (!LockFileEx(file, LOCKFILE_FAIL_IMMEDIATELY | LOCKFILE_EXCLUSIVE_LOCK, 0, 1, 0, &offset)) {
            CloseHandle(file);
            return false;
        }
        lease = file;
        return true;
    }
    void release() {
        current.clear();
        if (lease == INVALID_HANDLE_VALUE) return;
        OVERLAPPED offset{};
        UnlockFileEx(lease, 0, 1, 0, &offset);
        CloseHandle(lease);
        lease = INVALID_HANDLE_VALUE;
    }
    void shutdown() {
        toggle(false);
        release();
        if (allow) CloseHandle(allow);
        if (standby) CloseHandle(standby);
        if (released) { ResetEvent(released); CloseHandle(released); }
        if (foreground) { ResetEvent(foreground); CloseHandle(foreground); }
        allow = standby = foreground = released = nullptr;
        parked = false;
    }
    ~AgentControl() { shutdown(); }
};
inline AgentControl agentControl;
}
#endif
