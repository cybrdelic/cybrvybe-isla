// Fast deterministic world/UV-space photographic micro-weathering, surface breakup & avatar fabric/skin/hair realism
// Runs ONLY on primary G-Buffer hits (~0.03 ms); zero temporal flicker and zero GI/Spec/DI cost!
float coastalFadeOut(float lo, float hi, float x) {
    return 1.0 - smoothstep(lo, hi, x);
}
// Rotated octaves keep capillary detail off the world grid.
float channelChop(vec2 p) {
    mat2 turn=mat2(.8,.6,-.6,.8);
    return .57*valueNoise2D(p)+.29*valueNoise2D(turn*p*2.11)
         + .14*valueNoise2D(turn*turn*p*4.37);
}
void applyCoastalSurfaceRealism(MaterialGPU mat, HitSurface hit, vec3 V, inout SurfaceSample surf) {
    uint tag = (mat.gltfAuthored >> 8u) & 0xFFu;
    if (tag >= 31u && tag <= 38u) {
        // Visible aperture radiance. Illumination uses the two bounded
        // dynamic cones, without registering moving triangle lights.
        vec2 st=2.0*hit.uv-1.0;
        uint family=(mat.gltfAuthored>>16u)&7u;
        bool head=tag==31u, reverseLamp=tag==34u, red=tag==32u||tag==33u;
        bool strip=family==4u || (red && abs(hit.partPos.x)<.16);
        bool sealed=family==2u;
        float face=clamp(abs(dot(hit.normal,V)),0.,1.);
        float pitch=2.*abs(uCam.invProj[1][1])*hit.t/max(1.,float(uSettings.height));
        float resolved=1.-smoothstep(.001,.007,pitch/max(face,.2));
        // Reconstruct the cavity behind the cover. Snell refraction in
        // polycarbonate limits travel at grazing angles. Keep its lip fixed.
        vec2 tilt=vec2(dot(hit.tangent,V),dot(hit.bitangent,V));
        vec2 travel=tilt*inversesqrt(1.585*1.585-1.+face*face);
        bool roundDie=!strip && (family==0u || sealed || head);
        vec2 q=st;
        if(roundDie) q.y*=sqrt(max(0.,1.-st.x*st.x));
        float edge=roundDie ? length(q) : pow(pow(abs(q.x),6.)+pow(abs(q.y),6.),1./6.);
        vec2 well=q-travel*(head?.43:strip?.08:.24);
        float r=length(well);
        float lip=smoothstep(.81,.87,edge)*(1.-smoothstep(.89,.98,edge));
        float seat=1.-smoothstep(.76,.91,edge);
        float core=exp(-dot(well,well)*(sealed?9.:16.));
        float ring=exp(-130.*(r-.61)*(r-.61));
        float flux;
        if(strip && !head) {
            // Separate periodically fed light guides from the dark gasket.
            float feed=.5+.5*cos(60.*well.x);
            flux=(.28+.72*exp(-3.5*well.y*well.y))*(.82+.18*mix(.5,feed,resolved));
        } else if(head) {
            float grooves=.5+.5*cos(44.*well.x+1.8*sin(9.*well.y));
            float reflector=.5+.5*cos(19.*well.y);
            flux=sealed ? (.11+.42*core+.18*ring+.26*mix(.5,grooves,resolved)) :
                (.045+.78*core+.26*ring+.11*mix(.5,reflector,resolved));
            flux*=.23+.77*pow(face,sealed?4.:7.);
        } else {
            // Crossed optical facets over a deeper, ribbed reflector.
            vec2 grid=well*(family==1u ? vec2(40.,19.) : vec2(28.,23.));
            float prism=.64+.21*cos(grid.x+1.2*sin(grid.y))+.15*cos(grid.y);
            float flutes=.5+.5*cos(42.*r);
            flux=(.15+.43*exp(-2.6*r*r)+.36*ring+.15*mix(.5,flutes,resolved))
                 *mix(.64,prism,resolved)*(.59+.41*face);
        }
        vec3 glass=head||reverseLamp ? vec3(.56,.53,.47) :
                   red ? vec3(.32,.0014,.0005) : vec3(.52,.069,.001);
        vec3 outputRGB=head ? (sealed?vec3(26500.,19700.,12200.):vec3(34500.,30500.,24500.)) :
                       reverseLamp ? vec3(3850.,3270.,2430.) :
                       red ? vec3(1.,.0018,.00045)*(tag==32u?2350.:13200.) :
                             vec3(12700.,1820.,4.);
        surf.albedo=glass*(.045+.29*flux+.48*lip);
        surf.roughness=mix(.22,.09,lip);
        surf.emissive+=outputRGB*(flux*seat+.026*lip+.004);
        return;
    }
    if ((tag >= 28u && tag <= 30u) || tag == 39u) {
        // Coordinates follow the chassis, hinged panels and spinning wheels.
        // Fade unresolved detail over the projected pixel footprint instead
        // of injecting high frequency variance into ray reconstruction.
        vec3 p=hit.partPos;
        float incidence=clamp(abs(dot(surf.normal,V)),.16,1.);
        float footprint=2.*abs(uCam.invProj[1][1])*hit.t/(max(1.,float(uSettings.height))*incidence);
        float nearDetail=1.-smoothstep(.002,.011,footprint);
        float broad=1.-smoothstep(.012,.065,footprint);
        if (broad<=0.)return;
        float deposit=valueNoise3D(p*8.5);
        float grain=valueNoise3D(p*47.+vec3(.31,.89,2.7))-.5;
        float grit=(deposit-.5)*broad+grain*.42*nearDetail;
        if (tag==29u) {
            // Polished laminated glass, independent of architectural panes.
            surf.roughness=clamp(surf.roughness+.012*grit,.021,.052);
            return;
        }
        if (tag==30u) {
            float wear=clamp(.48+.35*grit,0.,1.);
            surf.albedo=mix(surf.albedo,vec3(.082,.073,.062),wear*.24*broad);
            surf.roughness=clamp(surf.roughness+.12*grit,.58,.91);
            return;
        }
        float cavity=1.-clamp(hit.color.r,0.,1.);
        float skirt=1.-smoothstep(.18,.66,p.y);
        float dust=broad*clamp((.055+.13*deposit)*skirt+.16*cavity,0.,.24);
        float wet=clamp(uSettings.weatherFx.x,0.,1.);
        dust*=1.-.8*wet;
        surf.albedo=mix(surf.albedo,vec3(.115,.092,.067)*hit.color.rgb,dust);
        surf.roughness=clamp(surf.roughness+.31*dust+.052*grit,.045,.93);
        // Clear lacquer has a fine orange-peel slope. Enamel scatters more
        // broadly. Perturb only the shading basis, never the geometric normal.
        if (tag==28u && nearDetail>0.) {
            float other=valueNoise3D(p*52.+vec3(8.1,4.2,3.6))-.5;
            vec3 slope=hit.tangent*grain+hit.bitangent*other;
            surf.normal=safeNormalize(surf.normal+slope*nearDetail*(tag==28u?.028:.009),surf.normal);
        }
        return;
    }
    if (tag == 0u) return;
    bool sceneAgnosticTag = (tag == 5u || tag == 6u || tag == 8u || tag == 13u || tag == 14u);
    if (!sceneAgnosticTag && uSettings.envMapParams.z >= -1.5) return;

    float normDev = max(0.0, 1.0 - max(0.0, dot(surf.normal, hit.normal)));
    float distFade = (1.0-smoothstep(3.5,48.0,hit.t));

    if (tag == 1u) {
        // 1: Weathered California sidewalk & curb concrete (organic mineral/oil blotches, broom-finish striations, grit & gutter grime)
        vec2 p = hit.pos.xz;
        float broad = valueNoise2D(p * 0.34 + vec2(3.1, 7.4)) * 0.58
                    + valueNoise2D(p * 1.45 + vec2(11.7, 2.3)) * 0.42;
        float stain = valueNoise2D(p * 0.16 + vec2(19.2, 5.8)) * 0.62
                    + valueNoise2D(p * 0.72 + vec2(4.9, 13.1)) * 0.38;
        float grit  = valueNoise2D(p * 22.0 + vec2(4.5, 9.1)) * 0.52
                    + valueNoise2D(p * 64.0 + vec2(1.3, 6.7)) * 0.48;
        float broom = valueNoise2D(vec2(p.x * 8.0, p.y * 92.0) + vec2(2.4, 5.1));
        float isFlat = smoothstep(0.65, 0.90, abs(hit.geomN.y));
        // Organic mineral/oil/leaf-tannin blotches + cool/warm weathered aggregate drift (respects authored diagonal slab joints)
        float stainDark = smoothstep(0.40, 0.82, stain) * 0.30;
        float valMod = (0.76 + 0.42 * broad - stainDark) * (0.88 + 0.24 * grit) * mix(1.0, 0.96 + 0.08 * broom, isFlat * distFade);
        vec3 tempTint = mix(vec3(0.92, 0.95, 1.04), vec3(1.06, 1.00, 0.91), broad);
        // Stronger gutter / curb-face contact grime, vertical runoff streaks & top curb-lip bevel wear!
        float isCurbSide = 1.0 - isFlat;
        float curbBevel = smoothstep(0.35, 0.82, abs(hit.geomN.y)) * coastalFadeOut(0.30, 0.70, abs(hit.geomN.y)) * 0.14;
        float runoff = isCurbSide * smoothstep(0.45, 0.85, valueNoise2D(vec2(p.x * 2.4 + p.y * 2.4, hit.pos.y * 0.9))) * 0.14;
        float gutterGrime = clamp(coastalFadeOut(-0.02, 0.20, hit.pos.y) * 0.26 + isCurbSide * coastalFadeOut(-0.02, 0.32, hit.pos.y) * 0.22 + runoff, 0.0, 0.44);
        float cav = 1.0 - clamp(normDev * 0.76 * distFade, 0.0, 0.38);
        surf.albedo *= valMod * tempTint * (1.0 - gutterGrime + curbBevel) * cav;
        surf.roughness = clamp(surf.roughness + (grit - 0.5) * 0.28 + (0.5 - broad) * 0.18, 0.42, 0.97);
        if (distFade > 0.05) {
            float gX = valueNoise2D(p * 34.0 + vec2(0.25, 0.0)) - valueNoise2D(p * 34.0 - vec2(0.25, 0.0));
            float gZ = valueNoise2D(p * 34.0 + vec2(0.0, 0.25)) - valueNoise2D(p * 34.0 - vec2(0.0, 0.25));
            float bZ = (valueNoise2D(vec2(p.x * 8.0, p.y * 92.0 + 0.35)) - valueNoise2D(vec2(p.x * 8.0, p.y * 92.0 - 0.35))) * isFlat;
            surf.normal = safeNormalize(surf.normal + (hit.tangent * gX + hit.bitangent * (gZ + bZ * 0.55)) * (0.22 * distFade), surf.normal);
        }
    } else if (tag == 2u) {
        // 2: Sun-baked troweled California stucco (broad plaster mottling, vertical rain/salt streaks beneath sills/eaves, bottom-35cm coastal dampness & sand grain)
        vec3 wp = hit.pos;
        float mottle = valueNoise3D(wp * 0.52 + vec3(2.3, 1.7, 5.1)) * 0.62
                     + valueNoise3D(wp * 1.95 + vec3(8.1, 4.2, 1.9)) * 0.38;
        float streakFine = valueNoise3D(vec3(wp.x * 4.2, wp.y * 0.28, wp.z * 4.2) + vec3(6.2, 0.9, 3.4));
        float streakWide = valueNoise3D(vec3(wp.x * 1.6, wp.y * 0.18, wp.z * 1.6) + vec3(13.4, 2.7, 8.1));
        float isWall = coastalFadeOut(0.20, 0.55, abs(hit.geomN.y));
        float dampBase = isWall * coastalFadeOut(-0.30, 0.14, wp.y);
        float baseSplash = min(0.12, isWall * coastalFadeOut(-0.18, 0.58, wp.y) * 0.10 + dampBase * 0.06);
        float dripZone = max(max(coastalFadeOut(0.0, 0.42, abs(wp.y - 0.62)), coastalFadeOut(0.0, 0.45, abs(wp.y - 3.72))),
                             max(coastalFadeOut(0.0, 0.50, abs(wp.y - 2.48)), coastalFadeOut(0.0, 0.55, abs(wp.y - 5.38))));
        float streakDark = min(0.065, isWall * smoothstep(0.50, 0.88, streakFine * 0.65 + streakWide * 0.35) * (0.04 + 0.04 * dripZone));
        float saltEfflor = min(0.035, isWall * smoothstep(0.76, 0.94, streakFine) * dampBase * 0.045);
        float cav = 1.0 - clamp(normDev * 0.48 * distFade, 0.0, 0.24);
        // Astra LOOKDEV_SPEC Directive #5: Restrain 6570 plaster chroma by 18% + chalky coastal tint
        float stLum = luminance(surf.albedo);
        vec3 restrainedStucco = mix(surf.albedo, vec3(stLum), 0.18) * vec3(0.97, 1.00, 1.025);
        float mottleMod = 0.96 + 0.08 * mottle;
        surf.albedo = restrainedStucco * (mottleMod - baseSplash - streakDark) * cav
                    + vec3(0.09, 0.09, 0.085) * saltEfflor;
        surf.roughness = clamp(0.81 + (0.5 - mottle) * 0.08 - dampBase * 0.06, 0.72, 0.90);
        if (distFade > 0.10) {
            float sX = valueNoise3D(wp * 22.0 + vec3(0.18, 0.0, 0.0)) - valueNoise3D(wp * 22.0 - vec3(0.18, 0.0, 0.0));
            float sY = valueNoise3D(wp * 22.0 + vec3(0.0, 0.18, 0.0)) - valueNoise3D(wp * 22.0 - vec3(0.0, 0.18, 0.0));
            surf.normal = safeNormalize(surf.normal + (hit.tangent * sX + hit.bitangent * sY) * (0.11 * distFade), surf.normal);
        }
    } else if (tag == 3u) {
        // 3: Exterior painted wood / enamel railings, posts & metallic trim (coastal chalking, patina & joint AO)
        float wear = valueNoise3D(hit.pos * 1.6 + vec3(4.1, 2.7, 8.3)) * 0.65
                   + valueNoise3D(hit.pos * 6.5 + vec3(1.2, 5.4, 3.8)) * 0.35;
        float cav = 1.0 - clamp(normDev * 0.42 * distFade, 0.0, 0.19);
        surf.albedo *= (0.91 + 0.15 * wear) * cav;
        surf.roughness = clamp(surf.roughness + (wear - 0.5) * 0.16, (surf.metallic > 0.25) ? 0.28 : 0.39, 0.68);
    } else if (tag == 4u) {
        // 4: Photorealistic Del Playa asphalt (crushed-basalt & sparkling quartz aggregate, meandering glossy tar cracks, tire sheen & gutter grit)
        vec2 p = hit.pos.xz;
        float isFlat = smoothstep(0.60, 0.90, abs(hit.geomN.y));
        // Suppress chalky white curb-edge repair/UV seams & compress bright smears into cohesive weathered Del Playa macadam!
        float baseLum = luminance(surf.albedo);
        // Distance to the nearest surveyed lane axis. El Embarcadero runs north/south.
        float across=abs(p.y-(60.73+.178*(p.x-263.)));
        if(p.x>217.)across=min(across,min(abs(p.y-12.),abs(p.y+61.7)));
        if(p.y<13.)across=min(across,abs(p.x-447.8));
        float gutterProx = smoothstep(2.96,3.75,across);
        float smearHi = smoothstep(0.12, 0.26, baseLum);
        float seamFix = clamp(smearHi * (0.64 + 0.28 * gutterProx), 0.0, 0.90);
        surf.albedo = mix(surf.albedo, surf.albedo * (0.135 / max(baseLum, 1e-4)), seamFix);
        float macroWear = valueNoise2D(p * 0.22 + vec2(9.4, 2.1)) * 0.62
                        + valueNoise2D(p * 0.85 + vec2(3.1, 6.7)) * 0.38;
        // Subtle longitudinal wheel-track polish along Del Playa travel lane (X axis)
        float track=across+.12*(macroWear-.5);
        float lane=1.-smoothstep(.07,.45,min(abs(track-.94),abs(track-2.58)));
        float tireTrack = smoothstep(0.55, 0.92, lane) * (0.55 + 0.45 * macroWear) * isFlat;
        // 3-octave crushed stone aggregate (coarse stone + medium grit + pin-sharp sunlit quartz mineral flecks)
        float aggCoarse = valueNoise2D(p * 24.0 + vec2(3.7, 8.2));
        float aggMed    = valueNoise2D(p * 68.0 + vec2(7.1, 1.5));
        float aggFine   = valueNoise2D(p * 156.0 + vec2(2.9, 11.4));
        float agg = aggCoarse * 0.34 + aggMed * 0.38 + aggFine * 0.28;
        float quartzSparkle = smoothstep(0.75, 0.94, aggFine) * smoothstep(0.45, 0.85, aggMed) * distFade;
        // Organic meandering glossy tar-sealant cracks (domain-warped ridge gated to weathered zones)
        vec2 warp = vec2(valueNoise2D(p * 0.46 + vec2(4.2, 9.1)), valueNoise2D(p * 0.46 + vec2(17.3, 2.8))) * 1.15;
        float cField = abs(valueNoise2D(p * 0.56 + warp) - 0.50);
        float crackZone = smoothstep(0.44, 0.72, valueNoise2D(p * 0.17 + vec2(5.1, 11.3)));
        float tarMask = (1.0 - smoothstep(0.006, 0.022, cField)) * crackZone * isFlat * (1.-smoothstep(2.5,38.,hit.t));
        // Damp/grimy gutter contact darkening + warm coastal grit grounding the asphalt-to-curb edge!
        // Follow the alignment, not the UV repeat, for old utility repairs.
        float ribbon = p.y - (60.73 + .178*(p.x-263.));
        float block = floor((p.x-268.)/32.);
        float offset = valueNoise2D(vec2(block, 32.7));
        float chainage = mod(p.x-268.,32.) - 6. - offset*12.;
        float margin = max(abs(chainage+.17*ribbon)-.23-.45*offset,
                           abs(ribbon-1.92*sign(offset-.48))-2.18);
        float edge = margin + .035*(aggMed-.5) + .08*(macroWear-.5);
        float filterWidth = clamp(hit.t*.0015,.009,.25);
        float repair = (1.-smoothstep(-filterWidth,filterWidth,edge))*isFlat
                       *smoothstep(257.,262.,p.x)*(1.-smoothstep(445.,448.,p.x));
        float pitchSeal = repair*(1.-smoothstep(.014,.041+filterWidth,abs(edge)));
        surf.albedo *= 1.-repair*(.34-.16*aggCoarse)-.28*pitchSeal;
        float gutterDamp = gutterProx * isFlat;
        float sandDust = gutterDamp * smoothstep(0.46, 0.82, aggCoarse) * 0.12;
        float gutterDark = gutterDamp * (0.20 + 0.14 * (1.0 - macroWear));
        float cav = 1.0 - clamp(normDev * 0.62 * distFade, 0.0, 0.28);
        vec3 stoneTint = mix(vec3(0.94, 0.95, 1.00), vec3(1.03, 1.01, 0.97), aggCoarse);
        float val = (0.84 + 0.32 * agg) * (0.90 + 0.18 * macroWear) * (1.0 - 0.07 * tireTrack) * (1.0 - gutterDark) * cav;
        surf.albedo = surf.albedo * stoneTint * val + vec3(0.012, 0.013, 0.014) * quartzSparkle;
        surf.albedo = mix(surf.albedo, surf.albedo * vec3(1.06, 1.02, 0.95) + vec3(0.008, 0.007, 0.006), sandDust);
        surf.albedo = mix(surf.albedo, surf.albedo * 0.45 + vec3(0.008, 0.008, 0.010), tarMask);
        float rough = clamp(0.72 + (agg - 0.5) * 0.14 + (0.5 - macroWear) * 0.08 - tireTrack * 0.06, 0.60, 0.84);
        surf.roughness = mix(rough, 0.52, tarMask);
        if (distFade > 0.04) {
            float mX = (valueNoise2D(p * 68.0 + vec2(0.28, 0.0)) - valueNoise2D(p * 68.0 - vec2(0.28, 0.0))) * 0.65
                     + (valueNoise2D(p * 156.0 + vec2(0.32, 0.0)) - valueNoise2D(p * 156.0 - vec2(0.32, 0.0))) * 0.35;
            float mZ = (valueNoise2D(p * 68.0 + vec2(0.0, 0.28)) - valueNoise2D(p * 68.0 - vec2(0.0, 0.28))) * 0.65
                     + (valueNoise2D(p * 156.0 + vec2(0.0, 0.32)) - valueNoise2D(p * 156.0 - vec2(0.0, 0.32))) * 0.35;
            float pebbleAmp = (0.30 * distFade) * (1.0 - 0.72 * tarMask);
            surf.normal = safeNormalize(surf.normal + (hit.tangent * mX + hit.bitangent * mZ) * pebbleAmp, surf.normal);
        }
    } else if (tag == 5u) {
        // 5: Avatar woven cotton / ribbed heather knit in UV space (readable fiber depth, fold AO & grazing velvet sheen)
        vec2 u = hit.uv;
        float heather = valueNoise2D(u * 15.0 + vec2(2.1, 5.7)) * 0.55
                      + valueNoise2D(u * 48.0 + vec2(9.3, 1.4)) * 0.45;
        float rib     = valueNoise2D(vec2(u.x * 185.0, u.y * 92.0) + vec2(3.4, 7.1));
        float fineX   = sin(u.x * 520.0) * 0.5 + 0.5;
        float fineY   = sin(u.y * 520.0) * 0.5 + 0.5;
        float weave   = mix(rib, 0.5 * (fineX + fineY), 0.45);
        float closeW  = coastalFadeOut(1.0, 14.0, hit.t);
        float fineW   = coastalFadeOut(0.9, 6.5, hit.t);
        float cav     = 1.0 - clamp(normDev * 0.74, 0.0, 0.34);
        float ndotv   = clamp(dot(surf.normal, V), 0.0, 1.0);
        float peach   = pow(1.0 - ndotv, 3.0) * 0.11;
        vec3 fiberTint = mix(vec3(0.94, 0.95, 1.02), vec3(1.04, 1.01, 0.96), heather);
        surf.albedo = surf.albedo * fiberTint * (0.83 + 0.24 * heather) * mix(1.0, 0.90 + 0.20 * weave, closeW) * cav
                    + vec3(peach) * (surf.albedo + vec3(0.04));
        surf.roughness = clamp(surf.roughness + (0.5 - heather) * 0.16 + (0.5 - weave) * 0.10 * closeW - peach * 0.35, 0.56, 0.95);
        if (fineW > 0.05) {
            float dwX = (valueNoise2D(vec2(u.x * 185.0 + 0.35, u.y * 92.0)) - valueNoise2D(vec2(u.x * 185.0 - 0.35, u.y * 92.0))) * 0.14 * fineW;
            float dwY = (valueNoise2D(vec2(u.x * 185.0, u.y * 92.0 + 0.35)) - valueNoise2D(vec2(u.x * 185.0, u.y * 92.0 - 0.35))) * 0.14 * fineW;
            surf.normal = safeNormalize(surf.normal + (hit.tangent * dwX + hit.bitangent * dwY), surf.normal);
        }
    } else if (tag == 6u) {
        // 6: Avatar human skin micro-pore roughness + pre-integrated warm reddish-amber dermal wrap-SSS terminator!
        float tone = valueNoise2D(hit.uv * 28.0 + vec2(1.7, 6.2));
        float pore = valueNoise2D(hit.uv * 165.0 + vec2(4.3, 8.9));
        float closeW = coastalFadeOut(0.8, 8.0, hit.t);
        vec3 sunD = safeNormalize(uSettings.sunDirIntensity.xyz, vec3(0.25, 0.78, 0.56));
        float ndotl = dot(surf.normal, sunD);
        // Warm hemoglobin scatter peaking right across the shadow terminator (eliminates cool grey shadow skin!)
        float termBand = smoothstep(-0.38, 0.20, ndotl) * (1.0 - smoothstep(0.08, 0.56, ndotl));
        float sunPow = clamp(uSettings.sunDirIntensity.w * 0.00001, 0.0, 1.5);
        surf.albedo *= mix(vec3(0.97, 0.96, 0.97), vec3(1.04, 1.00, 0.97), tone);
        surf.albedo = mix(surf.albedo, surf.albedo * vec3(1.10, 0.98, 0.92) + vec3(0.014, 0.005, 0.003), termBand * 0.36);
        surf.emissive += surf.albedo * vec3(1.0, 0.38, 0.20) * (termBand * 42.0 * sunPow);
        surf.roughness = clamp(surf.roughness + (pore - 0.5) * 0.12 * closeW, 0.39, 0.56);
    } else if (tag == 7u) {
        // 7: Natural coastal hedges & palm fronds with view-dependent backlit chlorophyll translucency & shadowed-underside lift
        float bio = valueNoise3D(hit.pos * 1.15 + vec3(5.3, 2.1, 7.8)) * 0.65
                  + valueNoise3D(hit.pos * 3.80 + vec3(1.9, 6.4, 3.2)) * 0.35;
        vec3 sunD = safeNormalize(uSettings.sunDirIntensity.xyz, vec3(0.25, 0.78, 0.56));
        float backView = pow(clamp(dot(-V, sunD) * 0.5 + 0.5, 0.0, 1.0), 3.0);
        float underLift = coastalFadeOut(-0.55, 0.25, surf.normal.y) * 0.08;
        vec3 leafShift = mix(vec3(0.88, 0.94, 0.85), vec3(1.06, 1.04, 0.84), bio);
        surf.albedo *= leafShift * (0.90 + 0.22 * bio + underLift);
        // Astra LOOKDEV_SPEC Directive #5: Remove additive green foliage emission; rely purely on physical BSDF leaf transmission!
        surf.roughness = clamp(surf.roughness + (0.5 - bio) * 0.14, 0.51, 0.74);
    } else if (tag == 8u) {
        // 8: Avatar Marschner/Kajiya-Kay dual-lobe warm chestnut hair sheen + sunlit translucent grazing rim strands!
        vec2 u = hit.uv;
        float lock   = valueNoise2D(vec2(u.x * 54.0, u.y * 7.5) + vec2(2.7, 4.1));
        float strand = valueNoise2D(vec2(u.x * 168.0, u.y * 14.0) + vec2(8.3, 1.9)) * 0.65
                     + valueNoise2D(vec2(u.x * 340.0, u.y * 26.0) + vec2(3.1, 6.5)) * 0.35;
        float closeW = coastalFadeOut(1.0, 14.0, hit.t);
        float cav    = 1.0 - clamp(normDev * 0.38, 0.0, 0.18);
        vec3 hairTint = mix(vec3(0.92, 0.86, 0.84), vec3(1.28, 1.12, 0.92), strand);
        // Lift crushed near-black shadow hair into rich natural brunette/chestnut base (zero glossy Darth Vader helmet!)
        surf.albedo = max(surf.albedo, vec3(0.036, 0.024, 0.018)) * hairTint * (0.88 + 0.34 * mix(lock, strand, 0.65)) * cav;
        vec3 sunD = safeNormalize(uSettings.sunDirIntensity.xyz, vec3(0.25, 0.78, 0.56));
        vec3 H = safeNormalize(V + sunD, surf.normal);
        vec3 hairT = safeNormalize(hit.bitangent + surf.normal * ((strand - 0.5) * 0.22), hit.bitangent);
        // Primary (R) soft cuticle sheen + shifted secondary (TRT) warm chestnut halo
        vec3 T1 = safeNormalize(hairT + surf.normal * 0.08, hairT);
        vec3 T2 = safeNormalize(hairT - surf.normal * 0.16, hairT);
        float sinTH1 = sqrt(max(0.0, 1.0 - dot(T1, H) * dot(T1, H)));
        float sinTH2 = sqrt(max(0.0, 1.0 - dot(T2, H) * dot(T2, H)));
        float lobeR   = pow(sinTH1, 32.0) * 0.34;
        float lobeTRT = pow(sinTH2, 11.0) * (0.42 + 0.58 * strand);
        float ndotv = clamp(dot(surf.normal, V), 0.0, 1.0);
        float rimGlow = pow(1.0 - ndotv, 2.4) * (0.35 + 0.65 * clamp(dot(surf.normal, sunD) * 0.5 + 0.6, 0.0, 1.0));
        float sunPow = clamp(uSettings.sunDirIntensity.w * 0.00001, 0.0, 1.5);
        vec3 trtCol = max(surf.albedo * 2.2, vec3(0.20, 0.13, 0.09));
        float sunLit = smoothstep(-0.15, 0.45, dot(surf.normal, sunD));
        surf.emissive += (vec3(0.96, 0.92, 0.86) * lobeR + trtCol * (lobeTRT * 1.05 + rimGlow * 0.55)) * (78.0 * sunPow * sunLit);
        surf.roughness = clamp(surf.roughness + (0.5 - strand) * 0.20 * closeW, 0.30, 0.54);
        if (closeW > 0.08) {
            float hs = (valueNoise2D(vec2(u.x * 168.0 + 0.4, u.y * 14.0)) - valueNoise2D(vec2(u.x * 168.0 - 0.4, u.y * 14.0))) * 0.14 * closeW;
            surf.normal = safeNormalize(surf.normal + hit.tangent * hs, surf.normal);
        }
    } else if (tag == 9u) {
        // 9: Weathered coastal cedar shakes & roof shingles (shake-to-shake warm/umber variation, vertical wood grain & lap shadows)
        vec3 wp = hit.pos;
        // Measure exposure along the pitch instead of stretching courses on low slopes.
        float course = wp.y * 4.8 / max(.06, length(hit.geomN.xz));
        float courseId = floor(course);
        float runCoord = (abs(hit.geomN.x) > abs(hit.geomN.z)) ? wp.z : wp.x;
        float shakeId  = floor(runCoord * 5.2 + fract(courseId * 0.37) * 3.1);
        float shakeRnd = valueNoise2D(vec2(shakeId * 1.73 + 2.1, courseId * 2.41 + 5.7));
        float grain    = valueNoise3D(vec3(wp.x * 28.0, wp.y * 4.5, wp.z * 28.0) + vec3(3.1, 1.4, 7.2));
        float lapFrac  = fract(course);
        float lapShade = smoothstep(0.0, 0.16, lapFrac);
        float cav      = 1.0 - clamp(normDev * 0.62 * distFade, 0.0, 0.30);
        vec3 shakeTint = mix(vec3(0.84, 0.82, 0.86), vec3(1.14, 1.01, 0.86), shakeRnd);
        surf.albedo *= shakeTint * (0.76 + 0.40 * shakeRnd) * (0.88 + 0.24 * grain) * mix(0.74, 1.0, lapShade) * cav;
        surf.roughness = clamp(surf.roughness + (0.5 - grain) * 0.20 + (shakeRnd - 0.5) * 0.14, 0.48, 0.96);
        if (distFade > 0.08) {
            float gX = valueNoise3D(vec3(wp.x * 36.0 + 0.25, wp.y * 5.0, wp.z * 36.0)) - valueNoise3D(vec3(wp.x * 36.0 - 0.25, wp.y * 5.0, wp.z * 36.0));
            surf.normal = safeNormalize(surf.normal + hit.tangent * (gX * 0.20 * distFade), surf.normal);
        }
    } else if (tag == 10u) {
        // 10: Ringed California Queen Palm trunks, coastal bark & weathered timber (annular leaf-scar rings + vertical wood fibers)
        vec3 wp = hit.pos;
        float warp = valueNoise3D(wp * 2.2 + vec3(4.1, 1.3, 6.7));
        float ring = sin(wp.y * 23.0 + warp * 2.8) * 0.5 + 0.5;
        float fib  = valueNoise3D(vec3(wp.x * 18.0, wp.y * 3.2, wp.z * 18.0) + vec3(2.5, 7.1, 4.3)) * 0.62
                   + valueNoise3D(vec3(wp.x * 46.0, wp.y * 8.0, wp.z * 46.0) + vec3(8.2, 1.9, 3.6)) * 0.38;
        float cav  = 1.0 - clamp(normDev * 0.64 * distFade, 0.0, 0.32);
        vec3 barkTint = mix(vec3(0.90, 0.84, 0.78), vec3(1.06, 1.06, 1.09), ring * 0.65 + fib * 0.35);
        surf.albedo *= barkTint * (0.78 + 0.28 * ring + 0.16 * fib) * cav;
        surf.roughness = clamp(surf.roughness + (0.5 - fib) * 0.20, 0.54, 0.97);
        if (distFade > 0.06) {
            float bX = valueNoise3D(vec3(wp.x * 26.0 + 0.22, wp.y * 4.5, wp.z * 26.0)) - valueNoise3D(vec3(wp.x * 26.0 - 0.22, wp.y * 4.5, wp.z * 26.0));
            float bY = cos(wp.y * 23.0 + warp * 2.8) * 0.35;
            surf.normal = safeNormalize(surf.normal + (hit.tangent * bX + hit.bitangent * bY) * (0.18 * distFade), surf.normal);
        }
    } else if (tag == 11u) {
        // 11: Architectural plate glass (crisp coastal wind/roller waviness + lived-in interior venetian blind / room bounce hint!)
        vec3 wp = hit.pos;
        float wX = valueNoise3D(wp * 1.45 + vec3(0.25, 0.0, 0.0)) - valueNoise3D(wp * 1.45 - vec3(0.25, 0.0, 0.0));
        float wY = valueNoise3D(wp * 1.45 + vec3(0.0, 0.25, 0.0)) - valueNoise3D(wp * 1.45 - vec3(0.0, 0.25, 0.0));
        float dust = valueNoise3D(wp * 4.2 + vec3(7.3, 2.9, 5.1));
        surf.normal = safeNormalize(surf.normal + (hit.tangent * wX + hit.bitangent * wY) * (0.0085 * distFade), surf.normal);
        surf.roughness = clamp(surf.roughness + (dust - 0.45) * 0.022, 0.018, 0.068);
        // Subtle sunlit interior venetian blind & warm apartment room bounce visible straight-on (fades naturally at grazing Fresnel angles!)
        float ndotv = clamp(abs(dot(surf.normal, V)), 0.0, 1.0);
        float fres = 0.048 + 0.952 * pow(1.0 - ndotv, 5.0);
        float slat = 0.55 + 0.45 * sin(wp.y * 125.0 + valueNoise3D(wp * 1.2) * 1.5);
        float roomVar = valueNoise3D(floor(wp * 0.32) * 3.7 + vec3(1.3, 2.9, 5.1));
        float blindMask = smoothstep(0.18, 0.85, valueNoise3D(vec3(wp.x * 0.65, wp.y * 0.30, wp.z * 0.65) + vec3(4.2, 1.1, 7.8)));
        vec3 roomCol = mix(vec3(0.68, 0.74, 0.78), vec3(0.92, 0.84, 0.70), roomVar);
        float sunPow = clamp(uSettings.sunDirIntensity.w * 0.00001, 0.0, 1.5);
        surf.emissive += roomCol * ((1.0 - fres) * (0.14 + 0.56 * blindMask * slat) * 115.0 * sunPow);
        // Storm / overcast warm amber interior apartment window glow (reflects richly in wet Del Playa puddles!)
        float stormGlow = clamp(uSettings.weatherFx.z * 1.35 + smoothstep(55000.0, 18000.0, uSettings.sunDirIntensity.w) * 0.85, 0.0, 1.0);
        float roomOccupied = smoothstep(0.24, 0.68, roomVar);
        vec3 warmLamp = mix(vec3(1.00, 0.68, 0.30), vec3(1.00, 0.80, 0.48), blindMask);
        surf.emissive += warmLamp * ((1.0 - fres * 0.75) * (0.35 + 0.65 * slat) * roomOccupied * stormGlow * 340.0);
    } else if (tag == 12u) {
        // 12: Sunlit California coastal lawn & fescue turf (height-graded golden-green blade tips over rich emerald thatch!)
        vec2 p = hit.pos.xz;
        float meadow = valueNoise2D(p * 0.65 + vec2(5.3, 7.8)) * 0.58
                     + valueNoise2D(p * 2.40 + vec2(1.9, 3.2)) * 0.42;
        float blades = valueNoise2D(p * 28.0 + vec2(4.1, 8.6)) * 0.52
                     + valueNoise2D(p * 74.0 + vec2(9.2, 1.7)) * 0.48;
        float tipH = smoothstep(0.28, 0.88, blades);
        vec3 thatchTint = vec3(0.76, 0.96, 0.66);
        vec3 tipTint    = vec3(1.26, 1.28, 0.64);
        vec3 turfTint   = mix(thatchTint, tipTint, mix(meadow, tipH, 0.55));
        surf.albedo *= turfTint * (0.86 + 0.40 * mix(meadow, tipH, 0.52));
        surf.roughness = clamp(surf.roughness + (0.5 - blades) * 0.22, 0.40, 0.85);
        if (distFade > 0.06) {
            float tX = valueNoise2D(p * 42.0 + vec2(0.3, 0.0)) - valueNoise2D(p * 42.0 - vec2(0.3, 0.0));
            float tZ = valueNoise2D(p * 42.0 + vec2(0.0, 0.3)) - valueNoise2D(p * 42.0 - vec2(0.0, 0.3));
            surf.normal = safeNormalize(surf.normal + (hit.tangent * tX + hit.bitangent * tZ) * (0.18 * distFade), surf.normal);
        }
    } else if (tag == 13u) {
        // 13: Avatar athletic sneakers (bind-pose sole height hit.color.r & heel-to-toe hit.color.g -> crisp white midsole, dark tread, knit/suede upper!)
        float h01 = clamp(hit.color.r, 0.0, 1.0);
        float z01 = clamp(hit.color.g, 0.0, 1.0);
        vec2 u = hit.uv;
        float knit = valueNoise2D(u * 145.0 + vec2(3.1, 5.7)) * 0.55
                   + (sin(u.x * 460.0) * sin(u.y * 460.0) * 0.5 + 0.5) * 0.45;
        float suede = valueNoise2D(u * 95.0 + vec2(7.3, 2.4));
        float closeW = coastalFadeOut(0.7, 9.0, hit.t);
        float treadMask   = 1.0 - smoothstep(0.09, 0.14, h01);
        float midsoleMask = smoothstep(0.11, 0.16, h01) * (1.0 - smoothstep(0.33, 0.37, h01));
        float weltMask    = smoothstep(0.34, 0.36, h01) * (1.0 - smoothstep(0.39, 0.42, h01));
        float upperMask   = smoothstep(0.38, 0.43, h01);
        float counterMask = clamp((1.0 - smoothstep(0.20, 0.30, z01)) + smoothstep(0.72, 0.84, z01), 0.0, 1.0);
        // Subtle sidewalk scuffs near sole bottom + crisp off-white vulcanized rubber midsole + charcoal/slate knit upper
        vec3 treadCol   = vec3(0.048, 0.050, 0.055) * (0.85 + 0.30 * suede);
        vec3 midsoleCol = vec3(0.76, 0.75, 0.71) * (0.90 + 0.14 * smoothstep(0.12, 0.34, h01)) * (0.94 + 0.10 * suede);
        vec3 weltCol    = vec3(0.09, 0.10, 0.12);
        vec3 knitCol    = vec3(0.14, 0.16, 0.21) * (0.84 + 0.32 * knit);
        vec3 suedeCol   = vec3(0.085, 0.092, 0.112) * (0.86 + 0.26 * suede);
        vec3 upperCol   = mix(knitCol, suedeCol, counterMask * 0.85);
        float cav       = 1.0 - clamp(normDev * 0.55, 0.0, 0.25);
        surf.albedo = (treadCol * treadMask + midsoleCol * midsoleMask + weltCol * weltMask + upperCol * upperMask) * cav;
        surf.roughness = treadMask * 0.78 + midsoleMask * 0.52 + weltMask * 0.62 + upperMask * mix(0.72, 0.86, counterMask);
        surf.metallic = 0.0;
        if (closeW > 0.08) {
            float rib = (midsoleMask > 0.4)
                ? (sin(z01 * 180.0) * 0.05)
                : ((valueNoise2D(u * 145.0 + vec2(0.35, 0.0)) - valueNoise2D(u * 145.0 - vec2(0.35, 0.0))) * 0.16);
            surf.normal = safeNormalize(surf.normal + hit.tangent * (rib * closeW), surf.normal);
        }
    } else if (tag == 14u) {
        // 14: Avatar stretch-jersey athletic leggings (fine vertical micro-rib, soft contour grazing sheen & side-seam crease)
        vec2 u = hit.uv;
        float fine = valueNoise2D(vec2(u.x * 165.0, u.y * 58.0) + vec2(5.1, 2.3));
        float weave = valueNoise2D(vec2(u.x * 380.0, u.y * 190.0) + vec2(1.7, 8.4));
        float closeW = coastalFadeOut(0.8, 8.0, hit.t);
        float ndotv = clamp(dot(surf.normal, V), 0.0, 1.0);
        float jerseySheen = pow(1.0 - ndotv, 2.6) * 0.14;
        float cav = 1.0 - clamp(normDev * 0.68, 0.0, 0.30);
        surf.albedo = surf.albedo * mix(1.0, 0.94 + 0.12 * mix(fine, weave, 0.45), closeW) * cav
                    + vec3(jerseySheen * 0.90, jerseySheen * 0.94, jerseySheen * 1.05) * (surf.albedo + vec3(0.03));
        surf.roughness = clamp(surf.roughness + (0.5 - weave) * 0.07 * closeW - jerseySheen * 0.40, 0.48, 0.80);
        if (closeW > 0.12) {
            float dR = (valueNoise2D(vec2(u.x * 165.0 + 0.3, u.y * 58.0)) - valueNoise2D(vec2(u.x * 165.0 - 0.3, u.y * 58.0))) * 0.09 * closeW;
            surf.normal = safeNormalize(surf.normal + hit.tangent * dR, surf.normal);
        }
    } else if (tag == 15u) {
        // 15: Oxidized cast-iron manholes, coastal galvanized flashing, window tracks & weathered street metal
        vec3 wp = hit.pos;
        float pat  = valueNoise3D(wp * 3.2 + vec3(2.1, 6.7, 4.3)) * 0.60
                   + valueNoise3D(wp * 14.0 + vec3(8.5, 1.4, 3.2)) * 0.40;
        float pit  = valueNoise3D(wp * 42.0 + vec3(4.7, 9.2, 1.8));
        float rust = smoothstep(0.56, 0.86, valueNoise3D(wp * 2.4 + vec3(11.3, 3.1, 7.6))) * smoothstep(0.38, 0.78, pat);
        float salt = smoothstep(0.64, 0.90, valueNoise3D(wp * 5.8 + vec3(3.9, 8.4, 2.2))) * 0.16;
        float cav  = 1.0 - clamp(normDev * 0.60 * distFade, 0.0, 0.30);
        surf.albedo = surf.albedo * (0.82 + 0.34 * pat) * cav;
        surf.albedo = mix(surf.albedo, vec3(0.24, 0.11, 0.055), rust * 0.42);
        surf.albedo = mix(surf.albedo, surf.albedo + vec3(0.12, 0.12, 0.13), salt);
        surf.roughness = clamp(surf.roughness + (pit - 0.5) * 0.22 + rust * 0.26, 0.39, 0.88);
        if (distFade > 0.06) {
            float pX = valueNoise3D(wp * 38.0 + vec3(0.25, 0.0, 0.0)) - valueNoise3D(wp * 38.0 - vec3(0.25, 0.0, 0.0));
            float pZ = valueNoise3D(wp * 38.0 + vec3(0.0, 0.0, 0.25)) - valueNoise3D(wp * 38.0 - vec3(0.0, 0.0, 0.25));
            surf.normal = safeNormalize(surf.normal + (hit.tangent * pX + hit.bitangent * pZ) * (0.18 * distFade), surf.normal);
        }
    } else if (tag == 16u) {
        // 16: Woven coastal rattan / wicker patio chairs (alternating over-under reed weave relief, reed variation & crevice AO)
        vec3 wp = hit.pos;
        float uW = (abs(hit.geomN.x) > abs(hit.geomN.z)) ? wp.z : wp.x;
        float vW = wp.y + uW * 0.08;
        float cellU = floor(uW * 34.0);
        float cellV = floor(vW * 22.0);
        float fU = fract(uW * 34.0);
        float fV = fract(vW * 22.0);
        float checker = mod(cellU + cellV, 2.0);
        float overWave = (checker < 0.5) ? sin(fU * 3.14159) : sin(fV * 3.14159);
        float reedVar = valueNoise2D(vec2(cellU * 1.7 + 3.1, cellV * 2.3 + 5.7));
        float weaveAO = 0.62 + 0.38 * overWave;
        vec3 reedTint = mix(vec3(0.84, 0.78, 0.72), vec3(1.16, 1.06, 0.90), reedVar);
        surf.albedo *= reedTint * weaveAO * (0.86 + 0.24 * reedVar);
        surf.roughness = clamp(surf.roughness + (0.5 - overWave) * 0.22, 0.44, 0.84);
        if (distFade > 0.08) {
            float gU = (checker < 0.5) ? cos(fU * 3.14159) : 0.0;
            float gV = (checker >= 0.5) ? cos(fV * 3.14159) : 0.0;
            surf.normal = safeNormalize(surf.normal + (hit.tangent * gU + hit.bitangent * gV) * (0.24 * distFade), surf.normal);
        }
    } else if (tag == 17u) {
        // 17: Interior wide-plank California white oak hardwood (staggered planks, V-bevel seams, cathedral grain & satin polyurethane sheen)
        vec3 wp = hit.pos;
        vec2 p = (abs(hit.geomN.y) > 0.65) ? wp.xz : vec2(wp.x + wp.z, wp.y);
        float plankRow = floor(p.x * 5.6);
        float stagger = fract(plankRow * 0.381966) * 1.4;
        float plankCol = floor((p.y + stagger) * 0.65);
        float pRnd = valueNoise2D(vec2(plankRow * 2.13 + 4.1, plankCol * 3.47 + 1.9));
        float rowF = fract(p.x * 5.6);
        float colF = fract((p.y + stagger) * 0.65);
        float seam = smoothstep(0.0, 0.045, min(rowF, 1.0 - rowF)) * smoothstep(0.0, 0.015, min(colF, 1.0 - colF));
        float grain = valueNoise2D(vec2(p.x * 38.0 + valueNoise2D(p * 3.2) * 1.6, p.y * 4.5));
        vec3 oakTint = mix(vec3(0.91, 0.87, 0.82), vec3(1.09, 1.04, 0.96), pRnd);
        surf.albedo *= oakTint * (0.86 + 0.24 * pRnd) * (0.91 + 0.16 * grain) * mix(0.64, 1.0, seam);
        surf.roughness = clamp(surf.roughness + (0.5 - grain) * 0.10 + (1.0 - seam) * 0.24, 0.39, 0.84);
    } else if (tag == 18u) {
        // 18: Interior matte eggshell California drywall & satin architectural millwork/cabinets (subtle roller micro-peel & crevice grounding)
        vec3 wp = hit.pos;
        float peel = valueNoise3D(wp * 34.0 + vec3(1.7, 4.3, 2.9));
        float broad = valueNoise3D(wp * 1.1 + vec3(5.2, 2.1, 8.4));
        float cav = 1.0 - clamp(normDev * 0.45 * distFade, 0.0, 0.20);
        surf.albedo *= (0.95 + 0.08 * broad + (peel - 0.5) * 0.04) * cav;
        surf.roughness = clamp(surf.roughness + (peel - 0.5) * 0.08, 0.39, 0.94);
    } else if (tag == 19u) {
        // 19: Honed coastal Calacatta quartz countertops & large-format limestone porcelain tile (delicate mineral veining & satin stone sheen)
        vec3 wp = hit.pos;
        float mineral = valueNoise3D(wp * 6.5 + vec3(3.1, 7.2, 1.8)) * 0.60
                      + valueNoise3D(wp * 24.0 + vec3(8.4, 2.5, 6.1)) * 0.40;
        float cav = 1.0 - clamp(normDev * 0.48 * distFade, 0.0, 0.22);
        surf.albedo *= (0.92 + 0.14 * mineral) * cav;
        surf.roughness = clamp(surf.roughness + (0.5 - mineral) * 0.10, 0.39, 0.78);
    } else if (tag == 20u) {
        // 20: Woven coastal linen / boucle upholstery & hand-woven jute rug (tactile cross-weave + soft grazing fabric sheen)
        vec3 wp = hit.pos;
        float weave = valueNoise3D(wp * 42.0 + vec3(2.4, 6.1, 3.8)) * 0.55
                    + valueNoise3D(wp * 115.0 + vec3(7.3, 1.9, 5.2)) * 0.45;
        float ndotv = clamp(dot(surf.normal, V), 0.0, 1.0);
        float sheen = pow(1.0 - ndotv, 2.8) * 0.12;
        float cav = 1.0 - clamp(normDev * 0.60 * distFade, 0.0, 0.26);
        surf.albedo = surf.albedo * (0.86 + 0.26 * weave) * cav + vec3(sheen) * (surf.albedo + vec3(0.05));
        surf.roughness = clamp(surf.roughness + (0.5 - weave) * 0.14 - sheen * 0.30, 0.62, 0.96);
    } else if (tag == 21u) {
        // 21: Built-up coastal tar-and-gravel flat roof deck (crushed pea-gravel aggregate, ponding mineral rings & weathered bitumen seams)
        vec2 p = hit.pos.xz;
        float broad = valueNoise2D(p * 0.28 + vec2(4.2, 8.1)) * 0.60 + valueNoise2D(p * 1.15 + vec2(9.3, 2.7)) * 0.40;
        float peb   = valueNoise2D(p * 26.0 + vec2(3.1, 6.4)) * 0.55 + valueNoise2D(p * 74.0 + vec2(7.8, 1.2)) * 0.45;
        float stain = smoothstep(0.45, 0.85, valueNoise2D(p * 0.19 + vec2(12.4, 5.9))) * 0.24;
        float cav   = 1.0 - clamp(normDev * 0.65 * distFade, 0.0, 0.30);
        vec3 gravTint = mix(vec3(0.92, 0.94, 0.98), vec3(1.06, 1.01, 0.93), peb);
        surf.albedo *= gravTint * (0.76 + 0.44 * peb) * (0.88 + 0.22 * broad - stain) * cav;
        surf.roughness = clamp(surf.roughness + (peb - 0.5) * 0.22, 0.56, 0.96);
        if (distFade > 0.06) {
            float gX = valueNoise2D(p * 64.0 + vec2(0.28, 0.0)) - valueNoise2D(p * 64.0 - vec2(0.28, 0.0));
            float gZ = valueNoise2D(p * 64.0 + vec2(0.0, 0.28)) - valueNoise2D(p * 64.0 - vec2(0.0, 0.28));
            surf.normal = safeNormalize(surf.normal + (hit.tangent * gX + hit.bitangent * gZ) * (0.24 * distFade), surf.normal);
        }
    } else if (tag == 22u) {
        // 22: Dusk & storm-reactive coastal streetlamp refractor lens & sconce diffuser
        float duskStorm = clamp(1.32 - uSettings.sunDirIntensity.w * 0.0000095 + uSettings.weatherFx.z * 0.85, 0.12, 1.95);
        surf.emissive += vec3(1.00, 0.80, 0.50) * (1550.0 * duskStorm);
        surf.roughness = 0.35;
    } else if (tag == 23u) {
        // 23: Clear walk-in architectural glass (subtle coastal roller waviness + authentic Fresnel sky gleam, ZERO opaque blind wash!)
        vec3 wp = hit.pos;
        float wX = valueNoise3D(wp * 1.45 + vec3(0.25, 0.0, 0.0)) - valueNoise3D(wp * 1.45 - vec3(0.25, 0.0, 0.0));
        float wY = valueNoise3D(wp * 1.45 + vec3(0.0, 0.25, 0.0)) - valueNoise3D(wp * 1.45 - vec3(0.0, 0.25, 0.0));
        surf.normal = safeNormalize(surf.normal + (hit.tangent * wX + hit.bitangent * wY) * (0.006 * distFade), surf.normal);
        surf.roughness = clamp(surf.roughness, 0.015, 0.040);
    } else if (tag == 40u || tag == 41u) {
        vec2 p=hit.pos.xz;
        float grain=valueNoise2D(p*43.)-.5;
        float patchNoise=valueNoise2D(p*.68)-.5;
        surf.albedo*=1.+.32*patchNoise+.21*grain;
        if(tag==40u) surf.albedo+=vec3(.045,.013,-.006)*patchNoise;
        surf.roughness=.85+.09*grain;
    } else if (tag == 42u) {
        vec2 p=hit.pos.xz;
        float dry=smoothstep(.32,.81,.58*valueNoise2D(.19*p)+.29*valueNoise2D(.72*p+7.)
                                      +.13*valueNoise2D(3.5*p));
        // Keep the sward's green base under the tillers, even in drier patches.
        surf.albedo*=mix(vec3(.90,.94,.88),vec3(1.19,1.06,1.04),dry);
        surf.roughness+=.04*(dry-.5);
        float bladeFade=coastalFadeOut(3.,22.,hit.t);
        if(bladeFade>0.) {
            vec2 uv=mat2(.8,.6,-.6,.8)*p;
            vec2 blade=vec2(valueNoise2D(uv*vec2(103.,19.)),
                            valueNoise2D(p*vec2(24.,86.)+11.))-.5;
            surf.albedo*=1.+.33*(blade.x+blade.y)*bladeFade;
            surf.normal=safeNormalize(surf.normal+.31*bladeFade*vec3(blade.x,0.,blade.y),surf.normal);
            surf.roughness+=.06*blade.x*bladeFade;
        }
    } else if (tag == 43u) {
        // 43: Santa Ynez Mountain Range — multi-band California chaparral, oak canyon draws,
        // Sespe/Coldwater sandstone outcrops & physically smooth coastal marine-layer aerial perspective.
        vec2 p = hit.pos.xz;
        float h = hit.pos.y;
        float steep = clamp(1.0 - surf.normal.y, 0.0, 1.0);
        float macro = 0.55 * valueNoise2D(p * 0.0022) + 0.30 * valueNoise2D(p * 0.0068 + 7.3)
                    + 0.15 * valueNoise2D(p * 0.021 + 19.1);
        float strata = 0.5 + 0.5 * sin(h * 0.18 + 3.2 * valueNoise2D(p * 0.005));
        float canyon = smoothstep(0.32, 0.72, valueNoise2D(p * 0.0045 + vec2(3.1, -5.4)));
        float rockMask = smoothstep(0.18, 0.52, steep + 0.24 * (macro - 0.5) + 0.14 * strata);
        vec3 oakDraw = vec3(0.085, 0.115, 0.058);
        vec3 chaparral = mix(vec3(0.135, 0.155, 0.078), vec3(0.245, 0.215, 0.118), macro);
        vec3 sandstone = mix(vec3(0.41, 0.35, 0.25), vec3(0.55, 0.46, 0.33), strata);
        vec3 land = mix(mix(oakDraw, chaparral, canyon), sandstone, rockMask);
        // True Santa Barbara coastal marine-haze aerial perspective with elevation & distance
        float haze = clamp(1.0 - exp(-max(0.0, hit.t - 350.0) * 0.00024), 0.0, 0.78);
        vec3 hazeCol = mix(vec3(0.38, 0.46, 0.55), vec3(0.52, 0.58, 0.65), smoothstep(40.0, 520.0, h));
        surf.albedo = mix(land, hazeCol, haze);
        surf.roughness = mix(0.95, 0.88, rockMask);
    } else if (tag == 27u) {
        // 27: Physically filtered Santa Barbara Channel Pacific Ocean & UCSB Campus Lagoon.
        // Ray-footprint Nyquist Gaussian attenuation + Toksvig slope-variance-to-roughness transfer
        // permanently eliminates periodic horizon waffle-grid moire at every distance & grazing angle.
        vec2 p = hit.pos.xz;
        float t = uSettings.time;
        bool lagoon = (p.x > 520.0 && p.y > 105.0 && p.y < 225.0);
        float incidence = clamp(abs(dot(surf.normal, V)), 0.055, 1.0);
        float footprint = 2.0 * abs(uCam.invProj[1][1]) * hit.t / max(1.0, float(uSettings.height));
        float sigma = footprint / incidence; // projected pixel footprint in metres along the water plane
        surf.metallic = 0.0;
        vec2 slope = vec2(0.0);
        float unresVar = 0.0;
        if (lagoon) {
            // Sheltered brackish-emerald UCSB Campus Lagoon: delicate capillary wind streaks, zero harsh grid
            const vec2 dirs[4] = vec2[4](
                vec2(0.84, 0.54), vec2(-0.42, 0.91), vec2(0.27, -0.96), vec2(-0.92, -0.39)
            );
            const float ks[4] = float[4](1.15, 2.03, 3.47, 5.81);
            const float amps[4] = float[4](0.011, 0.0075, 0.0045, 0.0024);
            const float spds[4] = float[4](0.65, 0.92, 1.28, 1.65);
            vec2 warp = vec2(valueNoise2D(p * 0.08 + t * 0.03), valueNoise2D(p * 0.11 - t * 0.02 + 9.4)) - 0.5;
            vec2 q = p + warp * 1.4;
            for (int i = 0; i < 4; ++i) {
                float k = ks[i];
                float a = amps[i];
                float atten = exp(-0.5 * (sigma * k * 1.15) * (sigma * k * 1.15));
                float ph = dot(dirs[i], q) * k + t * spds[i];
                slope += dirs[i] * (a * k * cos(ph) * atten);
                unresVar += (a * k) * (a * k) * max(0.0, 1.0 - atten * atten);
            }
            float bank = length((p - vec2(722.0, 164.0)) / vec2(154.0, 37.0));
            float edgeDark = smoothstep(0.72, 1.02, bank);
            float patchV = valueNoise2D(p * 0.045) * 0.65 + valueNoise2D(p * 0.13 + 4.1) * 0.35;
            vec3 deepLagoon = mix(vec3(0.010, 0.046, 0.038), vec3(0.020, 0.088, 0.064), patchV);
            surf.albedo = mix(deepLagoon, vec3(0.018, 0.034, 0.022), edgeDark * 0.55);
            surf.roughness = clamp(sqrt(0.038 * 0.038 + clamp(unresVar * 0.55, 0.0, 0.12)), 0.036, 0.24);
        } else {
            // 8 non-commensurate irrational Santa Barbara Channel wave components (WNW swell + coastal wind sea)
            const vec2 dirs[8] = vec2[8](
                vec2( 0.28,  0.960), vec2(-0.19,  0.982), vec2( 0.53,  0.848), vec2(-0.46,  0.888),
                vec2( 0.77,  0.638), vec2(-0.71,  0.704), vec2( 0.14, -0.990), vec2( 0.91, -0.415)
            );
            const float ks[8] = float[8](0.165, 0.258, 0.412, 0.635, 0.985, 1.54, 2.41, 3.87);
            const float amps[8] = float[8](0.210, 0.145, 0.088, 0.056, 0.034, 0.021, 0.012, 0.0068);
            const float spds[8] = float[8](1.22,  1.54,  1.91,  2.36,  2.88,  3.52,  4.25,  5.18);
            vec2 warp = vec2(valueNoise2D(p * 0.022 + t * 0.018), valueNoise2D(p * 0.031 - t * 0.015 + 17.3)) - 0.5;
            vec2 q = p + warp * 6.5;
            float swellCrest = 0.0;
            for (int i = 0; i < 8; ++i) {
                float k = ks[i];
                float a = amps[i];
                // Gaussian Nyquist filter: cleanly suppresses sub-pixel wave frequencies before they alias!
                float atten = exp(-0.5 * (sigma * k * 1.25) * (sigma * k * 1.25));
                float ph = dot(dirs[i], q) * k + t * spds[i];
                float c = cos(ph);
                slope += dirs[i] * (a * k * c * atten);
                unresVar += (a * k) * (a * k) * max(0.0, 1.0 - atten * atten);
                if (i < 2) swellCrest += sin(ph) * (i == 0 ? 0.62 : 0.38);
            }
            // Add high-frequency capillary chop strictly within footprint resolution
            float capAtten = exp(-0.5 * (sigma * 5.2) * (sigma * 5.2));
            if (capAtten > 0.01) {
                vec2 cuv = p * 0.85 + vec2(0.17, -0.24) * t;
                vec2 eps = vec2(0.16, 0.0);
                vec2 chop = vec2(channelChop(cuv + eps) - channelChop(cuv - eps),
                                 channelChop(cuv + eps.yx) - channelChop(cuv - eps.yx));
                slope += chop * (0.20 * capAtten);
            }
            unresVar += 0.042 * (1.0 - capAtten * capAtten);

            // True Del Playa -> El Embarcadero -> Campus Point shoreline distance for bathymetry & surf break
            float coastZ = min(224.0, 86.5 + 0.13 * max(0.0, p.x) + 69.0 * smoothstep(260.0, 520.0, p.x));
            float shoreDist = p.y - coastZ + warp.x * 5.5;
            float shallow = 1.0 - smoothstep(2.0, 78.0, shoreDist);
            float sandbar = 1.0 - smoothstep(0.0, 22.0, shoreDist);
            // Organic breaking surf lines + lacy foam (smoothly fades out with distance, zero hard Z box!)
            float foamTex = 0.55 * channelChop(p * 0.42 + vec2(0.10, 0.24) * t)
                          + 0.45 * valueNoise2D(p * 1.15 - vec2(0.08, 0.35) * t + 5.1);
            float breakWave = smoothstep(0.28, 0.86, sin(shoreDist * 0.34 - t * 1.45 + warp.y * 3.5) * 0.5 + 0.5 + 0.28 * swellCrest);
            float surfBand = smoothstep(-2.0, 3.0, shoreDist) * (1.0 - smoothstep(14.0, 42.0, shoreDist));
            float swashBand = smoothstep(-2.0, 1.5, shoreDist) * (1.0 - smoothstep(2.5, 11.0, shoreDist));
            float foamMask = clamp(
                smoothstep(0.46, 0.82, foamTex + 0.36 * breakWave) * surfBand * 0.85
                + smoothstep(0.32, 0.72, foamTex + 0.25) * swashBand * 0.92,
                0.0, 1.0) * coastalFadeOut(180.0, 620.0, hit.t);
            vec3 pelagic = vec3(0.004, 0.023, 0.062);
            vec3 coastalTeal = vec3(0.011, 0.088, 0.104);
            vec3 emeraldShoal = vec3(0.028, 0.158, 0.156);
            vec3 waterCol = mix(mix(pelagic, coastalTeal, shallow), emeraldShoal, sandbar * 0.65);
            surf.albedo = mix(waterCol, vec3(0.84, 0.88, 0.90), foamMask * 0.82);
            // Toksvig roughness transfer: unresolved high-freq wave slopes become silky horizon sheen!
            float toksvigRough = sqrt(0.044 * 0.044 + clamp(unresVar * 0.38, 0.0, 0.28));
            surf.roughness = mix(clamp(toksvigRough, 0.042, 0.44), 0.62, foamMask);
        }
        surf.normal = safeNormalize(surf.normal + vec3(slope.x, 0.0, slope.y), surf.normal);
    }
}

