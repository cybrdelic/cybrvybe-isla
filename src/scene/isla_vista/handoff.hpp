#pragma once
#include "scene/isla_vista/live.hpp"
#include "gameplay/camera.hpp"
#include <fstream>
#include <iomanip>

namespace aether::isla_vista {
// Only value data is transferred. No executable, paths, pointers, or commands
// are accepted from the camera snapshot.
inline fs::path resumeFile() {
    return project()/"build-fast"/"studio-view.txt";
}

inline bool saveView(const PhysicalCamera& cam, float gain, float sensitivity, bool invert) {
    auto pending = resumeFile();
    pending += ".tmp";
    std::ofstream stream(pending);
    stream << std::setprecision(9) << "IV1 " << int(cam.mode);
    for (float f : {cam.position.x,cam.position.y,cam.position.z,cam.yawDeg,cam.pitchDeg,cam.rollDeg,
                    cam.orbitTarget.x,cam.orbitTarget.y,cam.orbitTarget.z,cam.orbitDistance,
                    cam.orbitYawDeg,cam.orbitPitchDeg,cam.focalLengthMm,cam.sensorHeightMm,
                    cam.lensShiftUpNdc,cam.fStop,cam.shutterSpeedInv,cam.iso,cam.exposureCompensation,
                    cam.focusDistance,cam.droneCruiseSpeed,gain,sensitivity}) stream << ' ' << f;
    stream << ' ' << invert << ' ' << cam.autoExposure << '\n';
    stream.close();
    if (!stream) return false;
    std::error_code ec;
    fs::rename(pending,resumeFile(),ec);
    return !ec;
}

inline bool restoreView(PhysicalCamera& cam, float& gain, float& sensitivity, bool& invert) {
    std::ifstream stream(resumeFile());
    std::string version;
    int mode;
    if (!(stream >> version >> mode) || version!="IV1" || mode<0 || mode>1) return false;
    auto c = cam;
    float g, s;
    bool inv;
    for (auto* f : {&c.position.x,&c.position.y,&c.position.z,&c.yawDeg,&c.pitchDeg,&c.rollDeg,
                    &c.orbitTarget.x,&c.orbitTarget.y,&c.orbitTarget.z,&c.orbitDistance,
                    &c.orbitYawDeg,&c.orbitPitchDeg,&c.focalLengthMm,&c.sensorHeightMm,
                    &c.lensShiftUpNdc,&c.fStop,&c.shutterSpeedInv,&c.iso,&c.exposureCompensation,
                    &c.focusDistance,&c.droneCruiseSpeed,&g,&s}) {
        if (!(stream >> *f) || !std::isfinite(*f)) return false;
    }
    if (!(stream >> inv >> c.autoExposure) || c.orbitDistance<=0 || c.focalLengthMm<=0 ||
        c.sensorHeightMm<=0 || c.fStop<=0 || c.iso<=0 || c.shutterSpeedInv<=0 ||
        g<0 || g>1 || s<.35f || s>2.f) return false;
    c.mode = CameraMode(mode);
    c.targetOrbitPoint = c.orbitTarget;
    c.targetOrbitDist = c.orbitDistance;
    c.targetOrbitYawDeg = c.orbitYawDeg;
    c.targetOrbitPitchDeg = c.orbitPitchDeg;
    c.markMoved();
    cam = c;
    gain = g;
    sensitivity = s;
    invert = inv;
    return true;
}

#ifdef _WIN32
inline bool startReplacement(bool study, int w, int h, float scale) {
    // Spawn the successor before beginning normal shutdown. Its engine waits
    // for the session lease, so the two versions never own Vulkan together.
    const auto exe = project()/"build-fast"/"cybrvybe_studio.exe";
    const auto cwd = study ? project()/"renders/6570/growth" : project();
    std::wstring command = L"\"" + exe.wstring() +
        L"\" --realtime --scene isla-vista --dlss rr --isla-resume --width " +
        std::to_wstring(w) + L" --height " + std::to_wstring(h) +
        L" --scale " + std::to_wstring(scale);
    STARTUPINFOW si{sizeof(si)};
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(exe.c_str(),command.data(),nullptr,nullptr,FALSE,0,nullptr,cwd.c_str(),&si,&process))
        return false;
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return true;
}
#endif
}
