#define IV_DRAW_CHECK
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include <stb_image_write.h>
#include "scene/isla_vista/navigation.hpp"
using namespace aether;
int main(){
    using namespace isla_vista::navigation;

    setLogFile("out/navigation-check.log");
    SetProcessDPIAware();
    PhysicalCamera cam;
    cam.applyCameraPreset({"6570 Afternoon", {88.94f,2.17f,31.61f}, {90.40f,2.85f,19.75f}, 19.15f,11.f,0.f,0.f,20.25f});
    const auto center=cam.orbitTarget;
    const double radius=glm::distance(glm::dvec3(cam.position),glm::dvec3(center));
    View view;
    if(!view.start(cam,960,720,150,100,false))return 1;
    for(int i=0;i<4000&&!view.ready&&!view.failed;i++) Sleep(10);
    if(!view.ready)return 2;
    auto wnd=FindWindowW(L"CybrvybeIslaNavigation",nullptr);
    DWORD pid=0;
    if(!wnd||!GetWindowThreadProcessId(wnd,&pid)||pid!=GetCurrentProcessId())return 3;
    PostMessageW(wnd,WM_LBUTTONDOWN,MK_LBUTTON,MAKELPARAM(200,200));
    PostMessageW(wnd,WM_MOUSEMOVE,MK_LBUTTON,MAKELPARAM(280,211));
    PostMessageW(wnd,WM_LBUTTONUP,0,MAKELPARAM(280,211));
    PostMessageW(wnd,WM_KEYDOWN,'V',0);
    for(int i=0;i<3000&&view.inputFrames<11;i++)Sleep(10);
    bool play=false;
    view.finish(cam,play);
    if(!play||cam.position.x>=88.54f||cam.position.y<=2.17f)return 4;
    // A pure orbit keeps the original pivot and radius, even mid-damping.
    double residual=std::abs(glm::distance(glm::dvec3(cam.position),glm::dvec3(center))-radius);
    if(residual>.001||glm::distance(cam.orbitTarget,center)>.001f)return 5;
    AETHER_INFO("Test","Radius error %.6f m",residual);
    AETHER_INFO("Test","PASS camera and Play handoff");
    return 0;
}