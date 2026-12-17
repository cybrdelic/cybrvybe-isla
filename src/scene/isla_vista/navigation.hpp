#pragma once
#ifdef _WIN32
#include "core/engine_config.hpp"
#include "scene/isla_vista/handoff.hpp"
#include <atomic>
#include <thread>
#include <memory>
#include <stdexcept>
#include <algorithm>
#include <cmath>
#include <glm/gtc/packing.hpp>

namespace aether::isla_vista::navigation {
struct Vertex { float p[3]; signed char n[4]; unsigned char tint[4]; unsigned uv; };
struct Header { char magic[8]; unsigned vertices, layers, indices, stride; uint64_t exportTime; };
static_assert(sizeof(Vertex)==24 && sizeof(Header)==32);

// Depth-tested software rasterization of the authored navigation LOD. Keeps
// camera input and presentation off both the Vulkan and DXGI driver queues.
struct Raster {
    struct P { float x,y,z; };
    struct Shade { float u,v,r,g,b; };
    struct Mapping {
        void* data=nullptr;
        ~Mapping(){if(data)UnmapViewOfFile(data);}
    } map;
    HWND window{};
    UINT vertexCount=0,count=0,w=0,h=0;
    const Vertex* vertices=nullptr;
    const unsigned* indices=nullptr;
    const unsigned char* pixels=nullptr;
    std::vector<unsigned char> mip[3];
    std::vector<P> projected;
    std::vector<Shade> shade;
    std::vector<float> depth;
    std::vector<unsigned> color;
    static constexpr int side=256, shadowSize=1536;
    static constexpr glm::vec3 sun{.257f,.784f,.565f};
    unsigned char curve[2048]{};
    void init(HWND wnd,UINT width,UINT height,const fs::path& file) {
        window=wnd;
        float scale=std::min(1.f,960.f/std::max(width,height));
        w=std::max(1u,UINT(width*scale));h=std::max(1u,UINT(height*scale));
        HANDLE f=CreateFileW(file.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_DELETE,nullptr,OPEN_EXISTING,FILE_FLAG_SEQUENTIAL_SCAN,nullptr);
        if(f==INVALID_HANDLE_VALUE)throw std::runtime_error("Cannot read navigation cache");
        LARGE_INTEGER bytesOnDisk{};
        GetFileSizeEx(f,&bytesOnDisk);
        HANDLE mapping=CreateFileMappingW(f,nullptr,PAGE_READONLY,0,0,nullptr);
        CloseHandle(f);
        if(mapping){
            map.data=MapViewOfFile(mapping,FILE_MAP_READ,0,0,0);
            CloseHandle(mapping);
        }
        if(!map.data||bytesOnDisk.QuadPart<sizeof(Header))throw std::runtime_error("No navigation cache data");
        Header hdr{};memcpy(&hdr,map.data,sizeof(hdr));
        if(memcmp(hdr.magic,"IVNAV002",8)||hdr.stride!=sizeof(Vertex)||!hdr.layers||hdr.layers>256||
           !hdr.vertices||hdr.vertices>8000000||!hdr.indices||hdr.indices%3||hdr.indices>30000000)
            throw std::runtime_error("Invalid navigation cache");
        vertexCount=hdr.vertices;count=hdr.indices;
        if(bytesOnDisk.QuadPart!=sizeof(Header)+vertexCount*sizeof(Vertex)+count*4+side*side*4*hdr.layers)
            throw std::runtime_error("Incomplete navigation cache");
        vertices=reinterpret_cast<const Vertex*>(static_cast<const Header*>(map.data)+1);
        indices=reinterpret_cast<const unsigned*>(vertices+vertexCount);
        pixels=reinterpret_cast<const unsigned char*>(indices+count);
        for(UINT i=0;i<count;i++) if(indices[i]>=vertexCount)throw std::runtime_error("Invalid navigation index");
        for(UINT i=0;i<vertexCount;i++) if(vertices[i].tint[3]>=hdr.layers)throw std::runtime_error("Invalid texture");
        // Box-filter distant texture footprints once, keeping full-resolution
        // samples for close surfaces. Each source layer is 256 square.
        for(int level=0;level<3;level++){
            const unsigned char* src=level?mip[level-1].data():pixels;
            const int n=side>>(level+1);
            mip[level].resize(hdr.layers*n*n*4);
            for(int y=0;y<int(hdr.layers)*n;y++)for(int x=0;x<n;x++) {
                auto p=src+(4*y*n+x*2)*4;
                for(int k=0;k<3;k++)
                    mip[level][(y*n+x)*4+k]=(p[k]+p[k+4]+p[k+n*8]+p[k+n*8+4]+2)/4;
            }
        }
        for(int i=0;i<2048;i++){
            float x=i*(1.f/512);
            float mapped=(x*(2.51f*x+.03f))/(x*(2.43f*x+.59f)+.14f);
            curve[i]=(unsigned char)(255*std::sqrt(std::min(mapped,1.f)));
        }
        projected.resize(vertexCount);shade.resize(vertexCount);
        color.resize(w*h);
        depth.resize(shadowSize*shadowSize);
        // Orthographic sun depth from the same geometry, reused for every orbit.
        auto mid=glm::vec3(90,2,20);
        auto light=glm::ortho(-35.f,35.f,-35.f,35.f,.1f,160.f)*glm::lookAt(mid+sun*75.f,mid,glm::vec3(0,1,0));
        for(UINT i=0;i<vertexCount;++i){
            auto p=vertices[i].p;
            auto v=light*glm::vec4(p[0],p[1],p[2],1);
            projected[i]={(v.x+1)*(.5f*shadowSize),(1-v.y)*(.5f*shadowSize),1-v.z};
        }
        triangles<true>(shadowSize,shadowSize);
        for(UINT i=0;i<vertexCount;++i){
            auto p=projected[i];
            const auto& v=vertices[i];
            auto n=glm::vec3(v.n[0],v.n[1],v.n[2])/127.f;
            float s=glm::dot(n,sun);
            if(n.y<-.8f) s=-s;
            if(p.x>=0&&p.x<shadowSize&&p.y>=0&&p.y<shadowSize &&
                depth[int(p.y)*shadowSize+int(p.x)]>p.z+.0006f) s=0;
            s=std::max(0.f,s);
            auto lightColor=glm::vec3(.34f,.38f,.45f)+glm::vec3(2.55f,2.16f,1.79f)*s;
            auto tint=glm::vec3(v.tint[0],v.tint[1],v.tint[2])/255.f;
            tint*=tint*lightColor*(512.f/(255*255));
            auto uv=glm::unpackHalf2x16(v.uv)*float(side);
            shade[i]={uv.x,uv.y,tint.x,tint.y,tint.z};
        }
        depth.resize(w*h);
    }
    template<bool shadow>
    void triangles(int width,int height) {
        for(UINT j=0;j<count;j+=3){
            unsigned ia=indices[j],ib=indices[j+1],ic=indices[j+2];
            auto a=projected[ia],b=projected[ib],c=projected[ic];
            if(a.z<=0||b.z<=0||c.z<=0)continue;
            float l=std::min({a.x,b.x,c.x}),r=std::max({a.x,b.x,c.x});
            float t=std::min({a.y,b.y,c.y}),d=std::max({a.y,b.y,c.y});
            if(r<0||l>=width||d<0||t>=height)continue;
            int x0=int(std::max(0.f,l)),x1=int(std::min(float(width-1),r));
            int y0=int(std::max(0.f,t)),y1=int(std::min(float(height-1),d));
            float bx=b.x-a.x,by=b.y-a.y,cx=c.x-a.x,cy=c.y-a.y;
            float det=bx*cy-by*cx;
            if(std::abs(det)<.035f)continue;
            float inv=1.f/det;
            int level=0;
            if constexpr(!shadow){
                const auto &sa=shade[ia],&sb=shade[ib],&sc=shade[ic];
                float density=std::abs(((sb.u-sa.u)*(sc.v-sa.v)-(sb.v-sa.v)*(sc.u-sa.u))*inv);
                level=density>32?3:density>8?2:density>2?1:0;
            }
            for(int y=y0;y<=y1;y++) {
                float dy=y+.5f-a.y,dx=x0+.5f-a.x;
                float u=(dx*cy-dy*cx)*inv,v=(dy*bx-dx*by)*inv;
                for(int x=x0;x<=x1;x++,u+=cy*inv,v-=by*inv){
                    float wa=1.f-u-v;
                    if(u<0||v<0||wa<0)continue;
                    int k=y*width+x;
                    float z=wa*a.z+u*b.z+v*c.z;
                    if(z<=depth[k])continue;
                    depth[k]=z;
                    if constexpr(!shadow) {
                        float A=wa*a.z/z,B=u*b.z/z,C=1-A-B;
                        const auto &sa=shade[ia],&sb=shade[ib],&sc=shade[ic];
                        auto lerp=[&](float Shade::*p){return A*(sa.*p)+B*(sb.*p)+C*(sc.*p);};
                        int tx=int(lerp(&Shade::u))&255,ty=int(lerp(&Shade::v))&255;
                        int size=side>>level;
                        auto data=level?mip[level-1].data():pixels;
                        auto tex=data+4*((vertices[ia].tint[3]*size+(ty>>level))*size+(tx>>level));
                        auto channel=[&](unsigned value,float light){
                            return unsigned(curve[std::clamp(int(value*value*light),0,2047)]);
                        };
                        color[k]=(channel(tex[0],lerp(&Shade::r))<<16)|
                            (channel(tex[1],lerp(&Shade::g))<<8)|channel(tex[2],lerp(&Shade::b));
                    }
                }
            }
        }
    }
    void present(){
        BITMAPINFO info{};
        auto& b=info.bmiHeader;
        b.biSize=sizeof(b);b.biWidth=w;b.biHeight=-LONG(h);b.biPlanes=1;b.biBitCount=32;
        auto dc=GetDC(window);
        RECT r{};GetClientRect(window,&r);
        StretchDIBits(dc,0,0,r.right,r.bottom,0,0,w,h,color.data(),&info,DIB_RGB_COLORS,SRCCOPY);
        ReleaseDC(window,dc);
    }
    void draw(const PhysicalCamera& cam,UINT,UINT,bool){
        auto vp=cam.projMatrix()*cam.viewMatrix();
        for(UINT i=0;i<vertexCount;++i){
            auto p=vertices[i].p;
            auto v=vp*glm::vec4(p[0],p[1],p[2],1);
            float z=v.w>.05f?1.f/v.w:0.f;
            projected[i]={(v.x*z+1)*(.5f*w),(v.y*z+1)*(.5f*h),z};
        }
        std::fill(depth.begin(),depth.end(),0.f);
        for(UINT y=0;y<h;++y){
            unsigned g=unsigned(65*float(y)/h);
            std::fill_n(color.data()+y*w,w,0x6394c4+g*0x010100+(g>>1));
        }
        triangles<false>(w,h);
        present();
#ifdef IV_DRAW_CHECK
        static int frame=0;
        if(frame==1||frame==5||frame==12){
            auto path="out/navigation-"+std::to_string(frame)+".png";
            std::vector<unsigned char> rgb(3*w*h);
            for(UINT i=0;i<w*h;++i) for(int k=0;k<3;k++)rgb[i*3+k]=static_cast<unsigned char>(color[i]>>(16-8*k));
            stbi_write_png(path.c_str(),w,h,3,rgb.data(),w*3);
        }
        ++frame;
#endif
    }
};
class View {
    using Clock = std::chrono::steady_clock;
    PhysicalCamera camera;
    std::unique_ptr<Raster> raster;
    std::thread worker;
    std::atomic<bool> stopping{false};
    bool moved=false,play=false;
    int width=0,height=0;
    RECT placement{};
    bool dragging=false,pan=false,dirty=true;
    int mx=0,my=0;

