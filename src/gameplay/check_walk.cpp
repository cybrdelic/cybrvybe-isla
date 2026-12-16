// Optional integration test. Uses a virtual SDL controller and the installed Del Playa pack.
#include "gameplay/controller.hpp"
#include "renderer/renderer.hpp"
#include <SDL3/SDL.h>
#include <GLFW/glfw3.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string_view>
#include <vector>

using namespace aether;
using Clock = std::chrono::steady_clock;
static void check(bool pass, const char* what) {
    if (!pass) {
        std::fprintf(stderr, "FAIL %s\n", what);
        std::exit(1);
    }
}

struct Motors { int low{}, high{}; };
static void checkController() {
    // Never send a test pulse to real hardware, including a pad plugged in mid-test.
    for (const auto* hint : {SDL_HINT_JOYSTICK_DIRECTINPUT, SDL_HINT_JOYSTICK_RAWINPUT,
            SDL_HINT_JOYSTICK_WGI, SDL_HINT_JOYSTICK_HIDAPI, SDL_HINT_JOYSTICK_GAMEINPUT,
            SDL_HINT_XINPUT_ENABLED}) SDL_SetHintWithPriority(hint, "0", SDL_HINT_OVERRIDE);
    check(SDL_Init(SDL_INIT_GAMEPAD), "SDL init");
    Motors motors;
    SDL_VirtualJoystickDesc desc{};
    SDL_INIT_INTERFACE(&desc);
    desc.type = SDL_JOYSTICK_TYPE_GAMEPAD;
    desc.naxes = SDL_GAMEPAD_AXIS_COUNT;
    desc.nbuttons = SDL_GAMEPAD_BUTTON_COUNT;
    desc.name = "Street test pad";
    desc.userdata = &motors;
    desc.Rumble = [](void* data, Uint16 l, Uint16 h) {
        *static_cast<Motors*>(data) = {l, h};
        return true;
    };
    auto id = SDL_AttachVirtualJoystick(&desc);
    auto joy = SDL_OpenJoystick(id);
    check(joy != nullptr, "open virtual joystick");
    Gamepad pad(true);
    auto tick = [&] { return pad.poll(true, 1.f / 60); };
    auto button = [&](int n, bool down) { check(SDL_SetJoystickVirtualButton(joy,n,down), "button"); };
    auto axis = [&](int n, int v) { check(SDL_SetJoystickVirtualAxis(joy,n,Sint16(v)), "axis"); };
    button(SDL_GAMEPAD_BUTTON_START, true);
    check(!tick().options, "ignore held Options on attach");
    std::printf("virtual pad=%s id=%u\n",pad.name()?pad.name():"missing",id);
    check(SDL_GetGamepadFromID(id) != nullptr, "virtual gamepad selected");
    button(SDL_GAMEPAD_BUTTON_START, false);
    axis(SDL_GAMEPAD_AXIS_LEFTX, 3000);
    check(tick().right == 0, "dead zone");
    button(SDL_GAMEPAD_BUTTON_START, true);
    button(SDL_GAMEPAD_BUTTON_SOUTH, true);
    button(SDL_GAMEPAD_BUTTON_NORTH, true);
    button(SDL_GAMEPAD_BUTTON_DPAD_LEFT, true);
    button(SDL_GAMEPAD_BUTTON_EAST, true);
    axis(SDL_GAMEPAD_AXIS_RIGHT_TRIGGER, 32767);
    axis(SDL_GAMEPAD_AXIS_LEFTX, 32767);
    axis(SDL_GAMEPAD_AXIS_LEFTY, -32768);
    axis(SDL_GAMEPAD_AXIS_RIGHTX, 32767);
    auto first = tick();
    check(first.view && first.parkour && first.jump && first.options && first.crouch && first.slide && first.sprint, "button mapping");
    auto second = tick();
    check(!second.jump && !second.options && !second.slide && second.crouch, "edge and hold");
    check(std::abs(first.right - std::sqrt(.5)) < .0001 && std::abs(first.forward - std::sqrt(.5)) < .0001, "unit diagonal");
    for (int hz : {30,60,120}) {
        double turn = 0;
        for (int i=0; i<hz; ++i) turn += pad.poll(true,1.f/hz).yaw;
        check(std::abs(turn - 175.) < .001, "frame rate independent turn");
    }
    check(pad.rumbleAvailable(), "rumble capability");
    pad.strength = .5f;
    pad.play(Feedback::Landing);
    check(motors.low == 19500 && motors.high == 8500, "landing rumble");
    check(pad.poll(false, .016f).forward == 0 && !motors.low && !motors.high, "blur stops output");
    check(!tick().jump, "no jump on refocus");
    pad.play(Feedback::Impact);
    check(motors.high == 15500, "impact rumble");
    pad.stop();
    pad.strength = 0;
    pad.play(Feedback::Jump);
    check(!motors.high, "muted");
    SDL_CloseJoystick(joy);
    check(SDL_DetachVirtualJoystick(id), "detach");
    check(tick().forward == 0 && !pad.name(), "disconnect");
    id = SDL_AttachVirtualJoystick(&desc);
    for (int i=0; i<35; ++i) tick();
    check(pad.name() != nullptr, "hot plug");
    SDL_DetachVirtualJoystick(id);
    tick();
    SDL_QuitSubSystem(SDL_INIT_GAMEPAD);
    std::puts("PASS controller");
}

