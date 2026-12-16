#pragma once
#include <algorithm>
#include <cmath>
namespace aether::del_playa {
// Street spine in local world metres. The west segment follows the original
// running surface, the east segment follows the extension's surveyed bends.
inline float center(float x){
    if(x<=240.f)return .18f*x+13.34f;
    constexpr float z[]={56.54f,58.36f,60.18f,62.f,63.80f,65.61f,67.42f,
        69.22f,71.03f,72.84f,74.65f,76.46f,78.25f,79.97f,81.71f,83.43f,
        85.19f,86.42f,88.06f,89.76f,91.37f,91.77f};
    float t=std::min((x-240.f)*.1f,21.f);
    int i=std::min(20,int(t));
    return z[i]+(t-float(i))*(z[i+1]-z[i]);
}
inline float slope(float x){return (center(x+2.f)-center(x-2.f))*.25f;}
}
