#include "scene/world_module.hpp"
#include "scene/isla_vista/module.hpp"
#include "scene/isla_vista/handoff.hpp"
#include "scene/isla_vista/navigation.hpp"
#include "scene/isla_vista/agent_views.hpp"
#include "scene/isla_vista/agent_control.hpp"
#include "scene/isla_vista/agent_monitor.hpp"
#include "app/cli_options.hpp"
#include "core/engine_config.hpp"
#include "core/log.hpp"
#include "core/street_perf.hpp"
#include "editor/scene_modifiers.hpp"
#include "gameplay/camera.hpp"
#include "gameplay/controller.hpp"
#include "physics/physics.hpp"
#include "renderer/renderer.hpp"
#include "scene/scene.hpp"

#include <GLFW/glfw3.h>
#include <imgui.h>

#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <thread>

namespace aether::isla_vista {

namespace {

int privateRunRequired() {
    std::fprintf(stderr, "Desktop reserved for user. Use python scripts/studio_agent.py --name check --walk for a private game.\n");
    return 6;
}

#ifdef _WIN32
void drawAgentControlWidget(Renderer& renderer) {
    auto& gate = agentControl;
    if (!gate.allow) return;
    bool enabled = gate.enabled;
    if (ImGui::Checkbox("Allow agent rendering", &enabled)) gate.toggle(enabled);
    if (ImGui::IsItemHovered()) ImGui::SetTooltip("Only while Studio is in standby. Resuming takes priority over agent work.");
    static AgentMonitor monitor;
    static const auto adapter = [&] {
        VkPhysicalDeviceIDProperties ids{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_ID_PROPERTIES};
        VkPhysicalDeviceProperties2 props{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2};
        props.pNext = &ids;
        vkGetPhysicalDeviceProperties2(renderer.context().physicalDevice(), &props);
        LUID id{};
        if (ids.deviceLUIDValid) std::memcpy(&id, ids.deviceLUID, sizeof(id));
        return id;
    }();
    monitor.refresh(gate.build, adapter);
    const auto& r = monitor.report;
    const bool busy = r.occupied || !r.workers.empty() || !gate.current.empty() || gate.draining;
    const char* summary = !monitor.sampled ? "Checking GPU" :
        busy ? (enabled ? "GPU activity" : "Checking remaining work") :
        r.incomplete ? "Status unavailable" : gate.targets ? "Camera buffers resident" : "No agent work detected";
    const int queued = int(r.waiting.size() + gate.queued);
    if (!ImGui::TreeNodeEx("##AgentGPU", ImGuiTreeNodeFlags_SpanAvailWidth | ImGuiTreeNodeFlags_NoTreePushOnOpen,
                            "%s  /  %d queued", summary, queued)) return;
    auto usage = [](std::optional<UINT64> bytes) -> std::string {
        if (!bytes) return "VRAM unknown";
        if (*bytes && *bytes < 1048576) return "<1 MiB";
        return std::to_string(*bytes / 1048576) + " MiB";
    };
    ImGui::BeginChild("##AgentDetails", {0, 143}, ImGuiChildFlags_None);
    ImGui::TextWrapped("Studio total   %s", usage(r.desktop).c_str());
    ImGui::TextDisabled("Includes the resident scene");
    if (gate.compiling) ImGui::TextWrapped("Compiling camera shader");
    if (gate.targets) ImGui::TextWrapped("Camera targets   10.1 MiB in Studio");
    if (gate.draining) ImGui::TextWrapped("Releasing camera resources");
    if (!gate.current.empty()) ImGui::TextWrapped("Camera   %s", gate.current.c_str());
    if (r.occupied && r.workers.empty() && gate.current.empty())
        ImGui::TextWrapped("GPU reservation still held");
    for (const auto& w : r.workers) {
        ImGui::Separator();
        ImGui::TextWrapped("%s", w.name.c_str());
        ImGui::TextWrapped("%s   PID %lu   %s",
            w.active ? (enabled ? "Running" : "Finishing") : (w.bytes ? "Resident" : "Checking"),
            w.pid, usage(w.bytes).c_str());
    }
    if (r.incomplete) ImGui::TextWrapped("Some processes could not be checked.");
    if (gate.queued) ImGui::TextWrapped("%u camera requests waiting", gate.queued);
    for (const auto& name : r.waiting) ImGui::TextWrapped("Waiting   %s", name.c_str());
    ImGui::EndChild();
}
#endif

struct StandbyTransferState {
    Session session;
    bool pending = false, play = false, restore = false;
    PhysicalCamera camera{};
    std::optional<Revision> revision;
    StreetWalk walk{};
    StreetGame game{};
    bool firstPerson{}, grounded{};
    glm::vec3 velocity{};
    float cameraYaw{}, cameraPitch{};
    float strength{}, sensitivity{};
    bool invert{};
    std::chrono::steady_clock::time_point expires{};
};

class IslaVistaLiveHost final : public IWorldLiveHost {
public:
    std::optional<int> handleSpecialCli(int argc, char** argv, bool agentShell) override {
        if (argc != 2) return std::nullopt;
        const std::string_view arg(argv[1]);
        if (arg == "--isla-cook") {
            auto pack = std::make_unique<Scene>();
            pack->loadShowcase(ShowcaseSceneId::IslaVista);
            return pack->environment().cameraPresets.empty() ? 1 : 0;
        }
        if (arg == "--isla-prime") {
            Renderer warm;
            if (!warm.init(nullptr, 64, 64, true, false)) return 1;
            warm.shutdown();
            return 0;
        }
        if (arg == "--isla-test-park" && aether::envCStr("CYBRVYBE_LIVE_CHECK"))
            return Session::send(Session::TestClose) ? 0 : 3;
        if (arg == "--isla-status")
            return Session::send(Session::Main, true) ? 0 : 3;
        if (arg == "--isla-capture")
            return agentShell ? privateRunRequired() : (Session::send(Session::Capture) ? 0 : 3);
        if (arg == "--isla-reload")
            return Session::reload();
        if (arg == "--isla-upgrade")
            return Session::send(Session::Upgrade) ? 0 : 3;
        return std::nullopt;
    }

