// One section per independent roof plane system. Coordinates are metres.
struct RoofEnvelope {
    const char *lot, *finish, *render;
    float x0,x1,z0,z1,base,eave,rise;
    bool acrossZ;
};
constexpr RoofEnvelope roofEnvelopes[] = {
#include "roof_envelopes.inc"
};
static_assert(std::size(roofEnvelopes)==52);

using RoofPoint = glm::vec3;
constexpr RoofPoint roofUp(0,1,0);

// Folded ogee front, hem, sloping bed, rear upstand and under-shingle drip leg.
void eaveDrain(ArchBatch& batch,const UpgradeMaterials& m,RoofPoint a,RoofPoint b,
               RoofPoint out,float setback,float leaderOffset=.68f,
               float startMiter=0.f,float endMiter=0.f) {
    auto& metal=batch.mat(m.galvMetal);
    const glm::vec2 fold[]={{-.085f,.005f},{.014f,.005f},{.024f,-.025f},{0,-.042f},
        {0,-.127f},{.086f,-.127f},{.094f,-.095f},{.119f,-.081f},{.135f,-.051f},
        {.135f,-.024f},{.115f,-.024f},{.115f,-.034f}};
    RoofPoint along=glm::normalize(b-a);
    auto edge=[&](RoofPoint p,int i){
        float miter=p==a?startMiter:endMiter;
        return p+(out+along*miter)*fold[i].x+roofUp*fold[i].y;
    };
    for(int i=1;i<int(std::size(fold));++i)
        metal.addQuad(edge(a,i-1),edge(a,i),edge(b,i),edge(b,i-1));
    for(auto p:{a,b})if(startMiter==0.f && endMiter==0.f)
        for(int i=5;i<=9;++i)
            metal.addTri(edge(p,3),edge(p,i-1),edge(p,i),{0,0},{1,0},{1,1});

    if(setback<=0.f)return;
    // Bent rectangular leader, folded corners, two offset elbows and a kick-out.
    RoofPoint top=a+leaderOffset*along+.055f*out-.12f*roofUp;
    RoofPoint wall=top-out*(setback-.012f)-.46f*roofUp;
    RoofPoint foot(wall.x,-.22f,wall.z); // kick-out lands at Y=-0.34m grade instead of floating 46cm in mid-air!
    RoofPoint path[]={top,top-.12f*roofUp,wall,foot,foot+.18f*out-.12f*roofUp};
    glm::vec2 seam[]={{-.04f,-.028f},{-.034f,-.034f},{.034f,-.034f},{.04f,-.028f},
                      {.04f,.028f},{.034f,.034f},{-.034f,.034f},{-.04f,.028f}};
    RoofPoint prior[8]{};
    for(int i=0;i<5;++i){
        auto dir=glm::normalize(path[std::min(i+1,4)]-path[std::max(i-1,0)]);
        auto side=glm::normalize(out-dir*glm::dot(out,dir));
        RoofPoint next[8];
        for(int j=0;j<8;++j) next[j]=path[i]+along*seam[j].x+side*seam[j].y;
        if(i) for(int j=0;j<8;++j){
            int k=(j+1)%8;
            metal.addQuad(prior[j],prior[k],next[k],next[j]);
        }
        std::copy(next,next+8,prior);
    }
}

// Lapped ridge shingles, with a folded crown and exposed thick butt.
void roofCaps(ArchBucket& mat,RoofPoint a,RoofPoint b,float pitch){
    float length=glm::length(b-a);
    int count=std::max(1,int(std::ceil(length/.34f)));
    auto run=(b-a)/length;
    auto across=glm::normalize(glm::cross(roofUp,run));
    for(int i=0;i<count;++i){
        auto p=a+run*(length*i/count)-run*.018f+roofUp*.048f;
        auto q=a+run*(length*(i+1)/count)+roofUp*.029f;
        for(float side:{-1.f,1.f}){
            auto wing=across*(side*.155f)-roofUp*(pitch*.155f);
            auto lip=roofUp*.022f;
            if(side>0) {
                mat.addTri(p,q,q+wing, {0.0f, 0.0f}, {0.34f, 0.0f}, {0.34f, 0.16f});
                mat.addTri(p,q+wing,p+wing, {0.0f, 0.0f}, {0.34f, 0.16f}, {0.0f, 0.16f});
            } else {
                mat.addTri(p+wing,q+wing,q, {0.0f, 0.16f}, {0.34f, 0.16f}, {0.34f, 0.0f});
                mat.addTri(p+wing,q,p, {0.0f, 0.16f}, {0.34f, 0.0f}, {0.0f, 0.0f});
            }
            mat.addQuad(p+wing,q+wing,q+wing-lip,p+wing-lip);
            mat.addQuad(p,p+wing,p+wing-lip,p-lip);
        }
    }
}

