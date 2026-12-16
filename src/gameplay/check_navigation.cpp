// Link in place of main.cpp for the isolated Studio input test.
#include "gameplay/controller.hpp"
#include <imgui.h>
#include <chrono>
#include <memory>
#include <cstdio>
using namespace aether;
int main() {
    std::freopen("navigation-result.txt","w",stdout);
    std::setvbuf(stdout,nullptr,_IONBF,0);
    std::puts("TEST navigation start");
    if (!glfwInit()) return 2;
    glfwWindowHint(GLFW_VISIBLE,GLFW_FALSE);
    glfwWindowHint(GLFW_CLIENT_API,GLFW_NO_API);
    GLFWwindow* win=glfwCreateWindow(960,540,"Navigation check",nullptr,nullptr);
    if(!win)return 3;
    ImGui::CreateContext();
    auto& io=ImGui::GetIO();
    io.DisplaySize=ImVec2(960,540);io.IniFilename=nullptr;
    unsigned char* pixels;int w,h;
    io.Fonts->GetTexDataAsRGBA32(&pixels,&w,&h);
    auto sc=std::make_unique<Scene>();
    sc->loadShowcase(ShowcaseSceneId::IslaVista);
    auto ctl=std::make_unique<GameplayController>();
    PhysicsWorld phys;
    EngineActions actions;
    PhysicalCamera cam;
    const glm::vec3 eye{88.405f,-.052f,23.16f};
    cam.applyCameraPreset({"front",eye,eye+glm::vec3(0,0,-5),35.f,5.6f});
    cam.updateBasis(960,540);
    auto frame=[&](bool pressed) {
        io.AddMousePosEvent(480,270);io.AddMouseButtonEvent(0,pressed);
        ImGui::NewFrame();
        io.WantCaptureMouse=false;
        ctl->update(win,cam,*sc,phys,1.f/60.f,actions);
        ImGui::EndFrame();
    };
    frame(false);frame(true);frame(false);frame(true);frame(false);
    std::printf("TEST pivot %.5f %.5f %.5f drift %.6f\n",cam.orbitTarget.x,cam.orbitTarget.y,cam.orbitTarget.z,glm::distance(cam.position,eye));
    if (std::abs(cam.orbitTarget.z-21.87f)>.06f || glm::distance(cam.position,eye)>.001f) return 4;
    const auto pivot=cam.orbitTarget;
    cam.targetOrbitYawDeg+=18.f;
    for(int i=0;i<32;i++)frame(false);
    if(glm::distance(pivot,cam.orbitTarget)>.002f || glm::distance(cam.position,eye)<.1f) return 5;
    for(int i=0;i<5;i++){
        auto t=std::chrono::steady_clock::now();
        auto hit=phys.sweepCamera(*sc,eye,eye-glm::vec3(0,0,3),.08f);
        auto us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t).count();
        std::printf("TEST wall %.5f z normal %.5f sweep %.2f us\n",hit.distance,hit.normal.z,us);
        if(!hit.hit||hit.distance<1.12f||hit.distance>1.31f||hit.normal.z<.8f)return 6;
    }
    const auto clear=phys.sweepCamera(*sc,eye,eye+glm::vec3(.5,0,0),.08f);
    if(clear.hit)return 7;
    const auto floor=phys.sweepCamera(*sc,eye,eye-glm::vec3(0,2,0),.08f);
    if(!floor.hit || floor.normal.y<.8f)return 8;
    std::printf("TEST floor %.4f passed\n",floor.distance);
    ImGui::DestroyContext();glfwDestroyWindow(win);glfwTerminate();
}