    void onBeforeOfflineRender(bool daemonMode, bool privateSession, bool agentShell) override {
        if (daemonMode && !privateSession && !agentShell) {
            Session::beforeOfflineRender();
        }
    }

    void startPrivateRenderWatch(bool needed) override {
#ifdef _WIN32
        if (needed) {
            m_privateWatch = watchPrivateRender(project() / "build-fast");
        }
#else
        (void)needed;
#endif
    }

    void stopPrivateRenderWatch() override {
#ifdef _WIN32
        m_privateWatch = std::jthread{};
#endif
    }

    bool prepareInteractiveSession(int argc, char** argv, bool allowLive, bool liveCheck,
                                   bool agentShell, bool& resumeHost, bool& preload,
                                   bool& showAvatar, int& outExitCode) override {
        m_watch = Watch{};
        m_navigate = false;
        m_restorePlayer = false;
        if (liveCheck && aether::envCStr("CYBRVYBE_CHECK_STUDY")) {
            selectRoot(directory(true));
        }
        if (!allowLive) return true;

        if (agentShell && !preload && !resumeHost) {
            outExitCode = privateRunRequired();
            return false;
        }
        auto& session = m_transfer.session;
        if (resumeHost) {
            for (int tries = 0; tries < 1200 && !session.attach(); ++tries)
                std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }
        if (!session.attach()) {
            if (preload) {
                outExitCode = 0;
                return false;
            }
            const int action = isStudy(assetRoot()) ? Session::Study : Session::Main;
            outExitCode = Session::send(action) ? 0 : 3;
            return false;
        }
#ifdef _WIN32
        bool hasExitAfter = false;
        for (int i = 1; i + 1 < argc; ++i) {
            if (std::string_view(argv[i]) == "--exit-after-frames" && std::atoi(argv[i + 1]) > 0) {
                hasExitAfter = true;
            }
        }
        if (!liveCheck && !hasExitAfter) {
            auto& gate = agentControl;
            gate.start(project() / "build-fast");
            gate.setParked(false);
            if (preload && !m_transfer.restore && !resumeHost) {
                for (int i = 1; i < argc; ++i)
                    if (std::string_view(argv[i]) == "--allow-agent-rendering")
                        gate.toggle(true);
            }
        }
#endif
        if (m_transfer.restore) {
            resumeHost = false;
            preload = true;
            showAvatar = m_transfer.play;
        }
        session.preparing(true);
        m_watch.begin();
        return true;
    }

