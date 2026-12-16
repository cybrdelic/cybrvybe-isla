// Offline checks with the published game's ImGui and SDL implementations.
#define main checkWalkMain
#include "../src/gameplay/check_walk.cpp"
#undef main
#include "editor/studio_shell.hpp"
#include "editor/street_hud.hpp"
#include <imgui_internal.h>
#include <filesystem>
#include "gameplay/coastal_cycle.hpp"
#include "core/timer.hpp"
#include "scene/isla_vista/module.hpp"
#include "gameplay/street_save.hpp"

static void checkStreetPad() {
    check(SDL_Init(SDL_INIT_GAMEPAD),"start virtual pad");
    SDL_VirtualJoystickDesc desc{};
    SDL_INIT_INTERFACE(&desc);
    desc.type=SDL_JOYSTICK_TYPE_GAMEPAD;
    desc.naxes=SDL_GAMEPAD_AXIS_COUNT;
    desc.nbuttons=SDL_GAMEPAD_BUTTON_COUNT;
    desc.name="Street wheel test";
    Motors motors;
    desc.userdata=&motors;
    desc.Rumble=[](void* data,Uint16 l,Uint16 h){*static_cast<Motors*>(data)={l,h};return true;};
    auto id=SDL_AttachVirtualJoystick(&desc);
    auto joy=SDL_OpenJoystick(id);
    check(joy!=nullptr,"wheel pad");
    Gamepad pad(true);
    pad.poll(true,.016f);
    for(auto b:{SDL_GAMEPAD_BUTTON_LEFT_SHOULDER,SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER,
                SDL_GAMEPAD_BUTTON_BACK,SDL_GAMEPAD_BUTTON_DPAD_DOWN,SDL_GAMEPAD_BUTTON_RIGHT_STICK})
        check(SDL_SetJoystickVirtualButton(joy,b,true),"set wheel inputs");
    for(auto a:{SDL_GAMEPAD_AXIS_RIGHT_TRIGGER,SDL_GAMEPAD_AXIS_LEFT_TRIGGER,SDL_GAMEPAD_AXIS_RIGHTX})
        check(SDL_SetJoystickVirtualAxis(joy,a,32767),"set trigger");
    auto first=pad.poll(true,.016f);
    check(first.wheel && first.stunt && first.down && first.map && first.aim && first.fire &&
          first.aimView && first.selectorX>.99f && !first.stickSprint,"new Play inputs");
    auto next=pad.poll(true,.016f);
    check(next.wheel && !next.aimView && !next.down && !next.map,"held menu controls");
    auto foot=streetBindings(first,false,true), car=streetBindings(first,true,true);
    check(foot.fire && !foot.sprint && foot.view && !foot.map,"trigger and camera isolation");
    check(car.stunt && !car.shiftUp && car.rear,"R1 handbrake independent of shifts");
    auto press=[&](SDL_GamepadButton b,bool down){
        check(SDL_SetJoystickVirtualButton(joy,b,down),"set face button");
    };
    press(SDL_GAMEPAD_BUTTON_SOUTH,true);
    press(SDL_GAMEPAD_BUTTON_NORTH,true);
    press(SDL_GAMEPAD_BUTTON_EAST,true);
    auto raw=pad.poll(true,.016f);
    foot=streetBindings(raw,false,true);
    car=streetBindings(raw,true,true);
    check(!foot.run && foot.accept && foot.enter && !foot.view && foot.jump,"Cross jump and Triangle");
    check(foot.slide && foot.crouch && car.toggleManual && car.enter,"Circle and manual");
    press(SDL_GAMEPAD_BUTTON_LEFT_STICK,true);
    foot=streetBindings(pad.poll(true,.016f),false,true);
    check(foot.run && foot.leftClick && !foot.jump && !foot.accept && !foot.slide && foot.crouch && !foot.enter,"edge isolation");
    press(SDL_GAMEPAD_BUTTON_WEST,true);
    raw=pad.poll(true,.016f);
    foot=streetBindings(raw,false,true);
    check(foot.reload && !foot.combat && !foot.jump && streetBindings(raw,true,true).shiftUp,"aim chord and shift");
    raw.aim=false;
    foot=streetBindings(raw,false,true);
    check(!foot.reload && !foot.jump && foot.combat && !foot.wave,"Square combat");
    press(SDL_GAMEPAD_BUTTON_DPAD_RIGHT,true);
    raw=pad.poll(true,.016f);
    check(streetBindings(raw,false,false).interact && streetBindings(raw,true,false).light &&
          !streetBindings(raw,true,false).toggleManual,"door and lights");
    for(int hz:{30,60,120,240}){
        StreetGait gait;
        const float step=1.f/hz;
        for(int i=0;i<hz;++i) {
            auto g=gait.update(step,1,!i,!i,false,false);
            check(g.run && !g.sprint,"one L3 click latches running");
        }
        for(int i=0;i<hz;++i){
            auto g=gait.update(step,1,true,!i,false,false);
            if(i>=hz/2) check(g.sprint,"holding L3 sprints");
        }
        check(!gait.update(step,0,false,false,false,false).sprint,"stop clears sprint");
        check(!gait.update(step,1,false,false,false,false).run,"walk by default");
        check(gait.update(step,.83f,false,false,true,false).run,"auto start");
        check(gait.update(step,.72f,false,false,true,false).run,"stick hysteresis");
        check(!gait.update(step,.64f,false,false,true,false).run,"auto release");
        check(!gait.update(step,1,true,true,true,true).run,"walk override");
    }
    std::puts("PASS street pad routing and gait at 30/60/120/240 Hz");
    pad.strength=.5f;
    pad.play(Feedback::Pulse);
    check(motors.low==4000 && motors.high==9500,"fire rumble");
    pad.stop();
    SDL_CloseJoystick(joy);
    SDL_DetachVirtualJoystick(id);
    pad.poll(true,.016f);
    SDL_QuitSubSystem(SDL_INIT_GAMEPAD);
    std::puts("PASS virtual Play inputs and rumble");
}