int main(int argc, char** argv) {
    std::setvbuf(stdout,nullptr,_IONBF,0);
    if (argc < 2 || std::string_view(argv[1]) != "--motion") checkController();
    if (argc > 1 && std::string_view(argv[1]) == "--pad") return 0;
    const bool present = argc > 1;
    check(glfwInit(), "glfw");
    glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);
    glfwWindowHint(GLFW_CLIENT_API, GLFW_NO_API);
    auto window = glfwCreateWindow(960,540,"Play check",nullptr,nullptr);
    check(window != nullptr, "window");
    auto scene = std::make_unique<Scene>();
    scene->loadShowcase(ShowcaseSceneId::IslaVista);
    PhysicsWorld world;
    PhysicalCamera camera;
    auto& presets = scene->environment().cameraPresets;
    auto shot = std::find_if(presets.begin(),presets.end(),[](auto& p){ return p.name=="6570 balconies"; });
    check(shot != presets.end(), "6570 preset");
    camera.applyCameraPreset(*shot);
    camera.yawDeg = -90;
    auto controller = std::make_unique<GameplayController>();
    auto& walk = controller->street;
    auto& player = controller->character;
    EngineActions actions;
    auto renderer = std::make_unique<Renderer>();
    RendererSettings settings;
    if (present) {
        check(renderer->init(window,960,540,false,false), "renderer");
        renderer->syncSceneResources(*scene);
    }
    // Match desktop order. All original BLAS storage classes must survive
    // a subsequent character import, including the 6570 rolled armchair.
    std::vector<bool> dynamic;
    for (const auto& mesh : scene->meshes()) dynamic.push_back(mesh.dynamic);
    controller->enterPlayMode(window,camera,*scene,world,actions);
    check(scene->meshes().size() >= dynamic.size(), "street mesh count");
    for (std::size_t i=0; i<dynamic.size(); ++i)
        check(scene->meshes()[i].dynamic == dynamic[i], "street mesh became dynamic during avatar import");
    check(walk.active() && player.active && !player.firstPerson && player.enableParkour,"third person parkour");
    std::printf("spawn %.4f %.4f %.4f skeleton=%s native=%d\n",walk.spawn.x,walk.spawn.y,walk.spawn.z,
        scene->skeletons()[player.skeletonId].name.c_str(),player.isNativeMotionCpp());
    check(player.isRagdollRunning() && player.isNativeMotionCpp(),"native locomotion");
    check(std::abs(walk.spawn.z-shot->position.z)<.001f, "start below view");
    auto wall = world.raycast(*scene,walk.spawn+glm::vec3(0,.4f,0),{0,0,-1},20,true);
    std::printf("wall z=%.4f\n",wall.point.z);
    check(wall.hit && std::abs(wall.point.z-22.0423f)<.03f,"wall mesh reference");
    for(int run=0;run<4;++run) for(int mode=0;mode<2;++mode) {
        const auto from = glm::vec3(walk.spawn.x,0,23);
        const auto start = Clock::now();
        float distance=0;
        for(int n=0;n<50;++n) {
            const auto hit = mode ? world.sweepCamera(*scene,from,from-glm::vec3(0,0,2),.115f)
                                  : world.raycast(*scene,from,{0,0,-1},2,true);
            check(hit.hit,"camera wall");
            distance=hit.distance;
        }
        const auto us=std::chrono::duration<double,std::micro>(Clock::now()-start).count()/50;
        std::printf("camera mode=%d run=%d us/query=%.2f distance=%.4f\n",mode,run,us,distance);
        check(std::abs((23.f-22.0423f)-(mode?.115f:0.f)-distance)<.015f,"swept near plane");
    }
    if (present) {
        settings.applyInteractiveRealtimePreset(false,false,false);
        settings.applySceneEnvironmentFX(scene->environment());
        settings.dynamicResEnabled = false;
        settings.renderScale = 1.f;
        settings.maxFps = 0;
        renderer->resetCacheAndExposure(camera.computeManualEV100());
    }
    constexpr float dt=1.f/60;
    int pulses=0;
    bool jumped=false, slid=false, vaulted=false;
    std::vector<double> times;
    std::string last;
    for(int i=0;i<360;++i) {
        const auto start=Clock::now();
        glfwPollEvents();
        const bool render=present && i<90;
        if(render) renderer->beginInteractiveFrame(settings);
        CharacterInput input{};
        input.moveForward=i<300 ? 1.f : 0.f;
        input.sprint=i>=30;
        input.jumpPressed=i==52;
        input.slidePressed=i==245;
        input.crouchHeld=i>=245 && i<265;
        input.toggleFirstPerson=i==35 || i==55;
        input.toggleParkour=i==330 || i==340;
        player.step(*scene,world,camera,input,dt);
        player.postPhysicsUpdate(*scene,world,camera,dt);
        scene->stepAnimations(dt);
        camera.updateBasis(960,540);
        const auto tel=player.ragdollTelemetry();
        jumped |= tel.isAirborne;
        slid |= tel.isSliding;
        vaulted |= tel.parkourMode=="vault" || tel.parkourMode=="hurdle" || tel.parkourMode=="mantle";
        const auto pulse=walk.feedback(tel.isAirborne,tel.isSliding,tel.parkourMode=="vault" || tel.parkourMode=="mantle" || tel.parkourMode=="hurdle",tel.speed,dt);
        pulses+=pulse!=Feedback::None;
        if (i%60==0 || last!=tel.parkourMode) {
            std::printf("frame=%d xyz=%.3f %.3f %.3f speed=%.2f phase=%s parkour=%s\n",
                i,player.position.x,player.position.y,player.position.z,tel.speed,tel.phaseLabel.c_str(),tel.parkourMode.c_str());
            last=tel.parkourMode;
        }
        check(player.firstPerson==(i>=35 && i<55),"view toggle");
        check(player.enableParkour==!(i>=330 && i<340),"parkour toggle");
        check(std::isfinite(camera.yawDeg+camera.pitchDeg+camera.position.y),"finite camera");
        if (render) renderer->renderInteractiveFrame(*scene,camera,settings,i*dt,dt,true,{});
        if (render && i==49) check(renderer->captureOutputPNG("out/controls/eye.png"), "first person");
        if (i<90 && i%30>=10) times.push_back(std::chrono::duration<double,std::milli>(Clock::now()-start).count());
        if(i<90 && i%30==29) {
            std::sort(times.begin(),times.end());
            std::printf("present=%d run=%d ms median=%.3f p95=%.3f\n",render,i/30,(times[9]+times[10])*.5,times[18]);
            times.clear();
            if (render) check(renderer->captureOutputPNG(i==29 ? "out/controls/walk.png" :
                i==59 ? "out/controls/return.png" : "out/controls/run.png"),"capture");
        }
    }
    std::printf("jump=%d slide=%d vault=%d pulses=%d travel=%.3f\n",jumped,slid,vaulted,pulses,walk.spawn.z-player.position.z);
    check(jumped && pulses>0 && walk.spawn.z-player.position.z>2,"motion and events");
    controller->exitPlayMode(window,camera,scene.get(),&world);
    check(camera.position==shot->position && camera.focalLengthMm==shot->focalMm && camera.mode==CameraMode::Orbit,"restore camera");
    if (present) renderer->shutdown();
    glfwDestroyWindow(window);
    glfwTerminate();
    std::puts("PASS character");
}