    bool isWatchEnabled() const override { return m_watch.enabled; }
    bool isChanging() const override { return m_watch.changing; }
    bool isFastStreetEnabled() const override { return m_watch.enabled && !street_perf::baseline; }
    std::string watchRootString() const override { return m_watch.root.string(); }
    bool wantsEarlyAsyncLoad(bool gltfEmpty) const override { return gltfEmpty; }

    bool shouldStartHiddenForNavigationPreview(bool preload, bool exitAfterFrames, bool liveCheck,
                                               bool resumeHost, int initialCamPreset) const override {
#ifdef _WIN32
        return aether::envCStr("CYBRVYBE_NAVIGATION_PREVIEW") && !preload && m_watch.enabled &&
               !exitAfterFrames && !liveCheck && isStudy(m_watch.root) &&
               (resumeHost || initialCamPreset == 32) && !aether::envCStr("CYBRVYBE_DISABLE_NAVIGATION");
#else
        (void)preload; (void)exitAfterFrames; (void)liveCheck; (void)resumeHost; (void)initialCamPreset;
        return false;
#endif
    }

    void prepareNavigationPreview(GLFWwindow* window, u32 width, u32 height,
                                  bool preload, bool exitAfterFrames, bool liveCheck,
                                  bool resumeHost, int initialCamPreset) override {
#ifdef _WIN32
        m_navigate = shouldStartHiddenForNavigationPreview(preload, exitAfterFrames, liveCheck, resumeHost, initialCamPreset);
        if (!m_navigate || !window) return;
        const auto startup = std::chrono::steady_clock::now();
        PhysicalCamera entry;
        entry.applyCameraPreset(afternoon());
        float strength = 0, sensitivity = 0;
        bool invert = false;
        if (resumeHost) restoreView(entry, strength, sensitivity, invert);
        int x = 0, y = 0;
        glfwGetWindowPos(window, &x, &y);
        m_navigate = m_entryView.start(entry, width, height, x, y);
        const auto deadline = startup + std::chrono::milliseconds(850);
        while (m_navigate && !m_entryView.ready && !m_entryView.failed && std::chrono::steady_clock::now() < deadline)
            glfwWaitEventsTimeout(.01);
        if (!m_navigate || m_entryView.failed) glfwShowWindow(window);
#else
        (void)window; (void)width; (void)height; (void)preload;
        (void)exitAfterFrames; (void)liveCheck; (void)resumeHost; (void)initialCamPreset;
#endif
    }

    bool isNavigationPreviewActive() const override { return m_navigate; }

    void finishNavigationPreview(GLFWwindow* window, PhysicalCamera& camera, bool& showAvatar) override {
#ifdef _WIN32
        if (!m_navigate) return;
        takeNavigationView(window, m_entryView, camera, showAvatar);
        m_navigate = false;
#else
        (void)window; (void)camera; (void)showAvatar;
#endif
    }

    bool restoreInitialCameraView(PhysicalCamera& camera, GameplayController& controller,
                                  u32 width, u32 height, bool resumeHost) override {
        if (m_transfer.restore) {
            camera = m_transfer.camera;
            controller.gamepad.strength = m_transfer.strength;
            controller.gamepad.sensitivity = m_transfer.sensitivity;
            controller.gamepad.invertY = m_transfer.invert;
            camera.updateBasis(width, height);
            return true;
        }
        if (resumeHost && m_watch.enabled &&
            restoreView(camera, controller.gamepad.strength, controller.gamepad.sensitivity, controller.gamepad.invertY)) {
            camera.updateBasis(width, height);
            AETHER_INFO("Live", "Restored editor view %.4f %.4f %.4f", camera.position.x, camera.position.y, camera.position.z);
            return true;
        }
        return false;
    }