static void checkStreet() {
    using G=StreetGame;
    G g;
    for(int i=0;i<4;++i){
        G::Input b;
        b.wheel=true;g.navigate(b);
        b.x=float(i==1)-float(i==3);b.y=float(i==2)-float(i==0);g.navigate(b);
        check(g.hover==i,"wheel direction");
        g.navigate({});
        check(!g.paused() && g.slot==i,"equip on release");
    }
    g.tick(.02f,true,false);check(g.blockFire,"release latch");
    g.tick(.02f,false,false);check(!g.blockFire,"armed");
    g.tick(.016f,true,false);g.tick(.016f,false,false);check(g.queuedTap>0,"buffer a short tap");
    g.observe(1,0,0,0,false,false,.02f);check(!g.queuedTap && g.ammo[3]==11,"one confirmed shot");
    g.tick(.01f,false,true);check(g.reload>0,"start reload");
    for(int n=0;n<130;n++)g.tick(.01f,false,false);
    check(g.ammo[3]==12 && !g.reload,"reload complete");
    g.observe(1,0,5,0,true,false,.02f);g.observe(1,0,0,0,false,false,.02f);
    check(std::abs(g.health-73.6f)<.001f,"5 m fall");
    g.observe(1,0,0,0,false,true,.02f);g.observe(1,0,0,0,false,true,.02f);
    check(std::abs(g.health-48.6f)<.001f,"knockdown counted once");
    g.navigate({.pause=true});g.navigate({.down=true});g.navigate({.accept=true});
    check(g.screen==G::Map,"pause map");
    g.navigate({.up=true});g.navigate({.accept=true});
    check(g.objective==2 && !g.paused(),"wrap and confirm");
    g.navigate({.pause=true});g.navigate({.up=true});
    check(g.navigate({.accept=true}),"return to studio");
    std::puts("PASS Play controls");
}