void chimney(ArchBatch& batch,const UpgradeMaterials& m,u32 wall,RoofPoint p){
    auto& metal=batch.mat(m.galvMetal);
    // Tapered stucco flue, flared wash, screened arrestor and pitched rain hood.
    auto ring=[&](float height,float half){
        return std::array<RoofPoint,4>{p+RoofPoint(-half,height,-half*.76f),
            p+RoofPoint(-half,height,half*.76f),p+RoofPoint(half,height,half*.76f),
            p+RoofPoint(half,height,-half*.76f)};
    };
    auto a=ring(-.36f,.34f);
    for(auto section:{glm::vec2(.86f,.29f),glm::vec2(.9f,.34f),glm::vec2(.98f,.34f),
                      glm::vec2(1.03f,.25f),glm::vec2(1.21f,.25f),glm::vec2(1.23f,.33f),
                      glm::vec2(1.30f,.025f)}){
        auto b=ring(section.x,section.y);
        auto& skin=section.x<1.f?batch.mat(wall):section.x==1.21f?batch.mat(m.darkBronze):metal;
        for(int i=0;i<4;++i){
            int j=(i+1)%4;
            skin.addQuad(a[i],a[j],b[j],b[i]);
            if(section.x==1.21f) for(int k=0;k<8;++k){
                auto step=(a[j]-a[i])/8.f;
                auto start=a[i]+float(k)*step+.004f*glm::normalize(a[i]+a[j]-2.f*(p+1.03f*roofUp));
                metal.addQuad(start,start+step*.16f,start+step*.16f+.18f*roofUp,start+.18f*roofUp);
            }
        }
        a=b;
    }
    metal.addQuad(a[0],a[1],a[2],a[3]);
}