    void initLiveLoop(bool liveCheck, bool priorityCheck, u32 exitAfterFrames, bool agentSessionEnv) override {
        m_restorePlayer = m_transfer.restore && m_transfer.play && m_transfer.revision &&
                          m_transfer.revision == inspect(m_watch.root);
#ifdef _WIN32
        m_serveViews = liveCheck ? (aether::envCStr("CYBRVYBE_SHARED_CHECK") != nullptr)
                                 : (!exitAfterFrames && !agentSessionEnv);
        m_sharedStudy = m_serveViews && m_watch.enabled && isStudy(m_watch.root);
        if (priorityCheck && m_serveViews && m_watch.enabled) {
            agentControl.start(std::filesystem::current_path() / "test-gate");
            agentControl.toggle(true);
        }
#else
        (void)liveCheck; (void)priorityCheck; (void)exitAfterFrames; (void)agentSessionEnv;
#endif
    }

    bool hasPendingPlayerRestore() const override { return m_restorePlayer; }

    void applyPendingPlayerRestorePreEnter(GameplayController& controller) override {
        if (m_restorePlayer) controller.street = m_transfer.walk;
    }

    void applyPendingPlayerRestorePostEnter(Scene& scene, GameplayController& controller) override {
        if (!m_restorePlayer || !controller.street.active()) return;
        auto& body = controller.character;
        body.firstPerson = m_transfer.firstPerson;
        body.grounded = m_transfer.grounded;
        body.velocity = m_transfer.velocity;
        body.camYawRad = m_transfer.cameraYaw;
        body.camPitchRad = m_transfer.cameraPitch;
        const bool loaded = controller.game.propsLoaded;
        controller.game = m_transfer.game;
        controller.game.propsLoaded = loaded;
        scene.setCharacterFirstPerson(body.skeletonId, body.firstPerson);
        AETHER_INFO("Live", "Resumed player at %.4f %.4f %.4f", body.position.x, body.position.y, body.position.z);
        m_restorePlayer = false;
    }

    std::optional<std::chrono::steady_clock::time_point> consumeRestoredStandbyExpiry() override {
        if (!m_transfer.restore) return std::nullopt;
        auto exp = m_transfer.expires;
        m_transfer.restore = false;
        return exp;
    }

    bool shouldInterceptCloseForStandby(GLFWwindow* window, bool activeWorld, bool firstPresented,
                                        bool parked, bool liveCheck, bool upgradePending,
                                        u32 exitAfterFrames, const Scene& scene,
                                        const GameplayController& controller, int liveCapture) override {
#ifdef _WIN32
        const bool simulateClose = liveCheck && m_transfer.session.take(Session::TestClose);
        if ((glfwWindowShouldClose(window) || simulateClose) && activeWorld && m_watch.enabled &&
            firstPresented && !parked && (!liveCheck || simulateClose) && !upgradePending &&
            (!exitAfterFrames || simulateClose) && (!controller.playMode || controller.street.active()) && !controller.droneCursorLocked &&
            !scene.hasEditorPlacements() && !m_watch.changing && !liveCapture &&
            !glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) && !glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) &&
            !aether::envCStr("CYBRVYBE_DISABLE_STANDBY")) {
            glfwSetWindowShouldClose(window, GLFW_FALSE);
            return true;
        }
#else
        (void)window; (void)activeWorld; (void)firstPresented; (void)parked; (void)liveCheck;
        (void)upgradePending; (void)exitAfterFrames; (void)scene; (void)controller; (void)liveCapture;
#endif
        return false;
    }