// Render the actual ImGui triangle stream against a private scene capture for inspection.
// The game's PNG export is the render target immediately before the UI overlay.
static void proof(int which,unsigned char* atlas,int aw,int ah){
    int w=768,h=576;
    std::vector<unsigned char> pixels(w*h*3,100);
    if(auto* file=std::fopen("out/street-background.rgb","rb")){
        check(std::fread(pixels.data(),1,pixels.size(),file)==pixels.size(),"RGB size");
        std::fclose(file);
    }
    auto* draw=ImGui::GetDrawData();
    for(int n=0;n<draw->CmdListsCount;n++){
        const auto& l=*draw->CmdLists[n];
        for(auto& cmd:l.CmdBuffer)for(unsigned i=0;i<cmd.ElemCount;i+=3){
            auto vert=[&](int k){return l.VtxBuffer[cmd.VtxOffset+l.IdxBuffer[cmd.IdxOffset+i+k]];};
            auto a=vert(0),b=vert(1),c=vert(2);
            auto edge=[](ImVec2 p,ImVec2 q,ImVec2 r){return (q.x-p.x)*(r.y-p.y)-(q.y-p.y)*(r.x-p.x);};
            float area=edge(a.pos,b.pos,c.pos);
            if(std::abs(area)<.001f)continue;
            int x0=int(std::max(cmd.ClipRect.x,std::min({a.pos.x,b.pos.x,c.pos.x})));
            int x1=int(std::min(cmd.ClipRect.z,std::max({a.pos.x,b.pos.x,c.pos.x})+1));
            int y0=int(std::max(cmd.ClipRect.y,std::min({a.pos.y,b.pos.y,c.pos.y})));
            int y1=int(std::min(cmd.ClipRect.w,std::max({a.pos.y,b.pos.y,c.pos.y})+1));
            for(int y=std::max(0,y0);y<std::min(h,y1);y++)for(int x=std::max(0,x0);x<std::min(w,x1);x++){
                ImVec2 p{x+.5f,y+.5f};
                float u=edge(b.pos,c.pos,p)/area,v=edge(c.pos,a.pos,p)/area,t=1-u-v;
                if(std::min({u,v,t})<-.0001f)continue;
                int ax=std::clamp(int((a.uv.x*u+b.uv.x*v+c.uv.x*t)*aw),0,aw-1);
                int ay=std::clamp(int((a.uv.y*u+b.uv.y*v+c.uv.y*t)*ah),0,ah-1);
                auto channel=[&](int j){return ((a.col>>j)&255)*u+((b.col>>j)&255)*v+((c.col>>j)&255)*t;};
                float alpha=channel(24)*atlas[ay*aw+ax]/65025;
                for(int k=0;k<3;k++){
                    auto& dest=pixels[(y*w+x)*3+k];
                    dest=(unsigned char)std::clamp(channel(k*8)*alpha+dest*(1-alpha),0.f,255.f);
                }
            }
        }
    }
    char name[80];std::snprintf(name,sizeof name,"out/street-%d.ppm",which);
    auto* fp=std::fopen(name,"wb");check(fp!=nullptr,"open proof");
    std::fprintf(fp,"P6\n768 576\n255\n");std::fwrite(pixels.data(),1,pixels.size(),fp);std::fclose(fp);
}
static void checkStreetFooting() {
    // Independent samples of the road surface at XZ (90.51, 31.80).
    struct Ground { bool hit; float distance; glm::vec3 normal,point; };
    auto sample=[](int valid,float step,float groove,float slope,int& rays) {
        rays=0;
        float depth[]={groove,.4881f,.4854f,.4869f,.4861f+step};
        return aether::StreetGame::flipSupport(glm::vec3(0),.68f,[&](glm::vec3 p,float range){
            const int i=rays++;
            const float y=i?1.f:slope;
            return Ground{i<=valid && depth[i]<=range,depth[i],{0,y,0},p-glm::vec3(0,depth[i],0)};
        });
    };
    int rays=0;
    auto h=sample(4,0,.4977f,.677f,rays);
    check(h.hit && rays==5 && std::abs(h.point.y+.486625f)<1e-5f,"crack footprint");
    check(sample(3,0,.4977f,.677f,rays).hit,"three stable points");
    check(!sample(2,0,.4977f,.677f,rays).hit,"ledge");
    check(!sample(4,.12f,.4977f,.677f,rays).hit,"split levels");
    check(!sample(4,0,.62f,.677f,rays).hit,"deep depression");
    check(sample(4,0,.4977f,.95f,rays).hit && rays==1,"flat fast path");
    std::puts("PASS cracked street, ledge, height changes and flat support");
}