void completeRoof(Scene& scene,ArchBatch& batch,const UpgradeMaterials& m,const RoofEnvelope& r){
    auto wall=findSceneMat(scene,r.render,m.parapetStucco);
    auto& stucco=batch.mat(wall);
    auto& trim=batch.mat(m.whiteTrim);
    auto& surface=batch.mat(r.rise>0?findSceneMat(scene,r.finish,m.roofCedarDark):m.roofGravel);
    auto u=r.acrossZ?RoofPoint(0,0,-1):RoofPoint(1,0,0);
    auto v=glm::cross(u,roofUp);
    float w=.5f*(r.acrossZ?r.z1-r.z0:r.x1-r.x0);
    float l=.5f*(r.acrossZ?r.x1-r.x0:r.z1-r.z0);
    const bool pitched=(r.rise>0.f);
    // Flat parapet roofs sit flush inside the parapet perimeter (no 45cm cantilevered visor or overhanging exterior eave gutters!)
    float W=pitched?(w+.45f):w, L=pitched?(l+.45f):l, pitch=pitched?(r.rise/W):0.f;
    auto at=[&](float x,float z){
        return RoofPoint((r.x0+r.x1)*.5f,r.eave+r.rise-pitch*std::abs(x),(r.z0+r.z1)*.5f)+x*u+z*v;
    };
    auto thick=.16f*roofUp;
    auto skirt=[&](RoofPoint a,RoofPoint b){
        a-=thick; b-=thick;
        auto c=b,d=a;
        c.y=d.y=std::min(r.base,r.eave-.19f);
        stucco.addQuad(d,c,b,a);
    };
    for(float s:{-1.f,1.f}){
        auto a=at(s*W,-s*L),b=at(s*W,s*L),c=at(0,s*L),d=at(0,-s*L);
        surface.addQuad(b,a,d,c);
        trim.addQuad(c-thick,d-thick,a-thick,b-thick);
        trim.addQuad(a,b,b-thick,a-thick);
        trim.addQuad(b,c,c-thick,b-thick);
        trim.addQuad(d,a,a-thick,d-thick);
        // Keep leaders on the exposed ends of the two overlapping D6555
        // wings so the upper downspout cannot pierce the lower deck.
        auto lot=std::string_view(r.lot);
        if((lot=="D6555" && a.z>b.z)||(lot=="D6555 lower" && a.z<b.z))
            std::swap(a,b);
        if(pitched) eaveDrain(batch,m,a,b,s*u,.45f);
        skirt(at(s*w,s*l),at(s*w,-s*l));
        auto left=at(-s*w,s*l),right=at(s*w,s*l);
        skirt(left,right);
        if(r.rise>0){
            auto peak=at(0,s*l)-thick;
            stucco.addTri(left-thick,right-thick,peak,{0,0},{2*w,0},{w,w*pitch});
            // Louvered attic vent follows the rake.
            for(int i=0;i<4;++i){
                auto center=peak+s*.022f*v-(.22f+i*.067f)*roofUp;
                auto half=(.14f+.035f*i)*u;
                auto lip=.038f*roofUp-s*.018f*v;
                batch.mat(m.darkBronze).addQuad(center-half,center+half,center+half+lip,center-half+lip);
            }
        }
        addRoofVentStack(batch,m,at(.39f*w*s,.55f*l*s)-.05f*roofUp,.66f,.052f);
    }
    if(r.rise>0) roofCaps(surface,at(0,-L),at(0,L),pitch);
    else {
        addBeveledParapetRing(batch,wall,m.galvMetal,r.x0,r.x1,r.z0,r.z1,r.eave,.34f,.19f,true);
        // Sloped cant at the membrane upturn.
        for(float s:{-1.f,1.f}){
            auto a=at(s*(w-.19f),-s*(l-.19f)),b=at(s*(w-.19f),s*(l-.19f));
            auto c=at(-s*(w-.19f),s*(l-.19f));
            auto k=.11f*s*u,t=.11f*s*v,h=.11f*roofUp;
            surface.addQuad(a+h,b+h,b-k-t,a-k+t);
            surface.addQuad(b+h,c+h,c+k-t,b-k-t);
        }
        auto id=std::string_view(r.lot);
        if(id=="6552"||id=="6560"||id=="6565"||id=="6567")
            addSkylightAssembly(batch,m,r.x0+w-1.1f,r.x0+w+.5f,r.z0+l+.8f,r.z0+l+2.2f,r.eave,false);
        if(id=="6552"||id=="6556"||id=="6560"||id=="6562"||id=="6565"||id=="6567"||
           id=="6571"||id=="6573"||id=="6583")
            addRooftopHvacUnit(batch,m,at(.32f*w,-.28f*l));
    }
    chimney(batch,m,wall,at(-.35f*w,.36f*l));
}