    static LRESULT CALLBACK handle(HWND wnd,UINT msg,WPARAM wp,LPARAM lp){
        auto self=reinterpret_cast<View*>(GetWindowLongPtrW(wnd,GWLP_USERDATA));
        if(!self) return DefWindowProcW(wnd,msg,wp,lp);
        auto& cam=self->camera;
        int x=short(LOWORD(lp)),y=short(HIWORD(lp));
        switch(msg){
        case WM_PAINT:
            if(self->ready){
                PAINTSTRUCT ps{};BeginPaint(wnd,&ps);
                self->raster->present();
                EndPaint(wnd,&ps);return 0;
            }
            break;
        case WM_CLOSE:
            self->closed=true;
            ShowWindow(wnd,SW_HIDE);return 0;
        case WM_LBUTTONDOWN: case WM_RBUTTONDOWN: case WM_MBUTTONDOWN:
            self->dragging=true; self->pan=(msg==WM_MBUTTONDOWN || (wp&MK_SHIFT));
            self->mx=x;self->my=y;SetCapture(wnd);return 0;
        case WM_CAPTURECHANGED:
            self->dragging=false;return 0;
        case WM_LBUTTONUP:case WM_RBUTTONUP:case WM_MBUTTONUP:
            self->dragging=false;ReleaseCapture();return 0;
        case WM_MOUSEMOVE:
            if(self->dragging) {
                float dx=float(x-self->mx),dy=float(y-self->my);
                self->mx=x;self->my=y;
                if(self->pan) cam.targetOrbitPoint+=(-cam.right()*dx+cam.up()*dy)*cam.orbitDistance*.0014f;
                else {
                    cam.targetOrbitYawDeg-=dx*.25f;
                    cam.targetOrbitPitchDeg=std::clamp(cam.targetOrbitPitchDeg+dy*.25f,-82.f,82.f);
                }
                self->dirty=true;
            }
            return 0;
        case WM_MOUSEWHEEL:
            cam.targetOrbitDist=std::clamp(cam.targetOrbitDist*std::pow(.88f,GET_WHEEL_DELTA_WPARAM(wp)/120.f),.15f,60.f);
            self->dirty=true;return 0;
        case WM_KEYDOWN:
            if(wp=='V'||wp==VK_F3){
                self->play=true;
                SetWindowTextW(wnd,L"Isla Vista    /    Play queued    /    Preparing ray tracing");
            }
            return 0;
        }
        return DefWindowProcW(wnd,msg,wp,lp);
    }