static void checkSourceFracture(){
    auto world=std::make_unique<Scene>();
    world->clear();
    PhysicsWorld physics;
    DestructionSystem destruction;
    destruction.ensurePools(*world);
    VehicleManager cars;
    cars.spawnIslaVistaVehicles(*world,physics);
    check(cars.vehicles().size()==4,"load all vehicle assets");
    auto& reg=world->registry();
    cars.startTraffic(*world,physics);
    cars.startTraffic(*world,physics);
    check(cars.vehicles().size()==6 && cars.vehicles()[4].trafficDir==1 &&
          cars.vehicles()[5].trafficDir==-1,"traffic spawns once");
    auto& car=cars.vehicles().front();
    check(!car.glassWindshieldGroup.entries.empty(),"windshield group populated");
    const auto source=car.glassWindshieldGroup.entries.front().entity;
    // Exercise the same imported mesh as a standalone window, including reset.
    auto window=reg.create();
    const auto original=reg.get<MeshRenderer>(source);
    auto tf=reg.get<Transform>(source);
    tf.position.y+=10;
    reg.emplace<MeshRenderer>(window,original);
    reg.emplace<Transform>(window,tf);
    const auto& mesh=world->meshes().at(original.meshId);
    const auto at=glm::vec3(tf.matrix()*glm::vec4(mesh.positionAt(0),1));
    check(destruction.fractureEntity(*world,window,at,{0,0,2}),"source partition");
    check(!reg.get<MeshRenderer>(window).visible,"remove source once");
    check(!destruction.fractureEntity(*world,window,at,{0,0,2}),"duplicate impact rejected");
    auto parts=[&](){
        int count=0; float sumY=0;
        for(auto e:reg.view<VisualEffect>()){
            auto mr=reg.get<MeshRenderer>(e);
            if(mr.materialId!=original.materialId || !world->meshes()[mr.meshId].dynamic) continue;
            ++count;
            const auto& t=reg.get<Transform>(e);
            sumY+=t.position.y;
            check(std::isfinite(glm::length(t.position)) && std::abs(glm::length(t.rotation)-1)<.001f,"finite fracture pose");
        }
        return std::pair{count,sumY};
    };
    auto [n,y]=parts();
    check(n>=2,"source material assigned to actual cut meshes");
    for(int i=0;i<30;++i) destruction.step(*world,physics,1.f/60);
    auto [m,after]=parts();
    check(m==n && after<y-.9f*n,"independent gravity on detached pieces");
    destruction.reset(*world);
    check(reg.get<MeshRenderer>(window).visible,"restore source on reset");
    // An analytic two-triangle collision fixture far from the imported cars.
    MeshData sheet;
    sheet.name="unit test plaster wall";
    for(auto p:{glm::vec3(-2,-1,0),glm::vec3(2,-1,0),glm::vec3(2,1,0),glm::vec3(-2,1,0)}){
        VertexGPU x{};x.position=p;x.normal={0,0,1};sheet.vertices.push_back(x);
    }
    sheet.indices={0,1,2,0,2,3};
    computeBounds(sheet);
    Entity wall=reg.create();
    MeshRenderer mr{};
    mr.meshId=world->addMesh(std::move(sheet));
    mr.materialId=0;
    mr.castShadows=mr.visible=mr.primaryVisible=true;
    reg.emplace<MeshRenderer>(wall,mr);
    Transform pose{};
    pose.position={0,50,0};
    reg.emplace<Transform>(wall,pose);
    world->bumpTopologyVersion();
    auto solid=[&](float x){
        auto h=physics.raycast(*world,{x,50.01f,1},{0,0,-1},2,true);
        return h.hit && h.entity==wall;
    };
    check(solid(-.6f) && solid(.6f),"uncut wall");
    for(float x:{-.6f,.6f}){
        check(destruction.damageSurface(*world,wall,{x,50,0},{0,0,1},{0,0,-1}),"queue wall cut");
        destruction.finishDamage(*world);
        check(!solid(x) && solid(0) && solid(1.55f),"cut BVH and intact span");
    }
    check(!solid(-.6f),"second cut preserves first");
    auto dir=std::filesystem::absolute("out/structure-save-fixture");
    check(!_putenv_s("LOCALAPPDATA",dir.string().c_str()) && !_putenv_s("CYBRVYBE_LIVE_CHECK",""),"private save path");
    check(destruction.saveLayout(*world),"write cuts");
    destruction.reset(*world);
    check(solid(-.6f) && solid(.6f),"undo cuts");
    destruction.beginLayout(*world);
    check(!solid(-.6f) && !solid(.6f) && solid(0),"replayed collision");
    destruction.reset(*world);
    // A narrow separate member resting on the sheet must fall, a second
    // member away from the removed patch must remain attached.
    auto platform=[&](float x,float y,float scale){
        auto e=reg.create();
        reg.emplace<MeshRenderer>(e,mr);
        Transform t{};
        t.position={x,y,0};
        t.rotation=glm::angleAxis(-1.57079633f,glm::vec3(1,0,0));
        t.scale=glm::vec3(scale);
        reg.emplace<Transform>(e,t);
        return e;
    };
    auto base=platform(0,55,1);
    platform(0,54,1);
    auto load=platform(0,55.012f,.075f);
    auto safe=platform(.9f,55.012f,.04f);
    world->bumpTopologyVersion();
    check(destruction.damageSurface(*world,base,{0,55,0},{0,1,0},{0,-1,0},2),"remove bearing patch");
    destruction.finishDamage(*world);
    for(int i=0;i<5;++i) destruction.step(*world,physics,1.f/60);
    check(!reg.get<MeshRenderer>(load).visible && reg.get<MeshRenderer>(safe).visible,"local support cascade");
    for(int i=0;i<400;++i) destruction.step(*world,physics,1.f/120);
    check(destruction.saveLayout(*world),"save rubble");
    street_save::Layout layout;
    std::ifstream data(street_save::path());
    check(street_save::read(data,layout),"rubble format");
    auto item=layout.lower_bound("rubble/");
    if(item==layout.end() || !item->first.starts_with("rubble/")){
        for(auto e:reg.view<VisualEffect>()){
            auto& x=reg.get<Transform>(e);
            if(x.scale.x>.95f) std::printf("fall %.4f %.4f %.4f\n",x.position.x,x.position.y,x.position.z);
        }
    }
    check(item!=layout.end() && item->first.starts_with("rubble/"),"settled surfaces saved");
    destruction.reset(*world);
    destruction.beginLayout(*world);
    check(!reg.get<MeshRenderer>(load).visible,"member collapse restored");
    int restored=0;
    for(auto e:reg.view<VisualEffect>()) if(reg.get<Transform>(e).position.y>53.f) ++restored;
    check(restored>0,"rubble restored");
    destruction.reset(*world);
    check(reg.get<MeshRenderer>(load).visible,"collapse reset");
    std::puts("PASS local cuts, BVH revision, reset and private layout round trip");
    std::printf("PASS vehicle import, real windshield partition, gravity and reset (%d pieces)\n",n);
}

