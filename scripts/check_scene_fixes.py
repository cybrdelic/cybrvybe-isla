"""Private instrumented scenes. Cross projection with dispatch without changing the desktop."""
import argparse
import os
from unittest.mock import patch
import audit_scene_integration as audit

work = audit.agent.root / 'out/scene-fixes'


def observer(src):
    if src.name == 'dlss_context.cpp':
        key = 'createRes = NGX_VULKAN_CREATE_DLSSD_EXT1('
        return audit.one(src.read_text(encoding='utf-8-sig'), key,
            '''static bool failOnce = std::getenv("IV_TEST_RETRY") != nullptr;
            if (failOnce) { failOnce = false; return; }
            '''+key)
    if src.name == 'renderer.cpp':
        key = '    ensureEffectImages(false, false, false, false);'
        return audit.one(src.read_text(encoding='utf-8-sig'),key,'''    const bool eager = std::getenv("IV_TEST_EAGER") != nullptr;
    ensureEffectImages(eager, eager, eager, eager);''')
    if src.name == 'camera.cpp':
        return '#include <cstdlib>\n' + audit.one(src.read_text(encoding='utf-8-sig'),
            'm_proj = glm::perspective(fovY, aspect,',
            '''if (const char* a = std::getenv("IV_TEST_ASPECT")) aspect = float(std::atof(a));
    m_proj = glm::perspective(fovY, aspect,''')
    text = audit.instrument(src)
    if src.name == 'app_entry.cpp':
        key = 'const auto editorScale = settings.renderScale;'
        text = audit.one(text,key,'''if (privateSession && std::getenv("IV_TEST_RETRY") && interactiveFramesRendered == 8)
            settings.renderScale = .58f;
        if (privateSession && std::getenv("IV_TEST_EFFECTS")) {
            const auto frame = interactiveFramesRendered;
            settings.rainWetness = frame >= 24 && frame < 70 ? .25f : 0.f;
            settings.volumetricEnabled = frame >= 32 && frame < 70;
            scene.environment().fogDensity = settings.volumetricEnabled ? .01f : 0.f;
            settings.fireParticlesEnabled = frame >= 40 && frame < 56;
            scene.particleEmitters().clear();
            if (settings.fireParticlesEnabled) {
                ParticleEmitterGPU em{};
                em.posRadius = glm::vec4(-6.f,.25f,0.f,.25f);
                em.colorPower = glm::vec4(1.f,.5f,.25f,10.f);
                em.params = glm::vec4(0.f,1.f,.1f,1.f);
                em.extra.x = .5f;
                scene.particleEmitters().push_back(em);
                if (frame >= 48) {
                    em.params.x = 5.f;
                    scene.particleEmitters().push_back(em);
                }
            }
        }
        '''+key)
    if src.name == 'renderer_frame.cpp':
        key = 'if (m_frameIndex == 64u) {'
        text = audit.one(text,key,key+'''
        VkDeviceSize bytes = 0;
        for (auto* img : {&m_fluidVelA,&m_fluidVelB,&m_fluidFieldA,&m_fluidFieldB,&m_fluidPressA,
                &m_fluidPressB,&m_fluidSolidMask,&m_arenaVelA,&m_arenaVelB,&m_arenaFieldA,
                &m_arenaFieldB,&m_arenaPressA,&m_arenaPressB,&m_arenaSolidMask,&m_waterWaveA,
                &m_waterWaveB,&m_volFroxelCurr,&m_volFroxelPrev,&m_volFroxelAccum}) {
            VmaAllocationInfo info{};
            vmaGetAllocationInfo(m_ctx.allocator(), img->allocation, &info);
            bytes += info.size;
        }
        AETHER_INFO("AllocationTest","grid bytes %llu", (unsigned long long)bytes);''')
        key = 'vkCmdTraceRaysKHR(c, &m_pathtraceGiRt.rgen, &empty, &empty, &empty, m_renderWidth, m_renderHeight, 1);'
        assert text.count(key) == 2
        text = text.replace(key, '''const u32 trial = std::getenv("IV_PAD_TEST") ? (m_frameIndex / 8) % 8 : 0;
                constexpr u32 dx[]{0,1,8,32,160,0,0,160};
                constexpr u32 dy[]{0,0,0,0,0,1,32,32};
                street_perf::append("trial",trial);
                vkCmdTraceRaysKHR(c, &m_pathtraceGiRt.rgen, &empty, &empty, &empty, m_renderWidth+dx[trial], m_renderHeight+dy[trial], 1);''')
    return text


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('modes', nargs='+', choices=['build','sponza','sponzawide','isla','isla58','play','sponza58',
                                                'sponzaRetry','sponzaEager','sponza58Eager',
                                                'sponzaProjectedWide','sponzawideProjectedNarrow','sponzaPad','sponzawidePad','islaPad',
                                                'sponzaEffects','sponzaTall','sponzaShort','sponzaSquare','sponzaShift','sponzaHd'])
    p.add_argument('--frames', type=int, default=160)
    a = p.parse_args()
    audit.exe = work / 'observer.exe'
    for mode in a.modes:
        if mode == 'build':
            audit.detail.build(work, audit.exe, observer, ['app_entry','renderer_frame','camera','renderer','dlss_context'])
            continue
        with patch.dict(os.environ):
            os.environ.pop('IV_TEST_ASPECT', None)
            os.environ.pop('IV_PAD_TEST', None)
            os.environ.pop('IV_TEST_EFFECTS', None)
            os.environ.pop('IV_TEST_RETRY', None)
            os.environ.pop('IV_TEST_EAGER', None)
            if mode == 'sponzaRetry':
                os.environ['IV_TEST_RETRY']='1'
            if mode.endswith('Eager'):
                os.environ['IV_TEST_EAGER']='1'
                mode=mode.removesuffix('Eager')
            if mode=='sponzaEffects':
                os.environ['IV_TEST_EFFECTS']='1'
            if mode.endswith('Pad'):
                os.environ['IV_PAD_TEST'] = '1'
                if mode == 'islaPad':
                    mode = 'play'
            if 'Projected' in mode:
                os.environ['IV_TEST_ASPECT'] = str(16/9 if mode.endswith('Wide') else 4/3)
            sizes = {'sponzaTall':(1600,960),'sponzaShort':(1280,900),'sponzaSquare':(1440,960),
                     'sponzaShift':(1288,968),'sponzaHd':(1920,1080)}
            spawn = audit.agent.sp.Popen
            def sized(cmd,*args,**kwargs):
                if mode in sizes and '--capture-on-exit' in cmd:
                    cmd = list(cmd)
                    w,h = sizes[mode]
                    cmd[cmd.index('--width')+1] = str(w)
                    cmd[cmd.index('--height')+1] = str(h)
                return spawn(cmd,*args,**kwargs)
            with patch.object(audit.agent.sp,'Popen',sized):
                print(audit.run(mode,a.frames),flush=True)