    void run(fs::path file,Clock::time_point start,bool visible) {
        HWND wnd=nullptr;
        try {
            auto instance=GetModuleHandleW(nullptr);
            WNDCLASSW wc{};wc.lpfnWndProc=handle;wc.hInstance=instance;
            wc.hCursor=LoadCursorW(nullptr,MAKEINTRESOURCEW(32512));
            wc.lpszClassName=L"CybrvybeIslaNavigation";
            RegisterClassW(&wc);
            const DWORD style=WS_CAPTION|WS_SYSMENU|WS_MINIMIZEBOX;
            RECT r{0,0,width,height};
            AdjustWindowRect(&r,style,FALSE);
            int x=placement.left+r.left,y=placement.top+r.top;
            wnd=CreateWindowExW(0,wc.lpszClassName,
                L"Isla Vista    /    Drag to orbit    Shift + drag to pan    WASD to move    /    Preparing ray tracing",
                style,x,y,r.right-r.left,r.bottom-r.top,nullptr,nullptr,instance,nullptr);
            if(!wnd)throw std::runtime_error("No navigation window");
            SetWindowLongPtrW(wnd,GWLP_USERDATA,reinterpret_cast<LONG_PTR>(this));
            camera.updateBasis(width,height);
            raster=std::make_unique<Raster>();
            raster->init(wnd,width,height,file);
            if(!stopping){
                if(visible)ShowWindow(wnd,SW_SHOWNORMAL);
                raster->draw(camera,width,height,true);
                AETHER_INFO("Startup","Navigation presented in %.1f ms, %u triangles",
                    std::chrono::duration<double,std::milli>(Clock::now()-start).count(),raster->count/3);

#ifdef IV_DRAW_CHECK
                raster->draw(camera,width,height,false);
#endif
                ready=true;
            }
            auto last=Clock::now();
            unsigned frames=0; double frameMs=0;
            dirty=false;
            while(!stopping&&!closed) {
                MSG msg{};
                while(PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)){
                    TranslateMessage(&msg);DispatchMessageW(&msg);
                }
                auto now=Clock::now();
                float dt=std::min(.05f,std::chrono::duration<float>(now-last).count());last=now;
                if(GetForegroundWindow()==wnd) {
                    auto down=[](int key){return (GetAsyncKeyState(key)&0x8000)?1.f:0.f;};
                    glm::vec3 f=camera.forward();f.y=0;
                    auto delta=glm::normalize(f)*(down('W')-down('S'))+
                        camera.right()*(down('D')-down('A'))+glm::vec3(0,down('E')-down('Q'),0);
                    if(glm::dot(delta,delta)>.01f) {
                        camera.targetOrbitPoint+=delta*(dt*(down(VK_SHIFT)?9.f:3.5f));dirty=true;
                    }
                }
                if(dirty&&!closed){
                    camera.stepOrbitDamping(dt);
                    camera.updateBasis(width,height);
                    raster->draw(camera,width,height,false);
                    frameMs+=std::chrono::duration<double,std::milli>(Clock::now()-now).count();
                    ++frames;
                    moved=true;
#ifdef IV_DRAW_CHECK
                    ++inputFrames;
#endif
                    dirty=glm::distance(camera.orbitTarget,camera.targetOrbitPoint)>.001f ||
                        std::abs(camera.orbitDistance-camera.targetOrbitDist)>.001f ||
                        std::abs(camera.orbitYawDeg-camera.targetOrbitYawDeg)>.005f ||
                        std::abs(camera.orbitPitchDeg-camera.targetOrbitPitchDeg)>.005f;
                }
                MsgWaitForMultipleObjects(0,nullptr,FALSE,dirty?3:12,QS_ALLINPUT);
            }
            if(frames) AETHER_INFO("Startup","Navigation input frames %u, mean %.1f ms",frames,frameMs/frames);
            POINT p{};ClientToScreen(wnd,&p);placement.left=p.x;placement.top=p.y;
            minimized=IsIconic(wnd)!=0;
        }catch(const std::exception& e){
            failed=true;
            AETHER_WARN("Startup","Navigation unavailable: %s",e.what());
        }
        if(wnd)DestroyWindow(wnd);
        raster.reset();
    }
public:
    std::atomic<bool> ready{false},failed{false},closed{false};
#ifdef IV_DRAW_CHECK
    std::atomic<unsigned> inputFrames{0};
#endif
    bool minimized=false;
    bool start(const PhysicalCamera& cam,int w,int h,int x,int y,bool visible=true){
        std::error_code ec;
        auto file=project()/"build-fast"/"isla-navigation.bin";
        if(!fs::is_regular_file(file,ec)||w<128||h<100||cam.mode!=CameraMode::Orbit||
            glm::distance(cam.position,glm::vec3(90,2,20))>50.f||aether::envCStr("CYBRVYBE_DISABLE_NAVIGATION"))
            return false;
        camera=cam;width=w;height=h;placement.left=x;placement.top=y;
        try {worker=std::thread(&View::run,this,file,Clock::now(),visible);}
        catch(const std::exception&){return false;}
        return true;
    }
    bool active() const { return worker.joinable(); }
    int x() const {return placement.left;}
    int y() const {return placement.top;}
    void join(){
        stopping=true;
        if(worker.joinable())worker.join();
    }
    void finish(PhysicalCamera& cam,bool& queuePlay){
        join();
        if(moved){
            // Preserve the final camera's exposure and scene settings.
            cam.position=camera.position;cam.yawDeg=camera.yawDeg;cam.pitchDeg=camera.pitchDeg;
            cam.orbitTarget=cam.targetOrbitPoint=camera.orbitTarget;
            cam.orbitDistance=cam.targetOrbitDist=camera.orbitDistance;
            cam.orbitPitchDeg=cam.targetOrbitPitchDeg=camera.orbitPitchDeg;
            cam.orbitYawDeg=cam.targetOrbitYawDeg=camera.orbitYawDeg;
            cam.focusDistance=cam.orbitDistance;
            cam.updateBasis(width,height);
            cam.markMoved();
            AETHER_INFO("Startup","Transferred navigation camera %.4f %.4f %.4f",cam.position.x,cam.position.y,cam.position.z);
        }
        if(play)queuePlay=true;
    }
    ~View(){join();}
};
} // namespace aether::isla_vista::navigation
#endif