static void checkCoast(){
    using namespace aether::isla_vista;
    auto scene=std::make_unique<Scene>();
    scene->clear();
    RendererSettings settings{};
    CoastalCycle weather;
    auto sun=scene->environment().sunIntensity;
    for(int i=0;i<1800;++i) weather.tick(*scene,settings,true,.1f,{0,0,0},false);
    check(settings.rainIntensity>.7f && settings.rainWetness>.7f && scene->environment().sunIntensity<sun*.25f,"storm and water retention");
    weather.tick(*scene,settings,true,0,{0,0,0},false);
    check(std::abs(weather.time-180.f)<.01f,"pause");
    for(int i=0;i<1800;++i) weather.tick(*scene,settings,true,.1f,{0,0,0},false);
    check(settings.rainIntensity<.01f && settings.rainWetness<.32f,"drying");
    weather.tick(*scene,settings,false,0,{},false);
    check(scene->environment().sunIntensity==sun && settings.rainWetness==0,"editor lighting restore");
    for(float t:{0.f,3.f,9.f}){
        glm::vec3 p(2,-11,6);
        auto v=swell(p,t,.73f);
        auto slope=[&](glm::vec3 offset){return (swell(p+offset,t,.73f).height-swell(p-offset,t,.73f).height)/.02f;};
        check(std::abs(v.dx-slope({.01f,0,0}))<.0001f && std::abs(v.dz-slope({0,0,.01f}))<.0001f,"ocean gradient");
    }
    Breeze patch{};
    patch.kind=Breeze::Grass;patch.frequency=14;patch.lever={0,.1f,0};
    brush={{-.22f,0,0},{2,0,0},.67f};
    for(int i=0;i<60;++i) advance(patch,i/60.f,1.f/60,0);
    check(patch.bend.x>.1f,"grass contact");
    brush={};
    for(int i=0;i<120;++i) advance(patch,i/60.f,1.f/60,0);
    check(glm::length(patch.bend)<1e-4f,"grass recovery");
    std::puts("PASS storm, drying, restore, swell normals and grass contact");
    aether::isla_vista::load(*scene);
    int sliders=0,members=0,seats=0;
    auto& reg=scene->registry();
    for(auto& d:scene->interactiveDoors()) if(d.label.starts_with("Wardrobe ")){
        ++sliders;
        check(d.prop.entries.size()==2 && d.kind==Scene::DoorKind::Sliding,"wardrobe components");
        d.target01=1;
    }
    int drawers=0;
    for(auto& d:scene->interactiveDoors()) if(d.label.starts_with("Media drawer ")){
        check(d.prop.entries.size()==2,"drawer shell and pull");
        ++drawers;
        d.target01=1;
    }
    check(drawers==3,"three media drawers");
    for(int i=0;i<240;++i) scene->updateInteractiveDoors(1.f/60);
    for(auto& d:scene->interactiveDoors()) if(d.label.starts_with("Wardrobe ") || d.label.starts_with("Media drawer "))
        check(d.open01>.98f && glm::distance(d.interactAnchorWorld,d.pivotWorld+d.slideDeltaWorld+d.interactAnchorLocal)<.02f,"sliding anchor");
    for(auto e:reg.view<MeshRenderer>()){
        auto& mr=reg.get<MeshRenderer>(e);
        if(mr.meshId>=scene->meshes().size()) continue;
        auto& m=scene->meshes()[mr.meshId];
        members+=m.name.find("_member")!=std::string::npos;
        seats+=m.name.starts_with("IV2_Move_Chair");
    }
    weather.tick(*scene,settings,true,.05f,{100,-11,140},false);
    std::printf("authored members %d chairs %d sliders %d ocean meshes %zu\n",members,seats,sliders,weather.ocean.size());
    check(members>12 && seats==4 && sliders==4 && !weather.ocean.empty(),"asset bindings");
    weather.tick(*scene,settings,true,.05f,{100.2f,-11,140},false);
    check(weather.cursor==1,"wake event");
    weather.tick(*scene,settings,false,0,{},false);
    DestructionSystem furniture;
    PhysicsWorld physics;
    furniture.ensurePools(*scene);
    furniture.beginLayout(*scene);
    glm::vec3 feet(83.23f,-.25f,8.06f);
    bool moved=false;
    for(auto e:reg.view<MeshRenderer>()){
        auto mr=reg.get<MeshRenderer>(e);
        if(mr.meshId>=scene->meshes().size()) continue;
        const auto& mesh=scene->meshes()[mr.meshId];
        if(!mesh.name.starts_with("IV2_Move_Chair")) continue;
        auto center=.5f*(mesh.aabbMin+mesh.aabbMax);
        feet=center+glm::vec3(.01f,-.42f,center.z<9.65f?-1.f:1.f);
        auto look=glm::normalize(center-feet-glm::vec3(0,1.12f,0));
        if(!furniture.furniture(*scene,physics,feet,look,true,.016f)) continue;
        for(int i=0;i<12;++i) furniture.step(*scene,physics,1.f/60);
        if(glm::length(reg.get<Transform>(e).position)>.005f) {moved=true; break;}
    }
    check(moved,"chair interaction");
    furniture.reset(*scene);
    StreetProps props; props.bind(*scene);
    int counts[4]={};
    for(auto& i:props.items) ++counts[i.kind];
    std::printf("Street targets %d seats %d loose %d faucets %d screens\n",counts[0],counts[1],counts[2],counts[3]);
    check(counts[0] && counts[1]>=3 && counts[2] && counts[3],"interior targets");
    CharacterInput ci{};
    std::string prompt;
    for(auto& i:props.items) if(i.kind==StreetProps::Object){
        ci.wavePressed=true;
        auto feet=i.home.position+i.center-glm::vec3(0,.62f,0);
        props.interact(*scene,physics,feet,{0,-1,0},ci,false,true,.016f,prompt);
        if(props.held<0) continue;
        ci.wavePressed=false;
        props.interact(*scene,physics,feet,{1,0,0},ci,true,true,.016f,prompt);
        break;
    }
    check(props.held==-1 && !props.flight.empty(),"pickup and throw");
    for(auto kind:{StreetProps::Seat,StreetProps::Tap,StreetProps::Screen}){
        bool used=false;
        for(auto& item:props.items) if(item.kind==kind){
            auto& draw=reg.get<MeshRenderer>(item.e);
            for(auto approach:{glm::vec3(-.64f,.22f,0),glm::vec3(.64f,.22f,0),glm::vec3(0,.6f,0)}){
                auto target=item.home.position+item.center;
                if(kind==StreetProps::Tap) target.y+=.19f;
                ci={}; ci.wavePressed=true; ci.crouchHeld=kind==StreetProps::Seat;
                auto feet=target+approach-glm::vec3(0,1.25f,0);
                props.interact(*scene,physics,feet,-glm::normalize(approach),ci,false,true,.016f,prompt);
                if(props.sitting>=0){
                    for(int j=0;j<45;++j) props.pose(*scene,physics,feet,{0,0,1},ci,.016f);
                    used=ci.actionPhase01>.98f && ci.hasInteractTarget;
                    props.sitting=-1;
                }else if(kind==StreetProps::Tap) used=draw.visible;
                else if(kind==StreetProps::Screen) used=draw.materialId==props.lit;
                if(used) break;
            }
            if(used) break;
        }
        std::printf("Interaction kind %d success %d\n",int(kind),int(used));
        check(used,"sit and operate tap and TV");
    }
    props.reset(*scene);
    StreetLife life;
    auto player=scene->spawnPlayableCharacter({88,.2f,31});
    life.start(*scene,physics,player);
    auto n=scene->meshes().size();
    life.show(*scene,false); life.start(*scene,physics,player);
    std::printf("Spawned %zu residents\n",life.residents.size());
    check(life.residents.size()==8 && n==scene->meshes().size(),"resident setup and reuse");
    VehicleManager traffic;
    for (auto& resident : life.residents) {
        int rigidParts=0;
        auto& registry=scene->registry();
        for (auto e:registry.view<AnimatedNode>()) {
            const auto& node=registry.get<AnimatedNode>(e);
            if (node.skeletonId!=resident.id) continue;
            check(node.playing && registry.get<MeshRenderer>(e).visible,"resident rigid attachment visibility");
            ++rigidParts;
        }
        check(rigidParts==11,"all eleven resident face attachments");
    }
    auto start=life.residents.front().pos;
    for(int i=0;i<45;i++) life.tick(*scene,physics,traffic,glm::vec3(0),1.f/60);
    check(traffic.walkers.size()==8 && glm::distance(start,traffic.walkers.front())>.12f,"resident walk and support");
    check(scene->stepAnimations(.016f),"resident animations");
    auto pivot=life.residents.front().pos+glm::vec3(0,1,0);
    float blocked=.5f;
    check(!life.contact(pivot-glm::vec3(0,0,1),{0,0,1},blocked) && blocked==.5f,"resident behind obstacle");
    float clear=2.f;
    check(life.contact(pivot-glm::vec3(0,0,1),{0,0,1},clear) &&
          std::abs(clear-(1.f-.245f*life.residents.front().scale))<.001f,"nearest resident contact");
    auto id=life.residents.front().id;
    for(int tick=0;tick<5;++tick){
        life.tick(*scene,physics,traffic,glm::vec3(0),1.f/60);
        scene->stepAnimations(1.f/60);
    }
    check(scene->skeletons()[id].startleRadians.x>.40f && life.residents.front().speed==0,"resident startle and stop");
    for(int tick=0;tick<30;++tick)life.tick(*scene,physics,traffic,glm::vec3(0),1.f/60);
    check(scene->skeletons()[id].startleRadians==glm::vec2(0) && life.residents.front().alarm>0,"resident recovery");
    std::puts("PASS resident visibility, occlusion, contact, animation and recovery");
    life.alert(start);
    check(life.residents.front().alarm>0 && life.residents.back().alarm==0,"local alarm radius");
    auto mixer=std::make_unique<WeaponAudioEngine>();
    traffic.spawnIslaVistaVehicles(*scene,physics);
    traffic.startTraffic(*scene,physics);
    PhysicalCamera camera{};
    glm::vec3 observer(0);
    float yaw=0;
    bool parked[2]={},left[2]={};
    traffic.walkers.push_back({51,-.4f,25});
    // Two seven-stop, 380 m routes including parking and dwell time.
    for(int frame=0;frame<180*30;++frame){
        if(frame==30){
            auto& v=traffic.vehicles()[4];
            check(v.range=='P' && std::abs(v.x-48)<.15f,"yield to pedestrian");
            traffic.walkers.pop_back();
        }
        traffic.update(*scene,physics,*mixer,nullptr,VehicleInput{},camera,observer,yaw,false,0,0,1.f/30);
        for(int i=0;i<2;i++){
            auto& car=traffic.vehicles()[4+i];
            if(frame%150==0) std::printf("Route %d s %d x %.2f z %.2f speed %.2f yaw %.2f damage %.3f %c\n",i,frame/30,car.x,car.z,car.vz,car.yaw,car.damage01,car.range);
            if(car.range=='P' && std::abs(car.x-(i?393:62))<2) parked[i]=true;
            if(parked[i] && car.stopIndex && car.vz>1) left[i]=true;
        }
    }
    for(int i=0;i<2;i++){
        auto& v=traffic.vehicles()[4+i];
        check(v.damage01==0 && v.stopIndex==6 && v.range=='P' && std::abs(v.x-(i?49:430))<2,"finish route undamaged");
    }
    check(parked[0] && parked[1] && left[0] && left[1],"curb stop and restart both ways");
    for(auto name:{"supra","rav4","willys"}){
        engine_audio::Bank bank;
        bank.load(std::filesystem::path("assets/audio/engines")/(std::string(name)+".iva"));
        check(bank.ready,"engine bank");
        for(auto& pair:bank.samples) for(auto& cycle:pair){
            double energy=0;
            for(float x:cycle) energy+=x*x;
            check(energy>.01 && energy<=cycle.size(),"finite engine energy");
        }
    }
    std::puts("PASS movable chairs, authored interior, sliding cabinets, water and wake");
}