// Keep all weather data and both layer normals in the existing gbuffer.
// Encode two lacquer slopes, flake variation and rain exposure in the
// mantissa of a finite positive float. Only valid for painted primaries.
float vehicleLayerMeta(HitSurface hit,vec3 N,vec3 V,float metal,float rain) {
    float pixel=2.*abs(uCam.invProj[1][1])*hit.t/
                (max(1.,float(uSettings.height))*max(.1,abs(dot(N,V))));
    vec3 p=hit.partPos;
    vec3 tilt=vec3(0.);
    float gain=0.;
    if(pixel<.018) {
        vec3 ripple=vec3(valueNoise3D(p*73.),valueNoise3D(p*81.+2.7),valueNoise3D(p*77.+9.3))-.5;
        tilt=ripple*.0022*(1.-smoothstep(.003,.018,pixel));
        if(pixel<.004) {
            vec3 fine=vec3(valueNoise3D(p*419.),valueNoise3D(p*468.+4.3),valueNoise3D(p*439.+8.1))-.5;
            tilt+=fine*.0012*(1.-smoothstep(.0007,.004,pixel));
            if(metal>.01) {
                // Aggregate flake clusters. Unresolved variance decays with
                // footprint, leaving the measured mean in the binder BRDF.
                float cluster=valueNoise3D(p*639.+11.)-.5;
                float micro=valueNoise3D(p*3125.+5.)-.5;
                gain=(.80*cluster*(1.-smoothstep(.00048,.0024,pixel))+
                      1.12*micro*(1.-smoothstep(.00008,.00045,pixel)))*(metal<.2?.45:1.);
            }
        }
    }
    vec3 t,b;buildONB(N,t,b);
    vec3 slope=tilt-N*dot(tilt,N);
    uvec2 q=uvec2(round(clamp(vec2(dot(slope,t),dot(slope,b))*2400.,-31.,31.))+31.);
    uint exposure=rain<=-1.?1u+uint(round(clamp(-rain-1.,0.,1.)*62.)):0u;
    uint flake=uint(round(15.*gain)+15.);
    return uintBitsToFloat(0x3f800000u|q.x|(q.y<<6u)|(flake<<12u)|(exposure<<17u));
}
