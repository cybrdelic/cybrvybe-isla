#include "editor/studio_shell.hpp"
#include <imgui_internal.h>
#include <chrono>
#include <cstdio>
#include <stdexcept>
using namespace aether;
int main(){
    std::setvbuf(stdout,nullptr,_IONBF,0);
    ImGui::CreateContext();
    auto& io=ImGui::GetIO();io.IniFilename=nullptr;
    studio::setup();
    int W,H;unsigned char* atlas=nullptr;
    io.Fonts->GetTexDataAsAlpha8(&atlas,&W,&H);
    auto model=std::make_unique<Scene>();
    Scene& scene=*model;
    auto& views=scene.environment().cameraPresets;
    for(int i=0;i<32;++i){
        CameraPreset shot{};
        shot.name="View "+std::to_string(6540+i);
        shot.position={float(i),2,8};
        shot.target={0,1,0};
        shot.focalMm=35.f;
        views.push_back(shot);
    }
    scene.environment().envMapPath="isla-air-v1.hdr";
    auto rr=std::make_unique<Renderer>();
    auto ctl=std::make_unique<GameplayController>();
    SceneModifiers mods; PhysicsWorld physics; PhysicalCamera cam; RendererSettings settings;
    mods.onSceneLoaded(scene,physics);
    cam.applyCameraPreset(views.back());
    settings.restirDIEnabled=true;
    StudioUI ui;
    auto render=[&](float x=-1,float y=-1,bool down=false){
        EngineActions a{};
        io.AddMousePosEvent(x,y);io.AddMouseButtonEvent(0,down);
        ImGui::NewFrame();
        cam.updateBasis(io.DisplaySize.x,io.DisplaySize.y);
        ui.draw(scene,cam,physics,*rr,settings,*ctl,mods,44,a);
        ImGui::Render();
        return a;
    };
    auto click=[&](float x,float y){render(x,y,false);render(x,y,true);return render(x,y,false);};
    io.DisplaySize={1280,960};
    render();render();
    auto* button=ImGui::FindWindowByName("##StudioButton");
    if(!button || ui.inspectorOpen || button->Size.x*button->Size.y > 3000) return 3;
    auto measure=[&](const char* state){
        using Clock=std::chrono::steady_clock;
        for(int i=0;i<30;++i)render();
        std::printf("%s CPU us per UI frame",state);
        for(int trial=0;trial<3;++trial){
            auto start=Clock::now();
            for(int i=0;i<300;++i)render();
            std::printf(" %.2f", std::chrono::duration<double,std::micro>(Clock::now()-start).count()/300);
        }
        std::puts("");
    };
    measure("idle");
    auto menu=[&](){
        click(50,26);
        render();render();
        if(!ImGui::IsPopupOpen(nullptr, ImGuiPopupFlags_AnyPopup))
            throw std::runtime_error("Studio menu did not open");
    };
    for (int i=0;i<7;i++){
        menu();
        click(75,159+28*i);
        if(ui.tool!=i||!ui.inspectorOpen){std::printf("FAIL tool %d got %d\n",i,ui.tool);return 4;}
        render();render();render();
        if(i==0)measure("32 views");
        char id[40];std::snprintf(id,sizeof(id),"##Inspector%d",i);
        auto* win=ImGui::FindWindowByName(id);
        if(!win || win->ScrollMax.x>1.f || win->Size.x>321.f) return 12;
    }
    menu();
    click(75,159);
    std::snprintf(ui.viewSearch,sizeof(ui.viewSearch),"6570");
    render();render();
    click(302,193);
    if (*ui.viewSearch) {std::puts("Clear click failed");return 8;}
    click(276,72);
    render();render();
    if (!ui.rightDock || ImGui::FindWindowByName("##Inspector0")->Pos.x<900) return 9;
    click(1216,72);
    render();render();
    if (ui.rightDock) return 10;
    for(auto s:{ImVec2(960,540),ImVec2(640,360),ImVec2(1600,900)}){
        io.DisplaySize=s;
        render();render();render();
        auto* panel=ImGui::FindWindowByName("##Inspector0");
        if(panel->ScrollMax.y>1.f || panel->ScrollMax.x>1.f)return 11;
    }
    io.DisplaySize={1280,960};
    render();render();
    io.AddKeyEvent(ImGuiKey_Escape,true);render();
    io.AddKeyEvent(ImGuiKey_Escape,false);render();
    if(ui.inspectorOpen)return 13;
    menu();if(!click(80,70).togglePlayCharacter)return 5;
    menu();if(!click(80,360).captureScreenshot)return 6;
    menu();if(!click(80,126).setCameraMode)return 7;
    ctl->playMode=true;
    render();render();
    const int compact=ImGui::GetDrawData()->TotalVtxCount;
    io.AddKeyEvent(ImGuiKey_F6,true);render();
    io.AddKeyEvent(ImGuiKey_F6,false);render();
    if (!ui.fullPlayGuide || compact<4 || ImGui::GetDrawData()->TotalVtxCount<=compact)return 14;
    ctl->playMode=false;
    render();render();
    io.AddKeyEvent(ImGuiKey_F4,true);render();
    io.AddKeyEvent(ImGuiKey_F4,false);render();
    if(ui.visible || ImGui::GetDrawData()->TotalVtxCount>0)return 15;
    std::puts("PASS Studio menu, tools, search, docking, resize, Play guide, Capture, Drone, Esc and F4");
    ImGui::DestroyContext();
}