int main(){
    std::setvbuf(stdout,nullptr,_IONBF,0);
    {
        aether::StreetTime timer;
        double sum=timer.consume(.143);
        for(int i=0;i<100;i++)sum+=timer.consume(.01);
        check(std::abs(sum-1.143)<1.e-6 && timer.pending==0,"simulation time recovery");
        check(timer.consume(.45)<=.05f && timer.pending==0,"no catch-up after pause");
        for(int i=0;i<120;++i)check(timer.consume(.143)<=.05f && timer.pending<=.2,"bounded slow host");
        std::puts("PASS shared clock and bounded backlog");
    }
    checkSourceFracture();
    checkCoast();
    checkStreetFooting();
    checkController();checkStreetPad();checkStreet();
    ImGui::CreateContext();
    auto& io=ImGui::GetIO();io.IniFilename=nullptr;io.DisplaySize={768,576};
    studio::setup();
    int aw,ah;unsigned char* atlas;io.Fonts->GetTexDataAsAlpha8(&atlas,&aw,&ah);
    auto ctl=std::make_unique<GameplayController>();
    ctl->character.position={88.94f,.2f,31.61f};
    PhysicalCamera cam;cam.position={88.94f,2.17f,34.f};cam.yawDeg=-90;cam.updateBasis(768,576);
    for(int i=0;i<5;i++){
        ctl->game.screen=StreetGame::Screen(i);
        ctl->game.hover=1; ctl->game.slot=1;
        for(int j=0;j<2;j++){
            ImGui::NewFrame();
            street_hud::draw(*ctl,cam,true,48.f,false);
            ImGui::Render();
            check(ImGui::GetDrawData()->TotalVtxCount>100,"draw output");
        }
        proof(i,atlas,aw,ah);
    }
    ctl->game.screen=StreetGame::Play;
    ctl->vehicles.vehicles().emplace_back();
    auto& vehicle=ctl->vehicles.vehicles().back();
    vehicle.profile.displayName="Test car";
    float yaw=0;
    check(ctl->vehicles.enterVehicleByIndex(0,ctl->character.position,yaw,ctl->character.weaponAudio(),true),"seat driver");
    for(int i=0;i<2;++i){
        ImGui::NewFrame();
        street_hud::draw(*ctl,cam,i!=0,0,false);
        ImGui::Render();
        check(ImGui::GetDrawData()->TotalVtxCount>500,"persistent driving controls");
        proof(5+i,atlas,aw,ah);
    }
    ImGui::DestroyContext();
    std::puts("PASS HUD and menu draw lists");
}