// Clip a single shake to its facet in course coordinates. Shared hip/valley
// vertices stay on the surveyed roof lines even where the two pitches differ.
void cedarCourtRoof(ArchBatch& batch,const UpgradeMaterials& m,u32 shell){
    using P=RoofPoint;
    using Polygon=std::vector<P>;
    auto& trim=batch.mat(m.whiteTrim);
    auto& zinc=batch.mat(m.galvMetal);
    auto& cap=batch.mat(m.roofCedar);
    const u32 colors[]={m.roofCedar,m.roofCedarSilv,m.roofCedarDark};
    const float e=6.01f;
    const P a(77.82f,e,-3.68f),b(86.56f,e,-3.68f),c(86.56f,e,-8.62f),
            d(100.90f,e,-8.62f),f(100.90f,e,15.56f),g(90.56f,e,15.56f),
            h(90.56f,e,-2.40f),i(87.84f,e,-2.40f),j(87.84f,e,12.38f),k(77.82f,e,12.38f);
    // Exact 0.000 mm coplanar common-pitch (0.40 rise/run) roof skeleton solved by Astra Wave 1
    const P w(82.83f,8.014f,1.33f),W(82.83f,8.014f,7.37f),
            t(95.73f,8.078f,-3.45f),T(95.73f,8.078f,10.39f),
            saddle(87.20f,6.266f,-3.04f),r(89.67f,7.254f,-5.51f),R(93.67f,7.254f,-5.51f);
    const P split(93.67f,e,-8.62f);
    u32 seed=6570;
    auto random=[&](){
        seed=1664525u*seed+1013904223u;
        return float(seed>>8)/16777216.f;
    };
    // First edge is the exposed eave. The other vertices follow the
    // skeleton, so the flashing and caps never cover a second roof.
    const Polygon perimeter={a,b,c,split,d,f,g,h,i,j,k};
    auto facet=[&](Polygon poly,float soffit,float setback){
        P start=poly[0],end=poly[1],along=glm::normalize(end-start);
        P out=glm::cross(roofUp,along);
        if(glm::dot(poly[2]-start,out)>0)out=-out;
        if(glm::cross(along,-out).y<0){
            std::reverse(poly.begin()+2,poly.end());
            std::swap(poly[0],poly[1]);
            std::swap(start,end);
            along=-along;
        }
        auto uv=[&](P p){return glm::vec2(glm::dot(p-start,along),glm::dot(start-p,out));};
        auto low=[&](P p){p.y=soffit;return p;};
        // Continuous deck, boxed underside and exposed fascia return.
        float depth=0;
        for(size_t n=2;n<poly.size();++n){
            P u=poly[n-1],v=poly[n];
            depth=std::max(depth,uv(v).y);
            batch.mat(m.roofCedarDark).addTri(start,u,v,uv(start),uv(u),uv(v));
            trim.addTri(low(start),low(v),low(u),uv(start),uv(v),uv(u));
        }
        trim.addQuad(low(start),low(end),end,start);
        // The clockwise perimeter is reversed for upward-facing courses.
        // Intersect the adjoining ogee folds on the corner bisectors.
        auto miter=[&](P p,bool first){
            size_t n=size_t(std::find(perimeter.begin(),perimeter.end(),p)-perimeter.begin());
            auto neighbor=perimeter[(n+(first?1:perimeter.size()-1))%perimeter.size()];
            float turn=glm::dot(out,glm::normalize(neighbor-p));
            return (first?turn:-turn);
        };
        float offset=(start==f || start==j) && along.z<0.f ? 1.51f:.68f;
        eaveDrain(batch,m,start,end,out,setback,offset,miter(start,true),miter(end,false));
        auto clip=[&](const Polygon& in,int axis,float edge,float sign){
            Polygon result;
            if(in.empty())return result;
            P prev=in.back();
            float before=(uv(prev)[axis]-edge)*sign;
            for(P p:in){
                float after=(uv(p)[axis]-edge)*sign;
                if((before<0)!=(after<0))
                    result.push_back(glm::mix(prev,p,before/(before-after)));
                if(after>=0)result.push_back(p);
                before=after;prev=p;
            }
            return result;
        };
        int courses=std::max(1,int(std::round(depth/.165f)));
        float step=depth/courses;
        for(int row=0;row<courses;++row){
            float base=row*step;
            auto band=clip(clip(poly,1,base,1),1,base+1.23f*step,-1);
            float left=1e4f,right=-1e4f;
            for(P p:band){left=std::min(left,uv(p).x);right=std::max(right,uv(p).x);}
            for(float x=left-random()*.14f;x<right;){
                float next=x+.143f+.121f*random();
                auto cut=clip(clip(band,0,x+.002f,1),0,next-.002f,-1);
                x=next;
                if(cut.size()<3)continue;
                auto& shake=batch.mat(colors[int(random()*3.f)]);
                float butt=.025f+.006f*random();
                auto top=[&](P p){
                    return p+roofUp*glm::mix(butt,.004f,(uv(p).y-base)/(step*1.23f));
                };
                for(size_t n=2;n<cut.size();++n){
                    P l=cut[0],u=cut[n-1],v=cut[n];
                    // Align natural wood-grain UVs straight down-slope across every 3D hand-split cedar shake!
                    auto sUv = [&](P q){ auto t = uv(q); return glm::vec2(t.y * 0.72f, t.x * 0.72f); };
                    shake.addTri(top(l),top(u),top(v),sUv(l),sUv(u),sUv(v));
                }
                P last=cut.back();
                for(P p:cut){
                    shake.addQuad(last,p,top(p),top(last),1.f,.54f,.54f,.89f,.89f);
                    last=p;
                }
            }
        }
    };
    facet({a,b,saddle,w},5.84f,.60f);
    facet({b,c,r,saddle},5.84f,0);
    // Split at the re-entrant rear hip so the deck fan and clipped
    // courses on either side stay convex.
    facet({c,split,R,r},5.90f,.64f);
    facet({split,d,t,R},5.90f,.64f);
    facet({d,f,T,t},5.90f,.58f);
    facet({f,g,T},5.90f,1.18f);
    facet({g,h,R,t,T},5.90f,.59f);
    facet({h,i,saddle,r,R},5.84f,0);
    facet({i,j,W,w,saddle},5.84f,.60f);
    facet({j,k,W},5.84f,1.22f);
    facet({k,a,w,W},5.84f,.60f);
    // Close the change in soffit level along the connector underside.
    for(auto seam:std::initializer_list<std::pair<P,P>>{{c,r},{r,R},{R,h}}){
        auto u=seam.first,v=seam.second;
        u.y=v.y=5.84f;
        trim.addQuad(u,v,v+.06f*roofUp,u+.06f*roofUp);
    }
    for(auto edge:std::initializer_list<std::pair<P,P>>{
            {a,w},{k,W},{j,W},{saddle,w},{saddle,r},{c,r},{R,t},{d,t},{f,T},{g,T}})
        roofCaps(cap,edge.first,edge.second,.28f);
    for(auto edge:std::initializer_list<std::pair<P,P>>{{w,W},{t,T},{r,R}})
        roofCaps(cap,edge.first,edge.second,.40f);
    for(auto edge:std::initializer_list<std::pair<P,P>>{{b,saddle},{i,saddle},{h,R}}){
        P u=edge.first+.035f*roofUp,v=edge.second+.035f*roofUp;
        P wing=.11f*glm::normalize(glm::cross(roofUp,v-u));
        for(float side:{-1.f,1.f}){
            P fold=side*wing+.032f*roofUp;
            zinc.addQuad(u,v,v+fold,u+fold);
        }
    }
    // The float coats stop at the old apron. Close the upper reveals on
    // both sides of the projecting chimney breasts up to the new soffit.
    auto frieze=[&](float x0,float x1,float front,float y){
        P left(x0,y-.254f,front),right(x1,y-.254f,front);
        P up=.258f*roofUp,back(0,0,-.135f);
        batch.mat(shell).addQuad(left,right,right+up,left+up);
        trim.addQuad(left+back,right+back,right,left);
        trim.addQuad(left,left+up,left+up+back,left+back);
        trim.addQuad(right+back,right+up+back,right+up,right);
    };
    frieze(78.456f,81.836f,11.258f,5.84f);
    frieze(83.243f,87.178f,11.258f,5.84f);
    frieze(91.223f,95.091f,14.414f,5.90f);
    frieze(96.534f,100.234f,14.414f,5.90f);
    // Carry the east wall plate (surveyed at 5.856) to its higher soffit.
    const P plate[]={{91.153f,5.81f,14.39f},{91.153f,5.81f,-2.52f},
        {87.16f,5.81f,-2.52f},{87.16f,5.81f,-7.96f},
        {100.343f,5.81f,-7.96f},{100.343f,5.81f,14.39f}};
    for(size_t n=1;n<std::size(plate);++n){
        auto u=plate[n-1],v=plate[n];
        trim.addQuad(u,v,v+.094f*roofUp,u+.094f*roofUp);
    }
    auto stack=[&](P foot,float pitch){
        chimney(batch,m,shell,foot);
        // Stepped side aprons, upslope cricket and downslope drip.
        for(float side:{-1.f,1.f}){
            auto at=[&](float x,float z,float lift){return foot+P(x,pitch*x+lift,z);};
            for(int n=0;n<4;++n){
                float x=-.34f+.17f*n;
                P u=at(x,side*.25f,.039f),v=at(x+.17f,side*.25f,.039f);
                P fold(0,0,side*.118f);
                zinc.addQuad(u,v,v+fold,u+fold);
                P high=v+.135f*roofUp;
                zinc.addQuad(u,v,high,{u.x,high.y,u.z});
            }
            float x=side*.334f;
            P u=at(x,-.26f,.038f),v=at(x,.26f,.038f),fold(side*.16f,side*.16f*pitch,0);
            zinc.addQuad(u,v,v+fold,u+fold);
            zinc.addQuad(u,v,v+.14f*roofUp,u+.14f*roofUp);
        }
    };
    stack({79.72f,6.770f,4.12f}, 0.40f);
    stack({99.00f,6.770f,6.86f},-0.40f);
}