    void syncActiveWorldState(bool activeWorld, bool liveCheck, int& liveCapture) override {
        if (!activeWorld && m_watch.enabled) {
#ifdef _WIN32
            m_agentViews.suspend();
            if (!liveCheck) agentControl.shutdown();
            m_sharedStudy = false;
#endif
            m_transfer.session.release();
            m_watch.enabled = false;
            liveCapture = 0;
        }
        if (activeWorld && !m_watch.enabled && m_transfer.session.attach()) {
            m_watch.begin();
#ifdef _WIN32
            m_sharedStudy = m_serveViews && isStudy(m_watch.root);
            if (m_serveViews && !liveCheck)
                agentControl.start(project() / "build-fast");
#endif
        }
    }

    WorldLiveTickResult tickLiveSession(GLFWwindow* window, Renderer& renderer, Scene& scene,
                                        PhysicalCamera& camera, GameplayController& controller,
                                        bool& parked, bool& preload, bool liveCheck,
                                        bool priorityCheck, bool firstPresented,
                                        bool& upgradePending,
                                        std::chrono::steady_clock::time_point& expires) override {
        WorldLiveTickResult res{};
        if (!m_watch.enabled) return res;

        auto& session = m_transfer.session;
        const bool mainRequested = session.take(Session::Main);
        const bool studyRequested = session.take(Session::Study);
        const bool yieldIdle = session.take(Session::YieldIdle);
        if (mainRequested || studyRequested) {
            preload = false;
            m_transfer.restore = false;
            res.wakeFromStandby = true;
            m_watch.request(studyRequested);
            if (parked) {
                parked = false;
            }
            if (!liveCheck) {
                if (!glfwGetWindowAttrib(window, GLFW_VISIBLE)) glfwShowWindow(window);
                if (glfwGetWindowAttrib(window, GLFW_ICONIFIED)) glfwRestoreWindow(window);
                glfwFocusWindow(window);
                if (controller.playMode) {
                    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);
                    if (glfwRawMouseMotionSupported())
                        glfwSetInputMode(window, GLFW_RAW_MOUSE_MOTION, GLFW_TRUE);
                }
            }
            AETHER_INFO("Live", "Reused Studio window for %s", studyRequested ? "palm study" : "Del Playa");
        }
        if (session.take(Session::Capture)) res.triggerCapture = true;
        if (firstPresented && session.take(Session::Reload)) {
#ifdef _WIN32
            m_agentViews.suspend();
#endif
            const bool ok = renderer.reloadShaders();
            liveStatus = ok ? "Shaders updated" : "Shader reload failed";
            AETHER_INFO("Live", "Shader reload %s", ok ? "complete" : "failed");
            Session::send(ok ? Session::Loaded : Session::Rejected);
        }
        if (session.take(Session::Upgrade)) upgradePending = true;
#ifdef _WIN32
        if (m_serveViews && (!liveCheck || priorityCheck)) m_agentViews.serviceGate(renderer, parked);
        if (m_sharedStudy && firstPresented && !m_watch.changing && !upgradePending && !yieldIdle)
            m_agentViews.tick(renderer, scene, camera, parked, liveCheck);
        else
            m_agentViews.suspend();
#endif
        if (parked) {
#ifdef _WIN32
            if (m_serveViews && (!liveCheck || priorityCheck) && !upgradePending && !yieldIdle &&
                !controller.vehicles.isInVehicle() &&
                !m_watch.changing && !scene.hasEditorPlacements() &&
                agentControl.wantsPrivate()) {
                m_transfer.camera = camera;
                m_transfer.strength = controller.gamepad.strength;
                m_transfer.sensitivity = controller.gamepad.sensitivity;
                m_transfer.invert = controller.gamepad.invertY;
                m_transfer.pending = true;
                m_transfer.play = controller.street.active();
                m_transfer.revision = inspect(m_watch.root);
                if (m_transfer.play) {
                    const auto& body = controller.character;
                    m_transfer.walk = controller.street;
                    m_transfer.walk.spawn = body.position;
                    AETHER_INFO("Live", "Parked player at %.4f %.4f %.4f", body.position.x, body.position.y, body.position.z);
                    m_transfer.walk.yaw = body.charYawRad;
                    m_transfer.firstPerson = body.firstPerson;
                    m_transfer.grounded = body.grounded;
                    m_transfer.velocity = body.velocity;
                    m_transfer.cameraYaw = body.camYawRad;
                    m_transfer.cameraPitch = body.camPitchRad;
                    m_transfer.game = controller.game;
                }
                m_transfer.expires = expires;
                res.breakForStandbyTransfer = true;
                return res;
            }
#endif
            if (yieldIdle || upgradePending) {
                if (!liveCheck && std::chrono::steady_clock::now() < expires && isStudy(m_watch.root)) {
                    std::ofstream(project() / "build-fast" / "restore-standby.request") << "Play\n";
                }
                res.breakAndExit = true;
                return res;
            }
            if (std::chrono::steady_clock::now() >= expires) {
                res.breakAndExit = true;
                return res;
            }
            res.continueParked = true;
            return res;
        }
        return res;
    }

    bool pollAndReload(GLFWwindow* window, Renderer& renderer, Scene& scene,
                       PhysicsWorld& physics, PhysicalCamera& camera,
                       GameplayController& controller, SceneModifiers& modifiers,
                       bool liveCheck, u32 exitAfterFrames, int fbW, int fbH,
                       const std::function<void(const std::string&, std::function<void()>)>& runWithSplash) override {
        if (!m_watch.enabled || !m_watch.poll(controller.playMode || scene.hasEditorPlacements() ||
                modifiers.materialStudy != MaterialStudyMode::AuthoredPBR ||
                modifiers.lightStudy != LightStudyMode::Off || modifiers.mood != AtmosphereMood::SceneDefault)) {
            return false;
        }
        const auto target = m_watch.target();
        bool accepted = false;
#ifdef _WIN32
        navigation::View updating;
        if (aether::envCStr("CYBRVYBE_NAVIGATION_PREVIEW") && !liveCheck && !exitAfterFrames && !controller.droneCursorLocked &&
            glfwGetWindowAttrib(window, GLFW_FOCUSED) && isStudy(m_watch.root)) {
            int x = 0, y = 0;
            glfwGetWindowPos(window, &x, &y);
            if (updating.start(camera, fbW, fbH, x, y)) {
                const auto end = std::chrono::steady_clock::now() + std::chrono::milliseconds(850);
                while (!updating.ready && !updating.failed && std::chrono::steady_clock::now() < end)
                    glfwWaitEventsTimeout(.01);
                if (updating.ready) glfwHideWindow(window);
            }
        }
#endif
        runWithSplash("Updating Isla Vista", [&]() {
            try {
                if (!complete(target, m_watch.revision)) return;
                selectRoot(target, m_watch.textures);
                Scene next;
                next.loadShowcase(ShowcaseSceneId::IslaVista);
                if (next.environment().cameraPresets.empty() || inspect(target) != m_watch.revision) return;
                modifiers.rebaseLoadedMaterials(scene, next);
                scene.adoptReload(std::move(next));
                accepted = true;
                settleScenePhysicsIfDynamic(scene, physics, 64);
            } catch (const std::exception& ex) {
                AETHER_ERROR("Live", "Reload exception: %s", ex.what());
            }
        });
#ifdef _WIN32
        bool unusedShow = false;
        if (updating.active()) takeNavigationView(window, updating, camera, unusedShow);
#endif
        if (glfwWindowShouldClose(window)) return true;
        m_watch.finish(accepted);
#ifdef _WIN32
        m_agentViews.suspend();
        m_sharedStudy = m_serveViews && isStudy(m_watch.root);
#endif
        selectRoot(m_watch.root);
        if (accepted) {
            controller.onSceneReset();
            controller.character.reset();
            controller.game.propsLoaded = false;
            physics.setDynamicVehicleOBBs({});
            physics.setIgnoreVehicleIdx(-1);
            if (m_watch.textures) renderer.invalidateEnvironmentMap();
            renderer.resetCacheAndExposure(camera.computeManualEV100());
            AETHER_INFO("Live", "Updated %s at camera %.4f %.4f %.4f", m_watch.root.string().c_str(),
                        camera.position.x, camera.position.y, camera.position.z);
        } else {
            AETHER_WARN("Live", "Rejected incomplete revision, keeping the previous scene");
        }
        return true;
    }

    void onBeforeShaderReload() override {
#ifdef _WIN32
        m_agentViews.suspend();
#endif
    }

    void onFirstFramePresented() override {
        m_transfer.session.preparing(false);
    }

    std::filesystem::path liveCaptureOutputPath(bool liveCheck, bool agentSessionEnv) const override {
        if (liveCheck && agentSessionEnv) {
            return std::filesystem::current_path() / "agent-capture.png";
        }
        return project() / (liveCheck ? "renders/6570/live-check.png" : "renders/6570/live-session.png");
    }

    bool tryUpgradeTransfer(GLFWwindow* window, const PhysicalCamera& camera,
                            const GameplayController& controller, const RendererSettings& settings,
                            int fbW, int fbH) override {
#ifdef _WIN32
        if (saveView(camera, controller.gamepad.strength, controller.gamepad.sensitivity, controller.gamepad.invertY) &&
            startReplacement(isStudy(m_watch.root), fbW, fbH, settings.renderScale)) {
            AETHER_INFO("Live", "Transferring editor to the published host");
            glfwSetWindowShouldClose(window, GLFW_TRUE);
            return true;
        }
        AETHER_WARN("Live", "Host transfer unavailable, staying in this session");
        return false;
#else
        (void)window; (void)camera; (void)controller; (void)settings; (void)fbW; (void)fbH;
        return false;
#endif
    }

    bool handlePostStudioStandbyLoop() override {
        if (!m_transfer.pending) return false;
        m_transfer.pending = false;
#ifdef _WIN32
        auto& gate = agentControl;
        SetEvent(gate.released);
        while (gate.wantsPrivate() && std::chrono::steady_clock::now() < m_transfer.expires) {
            if (m_transfer.session.take(Session::Main)) {
                Session::send(Session::Main);
                break;
            }
            if (m_transfer.session.take(Session::Study)) {
                Session::send(Session::Study);
                break;
            }
            std::this_thread::sleep_for(std::chrono::milliseconds(20));
        }
        gate.setParked(false);
        if (std::chrono::steady_clock::now() >= m_transfer.expires) return false;
        m_transfer.restore = true;
        return true;
#else
        return false;
#endif
    }

    void drawStudioSceneHeaderControls(bool shortPanel) override {
        ImGui::Checkbox("Auto-reload", &liveEnabled);
        if (!shortPanel) {
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Reload the street after a complete asset export");
            ImGui::SameLine();
            ImGui::TextDisabled("%s", liveEnabled ? liveStatus : "Paused");
        }
    }

    void drawStudioSceneStatusControls(Renderer& renderer) override {
#ifdef _WIN32
        drawAgentControlWidget(renderer);
#else
        (void)renderer;
#endif
    }

private:
#ifdef _WIN32
    static void takeNavigationView(GLFWwindow* window, navigation::View& view, PhysicalCamera& camera, bool& showAvatar) {
        view.finish(camera, showAvatar);
        if (view.closed) glfwSetWindowShouldClose(window, GLFW_TRUE);
        else {
            if (view.ready) glfwSetWindowPos(window, view.x(), view.y());
            glfwShowWindow(window);
            if (view.minimized) glfwIconifyWindow(window);
        }
    }
#endif

    StandbyTransferState m_transfer{};
    Watch m_watch{};
    bool m_navigate = false;
    bool m_restorePlayer = false;
#ifdef _WIN32
    std::jthread m_privateWatch;
    navigation::View m_entryView;
    AgentViews m_agentViews;
    bool m_serveViews = false;
    bool m_sharedStudy = false;
#endif
};

} // namespace

IWorldLiveHost* getLiveHost() {
    static IslaVistaLiveHost s_host;
    return &s_host;
}

} // namespace aether::isla_vista
