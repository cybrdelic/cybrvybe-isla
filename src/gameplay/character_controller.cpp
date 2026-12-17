#include "gameplay/character_controller.hpp"
#include "gameplay/destruction.hpp"
#include "gameplay/vehicle_sim.hpp"
#include "gameplay/street_life.hpp"
#include "scene/isla_vista/breeze.hpp"
#include "scene/simulature_forest/module.hpp"
#include "core/log.hpp"

#include <algorithm>
#include <cmath>
#include <glm/gtc/constants.hpp>
#include <glm/gtc/matrix_transform.hpp>

namespace aether {

namespace {
f32 wrapAnglePi(f32 a) {
    while (a >  glm::pi<f32>()) a -= glm::two_pi<f32>();
    while (a < -glm::pi<f32>()) a += glm::two_pi<f32>();
    return a;
}

struct SnapContinuityState {
    bool hasJointPrev2[128]{};
    glm::quat jointPrev2[128]{};
    bool hasCamVel = false;
    glm::vec3 camVel{0.0f};
    bool hasPrevHeadAnchor = false;
    glm::vec3 prevHeadAnchor{0.0f};
    f32 camDodgeYaw = 0.0f;
    f32 camDodgeHoldTimer = 0.0f;
    f32 camDodgeHoldVal = 0.0f;
    f32 camPullHoldTimer = 0.0f;
    f32 camPullHoldDist = 6.0f;
    bool hasRifleRotPrev = false;
    glm::quat rifleRotPrev{1.0f, 0.0f, 0.0f, 0.0f};
    bool hasRifleRelPrev = false, hasRifleRelVelPrev = false;
    glm::vec3 rifleRelPrev{0.0f}, rifleRelVelPrev{0.0f};
    bool hasPistolRotPrev = false;
    glm::quat pistolRotPrev{1.0f, 0.0f, 0.0f, 0.0f};
    bool hasPistolRelPrev = false, hasPistolRelVelPrev = false;
    glm::vec3 pistolRelPrev{0.0f}, pistolRelVelPrev{0.0f};
    void reset() { *this = SnapContinuityState{}; }
};
SnapContinuityState g_snapState;
} // namespace

void PlayableCharacterController::reset() {
    if (m_ragdoll) {
        m_ragdoll->shutdown();
        m_ragdoll.reset();
    }
    active = false;
    headlessPhysics = false;
    firstPerson = false;
    strafeLock = false;
    grounded = true;
    position = glm::vec3(0.0f);
    headWorldPos = glm::vec3(0.0f, 1.55f, 0.0f);
    velocity = glm::vec3(0.0f);
    charYawRad = -glm::half_pi<f32>();
    camYawRad = -glm::half_pi<f32>();
    camPitchRad = -0.045f;
    currArmDist = springArmDist;
    animState = CharacterAnimState::Idle;
    waveTimer = 0.0f;
    m_leanPitchRad = 0.0f;
    m_prevMoveYawRad = 0.0f;
    m_hasPrevMoveYaw = false;
    m_prevMoveVelXZ = glm::vec2(0.0f);
    m_yawRateSmooth = 0.0f;
    m_accelFwdSmooth = 0.0f;
    m_bankRollSmooth = 0.0f;
    m_drivePitchSmooth = 0.0f;
    m_turnLeadYawSmooth = 0.0f;
    m_stopBrakeCooldown = 0.0f;
    m_curbLiftSmooth = 0.0f;
    m_wallShoulderShift = 0.0f;
    m_sprintFovSmooth = 0.0f;
    m_landCompress = 0.0f;
    m_landCompressVel = 0.0f;
    m_wasAirborneAnim = false;
    m_prevAirVelY = 0.0f;
    m_footContact={};
    m_gaitPhase = 0.0f;
    m_camRollSmooth = 0.0f;
    m_firstPose = true;
    m_camAnchorInit = false;
    m_sprintZoomSmooth = 0.0f;
    m_slideCamHold = 0.0f;
    m_overheadCeilSmooth = 2.60f;
    m_camLiftSmooth = 0.02f;
    m_camShoulderSmooth = 0.22f;
    m_camPitchSmooth = -0.045f;
    m_camLotusLiftSmooth = 0.0f;
    m_camPosSmooth = glm::vec3(0.0f);
    m_camPosSmoothInit = false;
    m_cmdVTgt = 0.0f;
    m_cmdVyTgt = 0.0f;
    m_cmdWzTgt = 0.0f;
    m_cmdJump = false;
    m_cmdSlide = false;
    m_cmdCrouchHeld = false;
    m_cmdSprint = false;
    m_hasPendingStep = false;
    m_hasLookDir = false;
    m_cmdLookDir = glm::vec3(0.0f, 0.0f, 1.0f);
    m_cmdWeapon = {};
    m_cmdTactical = {};
    m_cmdCarStageCourtyard = false;
    m_cmdCarDoorOpen01 = 0.0f;
    m_cmdCarDriveSpeedMps = 0.0f;
    m_cmdConsoleActivated = false;
    m_cmdShowBackSlingRifle = false;
    m_cmdPistolMode = 0;
    m_cmdMeleeSmashPulse = false;
    m_cmdCamZoomBias = 0.0f;
    m_charAnthro.reset();
    m_rifleMetrics = {};
    m_shotgunMetrics = {};
    m_pistolMetrics = {};
    m_carMetrics = {};
    m_propMetricsReady = false;
    m_coverCornerLeanSmooth = 0.38f;
    m_ropeSimTime = 0.0f;
    m_leftForegripSmooth = 1.0f;
    m_rifleRightIkSmooth = 0.0f;
    m_rollRifleBlend = 0.0f;
    m_lowHidePoleBlend = 0.0f;
    m_pistolIkSmooth = 0.0f;
    m_rifleSmoothM = glm::mat4(1.0f);
    m_prevRifleChestW = glm::vec3(0.0f);
    m_hasRifleSmooth = false;
    m_prevBakedRifleRel = glm::vec3(0.0f);
    m_hasPrevBakedRifleRel = false;
    m_prevBakedPistolRel = glm::vec3(0.0f);
    m_hasPrevBakedPistolRel = false;
    m_holsterStartRifleM = glm::mat4(1.0f);
    m_hasHolsterStartRifle = false;
    m_pistolSmoothM = glm::mat4(1.0f);
    m_hasPistolSmooth = false;
    m_holsterStartPistolM = glm::mat4(1.0f);
    m_hasHolsterStartPistol = false;
    m_hasPrevFingers = false;
    m_colDebug.reset();
    g_snapState.reset();
    m_hipsJoint = m_spine2Joint = m_neckJoint = m_headJoint = m_lClavJoint = m_rClavJoint = -1;
    m_lUpLegJoint = m_lLegJoint = m_lFootJoint = m_lToeJoint = m_rUpLegJoint = m_rLegJoint = m_rFootJoint = m_rToeJoint = -1;
    m_inertJoints.clear();
    m_prevInertState.clear();
    m_hasPrevInertPelvis = m_hasPrevInertPelvisDp = m_prevInertWasKo = false;
    m_pelvisInertOff = glm::vec3(0.0f);
    m_pelvisInertTimer = 0.0f;
    m_rArmJoint = m_rForeJoint = m_rHandJoint = m_rMidJoint = -1;
    m_secondary.reset();
    m_lArmJoint = m_lForeJoint = m_lHandJoint = m_lMidJoint = -1;
    for (int f = 0; f < 5; ++f) for (int p = 0; p < 3; ++p) { m_lFingerJoints[f][p] = -1; m_rFingerJoints[f][p] = -1; }
    m_rifleWasVisible = false;
    m_shotgunWasVisible = false;
    m_pistolWasVisible = false;
    m_prevShotsFired = 0;
    m_shotFiredPending = false;
    m_muzzleFlashTimer = 0.0f;
    m_recoilKickM = 0.0f;
    m_wallPullback = m_sprintViewSmooth = 0.f;
    m_recoilFlipRad = 0.0f;
    m_recoilFlipVel = 0.0f;
    m_recoilPitchDeg = 0.0f;
    m_recoilPitchVel = 0.0f;
    m_recoilYawDeg = 0.0f;
    m_recoilYawVel = 0.0f;
    m_recoilRollDeg = 0.0f;
    m_recoilRollVel = 0.0f;
    m_recoilFovKick = 0.0f;
    m_adsAlpha = 0.0f;
    m_fpEyeHeightSmooth = 1.56f;
    m_fpEyeHeightInit = false;
    m_viewSwayX = 0.0f;
    m_viewSwayY = 0.0f;
    m_reticleSpread = 0.0f;
    m_hitMarkerTimer = 0.0f;
    m_effects={}; m_effectCursor=0;
    m_triggerPullSmooth = 0.0f;
    m_carActive = false;
    m_carBraking = false;
    m_carHitDone = false;
    m_carCourtyardInited = false;
    m_carPos = glm::vec3(54.5f, 0.0f, 14.05f);
    m_carYawRad = 0.0f;
    m_carSpeed = 0.0f;
    m_carPitchRad = 0.0f;
    m_carDoorRad = 0.0f;
    m_carWheelSpinRad = 0.0f;
}

void PlayableCharacterController::attachToSkeleton(Scene& scene, u32 skelId, glm::vec3 startPos, f32 startYawRad) {
    skeletonId = skelId;
    position = startPos;
    headWorldPos = startPos + glm::vec3(0.0f, 1.55f, 0.0f);
    velocity = glm::vec3(0.0f);
    charYawRad = startYawRad;
    camYawRad = startYawRad;
    camPitchRad = -0.14f;
    currArmDist = springArmDist;
    grounded = true;
    strafeLock = false;
    animState = CharacterAnimState::Idle;
    waveTimer = 0.0f;
    m_leanPitchRad = 0.0f;
    m_firstPose = true;
    m_camAnchorInit = false;
    m_sprintZoomSmooth = 0.0f;
    m_slideCamHold = 0.0f;
    m_overheadCeilSmooth = 2.60f;
    m_camLiftSmooth = 0.14f;
    m_camShoulderSmooth = 0.32f;
    m_camLotusLiftSmooth = 0.0f;
    m_camPosSmooth = glm::vec3(0.0f);
    m_camPosSmoothInit = false;
    m_cmdVTgt = 0.0f;
    m_cmdVyTgt = 0.0f;
    m_cmdWzTgt = 0.0f;
    m_cmdJump = false;
    m_cmdSlide = false;
    m_cmdCrouchHeld = false;
    m_cmdSprint = false;
    m_hasPendingStep = false;
    m_hasLookDir = false;
    m_cmdWeapon = {};
    m_cmdTactical = {};
    m_cmdCarStageCourtyard = false;
    m_cmdCarDoorOpen01 = 0.0f;
    m_cmdCarDriveSpeedMps = 0.0f;
    m_cmdConsoleActivated = false;
    m_cmdShowBackSlingRifle = false;
    m_cmdPistolMode = 0;
    m_cmdMeleeSmashPulse = false;
    m_cmdCamZoomBias = 0.0f;
    m_charAnthro.reset();
    m_rifleMetrics = {};
    m_shotgunMetrics = {};
    m_pistolMetrics = {};
    m_carMetrics = {};
    m_propMetricsReady = false;
    m_coverCornerLeanSmooth = 0.38f;
    m_ropeSimTime = 0.0f;
    m_leftForegripSmooth = 1.0f;
    m_rifleRightIkSmooth = 0.0f;
    m_rollRifleBlend = 0.0f;
    m_lowHidePoleBlend = 0.0f;
    m_pistolIkSmooth = 0.0f;
    m_rifleSmoothM = glm::mat4(1.0f);
    m_prevRifleChestW = glm::vec3(0.0f);
    m_hasRifleSmooth = false;
    m_prevBakedRifleRel = glm::vec3(0.0f);
    m_hasPrevBakedRifleRel = false;
    m_prevBakedPistolRel = glm::vec3(0.0f);
    m_hasPrevBakedPistolRel = false;
    m_holsterStartRifleM = glm::mat4(1.0f);
    m_hasHolsterStartRifle = false;
    m_pistolSmoothM = glm::mat4(1.0f);
    m_hasPistolSmooth = false;
    m_holsterStartPistolM = glm::mat4(1.0f);
    m_hasHolsterStartPistol = false;
    m_hasPrevFingers = false;
    m_colDebug.reset();
    g_snapState.reset();
    m_hipsJoint = m_spine2Joint = m_neckJoint = m_headJoint = m_lClavJoint = m_rClavJoint = -1;
    m_lUpLegJoint = m_lLegJoint = m_lFootJoint = m_lToeJoint = m_rUpLegJoint = m_rLegJoint = m_rFootJoint = m_rToeJoint = -1;
    m_inertJoints.clear();
    m_prevInertState.clear();
    m_hasPrevInertPelvis = m_hasPrevInertPelvisDp = m_prevInertWasKo = false;
    m_pelvisInertOff = glm::vec3(0.0f);
    m_pelvisInertTimer = 0.0f;
    m_rArmJoint = m_rForeJoint = m_rHandJoint = m_rMidJoint = -1;
    m_secondary.reset();
    m_lArmJoint = m_lForeJoint = m_lHandJoint = m_lMidJoint = -1;
    for (int f = 0; f < 5; ++f) for (int p = 0; p < 3; ++p) { m_lFingerJoints[f][p] = -1; m_rFingerJoints[f][p] = -1; }
    m_rifleWasVisible = false;
    m_shotgunWasVisible = false;
    m_pistolWasVisible = false;
    m_prevShotsFired = 0;
    m_shotFiredPending = false;
    m_muzzleFlashTimer = 0.0f;
    m_recoilKickM = 0.0f;
    m_wallPullback = m_sprintViewSmooth = 0.f;
    m_recoilFlipRad = 0.0f;
    m_recoilFlipVel = 0.0f;
    m_recoilPitchDeg = 0.0f;
    m_recoilPitchVel = 0.0f;
    m_recoilYawDeg = 0.0f;
    m_recoilYawVel = 0.0f;
    m_recoilRollDeg = 0.0f;
    m_recoilRollVel = 0.0f;
    m_recoilFovKick = 0.0f;
    m_adsAlpha = 0.0f;
    m_fpEyeHeightSmooth = 1.56f;
    m_fpEyeHeightInit = false;
    m_viewSwayX = 0.0f;
    m_viewSwayY = 0.0f;
    m_reticleSpread = 0.0f;
    m_hitMarkerTimer = 0.0f;
    m_effects={}; m_effectCursor=0;
    m_triggerPullSmooth = 0.0f;
    m_carActive = false;
    m_carBraking = false;
    m_carHitDone = false;
    m_carCourtyardInited = false;
    m_carPos = glm::vec3(54.5f, 0.0f, 14.05f);
    m_carYawRad = 0.0f;
    m_carSpeed = 0.0f;
    m_carPitchRad = 0.0f;
    m_carDoorRad = 0.0f;
    m_carWheelSpinRad = 0.0f;
    active = true;
    ensureGeometryMetrics(scene);

    clipIdle = scene.findAnimationClip(skelId, "Idle");
    clipWalk = scene.findAnimationClip(skelId, "Walk");
    clipTurn = scene.findAnimationClip(skelId, "Turn");
    clipWave = scene.findAnimationClip(skelId, "Wave");
    hasWaveClip = (skelId < scene.skeletons().size() && scene.skeletons()[skelId].clips.size() > 1 && clipWave != clipIdle);

    scene.setCharacterVisible(skelId, true);

    if (useActiveRagdoll) {
        if (!m_ragdoll) m_ragdoll = std::make_unique<ActiveRagdollBridge>();
        if (m_ragdoll->start(startPos, startYawRad) && skelId < scene.skeletons().size()) {
            m_ragdoll->bindSkeleton(scene.skeletons()[skelId]);
            // Apply initial standing pose immediately
            glm::vec3 pelvPos = startPos + glm::vec3(0.0f, 0.95f, 0.0f);
            glm::vec3 headPos = startPos + glm::vec3(0.0f, 1.58f, 0.0f);
            f32 yawOut = startYawRad;
            PhysicsWorld dummyPhys;
            m_ragdoll->stepAndApplyPose(
                scene, skelId, dummyPhys,
                0.0f, 0.0f, false, 0.001f,
                pelvPos, headPos, yawOut, m_firstPose,
                nullptr, 0.0f, useZeroRootPolicy);
            position = glm::vec3(pelvPos.x, startPos.y, pelvPos.z);
            headWorldPos = headPos;
            scene.stepAnimations(0.0f);
            return;
        }
        AETHER_WARN("Character", "cybr::motion unavailable — using clip animation fallback.");
    }

    if (skelId < scene.skeletons().size()) {
        scene.skeletons()[skelId].externalPoseMode = false;
    }
    scene.setCharacterAnimationState(skelId, clipIdle, 1.0f, 0.0f, true);
    glm::mat4 rootM = glm::translate(glm::mat4(1.0f), position)
                    * glm::rotate(glm::mat4(1.0f), charYawRad, glm::vec3(0.0f, 1.0f, 0.0f));
    scene.setCharacterRootTransform(skelId, rootM, false);
    scene.stepAnimations(0.0f);
}

void PlayableCharacterController::spawnOrAttach(Scene& scene, glm::vec3 startPos, f32 startYawRad) {
    u32 sid = scene.spawnPlayableCharacter(startPos, startYawRad);
    attachToSkeleton(scene, sid, startPos, startYawRad);
}

bool PlayableCharacterController::startHeadlessPhysics(Scene& scene, glm::vec3 startPos, f32 startYawRad) {
    skeletonId = UINT32_MAX;
    headlessPhysics = true;
    useActiveRagdoll = true;
    position = startPos;
    headWorldPos = startPos + glm::vec3(0.0f, 1.55f, 0.0f);
    velocity = glm::vec3(0.0f);
    charYawRad = startYawRad;
    camYawRad = startYawRad;
    camPitchRad = -0.14f;
    currArmDist = springArmDist;
    grounded = true;
    strafeLock = false;
    animState = CharacterAnimState::Idle;
    waveTimer = 0.0f;
    m_leanPitchRad = 0.0f;
    m_firstPose = true;
    m_camAnchorInit = false;
    m_sprintZoomSmooth = 0.0f;
    m_slideCamHold = 0.0f;
    m_overheadCeilSmooth = 2.60f;
    m_camLiftSmooth = 0.14f;
    m_camShoulderSmooth = 0.32f;
    m_camLotusLiftSmooth = 0.0f;
    m_camPosSmooth = glm::vec3(0.0f);
    m_camPosSmoothInit = false;
    m_cmdVTgt = 0.0f;
    m_cmdVyTgt = 0.0f;
    m_cmdWzTgt = 0.0f;
    m_cmdJump = false;
    m_cmdSlide = false;
    m_cmdCrouchHeld = false;
    m_cmdSprint = false;
    m_hasPendingStep = false;
    m_hasLookDir = false;
    m_cmdWeapon = {};
    m_cmdTactical = {};
    m_cmdCarStageCourtyard = false;
    m_cmdCarDoorOpen01 = 0.0f;
    m_cmdCarDriveSpeedMps = 0.0f;
    m_cmdConsoleActivated = false;
    m_cmdShowBackSlingRifle = false;
    m_cmdPistolMode = 0;
    m_cmdMeleeSmashPulse = false;
    m_cmdCamZoomBias = 0.0f;
    m_charAnthro.reset();
    m_rifleMetrics = {};
    m_shotgunMetrics = {};
    m_pistolMetrics = {};
    m_carMetrics = {};
    m_propMetricsReady = false;
    m_coverCornerLeanSmooth = 0.38f;
    m_ropeSimTime = 0.0f;
    m_leftForegripSmooth = 1.0f;
    m_rifleRightIkSmooth = 0.0f;
    m_rollRifleBlend = 0.0f;
    m_lowHidePoleBlend = 0.0f;
    m_pistolIkSmooth = 0.0f;
    m_rifleSmoothM = glm::mat4(1.0f);
    m_prevRifleChestW = glm::vec3(0.0f);
    m_hasRifleSmooth = false;
    m_prevBakedRifleRel = glm::vec3(0.0f);
    m_hasPrevBakedRifleRel = false;
    m_prevBakedPistolRel = glm::vec3(0.0f);
    m_hasPrevBakedPistolRel = false;
    m_holsterStartRifleM = glm::mat4(1.0f);
    m_hasHolsterStartRifle = false;
    m_pistolSmoothM = glm::mat4(1.0f);
    m_hasPistolSmooth = false;
    m_holsterStartPistolM = glm::mat4(1.0f);
    m_hasHolsterStartPistol = false;
    m_hasPrevFingers = false;
    m_colDebug.reset();
    g_snapState.reset();
    m_hipsJoint = m_spine2Joint = m_neckJoint = m_headJoint = m_lClavJoint = m_rClavJoint = -1;
    m_lUpLegJoint = m_lLegJoint = m_lFootJoint = m_lToeJoint = m_rUpLegJoint = m_rLegJoint = m_rFootJoint = m_rToeJoint = -1;
    m_inertJoints.clear();
    m_prevInertState.clear();
    m_hasPrevInertPelvis = m_hasPrevInertPelvisDp = m_prevInertWasKo = false;
    m_pelvisInertOff = glm::vec3(0.0f);
    m_pelvisInertTimer = 0.0f;
    m_rArmJoint = m_rForeJoint = m_rHandJoint = m_rMidJoint = -1;
    m_secondary.reset();
    m_lArmJoint = m_lForeJoint = m_lHandJoint = m_lMidJoint = -1;
    for (int f = 0; f < 5; ++f) for (int p = 0; p < 3; ++p) { m_lFingerJoints[f][p] = -1; m_rFingerJoints[f][p] = -1; }
    m_rifleWasVisible = false;
    m_shotgunWasVisible = false;
    m_pistolWasVisible = false;
    m_prevShotsFired = 0;
    m_shotFiredPending = false;
    m_muzzleFlashTimer = 0.0f;
    m_recoilKickM = 0.0f;
    m_wallPullback = m_sprintViewSmooth = 0.f;
    m_recoilFlipRad = 0.0f;
    m_recoilFlipVel = 0.0f;
    m_recoilPitchDeg = 0.0f;
    m_recoilPitchVel = 0.0f;
    m_recoilYawDeg = 0.0f;
    m_recoilYawVel = 0.0f;
    m_recoilRollDeg = 0.0f;
    m_recoilRollVel = 0.0f;
    m_recoilFovKick = 0.0f;
    m_adsAlpha = 0.0f;
    m_fpEyeHeightSmooth = 1.56f;
    m_fpEyeHeightInit = false;
    m_viewSwayX = 0.0f;
    m_viewSwayY = 0.0f;
    m_reticleSpread = 0.0f;
    m_hitMarkerTimer = 0.0f;
    m_effects={}; m_effectCursor=0;
    m_triggerPullSmooth = 0.0f;
    m_carActive = false;
    m_carBraking = false;
    m_carHitDone = false;
    m_carCourtyardInited = false;
    m_carPos = glm::vec3(54.5f, 0.0f, 14.05f);
    m_carYawRad = 0.0f;
    m_carSpeed = 0.0f;
    m_carPitchRad = 0.0f;
    m_carDoorRad = 0.0f;
    m_carWheelSpinRad = 0.0f;

    if (!m_ragdoll) m_ragdoll = std::make_unique<ActiveRagdollBridge>();
    if (!m_ragdoll->start(startPos, startYawRad)) {
        AETHER_ERROR("Character", "Headless physics failed: cybr::motion unavailable.");
        active = false;
        headlessPhysics = false;
        return false;
    }
    active = true;
    ensureGeometryMetrics(scene);
    // Mirror attachToSkeleton's initial 1ms standing tick against the real scene for 1:1 parity with Vulkan runs
    glm::vec3 pelvPos = startPos + glm::vec3(0.0f, 0.95f, 0.0f);
    glm::vec3 headPos = startPos + glm::vec3(0.0f, 1.58f, 0.0f);
    f32 yawOut = startYawRad;
    PhysicsWorld dummyPhys;
    m_ragdoll->stepHeadless(
        scene, dummyPhys,
        0.0f, 0.0f, false, 0.001f,
        pelvPos, headPos, yawOut,
        nullptr, 0.0f, useZeroRootPolicy);
    position = glm::vec3(pelvPos.x, startPos.y, pelvPos.z);
    headWorldPos = headPos;
    m_firstPose = false;
    return true;
}

void PlayableCharacterController::triggerShove(f32 forceN) {
    if (!isRagdollRunning()) return;
    // Auto-calibrate impulse: Phase 2 Zero-Root RL has 0.0N/0.0Nm magic pelvis support (195N is a genuine athletic shove catch!),
    // while Phase 1 Full-Gravity VMC absorbs a heavier 620N shoulder check.
    const f32 effForce = (forceN > 1.0f) ? forceN : (useZeroRootPolicy ? 195.0f : 340.0f);
    const f32 upLift   = useZeroRootPolicy ? 18.0f : 32.0f;
    const f32 durSec   = useZeroRootPolicy ? 0.14f : 0.14f;
    glm::vec3 fwd(std::sin(charYawRad), 0.0f, std::cos(charYawRad));
    glm::vec3 side(-fwd.z, 0.0f, fwd.x);
    glm::vec3 fAether = glm::normalize(side * 0.92f - fwd * 0.35f) * effForce + glm::vec3(0.0f, upLift, 0.0f);
    m_ragdoll->queueImpulse(2 /* thorax */, fAether, false, durSec);
}

void PlayableCharacterController::triggerKnockdown(f32 forceN) {
    if (!isRagdollRunning()) return;
    // Heavy oblique chest tackle -> 0% active ragdoll fall -> floor get-up -> natural walk-out!
    glm::vec3 fwd(std::sin(charYawRad), 0.0f, std::cos(charYawRad));
    glm::vec3 side(-fwd.z, 0.0f, fwd.x);
    glm::vec3 fAether = glm::normalize(-fwd * 0.88f + side * 0.42f) * forceN + glm::vec3(0.0f, 100.0f, 0.0f);
    m_ragdoll->queueImpulse(2 /* thorax */, fAether, true, 0.18f);
}

void PlayableCharacterController::resetRagdollPose(Scene& scene) {
    if (!isRagdollRunning()) return;
    m_ragdoll->resetPose(position, charYawRad);
    m_firstPose = true;
    scene.markCharacterSkeletonDirty(skeletonId);
}

void PlayableCharacterController::teleportTo(Scene& scene, glm::vec3 newPos, f32 newYawRad) {
    m_footContact={};
    m_curbLiftSmooth=0;
    m_wasAirborneAnim=false;
    m_landCompress=m_landCompressVel=m_prevAirVelY=0;
    position = newPos;
    headWorldPos = newPos + glm::vec3(0.0f, 1.55f, 0.0f);
    velocity = glm::vec3(0.0f);
    charYawRad = newYawRad;
    camYawRad = newYawRad;
    grounded = true;
    m_firstPose = true;
    m_camAnchorInit = false;
    m_camPosSmoothInit = false;
    m_fpEyeHeightInit = false;
    if (isRagdollRunning()) {
        m_ragdoll->resetPose(position, charYawRad);
        scene.markCharacterSkeletonDirty(skeletonId);
    }
    if (!headlessPhysics && skeletonId < scene.skeletons().size()) {
        const glm::mat4 rootM = glm::translate(glm::mat4(1.0f), position)
                              * glm::rotate(glm::mat4(1.0f), charYawRad, glm::vec3(0.0f, 1.0f, 0.0f));
        scene.setCharacterRootTransform(skeletonId, rootM, false);
        const bool isOpenWorld = (scene.activeShowcase() == ShowcaseSceneId::IslaVista || scene.activeShowcase() == ShowcaseSceneId::SimulatureForest);
        if(isOpenWorld) scene.setCharacterFirstPerson(skeletonId,firstPerson);
        else scene.setCharacterVisible(skeletonId,!firstPerson);
        m_hasPistolSmooth=false;
    }
}

void PlayableCharacterController::hideWeaponsAndOpticForVehicle(Scene& scene) {
    const glm::mat4 hideM = glm::translate(glm::mat4(1.0f), glm::vec3(0.0f, -25.0f, 0.0f));
    m_muzzleFlashTimer=0;
    m_effects={}; m_effectCursor=0;
    for(auto& slot:scene.effects)
        for(auto* group:{&slot.line,&slot.burst,&slot.fragment})
            if(!group->entries.empty()) scene.setDynamicPropTransform(*group,hideM,false,false);
    m_shotFiredPending = false;
    for (auto* effect : {&scene.muzzleFlashProp(), &scene.tracerBoltProp(),
                         &scene.bulletImpactProp(), &scene.shellCasingProp()})
        if (!effect->entries.empty()) scene.setDynamicPropTransform(*effect, hideM, false, false);
    const auto light = scene.muzzleLightIndex();
    if (light >= 0 && static_cast<std::size_t>(light) < scene.dynamicLights().size())
        scene.dynamicLights()[light].colorIntensity.w = 0.f;
    if (m_rifleWasVisible) {
        scene.setDynamicPropTransform(scene.actionRifleProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionRifleMagProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionRifleBoltProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionRifleG33Prop(), hideM, false, false);
        m_rifleWasVisible = false;
    }
    if (m_shotgunWasVisible) {
        scene.setDynamicPropTransform(scene.actionShotgunProp(), hideM, false, false);
        m_shotgunWasVisible = false;
    }
    if (m_pistolWasVisible) {
        scene.setDynamicPropTransform(scene.actionPistolProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionPistolSlideProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionPistolMagProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionPistolTriggerProp(), hideM, false, false);
        scene.setDynamicPropTransform(scene.actionPistolHammerProp(), hideM, false, false);
        m_pistolWasVisible = false;
    }
    scene.setPathTracedOptic(Scene::PathTracedOpticState{});
    if (!headlessPhysics && skeletonId < scene.skeletons().size()) {
        scene.setCharacterVisible(skeletonId, false);
    }
}

void PlayableCharacterController::step(Scene& scene, const PhysicsWorld& physics, PhysicalCamera& camera,
                                       const CharacterInput& input, f32 dt) {
    if (!active || (!headlessPhysics && skeletonId >= scene.skeletons().size())) return;
    if(!(dt>0)) return;
    const f32 safeDt=std::min(dt,.1f);

    if (input.toggleFirstPerson) {
        firstPerson = !firstPerson;
        m_hasPistolSmooth=false;
        m_camAnchorInit = m_camPosSmoothInit = false;
        // Clear arm/shoulder inertializer history on 1P <-> 3P camera cut so arms snap cleanly to the new camera-space/world-space grip with ZERO forearm-through-shoulder sweep!
        for (auto& sl : m_inertJoints) {
            if (sl.index == m_lClavJoint || sl.index == m_rClavJoint ||
                sl.index == m_lArmJoint  || sl.index == m_rArmJoint  ||
                sl.index == m_lForeJoint || sl.index == m_rForeJoint ||
                sl.index == m_lHandJoint || sl.index == m_rHandJoint) {
                sl.hasPrev = false;
                sl.timer = 0.0f;
                sl.offAng = 0.0f;
                if (sl.index >= 0 && sl.index < 128) g_snapState.hasJointPrev2[sl.index] = false;
            }
        }
        // Full-body 1st-person: hide ONLY head/hair/face/eyes while keeping real arms, hands, shirt sleeves & legs visible!
        if (!headlessPhysics) {
            if (scene.activeShowcase() == ShowcaseSceneId::IslaVista || scene.activeShowcase() == ShowcaseSceneId::SimulatureForest)
                scene.setCharacterFirstPerson(skeletonId, firstPerson);
            else
                scene.setCharacterVisible(skeletonId, !firstPerson);
        }
    }
    if (input.swapShoulder && !firstPerson) {
        m_shoulderSideTarget = -m_shoulderSideTarget;
    }
    if (input.toggleOpticZoom && firstPerson && input.weaponType == 1) {
        m_opticZoom3x = !m_opticZoom3x;
    }
    if (input.weaponType != 1 || !firstPerson) {
        // Keep m_opticZoom3x remembered per MK18, only decay smooth zoom when not in MK18 1P ADS
    }

    if (input.toggleStrafeLock) {
        strafeLock = !strafeLock;
        AETHER_INFO("Character", "Combat Strafe-Lock %s", strafeLock ? "ENABLED" : "DISABLED");
    }

    if (input.toggleZeroRoot) {
        useZeroRootPolicy = !useZeroRootPolicy;
        AETHER_INFO("Character", "Switched cybr::motion controller -> %s",
                    useZeroRootPolicy ? "Phase 2 Zero-Root RL (0.0 N / 0.0 Nm)"
                                      : "V7 AAA PhysAnim (200Hz + 7-DOF IK + Euphoria Ragdoll)");
    }

    if (input.toggleParkour) {
        enableParkour = !enableParkour;
        AETHER_INFO("Character", "Parkour Auto-Vault/Mantle Assist %s", enableParkour ? "ENABLED" : "DISABLED (Trip Ragdoll Active)");
    }

    if (input.toggleRagdoll) {
        useActiveRagdoll = !useActiveRagdoll;
        if (useActiveRagdoll) {
            if (!m_ragdoll) m_ragdoll = std::make_unique<ActiveRagdollBridge>();
            if (m_ragdoll->start(position, charYawRad)) {
                m_ragdoll->bindSkeleton(scene.skeletons()[skeletonId]);
                m_firstPose = true;
                AETHER_INFO("Character", "Switched to cybr::motion Active Ragdoll (%s)",
                            useZeroRootPolicy ? "Phase 2 Zero-Root RL" : "Phase 1 VMC");
            } else {
                useActiveRagdoll = false;
            }
        } else {
            scene.skeletons()[skeletonId].externalPoseMode = false;
            m_firstPose = true;
            AETHER_INFO("Character", "Switched to glTF clip animation mode");
        }
    }

    // 1. Update third-person / first-person camera look angles + weighty viewmodel sway & ADS smoothing
    camYawRad   = wrapAnglePi(camYawRad - glm::radians(input.lookDeltaYawDeg));
    camPitchRad = std::clamp(camPitchRad - glm::radians(input.lookDeltaPitchDeg),
                             glm::radians(-52.0f), glm::radians(48.0f));
    {
        const f32 swayDecay = std::exp(-12.5f * safeDt);
        m_viewSwayX = std::clamp(m_viewSwayX * swayDecay + input.lookDeltaYawDeg * 0.042f, -1.0f, 1.0f);
        m_viewSwayY = std::clamp(m_viewSwayY * swayDecay + input.lookDeltaPitchDeg * 0.042f, -1.0f, 1.0f);
        const bool wantAdsNow = (input.weaponType != 0) && input.weaponAds &&
                                (input.tacticalAction != cybr::motion::TacticalAction::ReloadWeapon);
        const f32 adsRate = wantAdsNow ? 18.0f : 14.5f;
        m_adsAlpha += ((wantAdsNow ? 1.0f : 0.0f) - m_adsAlpha) * (1.0f - std::exp(-adsRate * safeDt));
        if (input.weaponType == 0) m_adsAlpha = 0.0f;
    }

    glm::vec3 camFlatFwd(std::sin(camYawRad), 0.0f, std::cos(camYawRad));
    glm::vec3 camFlatRight(-camFlatFwd.z, 0.0f, camFlatFwd.x); // cross(camFlatFwd, +Y)
    glm::vec3 camLookDir = glm::normalize(glm::vec3(
        std::sin(camYawRad) * std::cos(camPitchRad),
        std::sin(camPitchRad),
        std::cos(camYawRad) * std::cos(camPitchRad)
    ));

    // 2. Desired horizontal direction relative to camera look basis
    glm::vec3 moveDir = camFlatFwd * input.moveForward + camFlatRight * input.moveRight;
    f32 moveMag = glm::length(moveDir);
    bool wantsMove = (moveMag > 0.05f);
    if (wantsMove) {
        moveDir /= moveMag;
        moveMag = std::min(1.0f, moveMag);
        waveTimer = 0.0f;
    }

    // ---- MODE A: CYBR::MOTION PURE C++20 76-MUSCLE ACTIVE RAGDOLL ----
    if (isRagdollRunning()) {
        if (input.shovePressed)     triggerShove(0.0f);
        if (input.knockdownPressed) triggerKnockdown(940.0f);

        const bool useStrafe = strafeLock || input.strafeLock || firstPerson;
        const bool street = (scene.activeShowcase()==ShowcaseSceneId::IslaVista || scene.activeShowcase()==ShowcaseSceneId::SimulatureForest);
        const bool openWorld = street;
        const f32 walkSpd    = useZeroRootPolicy ? 1.55f : (openWorld && !street ? 2.10f : walkSpeed);
        const f32 jogSpd     = openWorld ? 3.85f : 2.65f;
        const f32 sprintSpd  = useZeroRootPolicy ? 4.05f : (street ? std::min(sprintSpeed, 6.35f) : (openWorld ? 6.25f : std::min(sprintSpeed, 4.05f)));
        const f32 backSpd    = openWorld && !useZeroRootPolicy ? (input.weaponAds ? 1.25f : 1.75f) : 0.95f;
        const f32 strafeSpd  = useZeroRootPolicy ? 1.10f : (openWorld ? (input.weaponAds ? 1.45f : 2.05f) : 0.90f);
        const f32 maxWz      = useZeroRootPolicy ? 2.20f : (openWorld ? 7.20f : 2.60f);

        f32 vTgt  = 0.0f;
        f32 vyTgt = 0.0f;
        f32 wzTgt = 0.0f;

        if (useStrafe) {
            // Combat / First-Person Strafe-Lock: character tracks aim heading (or camera heading), W/S = fwd/backpedal, A/D = true lateral strafe!
            const f32 targetFaceYaw = input.hasAimYawOverride ? input.aimYawOverrideRad : camYawRad;
            f32 yawErr = wrapAnglePi(targetFaceYaw - charYawRad);
            wzTgt = std::clamp(yawErr * (openWorld ? 10.5f : 3.4f), -maxWz, maxWz);
            f32 fwdIn = std::clamp(input.moveForward, -1.0f, 1.0f);
            f32 rgtIn = std::clamp(input.moveRight,   -1.0f, 1.0f);
            const f32 fwdCap = input.weaponAds ? 1.80f : (input.sprint ? sprintSpd : (input.cruiseRun ? 3.20f : (openWorld ? 2.45f : walkSpd)));
            if (fwdIn >= 0.0f) {
                vTgt = fwdIn * fwdCap;
            } else {
                vTgt = fwdIn * backSpd;
            }
            // In right-handed Y-up (+Z fwd, +X left), cybr::motion lateralSpeedMps > 0 = strafe LEFT (`A`, moveRight = -1).
            vyTgt = -rgtIn * strafeSpd;
        } else if (wantsMove) {
            // Free 3rd-person exploration: character turns athletically into camera-relative movement vector!
            f32 targetYaw = std::atan2(moveDir.x, moveDir.z);
            f32 yawErr = wrapAnglePi(targetYaw - charYawRad);
            f32 absYaw = std::abs(yawErr);
            const f32 maxSpd = input.sprint ? sprintSpd : (input.cruiseRun ? jogSpd : walkSpd);
            if (useZeroRootPolicy) {
                // Phase 3 V3 Procedural-IK Zero-Root RL (0N/0Nm): silky banked curve sprints + smooth speed-aligned turning (ZERO sudden brake high-side!)
                f32 pivotWzLim = (absYaw > 1.05f) ? 1.85f : 2.15f;
                wzTgt = std::clamp(yawErr * 2.6f, -pivotWzLim, pivotWzLim);
                f32 align = (absYaw > 1.65f) ? 0.0f : std::max(0.32f, std::pow(std::max(0.0f, std::cos(absYaw)), 0.85f));
                vTgt = maxSpd * moveMag * align;
            } else if (openWorld) {
                // Smooth athletic plant-and-cut steering (eliminates sluggish sticky turning & backward ice-skating on sharp reversals!)
                const f32 cutAlign = glm::mix(0.45f, 1.0f, std::clamp(0.5f + 0.5f * std::cos(absYaw), 0.0f, 1.0f));
                const glm::vec3 desiredVel = moveDir * (maxSpd * moveMag * cutAlign);
                const glm::vec3 charFwd(std::sin(charYawRad), 0.0f, std::cos(charYawRad));
                const glm::vec3 charLeft(std::cos(charYawRad), 0.0f, -std::sin(charYawRad));
                vTgt  = std::clamp(glm::dot(desiredVel, charFwd),  -backSpd,   maxSpd);
                vyTgt = std::clamp(glm::dot(desiredVel, charLeft), -strafeSpd, strafeSpd);
                wzTgt = std::clamp(yawErr * 10.5f, -maxWz, maxWz);
            } else {
                // V7 AAA PhysAnim: razor-sharp, 1-frame responsive 360-deg steering & banked curve sprints!
                f32 turnLim = (absYaw > 1.25f) ? 2.60f : 2.85f;
                wzTgt = std::clamp(yawErr * 3.8f, -turnLim, turnLim);
                f32 align = (absYaw > 1.35f) ? 0.0f : std::max(0.25f, std::cos(absYaw));
                vTgt = maxSpd * moveMag * align;
            }
        }

        m_cmdVTgt       = vTgt;
        m_cmdVyTgt      = vyTgt;
        m_cmdWzTgt      = wzTgt;
        m_cmdLookDir    = camLookDir;
        m_hasLookDir    = true;
        m_cmdCrouchHeld = input.crouchHeld;
        m_cmdSprint     = input.sprint;
        if (input.jumpPressed)  m_cmdJump  = true;
        if (input.slidePressed) m_cmdSlide = true;

        // Wire tactical 3D weapon commands (Carbine / Shotgun / Pistol + ADS + Fire)
        m_cmdWeapon = {};
        if (input.weaponType != 0) {
            m_cmdWeapon.weaponType   = static_cast<cybr::motion::WeaponType>(std::min<u8>(input.weaponType, 3));
            m_cmdWeapon.stance       = input.weaponAds ? cybr::motion::WeaponStance::Ads :
                (street && input.weaponFire ? cybr::motion::WeaponStance::HipFire : cybr::motion::WeaponStance::LowReady);
            m_cmdWeapon.fire         = input.weaponFire;
            m_cmdWeapon.aimPitchRad  = input.weaponAimPitch;
            m_cmdWeapon.aimYawRelRad = input.weaponAimYawRel;
        }
        // Wire Tactical & Open-World commands (Cover, Draw/Holster, Reload, Loot Pickup, Inspect, Melee, Terminal, Car Drive!)
        m_cmdTactical.coverMode         = input.coverMode;
        m_cmdTactical.tacticalAction    = input.tacticalAction;
        m_cmdTactical.actionPhase01     = input.actionPhase01;
        m_cmdTactical.hasInteractTarget = input.hasInteractTarget;
        m_cmdTactical.interactTargetW   = input.interactTargetW;
        m_cmdTactical.interactYawRad    = input.interactYawRad;
        m_cmdTactical.steerWheelRad     = input.steerWheelRad;
        m_cmdCarStageCourtyard          = input.carStageCourtyard;
        m_cmdCarDoorOpen01              = input.carDoorOpen01;
        m_cmdCarDriveSpeedMps           = input.carDriveSpeedMps;
        m_cmdConsoleActivated           = input.consoleActivated;
        m_cmdShowBackSlingRifle         = input.showBackSlingRifle;
        m_cmdPistolMode                 = input.pistolMode;
        if (input.meleeSmashPulse) m_cmdMeleeSmashPulse = true;
        m_cmdSuppressParkour            = input.suppressAutoParkour;
        m_cmdCamZoomBias                = input.camZoomBias;
        if (input.resetChargerCar) {
            m_carActive   = false;
            m_carBraking  = false;
            m_carHitDone  = false;
            m_carCourtyardInited = false;
            m_carPos      = glm::vec3(54.5f, 0.0f, 14.05f);
            m_carYawRad   = 0.0f;
            m_carSpeed    = 0.0f;
            m_carPitchRad = 0.0f;
            m_carDoorRad  = 0.0f;
            m_carWheelSpinRad = 0.0f;
        }
        if (input.launchChargerCar && !m_carActive && !m_carHitDone) {
            m_carActive   = true;
            m_carBraking  = false;
            m_carCourtyardInited = false;
            m_carPos      = glm::vec3(53.5f, 0.0f, 14.05f);
            m_carYawRad   = 0.0f;
            m_carSpeed    = 2.5f;
            m_carPitchRad = 0.0f;
            m_carDoorRad  = 0.0f;
            AETHER_INFO("ActionCar", "1969 Dodge Charger R/T launched down South Boulevard from x=%.1f!", m_carPos.x);
        }

        m_hasPendingStep = true;
        return; // Executed in postPhysicsUpdate() right after physics.step() for exact DLSS-RR motion vectors!
    }

    // ---- MODE B: FALLBACK KINEMATIC CAPSULE + GLTF CLIP PLAYBACK ----
    scene.skeletons()[skeletonId].externalPoseMode = false;
    f32 targetSpeed = wantsMove ? ((input.sprint ? sprintSpeed : walkSpeed) * moveMag) : 0.0f;
    glm::vec3 desiredHorizVel = wantsMove ? (moveDir * targetSpeed) : glm::vec3(0.0f);

    f32 accelRate = grounded ? (wantsMove ? 14.0f : 16.0f) : 4.0f;
    f32 velAlpha = 1.0f - std::exp(-accelRate * safeDt);
    velocity.x += (desiredHorizVel.x - velocity.x) * velAlpha;
    velocity.z += (desiredHorizVel.z - velocity.z) * velAlpha;

    if (input.jumpPressed && grounded) {
        velocity.y = jumpVelocity;
        grounded = false;
        waveTimer = 0.0f;
    }

    physics.moveCharacterCapsule(scene, position, velocity, capsuleRadius, capsuleHeight, safeDt, grounded);

    f32 horizSpeed = std::hypot(velocity.x, velocity.z);
    if (wantsMove) {
        f32 targetYaw = std::atan2(moveDir.x, moveDir.z);
        f32 diff = wrapAnglePi(targetYaw - charYawRad);
        f32 rotAlpha = 1.0f - std::exp(-11.0f * safeDt);
        charYawRad = wrapAnglePi(charYawRad + diff * rotAlpha);
    } else if (firstPerson) {
        f32 diff = wrapAnglePi(camYawRad - charYawRad);
        charYawRad = wrapAnglePi(charYawRad + diff * (1.0f - std::exp(-12.0f * safeDt)));
    }

    f32 targetLean = (input.sprint && horizSpeed > 2.2f && grounded) ? glm::radians(6.5f) : 0.0f;
    m_leanPitchRad += (targetLean - m_leanPitchRad) * (1.0f - std::exp(-8.0f * safeDt));

    if (input.wavePressed && grounded && !wantsMove && hasWaveClip) waveTimer = 2.2f;
    if (waveTimer > 0.0f) waveTimer = std::max(0.0f, waveTimer - safeDt);

    CharacterAnimState nextState = CharacterAnimState::Idle;
    if (!grounded)               nextState = CharacterAnimState::Airborne;
    else if (horizSpeed > 2.25f) nextState = CharacterAnimState::Sprint;
    else if (horizSpeed > 0.22f) nextState = CharacterAnimState::Walk;
    else if (waveTimer > 0.0f && hasWaveClip) nextState = CharacterAnimState::Wave;

    f32 desiredPlayback = 1.0f;
    u32 desiredClip = clipIdle;
    f32 blendSec = 0.18f;
    if (nextState == CharacterAnimState::Walk) {
        desiredClip = clipWalk; desiredPlayback = std::clamp(horizSpeed / 1.32f, 0.75f, 1.35f); blendSec = 0.16f;
    } else if (nextState == CharacterAnimState::Sprint) {
        desiredClip = clipWalk; desiredPlayback = std::clamp(horizSpeed / 1.65f, 1.35f, 1.95f); blendSec = 0.14f;
    } else if (nextState == CharacterAnimState::Airborne) {
        desiredClip = clipWalk; desiredPlayback = 0.25f; blendSec = 0.12f;
    } else if (nextState == CharacterAnimState::Wave) {
        desiredClip = clipWave; desiredPlayback = 1.0f; blendSec = 0.22f;
    } else {
        desiredClip = clipIdle; desiredPlayback = 1.0f; blendSec = 0.22f;
    }
    animState = nextState;
    scene.setCharacterAnimationState(skeletonId, desiredClip, desiredPlayback, blendSec, true);

    glm::mat4 rootM = glm::translate(glm::mat4(1.0f), position)
                    * glm::rotate(glm::mat4(1.0f), charYawRad, glm::vec3(0.0f, 1.0f, 0.0f))
                    * glm::rotate(glm::mat4(1.0f), m_leanPitchRad, glm::vec3(1.0f, 0.0f, 0.0f));
    scene.setCharacterRootTransform(skeletonId, rootM, !m_firstPose);
    m_firstPose = false;
    headWorldPos = position + glm::vec3(0.0f, 1.56f, 0.0f);

    updateCameraRig(scene, physics, camera, safeDt);
}

void PlayableCharacterController::postPhysicsUpdate(Scene& scene, const PhysicsWorld& physics, PhysicalCamera& camera, f32 dt) {
    if (!active || !isRagdollRunning() || (!headlessPhysics && skeletonId >= scene.skeletons().size())) return;
    if(!(dt>0)) return;
    const f32 safeDt=std::min(dt,.1f);

    // Even when exiting Play mode into Orbit/Drone camera, keep the 76-muscle humanoid breathing & physics-reactive!
    f32 vTgt  = m_hasPendingStep ? m_cmdVTgt  : 0.0f;
    f32 vyTgt = m_hasPendingStep ? m_cmdVyTgt : 0.0f;
    f32 wzTgt = m_hasPendingStep ? m_cmdWzTgt : 0.0f;
    bool jmp  = m_hasPendingStep && m_cmdJump;
    bool sld  = m_hasPendingStep && m_cmdSlide;
    bool crh  = m_hasPendingStep && m_cmdCrouchHeld;
    bool spr  = m_hasPendingStep && m_cmdSprint;
    bool updateCam = m_hasPendingStep;
    if (!updateCam) {
        m_cmdVTgt = m_cmdVyTgt = m_cmdWzTgt = 0.0f;
        if (scene.activeShowcase()==ShowcaseSceneId::IslaVista || scene.activeShowcase()==ShowcaseSceneId::SimulatureForest) {
            m_cmdWeapon = {}; m_cmdTactical = {}; m_cmdPistolMode = false;
        }
    }
    const auto prevTel = m_ragdoll->telemetry();
    const glm::vec3* lookPtr = (m_hasPendingStep && m_hasLookDir && !prevTel.isKo && !prevTel.isGetup)
                                   ? &m_cmdLookDir : nullptr;
    m_cmdJump       = false;
    m_cmdSlide      = false;
    // Held state also drives the pose and camera later in this frame.
    // The next command overwrites it. A frame without a command clears it.
    m_cmdCrouchHeld = crh;
    m_cmdSprint     = spr;
    m_hasPendingStep = false;

    ensureGeometryMetrics(scene);

    // Stage & advance drivable Courtyard 1969 Dodge Charger BEFORE ragdoll step so driver seat + character move with 0-frame lag!
    if (updateCam && m_cmdCarStageCourtyard) {
        if (!m_carCourtyardInited) {
            m_carCourtyardInited = true;
            m_carActive = false;
            m_carBraking = false;
            m_carHitDone = false;
            m_carPos = glm::vec3(-1.5f, 0.0f, 13.4f);
            m_carYawRad = glm::pi<f32>(); // Nose points East (+X), driver door on North (-Z) facing Courtyard!
            m_carSpeed = 0.0f;
            m_carPitchRad = 0.0f;
            m_carDoorRad = 0.0f;
            m_carWheelSpinRad = 0.0f;
        }
        const f32 targetSpd = std::max(0.0f, m_cmdCarDriveSpeedMps);
        const bool isBraking = (targetSpd < m_carSpeed - 0.15f);
        const f32 accel = isBraking ? 9.5f : 5.2f;
        if (m_carSpeed < targetSpd) m_carSpeed = std::min(targetSpd, m_carSpeed + accel * safeDt);
        else                        m_carSpeed = std::max(targetSpd, m_carSpeed - accel * safeDt);
        // Car local nose is -X -> rotated by m_carYawRad around +Y gives world forward (-cos(yaw), 0, sin(yaw))
        const glm::vec3 carFwdW(-std::cos(m_carYawRad), 0.0f, std::sin(m_carYawRad));
        const f32 dDist = m_carSpeed * safeDt;
        m_carPos += carFwdW * dDist;
        m_carWheelSpinRad += dDist / std::max(0.18f, m_carMetrics.wheelRadius);
        const f32 tgtPitch = (m_carSpeed > 0.25f)
            ? (isBraking ? glm::radians(1.65f) : glm::radians(-0.95f))
            : 0.0f;
        m_carPitchRad += (tgtPitch - m_carPitchRad) * (1.0f - std::exp(-10.0f * safeDt));
        const f32 tgtDoor = std::clamp(m_cmdCarDoorOpen01, 0.0f, 1.0f) * glm::radians(68.0f);
        m_carDoorRad += (tgtDoor - m_carDoorRad) * (1.0f - std::exp(-14.0f * safeDt));
        if (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EnterCar ||
            m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::SeatedDrive ||
            m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::ExitCar) {
            m_cmdTactical.hasInteractTarget = true;
            m_cmdTactical.interactTargetW   = chargerDriverSeatWorld();
            // Car forward (+X when yaw=180 deg) in Y-up character yaw: atan2(fwd.x, fwd.z) = +pi/2!
            m_cmdTactical.interactYawRad    = std::atan2(carFwdW.x, carFwdW.z);
        }
    }

    // Forward auto-measured Character Anthropometry, Firearm ADS Reaches, Vehicle Bounds & Live Cover-Corner Raycast into cybr::motion!
    if (updateCam) {
        if (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Carbine ||
            m_cmdWeapon.weaponType == cybr::motion::WeaponType::Shotgun) {
            m_rifleMetrics.computeAdsReaches(m_charAnthro, m_cmdWeapon.adsRightDistM, m_cmdWeapon.adsLeftDistM);
        } else if (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol) {
            m_pistolMetrics.computeAdsReaches(m_charAnthro, m_cmdWeapon.adsRightDistM, m_cmdWeapon.adsLeftDistM);
        }
        m_cmdTactical.charCapsuleR        = m_charAnthro.capsuleRadius;
        m_cmdTactical.charPelvisToCrownM  = m_charAnthro.standingPelvisToCrown;
        m_cmdTactical.carDoorHingeOffFwdM = m_carMetrics.hingeOffFwdFromSeat();
        m_cmdTactical.carDoorHingeOffLatM = m_carMetrics.hingeOffLatFromSeat();
        m_cmdTactical.carDoorLenM         = m_carMetrics.doorLen;
        m_cmdTactical.carDoorMaxOpenRad   = glm::radians(68.0f);
        m_cmdTactical.carRoofRailRelY     = m_carMetrics.roofRailY;
        m_cmdTactical.carSteerOffFwdM     = m_carMetrics.driverSeatLocal.x - m_carMetrics.steeringWheelLocal.x;
        m_cmdTactical.carSteerOffUpM      = m_carMetrics.steeringWheelLocal.y - m_carMetrics.driverSeatLocal.y;
        m_cmdTactical.carSteerRadiusM     = m_carMetrics.steeringWheelRadius;

        // Live Physics-Raycast High-Cover Corner Clearance: probe laterally along charRightW until BOTH shoulder & full weapon barrel clear the cover corner!
        if (m_cmdTactical.coverMode == cybr::motion::CoverMode::HighPeekRight) {
            const glm::vec3 fwdW(std::sin(charYawRad), 0.0f, std::cos(charYawRad));
            const glm::vec3 rgtW(-fwdW.z, 0.0f, fwdW.x);
            const f32 barrelFwd = m_rifleMetrics.valid
                ? std::max(0.55f, m_rifleMetrics.muzzleTipLocal().x - m_rifleMetrics.gripAabb.center().x + 0.45f)
                : 1.05f;
            const f32 probeY = position.y + 1.24f;
            f32 solvedLat = 0.36f;
            for (int k = 0; k <= 14; ++k) {
                const f32 lat = 0.16f + static_cast<f32>(k) * 0.03f; // 0.16 .. 0.58 m
                const glm::vec3 oCenter = glm::vec3(position.x, probeY, position.z) + rgtW * lat;
                const glm::vec3 oLeft   = oCenter - rgtW * (m_charAnthro.hipRadius * 0.85f);
                const PhysicsRayHit hC = physics.raycast(scene, oCenter, fwdW, barrelFwd, true);
                const PhysicsRayHit hL = physics.raycast(scene, oLeft,   fwdW, barrelFwd, true);
                if (!hC.hit && !hL.hit) {
                    solvedLat = std::max(0.32f, lat + 0.06f);
                    break;
                }
            }
            m_coverCornerLeanSmooth += (solvedLat - m_coverCornerLeanSmooth) * (1.0f - std::exp(-10.0f * safeDt));
            m_cmdTactical.coverCornerLeanLatM = m_coverCornerLeanSmooth;
        }
    }

    const cybr::motion::WeaponCommand* weapPtr =
        (updateCam && m_cmdWeapon.weaponType != cybr::motion::WeaponType::None) ? &m_cmdWeapon : nullptr;
    const TacticalBridgeCommand* tactPtr = updateCam ? &m_cmdTactical : nullptr;
    glm::vec3 pelvPos = position + glm::vec3(0.0f, 0.95f, 0.0f);
    glm::vec3 headPos = headWorldPos;
    f32 yawOut = charYawRad;
    const bool effParkour = enableParkour && !(updateCam && m_cmdSuppressParkour);
    bool ok = headlessPhysics
        ? m_ragdoll->stepHeadless(
              scene, physics,
              vTgt, wzTgt, jmp, safeDt,
              pelvPos, headPos, yawOut,
              lookPtr, vyTgt, useZeroRootPolicy, weapPtr, sld, 1.051f, crh, spr, effParkour, tactPtr)
        : m_ragdoll->stepAndApplyPose(
              scene, skeletonId, physics,
              vTgt, wzTgt, jmp, safeDt,
              pelvPos, headPos, yawOut, m_firstPose,
              lookPtr, vyTgt, useZeroRootPolicy, weapPtr, sld, crh, spr, effParkour, tactPtr);
    if (!ok) {
        useActiveRagdoll = false;
        if (!headlessPhysics) scene.skeletons()[skeletonId].externalPoseMode = false;
        return;
    }

    const auto& tel = m_ragdoll->telemetry();
    glm::vec3 prevPos = position;
    const f32 floorRefY = m_ragdoll->lastFloorY();
    const bool isCarAct = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EnterCar ||
                           m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::SeatedDrive ||
                           m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::ExitCar);
    const bool lowRootState = tel.isSliding || tel.isKo || tel.isGetup || isCarAct;
    const f32 rawNextY = (lowRootState || !tel.isAirborne)
        ? floorRefY
        : std::max(floorRefY, pelvPos.y - 0.92f);
    position = glm::vec3(pelvPos.x, rawNextY, pelvPos.z);
    const glm::vec3 rawVel = (position - prevPos) / safeDt;
    velocity = m_firstPose ? rawVel : glm::mix(velocity, rawVel, 1.0f - std::exp(-24.0f * safeDt));
    headWorldPos = headPos;

    // Eliminate 180-deg inverted-pelvis atan2 gimbal flips on BackFlip/FrontFlip/RopeRelease/Roll without delaying stage turns!
    const bool isInvertedFlipOrRoll =
        (tel.parkourMode == "roll") ||
        (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::AcroBackFlip) ||
        (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::AcroFrontFlip) ||
        (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::AcroSideCartwheel) ||
        (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::RopeSwing);
    if (m_firstPose || tel.isKo) {
        charYawRad = yawOut;
    } else {
        const f32 dyaw = wrapAnglePi(yawOut - charYawRad);
        if (isInvertedFlipOrRoll && std::abs(dyaw) > glm::radians(45.0f)) {
            // Preserve true heading yaw ONLY when pelvis is inverted/tumbling during flips/rolls (kills 180-deg gimbal flips!)
        } else {
            const f32 maxYawStep = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::MeleeSpinKick)
                ? glm::radians(28.0f) : glm::radians(26.0f);
            charYawRad = wrapAnglePi(charYawRad + std::clamp(dyaw, -maxYawStep, maxYawStep));
        }
    }
    grounded = !tel.isAirborne && (tel.totalGrfN > 40.0f);

    if (tel.speed > 2.05f)      animState = CharacterAnimState::Sprint;
    else if (tel.speed > 0.18f) animState = CharacterAnimState::Walk;
    else                        animState = CharacterAnimState::Idle;

    // Tactile shot detection, recoil viewpunch springs, weapon audio & reticle spread (runs BEFORE camera so shots kick immediately!)
    {
        auto nextShotRand = [&]() -> f32 {
            m_shotRng = m_shotRng * 1664525u + 1013904223u;
            return static_cast<f32>((m_shotRng >> 8) & 0xFFFFu) * (1.0f / 65535.0f);
        };
        const auto wtReset = m_cmdWeapon.weaponType;
        if (wtReset != m_prevWeaponType) {
            m_prevWeaponType = wtReset;
            m_recoilFlipRad = m_recoilFlipVel = m_recoilKickM = 0.0f;
            m_recoilPitchDeg = m_recoilPitchVel = m_recoilYawDeg = m_recoilYawVel = 0.0f;
            m_recoilRollDeg = m_recoilRollVel = m_pistolWristRoll = m_pistolWristRollVel = 0.0f;
        }
        if (tel.weaponShotsFired > m_prevShotsFired) {
            m_prevShotsFired   = tel.weaponShotsFired;
            m_shotFiredPending = true;
            const auto wt      = m_cmdWeapon.weaponType;
            const f32 aimScale = firstPerson
                ? (0.62f + 0.38f * (1.0f - m_adsAlpha))
                : (0.76f + 0.24f * (1.0f - m_adsAlpha));
            const f32 rYaw  = nextShotRand() * 2.0f - 1.0f;
            const f32 rRoll = nextShotRand() * 2.0f - 1.0f;
            if (wt == cybr::motion::WeaponType::Shotgun) {
                m_rifleBoltKick=1.f;
                m_muzzleFlashTimer = 0.072f;
                m_recoilKickM      = std::min(0.056f, m_recoilKickM + (firstPerson ? 0.032f : 0.042f));
                m_recoilFlipVel   += glm::radians(firstPerson ? 52.0f : 64.0f);
                camPitchRad        = std::clamp(camPitchRad + glm::radians(aimScale * 1.10f), glm::radians(-52.0f), glm::radians(48.0f));
                m_recoilPitchVel  += aimScale * 42.0f;
                m_recoilYawVel    += aimScale * rYaw * 15.0f;
                m_recoilRollVel   += aimScale * rRoll * 22.0f;
                m_recoilFovKick    = std::min(0.095f, m_recoilFovKick + 0.064f);
                m_reticleSpread    = std::min(1.0f, m_reticleSpread + 0.58f);
                m_weaponAudio.playShot(2);
            } else if (wt == cybr::motion::WeaponType::Pistol) {
                // Snappy comped 2011 competition pistol impulse: reciprocating slide kick, hammer drop, crisp wrist flip & subtle roll torque!
                m_muzzleFlashTimer  = 0.044f;
                m_pistolSlideKick   = 1.0f;
                m_pistolHammerKick  = 1.0f;
                m_recoilKickM       = std::min(0.028f, m_recoilKickM + (firstPerson ? 0.015f : 0.018f));
                m_recoilFlipVel    += glm::radians(firstPerson ? 56.0f : 62.0f) * (0.72f + 0.28f * (1.0f - m_adsAlpha));
                m_pistolWristRollVel += glm::radians((rRoll * 0.65f + 0.35f) * 28.0f);
                camPitchRad         = std::clamp(camPitchRad + glm::radians(aimScale * 0.34f), glm::radians(-52.0f), glm::radians(48.0f));
                m_recoilPitchVel   += aimScale * 18.0f;
                m_recoilYawVel     += aimScale * rYaw * 5.2f;
                m_recoilRollVel    += aimScale * rRoll * 7.5f;
                m_recoilFovKick     = std::min(0.042f, m_recoilFovKick + 0.016f);
                m_reticleSpread     = std::min(1.0f, m_reticleSpread + 0.24f);
                m_weaponAudio.playShot(3);
            } else {
                m_muzzleFlashTimer = 0.056f;
                m_rifleBoltKick    = 1.0f;
                m_recoilKickM      = std::min(0.034f, m_recoilKickM + (firstPerson ? 0.016f : 0.022f));
                m_recoilFlipVel   += glm::radians(firstPerson ? 26.0f : 34.0f);
                camPitchRad        = std::clamp(camPitchRad + glm::radians(aimScale * 0.32f), glm::radians(-52.0f), glm::radians(48.0f));
                m_recoilPitchVel  += aimScale * 17.5f;
                m_recoilYawVel    += aimScale * rYaw * 7.5f;
                m_recoilRollVel   += aimScale * rRoll * 11.0f;
                m_recoilFovKick    = std::min(0.055f, m_recoilFovKick + 0.024f);
                m_reticleSpread    = std::min(1.0f, m_reticleSpread + 0.24f);
                m_weaponAudio.playShot(1);
            }
        } else if (tel.weaponShotsFired < m_prevShotsFired) {
            m_prevShotsFired = tel.weaponShotsFired;
        }
        auto stepSpring = [&](f32& x, f32& v, f32 k, f32 c, f32 lim) {
            const f32 h = safeDt * 0.5f;
            for (int i = 0; i < 2; ++i) {
                const f32 a = -k * x - c * v;
                v += a * h;
                x += v * h;
            }
            x = std::clamp(x, -lim, lim);
        };
        const bool pistolActive = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol);
        // Pistol gets crisp, high-frequency wrist return so double-taps lock straight back onto the collimated SRO dot!
        stepSpring(m_recoilFlipRad,  m_recoilFlipVel,  pistolActive ? 465.0f : 320.0f, pistolActive ? 34.0f : 28.0f, glm::radians(pistolActive ? 19.0f : 16.0f));
        stepSpring(m_pistolWristRoll, m_pistolWristRollVel, 420.0f, 32.0f, glm::radians(10.0f));
        stepSpring(m_recoilPitchDeg, m_recoilPitchVel, 260.0f, 26.0f, 6.5f);
        stepSpring(m_recoilYawDeg,   m_recoilYawVel,   240.0f, 26.0f, 3.2f);
        stepSpring(m_recoilRollDeg,  m_recoilRollVel,  260.0f, 27.0f, 3.5f);
        m_recoilKickM      *= std::exp((pistolActive ? -28.0f : -22.0f) * safeDt);
        m_recoilFovKick    *= std::exp(-18.0f * safeDt);
        m_pistolSlideKick  *= std::exp(-34.0f * safeDt);
        m_pistolHammerKick *= std::exp(-24.0f * safeDt);
        m_rifleBoltKick    *= std::exp(-32.0f * safeDt);
        const bool shotThisFrame = m_shotFiredPending;
        const f32 tgtG33Flip = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Carbine && m_opticZoom3x) ? 0.0f : 1.0f;
        m_g33FlipSmooth += (tgtG33Flip - m_g33FlipSmooth) * (1.0f - std::exp(-16.0f * safeDt));
        if (!shotThisFrame) {
            m_muzzleFlashTimer = std::max(0.0f, m_muzzleFlashTimer - safeDt);
        }
        for(auto& fx:m_effects){
        fx.m_tracerTimer       = std::max(0.0f, fx.m_tracerTimer - safeDt);
        fx.m_impactTimer       = std::max(0.0f, fx.m_impactTimer - safeDt);
        }
        m_hitMarkerTimer    = std::max(0.0f, m_hitMarkerTimer - safeDt);
        const f32 moveBloom = std::clamp(tel.speed / std::max(1.0f, sprintSpeed), 0.0f, 1.0f) * (1.0f - 0.72f * m_adsAlpha) * 0.36f
                            + (tel.isAirborne ? 0.35f : 0.0f);
        m_reticleSpread     = std::max(moveBloom, m_reticleSpread * std::exp(-8.5f * safeDt));
    }

    const bool street = (scene.activeShowcase() == ShowcaseSceneId::IslaVista || scene.activeShowcase() == ShowcaseSceneId::SimulatureForest);
    if (street) {
        if (updateCam) {
            updateCameraRig(scene, physics, camera, safeDt);
        }
        updateActionProps(scene, physics, updateCam ? &camera : nullptr, safeDt);
    } else {
        updateActionProps(scene, physics, nullptr, safeDt);
        if (updateCam) {
            updateCameraRig(scene, physics, camera, safeDt);
        }
    }
}

glm::vec3 PlayableCharacterController::chargerDriverSeatWorld() const {
    glm::mat4 carM = glm::translate(glm::mat4(1.0f), m_carPos)
                   * glm::rotate(glm::mat4(1.0f), m_carYawRad, glm::vec3(0.0f, 1.0f, 0.0f));
    return glm::vec3(carM * glm::vec4(m_carMetrics.driverSeatLocal, 1.0f));
}

glm::vec3 PlayableCharacterController::chargerDoorWaitWorld() const {
    glm::mat4 carM = glm::translate(glm::mat4(1.0f), m_carPos)
                   * glm::rotate(glm::mat4(1.0f), m_carYawRad, glm::vec3(0.0f, 1.0f, 0.0f));
    return glm::vec3(carM * glm::vec4(m_carMetrics.doorWaitLocal(m_charAnthro.capsuleRadius), 1.0f));
}

void PlayableCharacterController::ensureGeometryMetrics(Scene& scene) {
    if (!m_charAnthro.valid && !headlessPhysics && skeletonId < scene.skeletons().size()) {
        m_charAnthro = measureCharacterAnthropometry(scene, skeletonId);
        m_hipsJoint   = m_charAnthro.hipsJoint;
        m_spine2Joint = m_charAnthro.spine2Joint;
        m_neckJoint   = m_charAnthro.neckJoint;
        m_headJoint   = m_charAnthro.headJoint;
        m_rUpLegJoint = m_charAnthro.rUpLegJoint;
        m_rLegJoint   = m_charAnthro.rLegJoint;
        m_lArmJoint   = m_charAnthro.lArmJoint;
        m_lForeJoint  = m_charAnthro.lForeJoint;
        m_lHandJoint  = m_charAnthro.lHandJoint;
        m_lMidJoint   = m_charAnthro.lMidJoint;
        m_rArmJoint   = m_charAnthro.rArmJoint;
        m_rForeJoint  = m_charAnthro.rForeJoint;
        m_rHandJoint  = m_charAnthro.rHandJoint;
        m_rMidJoint   = m_charAnthro.rMidJoint;
        {
            const SkeletonData& sk = scene.skeletons()[skeletonId];
            m_lClavJoint = m_rClavJoint = -1;
            m_spineJoint = m_spine1Joint = -1;
            m_lUpLegJoint = m_lLegJoint = m_lFootJoint = m_lToeJoint = m_rFootJoint = m_rToeJoint = -1;
            m_inertJoints.clear();
            auto addInert = [&](i32 idx, bool isSh) {
                if (idx >= 0) {
                    JointInertialSlot sl{};
                    sl.index = idx;
                    sl.isShoulder = isSh;
                    m_inertJoints.push_back(sl);
                }
            };
            for (std::size_t ji = 0; ji < sk.joints.size(); ++ji) {
                std::string jn = detail_geom::toLowerCopy(sk.joints[ji].name);
                if (auto p = jn.rfind(':'); p != std::string::npos) jn = jn.substr(p + 1);
                const i32 idx = static_cast<i32>(ji);
                if (jn == "spine")          m_spineJoint  = idx;
                if (jn == "spine1")         m_spine1Joint = idx;
                if (jn == "leftshoulder")   m_lClavJoint  = idx;
                if (jn == "rightshoulder")  m_rClavJoint  = idx;
                if (jn == "leftupleg")      m_lUpLegJoint = idx;
                if (jn == "leftleg")        m_lLegJoint   = idx;
                if (jn == "leftfoot")       m_lFootJoint  = idx;
                if (jn == "lefttoebase")    m_lToeJoint   = idx;
                if (jn == "rightfoot")      m_rFootJoint  = idx;
                if (jn == "righttoebase")   m_rToeJoint   = idx;
                if (jn == "hips" || jn == "spine" || jn == "spine1" || jn == "spine2" ||
                    jn == "neck" || jn == "head" ||
                    jn == "leftforearm" || jn == "rightforearm" ||
                    jn == "lefthand" || jn == "righthand" ||
                    jn == "leftupleg" || jn == "rightupleg" ||
                    jn == "leftleg" || jn == "rightleg" ||
                    jn == "leftfoot" || jn == "rightfoot") {
                    addInert(idx, false);
                } else if (jn == "leftshoulder" || jn == "rightshoulder" ||
                           jn == "leftarm" || jn == "rightarm") {
                    addInert(idx, true);
                }
            }
            m_secondary.bind(scene, skeletonId);
        }
        for (int fi = 0; fi < 5; ++fi) {
            for (int pi = 0; pi < 3; ++pi) {
                m_lFingerJoints[fi][pi] = m_charAnthro.fingerJoints[0][fi][pi];
                m_rFingerJoints[fi][pi] = m_charAnthro.fingerJoints[1][fi][pi];
            }
        }
    }
    // Street props stream in after spawn. Empty groups cannot seed the pose cache.
    if (!m_propMetricsReady || (!m_rifleMetrics.valid && !scene.actionRifleProp().entries.empty()) ||
        (!m_shotgunMetrics.valid && !scene.actionShotgunProp().entries.empty()) ||
        (!m_pistolMetrics.valid && !scene.actionPistolProp().entries.empty())) {
        auto combineGroups = [](std::initializer_list<const Scene::DynamicPropGroup*> grps) {
            Scene::DynamicPropGroup out{};
            for (const auto* g : grps) {
                if (g) out.entries.insert(out.entries.end(), g->entries.begin(), g->entries.end());
            }
            return out;
        };
        const auto fullRifle = combineGroups({&scene.actionRifleProp(), &scene.actionRifleBoltProp(), &scene.actionRifleG33Prop()});
        const auto fullPistol = combineGroups({&scene.actionPistolProp(), &scene.actionPistolSlideProp(), &scene.actionPistolTriggerProp(), &scene.actionPistolHammerProp()});
        m_rifleMetrics   = measureFirearmMetrics(scene, fullRifle, &scene.actionRifleMagProp());
        m_shotgunMetrics = measureFirearmMetrics(scene, scene.actionShotgunProp(), nullptr);
        m_pistolMetrics  = measureFirearmMetrics(scene, fullPistol, &scene.actionPistolMagProp());
        m_carMetrics     = measureVehicleMetrics(scene, scene.actionCarProp(), scene.actionCarDoorLProp(),
                                                 scene.actionCarWheelsFProp(), scene.actionCarWheelsRProp());
        const auto& animated=scene.actionPistolHammerProp();
        const auto bounds=detail_geom::computePropGroupAabb(scene,animated);
        if(bounds.valid && !animated.entries.empty()){
            const auto authored=glm::vec3(animated.entries.front().localMatrix[3]);
            const auto nearest=glm::clamp(authored,bounds.min,bounds.max);
            m_animationPivot=glm::length(authored-nearest)<.001f ? authored : bounds.center();
        }
        m_propMetricsReady = true;
    }
}

void PlayableCharacterController::cacheHandJointIndices(Scene& scene) {
    ensureGeometryMetrics(scene);
}

namespace {
glm::mat3 orthonormalMat3(const glm::mat4& m) {
    glm::vec3 c0(m[0]), c1(m[1]), c2(m[2]);
    f32 l0 = glm::length(c0), l1 = glm::length(c1), l2 = glm::length(c2);
    if (l0 > 1e-6f) c0 /= l0;
    if (l1 > 1e-6f) c1 /= l1;
    if (l2 > 1e-6f) c2 /= l2;
    return glm::mat3(c0, c1, c2);
}

glm::quat shortestArcBetween(const glm::vec3& from, const glm::vec3& to) {
    f32 lf = glm::length(from), lt = glm::length(to);
    if (lf < 1e-5f || lt < 1e-5f) return glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
    glm::vec3 u = from / lf;
    glm::vec3 v = to / lt;
    f32 d = std::clamp(glm::dot(u, v), -1.0f, 1.0f);
    if (d > 0.99998f) return glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
    if (d < -0.99998f) {
        glm::vec3 ax = (std::abs(u.x) < 0.8f) ? glm::vec3(1.0f, 0.0f, 0.0f) : glm::vec3(0.0f, 0.0f, 1.0f);
        return glm::angleAxis(glm::pi<f32>(), glm::normalize(glm::cross(u, ax)));
    }
    glm::vec3 c = glm::cross(u, v);
    f32 s = std::sqrt((1.0f + d) * 2.0f);
    return glm::normalize(glm::quat(s * 0.5f, c.x / s, c.y / s, c.z / s));
}
} // namespace

void PlayableCharacterController::syncVehicleDriverAvatar(Scene& scene, const glm::mat4& vehicleWorldM,
                                                          const glm::vec3& seatHipLocal, const glm::vec3& steerPivotLocal,
                                                          f32 steerTiltRad, f32 steerAngleRad, bool hideAvatar, f32 seatedWeight, bool lowCabin) {
    if (headlessPhysics || skeletonId >= scene.skeletons().size()) return;
    scene.setCharacterFirstPerson(skeletonId, false);
    scene.setCharacterVisible(skeletonId, !hideAvatar);
    if (hideAvatar) return;

    ensureGeometryMetrics(scene);
    cacheHandJointIndices(scene);
    auto& skel = scene.skeletons()[skeletonId];
    skel.externalPoseMode = true;
    for (auto& j : skel.joints) {
        j.localTranslation = j.bindTranslation;
        j.localRotation    = j.bindRotation;
        j.localScale       = j.bindScale;
    }
    skel.updateWorldFromLocalPose();

    const glm::vec3 hipsBind = (m_hipsJoint >= 0) ? glm::vec3(skel.joints[static_cast<std::size_t>(m_hipsJoint)].worldMatrix[3])
                                                  : glm::vec3(0.0f, 0.92f, 0.0f);
    const glm::mat4 charRootM = vehicleWorldM * glm::translate(glm::mat4(1.0f), seatHipLocal - hipsBind*seatedWeight);

    auto aimJointC = [&](i32 ji, i32 childJi, const glm::vec3& desiredDirC) {
        if (ji < 0 || childJi < 0 || glm::length(desiredDirC) < 1e-4f) return;
        const glm::vec3 p0 = glm::vec3(skel.joints[static_cast<std::size_t>(ji)].worldMatrix[3]);
        const glm::vec3 p1 = glm::vec3(skel.joints[static_cast<std::size_t>(childJi)].worldMatrix[3]);
        const glm::vec3 curDir = p1 - p0;
        if (glm::length(curDir) < 1e-4f) return;
        const glm::quat dq = shortestArcBetween(curDir, glm::normalize(desiredDirC));
        const i32 par = skel.joints[static_cast<std::size_t>(ji)].parentIndex;
        const glm::quat qCurC = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(ji)].worldMatrix)));
        const glm::quat qParC = (par >= 0)
            ? glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(par)].worldMatrix)))
            : glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
        skel.joints[static_cast<std::size_t>(ji)].localRotation =
            glm::normalize(glm::inverse(qParC) * glm::normalize(dq * qCurC));
        skel.updateWorldFromLocalPose();
    };

    // Match thigh rise and shin angle to the footwell. Low sports seats
    // need raised knees to keep the shoes above the floor pan.
    const float sport = lowCabin ? 1.f : glm::clamp((.64f-seatHipLocal.y)/.24f,0.f,1.f);
    const float rise = glm::mix(-.08f, lowCabin ? .395f : .18f, sport);
    const float drop = glm::mix(.72f, lowCabin ? .303f : .51f, sport);
    aimJointC(m_lUpLegJoint,m_lLegJoint,{ .08f,rise,1.f});
    aimJointC(m_rUpLegJoint,m_rLegJoint,{-.08f,rise,1.f});
    const float reach=std::sqrt(1.f-drop*drop);
    aimJointC(m_lLegJoint,m_lFootJoint,{ .02f,-drop,reach});
    aimJointC(m_rLegJoint,m_rFootJoint,{-.02f,-drop,reach});
    // Recline at the lumbar spine and bring the head back to the road.
    aimJointC(m_spineJoint,m_spine2Joint>=0?m_spine2Joint:m_spine1Joint,
              {0.f,.98f,lowCabin?-.52f:-.16f});
    if(lowCabin) aimJointC(m_neckJoint,m_headJoint,{0.f,1.f,.12f});

    // Steering wheel rim grips transformed cleanly to world space matching Steering_Wheel column axis
    const glm::vec3 colAxis = glm::normalize(glm::vec3(0.0f, std::sin(steerTiltRad), -std::cos(steerTiltRad)));
    const glm::vec3 rimBaseRight = glm::vec3(-0.16f, 0.02f, -0.02f);
    const glm::vec3 rimBaseLeft  = glm::vec3( 0.16f, 0.02f, -0.02f);
    const glm::mat4 wheelSpin = glm::rotate(glm::mat4(1.0f), steerAngleRad, colAxis);
    const glm::vec3 lRimW = glm::vec3(vehicleWorldM * (glm::translate(glm::mat4(1.0f), steerPivotLocal) * wheelSpin * glm::vec4(rimBaseLeft, 1.0f)));
    const glm::vec3 rRimW = glm::vec3(vehicleWorldM * (glm::translate(glm::mat4(1.0f), steerPivotLocal) * wheelSpin * glm::vec4(rimBaseRight, 1.0f)));
    const glm::vec3 vehLeftW = glm::normalize(glm::vec3(vehicleWorldM[0]));
    const glm::vec3 vehUpW   = glm::normalize(glm::vec3(vehicleWorldM[1]));
    const glm::vec3 lPoleW   = glm::normalize(vehLeftW * 0.75f - vehUpW * 0.55f);
    const glm::vec3 rPoleW   = glm::normalize(-vehLeftW * 0.75f - vehUpW * 0.55f);
    solveTwoBoneArmIK(skel, charRootM, m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, lRimW, lPoleW, nullptr);
    solveTwoBoneArmIK(skel, charRootM, m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, rRimW, rPoleW, nullptr);
    // Curl fingers loosely around steering wheel rim
    auto setSeatedFingers = [&](const i32 fingers[5][3]) {
        for (int f = 0; f < 5; ++f) {
            const f32 ang = (f == 0) ? 0.42f : 0.65f;
            for (int ph = 0; ph < 3; ++ph) {
                const i32 ji = fingers[f][ph];
                if (ji < 0 || ji >= static_cast<i32>(skel.joints.size())) continue;
                skel.joints[static_cast<std::size_t>(ji)].localRotation =
                    skel.joints[static_cast<std::size_t>(ji)].bindRotation *
                    glm::angleAxis(ang * (ph == 0 ? 0.9f : 0.75f), glm::vec3(1.0f, 0.0f, 0.0f));
            }
        }
    };
    setSeatedFingers(m_lFingerJoints);
    setSeatedFingers(m_rFingerJoints);
    if(seatedWeight<1.f) for(auto& j:skel.joints)
        j.localRotation=glm::normalize(glm::slerp(j.bindRotation,j.localRotation,seatedWeight));
    skel.updateWorldFromLocalPose();

    scene.setCharacterRootTransform(skeletonId, charRootM, false);
    scene.markCharacterSkeletonDirty(skeletonId);
}

void PlayableCharacterController::solveTwoBoneArmIK(
    SkeletonData& skel, const glm::mat4& charRootM,
    i32 iArm, i32 iFore, i32 iHand, i32 iMid,
    const glm::vec3& targetPalmW, const glm::vec3& poleDirW,
    const glm::vec3* knownFingerDirW)
{
    if (iArm < 0 || iFore < 0 || iHand < 0) return;
    const glm::mat4 invRoot = glm::inverse(charRootM);
    const glm::vec3 targetPalmC = glm::vec3(invRoot * glm::vec4(targetPalmW, 1.0f));
    const glm::vec3 poleDirC = glm::normalize(glm::mat3(invRoot) * poleDirW);
    glm::vec3 knownPalmOffC(0.0f);
    const bool hasKnownF = (knownFingerDirW != nullptr && glm::length(*knownFingerDirW) > 1e-4f);
    if (hasKnownF) {
        knownPalmOffC = glm::normalize(glm::mat3(invRoot) * (*knownFingerDirW)) * (m_charAnthro.palmCenterFrac * m_charAnthro.palmLen);
    }

    // When final hand finger direction is known, targetWrist is CONSTANT -> 1 exact analytical pass = 0.000 mm with ZERO fixed-point oscillation!
    const int nPasses = hasKnownF ? 1 : 2;
    for (int pass = 0; pass < nPasses; ++pass) {
        skel.updateWorldFromLocalPose();
        const glm::vec3 S = glm::vec3(skel.joints[static_cast<std::size_t>(iArm)].worldMatrix[3]);
        const glm::vec3 E = glm::vec3(skel.joints[static_cast<std::size_t>(iFore)].worldMatrix[3]);
        const glm::vec3 W = glm::vec3(skel.joints[static_cast<std::size_t>(iHand)].worldMatrix[3]);
        glm::vec3 palmOff = knownPalmOffC;
        if (!hasKnownF && iMid >= 0) {
            const glm::vec3 M = glm::vec3(skel.joints[static_cast<std::size_t>(iMid)].worldMatrix[3]);
            palmOff = m_charAnthro.palmCenterFrac * (M - W);
        }
        const glm::vec3 Tw = targetPalmC - palmOff;
        const f32 L1 = glm::length(E - S);
        const f32 L2 = glm::length(W - E);
        if (L1 < 0.05f || L2 < 0.05f) return;

        glm::vec3 dVec = Tw - S;
        f32 dRaw = glm::length(dVec);
        if (dRaw < 1e-4f) return;
        const f32 D = std::clamp(dRaw, std::abs(L1 - L2) + 0.015f, (L1 + L2) - 0.004f);
        const glm::vec3 u = dVec / dRaw;

        const f32 cosA = std::clamp((L1 * L1 + D * D - L2 * L2) / (2.0f * L1 * D), -1.0f, 1.0f);
        const f32 sinA = std::sqrt(std::max(0.0f, 1.0f - cosA * cosA));

        glm::vec3 p = poleDirC - u * glm::dot(poleDirC, u);
        if (glm::length(p) < 1e-4f) {
            p = (E - S) - u * glm::dot(E - S, u);
        }
        if (glm::length(p) < 1e-4f) return;
        p = glm::normalize(p);

        const glm::vec3 Enew = S + u * (L1 * cosA) + p * (L1 * sinA);

        // Rotate upper arm so S->E aligns with S->Enew
        const glm::quat dqArm = shortestArcBetween(E - S, Enew - S);
        const i32 parArm = skel.joints[static_cast<std::size_t>(iArm)].parentIndex;
        const glm::quat qArmCurW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iArm)].worldMatrix)));
        const glm::quat qArmParW = (parArm >= 0)
            ? glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(parArm)].worldMatrix)))
            : glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
        skel.joints[static_cast<std::size_t>(iArm)].localRotation =
            glm::normalize(glm::inverse(qArmParW) * glm::normalize(dqArm * qArmCurW));

        skel.updateWorldFromLocalPose();

        // Rotate forearm so E2->W2 aligns with E2->Tw
        const glm::vec3 E2 = glm::vec3(skel.joints[static_cast<std::size_t>(iFore)].worldMatrix[3]);
        const glm::vec3 W2 = glm::vec3(skel.joints[static_cast<std::size_t>(iHand)].worldMatrix[3]);
        const glm::quat dqFore = shortestArcBetween(W2 - E2, Tw - E2);
        const glm::quat qForeCurW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iFore)].worldMatrix)));
        const glm::quat qForeParW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iArm)].worldMatrix)));
        skel.joints[static_cast<std::size_t>(iFore)].localRotation =
            glm::normalize(glm::inverse(qForeParW) * glm::normalize(dqFore * qForeCurW));
    }
    skel.updateWorldFromLocalPose();
}

void PlayableCharacterController::alignHandAndForearmTwist(
    SkeletonData& skel, const glm::mat4& charRootM,
    i32 iArm, i32 iFore, i32 iHand,
    const glm::vec3& desiredFingersW,
    const glm::vec3& desiredPalmNormalW)
{
    if (iArm < 0 || iFore < 0 || iHand < 0) return;
    const f32 fLen = glm::length(desiredFingersW);
    if (fLen < 1e-4f) return;
    const glm::vec3 fW = desiredFingersW / fLen;
    glm::vec3 nProj = desiredPalmNormalW - fW * glm::dot(desiredPalmNormalW, fW);
    const f32 nLen = glm::length(nProj);
    if (nLen < 1e-4f) return;
    const glm::vec3 nW = nProj / nLen;
    const glm::vec3 xW = glm::normalize(glm::cross(fW, nW)); // Right-handed: cross(+Y_fingers, +Z_palmIn) = +X

    // Verified Mixamo Vitruvian hand local basis: +Y = fingers, +Z = palm inward normal, +X = cross(+Y, +Z)
    const glm::mat3 rRootW = orthonormalMat3(charRootM);
    const glm::mat3 rTargetC = glm::transpose(rRootW) * glm::mat3(xW, fW, nW);
    const glm::quat qTargetC = glm::normalize(glm::quat_cast(rTargetC));

    skel.updateWorldFromLocalPose();
    const glm::quat qForeC = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iFore)].worldMatrix)));
    glm::quat qRel = glm::normalize(glm::inverse(qForeC) * qTargetC);
    if (qRel.w < 0.0f) qRel = -qRel;

    // Exact Swing-Twist decomposition around the TRUE ForeArm->Hand bone axis (handJ.localTranslation):
    // Rotating ForeArm around its exact longitudinal axis leaves the wrist world position 100.000% INVARIANT (0.00 mm drift!)
    // while distributing 65% of axial pronation/supination twist onto ForeArm (zero candy-wrapper wrist pinch!).
    const glm::vec3 handOff = skel.joints[static_cast<std::size_t>(iHand)].localTranslation;
    const f32 hOffLen = glm::length(handOff);
    const glm::vec3 foreAxis = (hOffLen > 1e-4f) ? (handOff / hOffLen) : glm::vec3(0.0f, 1.0f, 0.0f);
    const f32 twistProj = glm::dot(glm::vec3(qRel.x, qRel.y, qRel.z), foreAxis);
    const f32 twLen = std::hypot(qRel.w, twistProj);
    if (twLen > 1e-5f) {
        const f32 twistAng = 2.0f * std::atan2(twistProj / twLen, qRel.w / twLen);
        const f32 foreTwist = std::clamp(twistAng * 0.65f, -1.36f, 1.36f);
        const glm::quat qForeTwist = glm::angleAxis(foreTwist, foreAxis);
        auto& foreJ = skel.joints[static_cast<std::size_t>(iFore)];
        foreJ.localRotation = glm::normalize(foreJ.localRotation * qForeTwist);
        skel.updateWorldFromLocalPose();
    }

    const glm::quat qForeNewC = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iFore)].worldMatrix)));
    skel.joints[static_cast<std::size_t>(iHand)].localRotation = glm::normalize(glm::inverse(qForeNewC) * qTargetC);
    skel.updateWorldFromLocalPose();
}

void PlayableCharacterController::applyClaviclePreReach(
    SkeletonData& skel, const glm::mat4& charRootM, bool isLeft, const glm::vec3& tgtPalmW, f32 maxWeight)
{
    const i32 iClav = isLeft ? m_lClavJoint : m_rClavJoint;
    const i32 iArm  = isLeft ? m_lArmJoint  : m_rArmJoint;
    if (iClav < 0 || iArm < 0) return;
    const f32 armTotal = m_charAnthro.upperArmLen + m_charAnthro.foreArmLen;
    if (armTotal < 0.25f) return;

    const glm::vec3 clavW = glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(iClav)].worldMatrix * glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
    const glm::vec3 armW  = glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(iArm)].worldMatrix  * glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
    const glm::vec3 curDir = armW - clavW;
    const glm::vec3 tgtDir = tgtPalmW - clavW;
    const f32 reachDist = glm::length(tgtDir);
    const f32 reachU = std::clamp((reachDist / armTotal - 0.54f) / 0.46f, 0.0f, 1.0f);
    if (reachU <= 1e-3f || glm::length(curDir) < 1e-4f || reachDist < 1e-4f) return;

    const f32 blendW = std::clamp(maxWeight * reachU, 0.0f, 0.20f);
    const glm::quat qSwingW = shortestArcBetween(curDir, tgtDir);
    const f32 fullAng = 2.0f * std::acos(std::clamp(std::abs(qSwingW.w), 0.0f, 1.0f));
    const f32 effBlend = (fullAng > 1e-4f) ? std::min(blendW, glm::radians(10.0f) / fullAng) : 0.0f;
    const glm::quat qClavW = glm::slerp(glm::quat(1.0f, 0.0f, 0.0f, 0.0f), qSwingW, effBlend);

    auto& jClav = skel.joints[static_cast<std::size_t>(iClav)];
    const i32 parentIdx = jClav.parentIndex;
    glm::quat qParentW = glm::normalize(glm::quat_cast(orthonormalMat3(charRootM)));
    if (parentIdx >= 0 && static_cast<std::size_t>(parentIdx) < skel.joints.size()) {
        qParentW = glm::normalize(glm::quat_cast(orthonormalMat3(charRootM * skel.joints[static_cast<std::size_t>(parentIdx)].worldMatrix)));
    }
    const glm::quat qCurW = glm::normalize(glm::quat_cast(orthonormalMat3(charRootM * jClav.worldMatrix)));
    jClav.localRotation = glm::normalize(glm::inverse(qParentW) * qClavW * qCurW);
    skel.updateWorldFromLocalPose();
}

void PlayableCharacterController::solveTwoBoneLegFloorIK(
    SkeletonData& skel, const glm::mat4& charRootM,
    f32 leftFloorY, f32 rightFloorY, const glm::vec3& charFwdW,
    const PhysicsWorld* physics, const Scene* scene, f32 speedXZ, f32 gaitPhase, f32 dt)
{
    if (m_lUpLegJoint < 0 || m_lLegJoint < 0 || m_lFootJoint < 0 ||
        m_rUpLegJoint < 0 || m_rLegJoint < 0 || m_rFootJoint < 0) {
        return;
    }
    const glm::mat4 invRoot = glm::inverse(charRootM);
    const glm::vec3 fwdC = glm::normalize(glm::mat3(invRoot) * charFwdW);
    const glm::vec3 rgtW = glm::normalize(glm::cross(charFwdW, glm::vec3(0.0f, 1.0f, 0.0f)));
    const glm::vec3 rgtC = glm::normalize(glm::mat3(invRoot) * rgtW);

    // Sample along travel, independent of torso yaw. Correction passes must
    // neither advance the anticipation filter nor lift the same foot twice.
    const glm::vec3 horizontal(velocity.x,0,velocity.z);
    const auto travel=glm::length(horizontal)>.15f?glm::normalize(horizontal):charFwdW;
    const auto across=glm::cross(travel,glm::vec3(0,1,0));
    f32 targetCurbLift = 0.0f;
    if (physics && scene && speedXZ > 0.50f && !m_cmdCrouchHeld) {
        const f32 baseFlY = 0.5f * (leftFloorY + rightFloorY);
        const glm::vec3 probeC = position + travel * 0.44f + glm::vec3(0.0f, 0.32f, 0.0f);
        const glm::vec3 probeL = probeC - across * 0.16f;
        const glm::vec3 probeR = probeC + across * 0.16f;
        const PhysicsRayHit chC = physics->raycast(*scene, probeC, glm::vec3(0.0f, -1.0f, 0.0f), 0.90f, true);
        const PhysicsRayHit chL = physics->raycast(*scene, probeL, glm::vec3(0.0f, -1.0f, 0.0f), 0.90f, true);
        const PhysicsRayHit chR = physics->raycast(*scene, probeR, glm::vec3(0.0f, -1.0f, 0.0f), 0.90f, true);
        if (chC.hit && chL.hit && chR.hit && chC.normal.y > 0.78f && chL.normal.y > 0.78f && chR.normal.y > 0.78f) {
            const f32 riseC = chC.point.y - baseFlY;
            const f32 riseL = chL.point.y - baseFlY;
            const f32 riseR = chR.point.y - baseFlY;
            if (riseC > 0.06f && riseC < 0.25f && riseL > 0.04f && riseR > 0.04f) {
                targetCurbLift = riseC * 0.52f;
            }
        }
    }
    if(dt>0) m_curbLiftSmooth += (targetCurbLift-m_curbLiftSmooth)*(1.f-std::exp(-15.f*dt));
    const f32 footRadius = 0.028f; // Exact CAP_L_FOOT / CAP_R_FOOT collision capsule radius
    const f32 clearanceM = 0.004f; // +4 mm safety margin above floor -> strictly 0.0 mm floor sink!

    auto jWorld = [&](i32 idx) -> glm::vec3 {
        return glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(idx)].worldMatrix * glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
    };

    auto addHipsWorldOffset = [&](const glm::vec3& deltaW) {
        if (m_hipsJoint < 0 || !std::isfinite(deltaW.x + deltaW.y + deltaW.z)) return;
        const i32 par = skel.joints[static_cast<std::size_t>(m_hipsJoint)].parentIndex;
        const glm::mat4 parW = (par >= 0) ? (charRootM * skel.joints[static_cast<std::size_t>(par)].worldMatrix) : charRootM;
        const glm::vec3 curW = jWorld(m_hipsJoint);
        skel.joints[static_cast<std::size_t>(m_hipsJoint)].localTranslation =
            glm::vec3(glm::inverse(parW) * glm::vec4(curW + deltaW, 1.0f));
        skel.updateWorldFromLocalPose();
    };

    auto computeFootSink = [&](i32 iFoot, i32 iToe, f32 flY) -> f32 {
        const glm::vec3 fW = jWorld(iFoot);
        f32 minY = fW.y - footRadius;
        if (iToe >= 0) {
            const glm::vec3 tW = jWorld(iToe);
            minY = std::min(minY, tW.y - footRadius);
        }
        return (flY + clearanceM) - minY;
    };

    // Pass 1: If either foot sinks deeply (e.g. deep Crouch-Walk / LowHide), lift Hips minimally in WORLD METERS
    // so knees never hyper-fold when planting both soles flush onto the floor!
    skel.updateWorldFromLocalPose();
    const f32 sinkL0 = computeFootSink(m_lFootJoint, m_lToeJoint, leftFloorY);
    const f32 sinkR0 = computeFootSink(m_rFootJoint, m_rToeJoint, rightFloorY);
    const f32 maxSink0 = std::max(sinkL0, sinkR0);
    if (maxSink0 > 0.001f && m_hipsJoint >= 0) {
        const f32 hipLiftW = std::clamp(maxSink0 * 0.72f, 0.0f, 0.085f);
        addHipsWorldOffset(glm::vec3(0.0f, hipLiftW, 0.0f));
    }

    // Subtle natural stance-leg pelvic roll (Trendelenburg gait sway) during walking/running!
    if (speedXZ > 0.35f && m_hipsJoint >= 0 && static_cast<std::size_t>(m_hipsJoint) < skel.joints.size()) {
        const f32 swayW = std::clamp((speedXZ - 0.35f) / 2.2f, 0.0f, 1.0f);
        const f32 pelvRollRad = std::sin(gaitPhase) * glm::radians(2.1f) * swayW;
        if (std::abs(pelvRollRad) > 1e-4f) {
            const glm::quat dqPelv = glm::angleAxis(pelvRollRad, fwdC);
            const i32 par = skel.joints[static_cast<std::size_t>(m_hipsJoint)].parentIndex;
            const glm::quat qCur = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(m_hipsJoint)].worldMatrix)));
            const glm::quat qPar = (par >= 0)
                ? glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(par)].worldMatrix)))
                : glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
            skel.joints[static_cast<std::size_t>(m_hipsJoint)].localRotation =
                glm::normalize(glm::inverse(qPar) * glm::normalize(dqPelv * qCur));
            skel.updateWorldFromLocalPose();
        }
    }
    const glm::vec3 hipsRefW = (m_hipsJoint >= 0) ? jWorld(m_hipsJoint) : (position + glm::vec3(0.0f, 0.92f, 0.0f));

    // Pass 2: Exact analytical 2-bone Hip->Knee->Ankle IK + curb step-up pre-lift + heel-strike/toe-off ankle roll!
    auto solveLeg = [&](i32 iHip, i32 iKnee, i32 iFoot, i32 iToe, f32 flY) {
        const glm::vec3 fPreW = jWorld(iFoot);
        const f32 fwdRel = glm::dot(fPreW - hipsRefW, travel);
        const f32 footClear = (fPreW.y - footRadius) - flY;
        const f32 curbBoost = (dt>0 && m_curbLiftSmooth > 0.005f && fwdRel > 0.04f && footClear > 0.012f)
            ? (m_curbLiftSmooth * std::clamp(fwdRel / 0.22f, 0.0f, 1.0f)) : 0.0f;
        const f32 sink = computeFootSink(iFoot, iToe, flY) + curbBoost;
        if (sink > 0.0005f) {

        const glm::vec3 H = glm::vec3(skel.joints[static_cast<std::size_t>(iHip)].worldMatrix[3]);
        const glm::vec3 K = glm::vec3(skel.joints[static_cast<std::size_t>(iKnee)].worldMatrix[3]);
        const glm::vec3 A = glm::vec3(skel.joints[static_cast<std::size_t>(iFoot)].worldMatrix[3]);
        const f32 L1 = glm::length(K - H);
        const f32 L2 = glm::length(A - K);
        if (L1 < 0.10f || L2 < 0.10f) return;

        const glm::vec3 liftC = glm::mat3(invRoot) * glm::vec3(0.0f, sink, 0.0f);
        const glm::vec3 Ta = A + liftC;

        glm::vec3 dVec = Ta - H;
        const f32 dRaw = glm::length(dVec);
        if (dRaw < 1e-4f) return;
        const f32 minReach = std::max(std::abs(L1 - L2) + 0.03f, (L1 + L2) * 0.34f);
        // Exponential Soft-IK knee cushion prevents straight-leg 2-bone IK knee snap!
        const f32 maxLen    = L1 + L2;
        const f32 softStart = maxLen * 0.92f;
        const f32 softSpan  = maxLen * 0.072f;
        f32 D = std::max(dRaw, minReach);
        if (D > softStart) {
            D = softStart + softSpan * (1.0f - std::exp(-(D - softStart) / softSpan));
        }
        const glm::vec3 u = dVec / dRaw;

        const f32 cosA = std::clamp((L1 * L1 + D * D - L2 * L2) / (2.0f * L1 * D), -1.0f, 1.0f);
        const f32 sinA = std::sqrt(std::max(0.0f, 1.0f - cosA * cosA));

        glm::vec3 curBend = (K - H) - u * glm::dot(K - H, u);
        glm::vec3 poleDir = (glm::length(curBend) > 0.02f)
            ? glm::normalize(glm::normalize(curBend) * 0.65f + fwdC * 0.35f)
            : fwdC;
        glm::vec3 p = poleDir - u * glm::dot(poleDir, u);
        if (glm::length(p) < 1e-4f) p = fwdC - u * glm::dot(fwdC, u);
        if (glm::length(p) < 1e-4f) return;
        p = glm::normalize(p);

        const glm::vec3 Knew = H + u * (L1 * cosA) + p * (L1 * sinA);

        const glm::quat dqHip = shortestArcBetween(K - H, Knew - H);
        const i32 parHip = skel.joints[static_cast<std::size_t>(iHip)].parentIndex;
        const glm::quat qHipCurW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iHip)].worldMatrix)));
        const glm::quat qHipParW = (parHip >= 0)
            ? glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(parHip)].worldMatrix)))
            : glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
        skel.joints[static_cast<std::size_t>(iHip)].localRotation =
            glm::normalize(glm::inverse(qHipParW) * glm::normalize(dqHip * qHipCurW));
        skel.updateWorldFromLocalPose();

        const glm::vec3 K2 = glm::vec3(skel.joints[static_cast<std::size_t>(iKnee)].worldMatrix[3]);
        const glm::vec3 A2 = glm::vec3(skel.joints[static_cast<std::size_t>(iFoot)].worldMatrix[3]);
        const glm::quat dqKnee = shortestArcBetween(A2 - K2, Ta - K2);
        const glm::quat qKneeCurW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iKnee)].worldMatrix)));
        const glm::quat qKneeParW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iHip)].worldMatrix)));
        skel.joints[static_cast<std::size_t>(iKnee)].localRotation =
            glm::normalize(glm::inverse(qKneeParW) * glm::normalize(dqKnee * qKneeCurW));
        skel.updateWorldFromLocalPose();

        } // end sink > 0.0005f leg lift

        // Authentic heel-strike -> flat-foot -> toe-off ankle roll when striding!
        if (speedXZ > 0.35f) {
            const glm::vec3 fNowW = jWorld(iFoot);
            const f32 fClr = (fNowW.y - footRadius) - flY;
            const f32 fFwd = glm::dot(fNowW - hipsRefW, charFwdW);
            const f32 strideGain = std::clamp((speedXZ - 0.35f) / 2.8f, 0.0f, 1.0f);
            f32 anklePitchRad = 0.0f;
            if (fFwd > 0.07f && fClr > 0.015f && fClr < 0.22f) {
                // Leading foot reaching forward: crisp heel-strike dorsiflexion (toes slightly up!)
                anklePitchRad = +glm::radians(10.5f) * std::clamp((fFwd - 0.07f) / 0.18f, 0.0f, 1.0f) * strideGain;
            } else if (fFwd < -0.07f && fClr < 0.14f) {
                // Trailing push-off foot behind pelvis: natural toe-off plantarflexion (heel lifts off!)
                anklePitchRad = -glm::radians(13.5f) * std::clamp((-fFwd - 0.07f) / 0.18f, 0.0f, 1.0f) * strideGain;
            }
            if (std::abs(anklePitchRad) > 1e-4f) {
                const glm::quat dqRoll = glm::angleAxis(anklePitchRad, rgtC);
                const glm::quat qFootCurW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iFoot)].worldMatrix)));
                const glm::quat qFootParW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iKnee)].worldMatrix)));
                skel.joints[static_cast<std::size_t>(iFoot)].localRotation =
                    glm::normalize(glm::inverse(qFootParW) * glm::normalize(dqRoll * qFootCurW));
                skel.updateWorldFromLocalPose();
            }
        }

        // Level toe flat onto the floor if the toe joint still dips below flY + footRadius!
        if (iToe >= 0) {
            const glm::vec3 fW = jWorld(iFoot);
            const glm::vec3 tW = jWorld(iToe);
            const f32 toeMinY = tW.y - footRadius;
            if (toeMinY < flY + clearanceM) {
                const glm::vec3 curToeV = tW - fW;
                const f32 tLen = glm::length(curToeV);
                if (tLen > 0.02f) {
                    glm::vec3 tgtToeW = tW;
                    tgtToeW.y = flY + footRadius + clearanceM;
                    glm::vec3 tgtToeV = tgtToeW - fW;
                    if (glm::length(tgtToeV) > 0.02f) {
                        const glm::vec3 curToeC = glm::mat3(invRoot) * curToeV;
                        const glm::vec3 tgtToeC = glm::mat3(invRoot) * tgtToeV;
                        const glm::quat dqFoot = shortestArcBetween(curToeC, tgtToeC);
                        const glm::quat qFootCurW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iFoot)].worldMatrix)));
                        const glm::quat qFootParW = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(iKnee)].worldMatrix)));
                        skel.joints[static_cast<std::size_t>(iFoot)].localRotation =
                            glm::normalize(glm::inverse(qFootParW) * glm::normalize(dqFoot * qFootCurW));
                        skel.updateWorldFromLocalPose();
                    }
                }
            }
        }
    };

    solveLeg(m_lUpLegJoint, m_lLegJoint, m_lFootJoint, m_lToeJoint, leftFloorY);
    solveLeg(m_rUpLegJoint, m_rLegJoint, m_rFootJoint, m_rToeJoint, rightFloorY);

    // Final safety guarantee in WORLD METERS: if extreme compression left any residual mm of sink, lift Hips by the exact delta!
    const f32 remSink = std::max(computeFootSink(m_lFootJoint, m_lToeJoint, leftFloorY),
                                 computeFootSink(m_rFootJoint, m_rToeJoint, rightFloorY));
    if (remSink > 0.0005f && m_hipsJoint >= 0) {
        addHipsWorldOffset(glm::vec3(0.0f, std::min(remSink, 0.12f), 0.0f));
    }
}

void PlayableCharacterController::applyUniversalSkeletonInertializer(
    SkeletonData& skel, const glm::mat4& charRootM, const std::string& curState, bool isKo, bool isAirborne, f32 safeDt)
{
    const bool stateChanged = !m_prevInertState.empty() && (m_prevInertState != curState);
    const bool koImpactNow  = isKo && !m_prevInertWasKo;
    const bool isHighSpin   = (curState.find("FLIP") != std::string::npos) ||
                              (curState.find("CARTWHEEL") != std::string::npos) ||
                              (curState.find("ROLL") != std::string::npos) ||
                              (curState.find("ROUNDHOUSE") != std::string::npos);

    // 1. Surgical Snap-Only C1 Quintic Inertializer (ONLY fires on real glitch/transition pops -> ZERO floaty/underwater lag!)
    for (auto& sl : m_inertJoints) {
        if (sl.index < 0 || static_cast<std::size_t>(sl.index) >= skel.joints.size()) continue;
        glm::quat qRaw = glm::normalize(skel.joints[static_cast<std::size_t>(sl.index)].localRotation);
        if (!sl.hasPrev || isKo || koImpactNow) {
            sl.prevRot = qRaw;
            sl.offAng  = 0.0f;
            sl.offVel  = 0.0f;
            sl.timer   = 0.0f;
            sl.hasPrev = true;
            if (sl.index < 128) { g_snapState.jointPrev2[sl.index] = qRaw; g_snapState.hasJointPrev2[sl.index] = true; }
            continue;
        }
        glm::quat qAlign = (glm::dot(sl.prevRot, qRaw) < 0.0f) ? -qRaw : qRaw;
        const f32 stepAng = 2.0f * std::acos(std::clamp(glm::dot(sl.prevRot, qAlign), -1.0f, 1.0f));

        // Momentum prediction from previous frame's angular velocity -> isolates genuine glitch pops from crisp athletic accelerations!
        glm::quat qPred = sl.prevRot;
        if (sl.index < 128 && g_snapState.hasJointPrev2[sl.index]) {
            glm::quat qP2 = g_snapState.jointPrev2[sl.index];
            glm::quat qD = glm::normalize(glm::inverse(qP2) * sl.prevRot);
            if (qD.w < 0.0f) qD = -qD;
            const f32 dA = 2.0f * std::acos(std::clamp(qD.w, -1.0f, 1.0f));
            const f32 sA = std::sqrt(std::max(0.0f, 1.0f - qD.w * qD.w));
            if (dA > 1e-4f && sA > 1e-5f) {
                const glm::vec3 ax = glm::vec3(qD.x, qD.y, qD.z) / sA;
                qPred = glm::normalize(sl.prevRot * glm::angleAxis(std::min(dA * 0.70f, glm::radians(32.0f)), ax));
            }
        }
        glm::quat qPredAlign = (glm::dot(qPred, qAlign) < 0.0f) ? -qAlign : qAlign;
        const f32 jerkAng = 2.0f * std::acos(std::clamp(glm::dot(qPred, qPredAlign), -1.0f, 1.0f));

        // Keep caps right below Shoulder-Whip (38 deg) & Joint-Snap (50 deg); pass raw MuJoCo physics straight through on flips/rolls/airborne!
        const f32 maxStepRad = sl.isShoulder ? glm::radians(37.0f) : glm::radians(48.0f);
        const f32 maxJerkRad = isHighSpin ? glm::radians(65.0f) : glm::radians(36.0f);

        if ((isHighSpin || isAirborne)) {
            // Raw physics passthrough during ballistic flight & rolls — ONLY fire if a true >48 deg single-frame glitch occurs!
            if (stepAng > maxStepRad) {
                glm::quat qDiff = glm::normalize(glm::inverse(qAlign) * sl.prevRot);
                if (qDiff.w < 0.0f) qDiff = -qDiff;
                const f32 dAng = 2.0f * std::acos(std::clamp(qDiff.w, -1.0f, 1.0f));
                const f32 sAxis = std::sqrt(std::max(0.0f, 1.0f - qDiff.w * qDiff.w));
                if (dAng > 1e-4f && sAxis > 1e-5f) {
                    sl.offAxis = glm::vec3(qDiff.x, qDiff.y, qDiff.z) / sAxis;
                    sl.offAng  = dAng;
                    sl.offVel  = 0.0f;
                    sl.dur     = 0.065f;
                    sl.timer   = sl.dur;
                }
            } else {
                sl.timer = 0.0f;
                sl.offAng = 0.0f;
            }
        } else if ((stateChanged && stepAng > glm::radians(22.0f)) || (jerkAng > maxJerkRad) || stepAng > maxStepRad) {
            glm::quat qDiff = glm::normalize(glm::inverse(qAlign) * sl.prevRot);
            if (qDiff.w < 0.0f) qDiff = -qDiff;
            const f32 dAng = 2.0f * std::acos(std::clamp(qDiff.w, -1.0f, 1.0f));
            const f32 sAxis = std::sqrt(std::max(0.0f, 1.0f - qDiff.w * qDiff.w));
            if (dAng > 1e-4f && sAxis > 1e-5f) {
                sl.offAxis = glm::vec3(qDiff.x, qDiff.y, qDiff.z) / sAxis;
                sl.offAng  = dAng;
                sl.offVel  = 0.0f;
                // Snappy 0.075..0.125s recovery (eliminates sluggish 0.25s molasses on rolls, flips, & strides!)
                sl.dur     = std::clamp(0.075f + 0.055f * (dAng / glm::pi<f32>()), 0.075f, 0.130f);
                sl.timer   = sl.dur;
            }
        }

        glm::quat qOut = qAlign;
        if (sl.timer > 1e-4f && std::abs(sl.offAng) > 1e-4f) {
            sl.timer = std::max(0.0f, sl.timer - safeDt);
            const f32 t = std::clamp(1.0f - sl.timer / std::max(sl.dur, 1e-3f), 0.0f, 1.0f);
            const f32 decay = 1.0f - t * t * t * (10.0f + t * (-15.0f + 6.0f * t));
            const f32 remAng = sl.offAng * decay;
            if (remAng > 1e-4f) {
                qOut = glm::normalize(qAlign * glm::angleAxis(remAng, sl.offAxis));
            }
        }

        glm::quat qOutAlign = (glm::dot(sl.prevRot, qOut) < 0.0f) ? -qOut : qOut;
        const f32 outAng = 2.0f * std::acos(std::clamp(glm::dot(sl.prevRot, qOutAlign), -1.0f, 1.0f));
        if (outAng > maxStepRad && outAng > 1e-4f) {
            qOut = glm::normalize(glm::slerp(sl.prevRot, qOutAlign, maxStepRad / outAng));
        }

        if (sl.index < 128) { g_snapState.jointPrev2[sl.index] = sl.prevRot; g_snapState.hasJointPrev2[sl.index] = true; }
        skel.joints[static_cast<std::size_t>(sl.index)].localRotation = qOut;
    }

    skel.updateWorldFromLocalPose();

    // 2. Grounded-Seam-Only Pelvis Continuity Guard (NEVER clamps Earth gravity, jumps, flips, vaults, or rolls!)
    if (m_hipsJoint >= 0 && static_cast<std::size_t>(m_hipsJoint) < skel.joints.size()) {
        const i32 par = skel.joints[static_cast<std::size_t>(m_hipsJoint)].parentIndex;
        const glm::mat4 parW = (par >= 0) ? (charRootM * skel.joints[static_cast<std::size_t>(par)].worldMatrix) : charRootM;
        const glm::vec3 pelCurW = glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(m_hipsJoint)].worldMatrix[3]);

        // NEVER fight ballistic physics (jumps, flips, falls, vaults, rolls, slides) -> 100% crisp Earth gravity!
        const bool isBallisticOrAcro = isAirborne || isHighSpin ||
            (curState.find("JUMP") != std::string::npos) ||
            (curState.find("FLAIL") != std::string::npos) ||
            (curState.find("VAULT") != std::string::npos) ||
            (curState.find("SLIDE") != std::string::npos) ||
            (curState.find("DIVE") != std::string::npos) ||
            (curState.find("ROPE") != std::string::npos) ||
            (curState.find("ZIPLINE") != std::string::npos);

        if (!m_hasPrevInertPelvis || isKo || koImpactNow || !std::isfinite(pelCurW.x + pelCurW.y + pelCurW.z)) {
            m_prevInertPelvisLocal = pelCurW;
            m_hasPrevInertPelvis = true;
            m_hasPrevInertPelvisDp = false;
            m_pelvisInertOff = glm::vec3(0.0f);
            m_pelvisInertTimer = 0.0f;
        } else if (isBallisticOrAcro) {
            // Pass true physics pelvis straight through (ZERO moon-gravity lag or upside-down floor bury!)
            m_pelvisInertOff = glm::vec3(0.0f);
            m_pelvisInertTimer = 0.0f;
            m_prevInertPelvisDp = pelCurW - m_prevInertPelvisLocal;
            m_hasPrevInertPelvisDp = true;
            m_prevInertPelvisLocal = pelCurW;
        } else {
            glm::vec3 pelOutW = pelCurW;
            const glm::vec3 rawDp = pelCurW - m_prevInertPelvisLocal;
            const f32 rawDv = m_hasPrevInertPelvisDp ? glm::length(rawDp - m_prevInertPelvisDp) : 0.0f;
            if (stateChanged && (std::abs(rawDp.y) > 0.085f || rawDv > 0.110f)) {
                glm::vec3 seedOff = m_prevInertPelvisLocal - pelCurW;
                const f32 sLen = glm::length(seedOff);
                if (sLen > 0.35f) seedOff *= (0.35f / sLen);
                m_pelvisInertOff   = seedOff;
                m_pelvisInertDur   = 0.095f;
                m_pelvisInertTimer = m_pelvisInertDur;
            }
            if (m_pelvisInertTimer > 1e-4f) {
                m_pelvisInertTimer = std::max(0.0f, m_pelvisInertTimer - safeDt);
                const f32 t = std::clamp(1.0f - m_pelvisInertTimer / std::max(m_pelvisInertDur, 1e-3f), 0.0f, 1.0f);
                const f32 decay = 1.0f - t * t * t * (10.0f + t * (-15.0f + 6.0f * t));
                pelOutW += m_pelvisInertOff * decay;
            }
            const bool isClimbStepUp = (curState.find("MANTLE") != std::string::npos) ||
                                       (curState.find("LADDER") != std::string::npos);
            if (isClimbStepUp && std::abs(pelOutW.y - m_prevInertPelvisLocal.y) > 0.115f) {
                pelOutW.y = m_prevInertPelvisLocal.y + std::copysign(0.115f, pelOutW.y - m_prevInertPelvisLocal.y);
            }
            if (glm::length(pelOutW - pelCurW) > 1e-4f) {
                skel.joints[static_cast<std::size_t>(m_hipsJoint)].localTranslation =
                    glm::vec3(glm::inverse(parW) * glm::vec4(pelOutW, 1.0f));
                skel.updateWorldFromLocalPose();
            }
            m_prevInertPelvisDp = pelOutW - m_prevInertPelvisLocal;
            m_hasPrevInertPelvisDp = true;
            m_prevInertPelvisLocal = pelOutW;
        }
    }

    m_prevInertState = curState;
    m_prevInertWasKo = isKo;
}

void PlayableCharacterController::applyProceduralHandFingers(
    SkeletonData& skel, bool isLeft, HandFingerPreset preset, f32 triggerPull01)
{
    // Verified directly from vitruvian_complete_pbr.gltf:
    // On BOTH LeftHand* and RightHand* Mixamo finger joints, local +Y runs along the finger
    // and local +Z faces INWARD toward the palm -> positive rotation around local +X curls fingers INWARD!
    f32 curl[5][3]{}; // [Thumb, Index, Middle, Ring, Pinky][1,2,3]
    f32 thumbOppZ = 0.0f;

    switch (preset) {
    case HandFingerPreset::Relaxed: {
        const f32 exCurl = m_secondary.exertion01() * 0.14f;
        const f32 c[5][3] = {
            {0.18f + exCurl * 0.5f, 0.22f + exCurl * 0.6f, 0.14f + exCurl * 0.4f}, // Thumb
            {0.22f + exCurl,        0.28f + exCurl,        0.18f + exCurl * 0.7f}, // Index
            {0.30f + exCurl,        0.36f + exCurl,        0.22f + exCurl * 0.7f}, // Middle
            {0.38f + exCurl,        0.44f + exCurl,        0.28f + exCurl * 0.7f}, // Ring
            {0.46f + exCurl,        0.52f + exCurl,        0.34f + exCurl * 0.7f}, // Pinky
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.22f + exCurl * 0.4f;
        break;
    }
    case HandFingerPreset::Athletic: {
        const f32 c[5][3] = {
            {0.42f, 0.56f, 0.36f},
            {0.82f, 1.04f, 0.72f},
            {0.92f, 1.12f, 0.78f},
            {0.98f, 1.16f, 0.82f},
            {1.04f, 1.20f, 0.86f},
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.42f;
        break;
    }
    case HandFingerPreset::PistolGrip: {
        const f32 pull = std::clamp(triggerPull01, 0.0f, 1.0f);
        const f32 c[5][3] = {
            {0.36f, 0.50f, 0.32f},                                       // Thumb wrapped over grip tang
            {0.26f + 0.48f * pull, 0.36f + 0.62f * pull, 0.20f + 0.38f * pull}, // Live trigger finger!
            {1.18f, 1.32f, 0.92f},                                       // Middle wrapped tight on grip
            {1.24f, 1.36f, 0.96f},                                       // Ring wrapped tight on grip
            {1.28f, 1.38f, 0.98f},                                       // Pinky wrapped tight on grip
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.52f;
        break;
    }
    case HandFingerPreset::ForegripWrap: {
        const f32 c[5][3] = {
            {0.24f, 0.30f, 0.18f}, // Thumb angled forward along handguard rail
            {0.92f, 1.08f, 0.74f}, // Index firm wrap
            {1.04f, 1.18f, 0.80f}, // Middle
            {1.10f, 1.22f, 0.84f}, // Ring
            {1.16f, 1.26f, 0.86f}, // Pinky
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.38f;
        break;
    }
    case HandFingerPreset::TightGrasp: {
        const f32 c[5][3] = {
            {0.48f, 0.60f, 0.42f},
            {1.16f, 1.28f, 0.90f},
            {1.22f, 1.32f, 0.94f},
            {1.24f, 1.34f, 0.96f},
            {1.26f, 1.36f, 0.96f},
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.56f;
        break;
    }
    case HandFingerPreset::PointTap: {
        const f32 c[5][3] = {
            {0.34f, 0.42f, 0.26f},
            {0.04f, 0.06f, 0.04f}, // Index straight out tapping console screen!
            {1.06f, 1.18f, 0.84f},
            {1.12f, 1.22f, 0.88f},
            {1.16f, 1.24f, 0.90f},
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.34f;
        break;
    }
    case HandFingerPreset::SupportWrap: {
        const f32 c[5][3] = {
            {0.14f, 0.18f, 0.10f}, // Thumbs-forward straight along slide / dust cover!
            {0.64f, 0.76f, 0.50f}, // Gentle wrap outside right knuckles (ZERO hand-through-hand clip!)
            {0.68f, 0.80f, 0.52f},
            {0.72f, 0.84f, 0.56f},
            {0.76f, 0.88f, 0.58f},
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.26f;
        break;
    }
    case HandFingerPreset::SaluteFlat: {
        const f32 c[5][3] = {
            {0.16f, 0.14f, 0.08f}, // Thumb tucked tight against crisp flat knife-hand!
            {0.02f, 0.02f, 0.02f},
            {0.02f, 0.02f, 0.02f},
            {0.03f, 0.03f, 0.02f},
            {0.04f, 0.04f, 0.03f},
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.20f;
        break;
    }
    case HandFingerPreset::WaveOpen: {
        const f32 c[5][3] = {
            {0.08f, 0.10f, 0.06f}, // Friendly open waving palm!
            {0.08f, 0.12f, 0.08f},
            {0.10f, 0.14f, 0.08f},
            {0.14f, 0.18f, 0.10f},
            {0.18f, 0.22f, 0.12f},
        };
        std::memcpy(curl, c, sizeof(curl));
        thumbOppZ = 0.14f;
        break;
    }
    }

    const auto& table = isLeft ? m_lFingerJoints : m_rFingerJoints;
    const f32 sideSgn = isLeft ? +1.0f : -1.0f;
    for (int fi = 0; fi < 5; ++fi) {
        for (int pi = 0; pi < 3; ++pi) {
            const i32 ji = table[fi][pi];
            if (ji < 0 || static_cast<std::size_t>(ji) >= skel.joints.size()) continue;
            auto& j = skel.joints[static_cast<std::size_t>(ji)];
            glm::quat qDelta = glm::angleAxis(curl[fi][pi], glm::vec3(1.0f, 0.0f, 0.0f));
            if (fi == 0 && pi == 0) {
                qDelta = glm::angleAxis(sideSgn * thumbOppZ, glm::vec3(0.0f, 0.0f, 1.0f)) * qDelta;
            }
            j.localRotation = glm::normalize(j.bindRotation * qDelta);
        }
    }
}

void PlayableCharacterController::updateChargerArticulated(
    Scene& scene, const glm::mat4& carRootM, f32 doorOpenRad, f32 wheelSpinRad, bool updatePrev)
{
    if (!headlessPhysics) {
        if (!scene.actionCarProp().entries.empty()) {
            scene.setDynamicPropTransform(scene.actionCarProp(), carRootM, true, updatePrev);
        }
        if (!scene.actionCarDoorLProp().entries.empty()) {
            // Auto-measured A-pillar door hinge pivot directly from hardtop-door__left mesh AABB!
            const glm::vec3 pHinge = m_carMetrics.doorHingeLocal;
            glm::mat4 doorM = carRootM
                * glm::translate(glm::mat4(1.0f), pHinge)
                * glm::rotate(glm::mat4(1.0f), -doorOpenRad, glm::vec3(0.0f, 1.0f, 0.0f))
                * glm::translate(glm::mat4(1.0f), -pHinge);
            scene.setDynamicPropTransform(scene.actionCarDoorLProp(), doorM, true, updatePrev);
        }
        if (!scene.actionCarWheelsFProp().entries.empty()) {
            const glm::vec3 pFront = m_carMetrics.frontAxleLocal;
            glm::mat4 wfM = carRootM
                * glm::translate(glm::mat4(1.0f), pFront)
                * glm::rotate(glm::mat4(1.0f), wheelSpinRad, glm::vec3(0.0f, 0.0f, 1.0f))
                * glm::translate(glm::mat4(1.0f), -pFront);
            scene.setDynamicPropTransform(scene.actionCarWheelsFProp(), wfM, true, updatePrev);
        }
        if (!scene.actionCarWheelsRProp().entries.empty()) {
            const glm::vec3 pRear = m_carMetrics.rearAxleLocal;
            glm::mat4 wrM = carRootM
                * glm::translate(glm::mat4(1.0f), pRear)
                * glm::rotate(glm::mat4(1.0f), wheelSpinRad, glm::vec3(0.0f, 0.0f, 1.0f))
                * glm::translate(glm::mat4(1.0f), -pRear);
            scene.setDynamicPropTransform(scene.actionCarWheelsRProp(), wrM, true, updatePrev);
        }
    }

    // Update Charger twin volumetric headlight SpotLights & brake taillight from auto-measured lamp submesh positions!
    const i32 hlL = scene.carHeadlightLIndex();
    const i32 hlR = scene.carHeadlightRIndex();
    const i32 tlI = scene.carTaillightIndex();
    auto& lights = scene.dynamicLights();
    const glm::vec3 hlDirW = glm::normalize(glm::mat3(carRootM) * glm::vec3(-1.0f, -0.09f, 0.0f));
    const glm::vec3 hlPosLW = glm::vec3(carRootM * glm::vec4(m_carMetrics.headlightLLocal, 1.0f));
    const glm::vec3 hlPosRW = glm::vec3(carRootM * glm::vec4(m_carMetrics.headlightRLocal, 1.0f));
    const glm::vec3 tlPosW  = glm::vec3(carRootM * glm::vec4(m_carMetrics.taillightLocal,  1.0f));
    if (hlL >= 0 && static_cast<std::size_t>(hlL) < lights.size()) {
        lights[static_cast<std::size_t>(hlL)].posRadius = glm::vec4(hlPosLW, 0.07f);
        lights[static_cast<std::size_t>(hlL)].dirSpot   = glm::vec4(hlDirW, lights[static_cast<std::size_t>(hlL)].dirSpot.w);
    }
    if (hlR >= 0 && static_cast<std::size_t>(hlR) < lights.size()) {
        lights[static_cast<std::size_t>(hlR)].posRadius = glm::vec4(hlPosRW, 0.07f);
        lights[static_cast<std::size_t>(hlR)].dirSpot   = glm::vec4(hlDirW, lights[static_cast<std::size_t>(hlR)].dirSpot.w);
    }
    if (tlI >= 0 && static_cast<std::size_t>(tlI) < lights.size()) {
        lights[static_cast<std::size_t>(tlI)].posRadius      = glm::vec4(tlPosW, 0.14f);
        lights[static_cast<std::size_t>(tlI)].colorIntensity = glm::vec4(1.00f, 0.06f, 0.03f, m_carBraking ? 38000.0f : 14000.0f);
    }
    const i32 cabI = scene.carCabinLightIndex();
    if (cabI >= 0 && static_cast<std::size_t>(cabI) < lights.size()) {
        const glm::vec3 cabPosW = glm::vec3(carRootM * glm::vec4(m_carMetrics.driverSeatLocal + glm::vec3(-0.08f, 0.64f, -0.04f), 1.0f));
        lights[static_cast<std::size_t>(cabI)].posRadius      = glm::vec4(cabPosW, 0.10f);
        lights[static_cast<std::size_t>(cabI)].colorIntensity = glm::vec4(0.76f, 0.94f, 1.00f, m_cmdCarStageCourtyard ? 3200.0f : 0.0f);
    }
}

void PlayableCharacterController::updateActionProps(Scene& scene, const PhysicsWorld& physics, const PhysicalCamera* camera, f32 safeDt) {
    ensureGeometryMetrics(scene);
    const auto tel = m_ragdoll->telemetry();
    const auto tact = m_cmdTactical.tacticalAction;
    const f32  actU = std::clamp(m_cmdTactical.actionPhase01, 0.0f, 1.0f);

    // 0. Cyber Security Terminal console glow state + Melee Crate Smash physical impulse!
    scene.setConsoleActivated(m_cmdConsoleActivated);
    if (m_cmdMeleeSmashPulse) {
        m_cmdMeleeSmashPulse = false;
        const glm::vec3 kickFwd(std::sin(charYawRad), 0.0f, std::cos(charYawRad));
        for (Entity e : scene.registry().view<RigidBody>()) {
            if (!scene.registry().has<Transform>(e)) continue;
            auto& rb = scene.registry().get<RigidBody>(e);
            if (rb.isStatic || rb.isKinematic) continue;
            const glm::vec3 posE = scene.registry().get<Transform>(e).position;
            const glm::vec3 d = posE - position;
            const f32 distXZ = std::hypot(d.x, d.z);
            const float reach=glm::dot(d,kickFwd);
            if (reach>0 && reach<1.55f && std::abs(d.y-.7f)<.85f &&
                distXZ*distXZ-reach*reach<.55f*.55f) {
                glm::vec3 pushDir = (distXZ > 0.1f) ? glm::normalize(glm::vec3(d.x, 0.0f, d.z) * 0.55f + kickFwd * 0.45f) : kickFwd;
                rb.velocity += pushDir * 8.6f + glm::vec3(0.0f, 3.6f + 0.8f * posE.y, 0.0f);
                rb.angularVelocity += glm::vec3(-pushDir.z, 0.5f, pushDir.x) * 6.5f;
            }
        }
    }

    // 1. Trigger finger tracking (shot impulse, viewpunch springs & audio stepped in postPhysicsUpdate before camera!)
    const f32 tgtTrigger = (m_cmdWeapon.fire || m_muzzleFlashTimer > 0.005f) ? 1.0f : 0.0f;
    m_triggerPullSmooth += (tgtTrigger - m_triggerPullSmooth) * (1.0f - std::exp(-28.0f * safeDt));

    const glm::mat4 hideM = glm::translate(glm::mat4(1.0f), glm::vec3(0.0f, -12.0f, 0.0f));
    const bool carbineHeld = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Carbine ||
                              m_cmdWeapon.weaponType == cybr::motion::WeaponType::Shotgun) &&
                             !tel.weaponDropped && !tel.isKo && !tel.isGetup;
    const bool pistolHeld  = ((m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol) ||
                              m_cmdPistolMode == 2 || m_cmdPistolMode == 3) &&
                             !tel.weaponDropped && !tel.isKo && !tel.isGetup;
    const bool isDrawCarbine    = (tact == cybr::motion::TacticalAction::DrawCarbine);
    const bool isHolsterCarbine = (tact == cybr::motion::TacticalAction::HolsterCarbine);
    const bool isReloading      = (tact == cybr::motion::TacticalAction::ReloadWeapon);

    // 1B. Synchronized 1:1 Articulated Next-Gen Parkour Props (Pendulum Braided Cyber Rope + Overhead Zipline Trolley!)
    m_ropeSimTime += safeDt;
    glm::mat4 activeRopeM(1.0f);
    glm::mat4 activeZipM(1.0f);
    if (!scene.actionRopeProp().entries.empty()) {
        const glm::vec3 ropeAnchorW = (tact == cybr::motion::TacticalAction::RopeSwing && m_cmdTactical.hasInteractTarget)
            ? m_cmdTactical.interactTargetW : glm::vec3(39.0f, 5.45f, 20.4f);
        constexpr f32 kTh0 = -0.76f;
        constexpr f32 kTh1 = +0.78f;
        f32 ropeTheta = 0.032f * std::sin(m_ropeSimTime * 1.45f);
        if (tact == cybr::motion::TacticalAction::RopeSwing) {
            if (actU < 0.76f) {
                const f32 uS = std::clamp((actU - 0.08f) / 0.68f, 0.0f, 1.0f);
                ropeTheta = 0.5f * (kTh0 + kTh1) - 0.5f * (kTh1 - kTh0) * std::cos(glm::pi<f32>() * uS);
            } else {
                const f32 uRel = (actU - 0.76f) / 0.24f;
                ropeTheta = kTh1 * std::cos(3.6f * uRel) * std::exp(-1.8f * uRel);
            }
        }
        activeRopeM = glm::translate(glm::mat4(1.0f), ropeAnchorW)
                    * glm::rotate(glm::mat4(1.0f), ropeTheta, glm::vec3(0.0f, 0.0f, 1.0f));
        scene.setDynamicPropTransform(scene.actionRopeProp(), activeRopeM, true, true);
    }
    if (!scene.actionZiplineProp().entries.empty()) {
        const glm::vec3 zipStartW = (tact == cybr::motion::TacticalAction::ZiplineRide && m_cmdTactical.hasInteractTarget)
            ? m_cmdTactical.interactTargetW : glm::vec3(24.75f, 4.15f, 20.4f);
        f32 sZip = 0.0f;
        if (tact == cybr::motion::TacticalAction::ZiplineRide) {
            const f32 uZ = std::clamp((actU - 0.06f) / 0.82f, 0.0f, 1.0f);
            sZip = 0.35f * uZ + 0.65f * uZ * uZ;
        }
        const glm::vec3 zipPosW = zipStartW + glm::vec3(8.40f * sZip, -0.513f * sZip, 0.0f);
        activeZipM = glm::translate(glm::mat4(1.0f), zipPosW);
        scene.setDynamicPropTransform(scene.actionZiplineProp(), activeZipM, true, true);
    }

    // Track active weapon transforms & ignore masks for every-frame CollisionDebugger audit!
    bool hasAuditRifle = false, auditLongIsShotgun = false, auditRifleHasMag = true, auditRifleInHand = false, auditRifleSlung = false;
    bool auditRifleIsReloading = false;
    f32 auditRifleActU = 0.0f;
    glm::vec3 auditRifleGripLoc(0.0f);
    glm::mat4 auditRifleM(1.0f);
    glm::mat4 auditRifleMagM(1.0f);
    u32 auditRifleMask = 0u;
    bool hasAuditPistol = false, auditPistolInHand = false, auditPistolHolstered = false;
    bool auditPistolIsReloading = false;
    f32 auditPistolActU = 0.0f;
    glm::vec3 auditPistolGripLoc(0.0f);
    glm::mat4 auditPistolM(1.0f);
    u32 auditPistolMask = 0u;

    // 2. Post-Retarget 0.0 mm Hand-Grip Arm IK + Full 30-Bone Procedural Finger Curl + Live 3D Firearms + Continuous Anti-Clipping!
    if (!headlessPhysics && skeletonId < scene.skeletons().size()) {
        if (m_rHandJoint < 0 || m_lHandJoint < 0 || m_lArmJoint < 0 || m_rUpLegJoint < 0) cacheHandJointIndices(scene);
        SkeletonData& skel = scene.skeletons()[skeletonId];

        // Choose anatomically accurate 30-bone finger presets for BOTH hands (ZERO flat mannequin paddles!)
        HandFingerPreset lPreset = (tel.speed > 2.2f) ? HandFingerPreset::Athletic : HandFingerPreset::Relaxed;
        HandFingerPreset rPreset = lPreset;
        if (tel.parkourMode == "ladder" || tel.parkourMode == "mantle" ||
            tact == cybr::motion::TacticalAction::LedgeHangMantle ||
            tact == cybr::motion::TacticalAction::RopeSwing ||
            tact == cybr::motion::TacticalAction::ZiplineRide) {
            lPreset = rPreset = HandFingerPreset::TightGrasp;
        } else if (tact == cybr::motion::TacticalAction::EmoteWave) {
            rPreset = HandFingerPreset::WaveOpen;
            lPreset = HandFingerPreset::Relaxed;
        } else if (tact == cybr::motion::TacticalAction::EmoteSalute) {
            rPreset = HandFingerPreset::SaluteFlat;
            lPreset = HandFingerPreset::Relaxed;
        } else if (tact == cybr::motion::TacticalAction::EmoteDanceGroove ||
                   tact == cybr::motion::TacticalAction::EmoteTauntBringIt) {
            lPreset = rPreset = HandFingerPreset::WaveOpen;
        } else if (tact == cybr::motion::TacticalAction::EmoteVictoryCheer ||
                   tact == cybr::motion::TacticalAction::MeleeBoxingCombo ||
                   tact == cybr::motion::TacticalAction::MeleeSpinKick ||
                   tact == cybr::motion::TacticalAction::AcroBackFlip ||
                   tact == cybr::motion::TacticalAction::AcroFrontFlip ||
                   tact == cybr::motion::TacticalAction::AcroSideCartwheel) {
            lPreset = rPreset = HandFingerPreset::Athletic;
        } else if (tact == cybr::motion::TacticalAction::TerminalInteract) {
            rPreset = HandFingerPreset::PointTap;
            lPreset = HandFingerPreset::Relaxed;
        } else if (tact == cybr::motion::TacticalAction::LootPickup) {
            rPreset = (actU > 0.38f) ? HandFingerPreset::PistolGrip : HandFingerPreset::Relaxed;
            lPreset = HandFingerPreset::Relaxed;
        } else if (tact == cybr::motion::TacticalAction::InspectItem) {
            rPreset = HandFingerPreset::PistolGrip;
            lPreset = HandFingerPreset::SupportWrap;
        } else if (tact == cybr::motion::TacticalAction::MeleeStrike) {
            lPreset = rPreset = HandFingerPreset::Athletic;
        } else if (tact == cybr::motion::TacticalAction::EnterCar ||
                   tact == cybr::motion::TacticalAction::SeatedDrive ||
                   tact == cybr::motion::TacticalAction::ExitCar) {
            lPreset = rPreset = HandFingerPreset::TightGrasp;
        } else if (carbineHeld || isDrawCarbine || isHolsterCarbine) {
            rPreset = HandFingerPreset::PistolGrip;
            lPreset = isReloading ? HandFingerPreset::TightGrasp : HandFingerPreset::ForegripWrap;
        } else if (pistolHeld) {
            rPreset = HandFingerPreset::PistolGrip;
            lPreset = HandFingerPreset::SupportWrap;
        }
        applyProceduralHandFingers(skel, true,  lPreset, 0.0f);
        const f32 effTrig = (tact == cybr::motion::TacticalAction::InspectItem) ? 0.55f : m_triggerPullSmooth;
        applyProceduralHandFingers(skel, false, rPreset, effTrig);
        skel.updateWorldFromLocalPose();

        // Recover live world root transform of the skinned character
        glm::mat4 charRootM(1.0f);
        for (Entity e : scene.registry().view<SkinnedMesh>()) {
            if (scene.registry().get<SkinnedMesh>(e).skeletonId == skeletonId && scene.registry().has<Transform>(e)) {
                charRootM = scene.registry().get<Transform>(e).matrix();
                break;
            }
        }
        auto jointWorldPos = [&](i32 idx) -> glm::vec3 {
            return glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(idx)].worldMatrix * glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
        };
        auto palmWorld = [&](i32 hIdx, i32 mIdx, glm::vec3 fallback) -> glm::vec3 {
            if (hIdx < 0) return fallback;
            glm::vec3 hw = jointWorldPos(hIdx);
            return (mIdx >= 0) ? glm::mix(hw, jointWorldPos(mIdx), m_charAnthro.palmCenterFrac) : hw;
        };
        auto smooth01 = [](f32 a, f32 b, f32 x) -> f32 {
            f32 u = std::clamp((x - a) / std::max(b - a, 1e-4f), 0.0f, 1.0f);
            return u * u * (3.0f - 2.0f * u);
        };
        // Weighted anti-snap 2-bone arm IK + bone-axis twist blending cleanly with animated pose!
        auto blendArmAndHand = [&](i32 iArm, i32 iFore, i32 iHand, i32 iMid,
                                   const glm::vec3& tgtPalmW, const glm::vec3& poleW,
                                   const glm::vec3& fW, const glm::vec3& nW,
                                   f32 blendW = 1.0f) {
            if (!std::isfinite(tgtPalmW.x + tgtPalmW.y + tgtPalmW.z)) return;
            const f32 w = std::clamp(blendW, 0.0f, 1.0f);
            if (w <= 1e-3f || iArm < 0 || iFore < 0 || iHand < 0) return;
            const glm::quat qArm0  = skel.joints[static_cast<std::size_t>(iArm)].localRotation;
            const glm::quat qFore0 = skel.joints[static_cast<std::size_t>(iFore)].localRotation;
            const glm::quat qHand0 = skel.joints[static_cast<std::size_t>(iHand)].localRotation;
            solveTwoBoneArmIK(skel, charRootM, iArm, iFore, iHand, iMid, tgtPalmW, poleW, &fW);
            alignHandAndForearmTwist(skel, charRootM, iArm, iFore, iHand, fW, nW);
            if (w < 0.995f) {
                auto slerpShort = [w](const glm::quat& a, glm::quat b) {
                    if (glm::dot(a, b) < 0.0f) b = -b;
                    return glm::normalize(glm::slerp(a, b, w));
                };
                skel.joints[static_cast<std::size_t>(iArm)].localRotation  = slerpShort(qArm0,  skel.joints[static_cast<std::size_t>(iArm)].localRotation);
                skel.joints[static_cast<std::size_t>(iFore)].localRotation = slerpShort(qFore0, skel.joints[static_cast<std::size_t>(iFore)].localRotation);
                skel.joints[static_cast<std::size_t>(iHand)].localRotation = slerpShort(qHand0, skel.joints[static_cast<std::size_t>(iHand)].localRotation);
                skel.updateWorldFromLocalPose();
            }
        };

        const glm::vec3 upRef(0.0f, 1.0f, 0.0f);
        const glm::vec3 charFwdW(std::sin(charYawRad), 0.0f, std::cos(charYawRad));
        const glm::vec3 charRightW(-charFwdW.z, 0.0f, charFwdW.x);
        glm::vec3 activeGazeAimW = charFwdW;
        glm::vec3 rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, position + glm::vec3(0.0f, 1.32f, 0.0f));
        glm::vec3 lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, rPalmW + charFwdW * 0.26f);
        bool lArmLocked = false;
        bool rArmLocked = false;

        // Post-Retarget 0.0 mm Contact IK driven by LIVE PHYSICS RAYCASTS & AUTO-MEASURED ANTHROPOMETRY!
        if (tact == cybr::motion::TacticalAction::TerminalInteract) {
            const f32 wTap = smooth01(0.08f, 0.28f, actU) * (1.0f - smooth01(0.74f, 0.92f, actU));
            if (wTap > 0.04f) {
                const f32 pushIn = 0.015f * std::sin(glm::pi<f32>() * std::clamp((actU - 0.36f) / 0.28f, 0.0f, 1.0f));
                // Live raycast forward toward console screen + offset back by auto-measured indexTipFromPalm!
                const glm::vec3 fallbackHit = m_cmdTactical.hasInteractTarget
                    ? m_cmdTactical.interactTargetW : (position + charFwdW * 0.85f + glm::vec3(0.0f, 1.24f, 0.0f));
                const glm::vec3 rayOrig(position.x, fallbackHit.y, position.z);
                const auto offset=fallbackHit-rayOrig;
                const float range=glm::length(offset);
                const auto direction=range>.001f ? offset/range : charFwdW;
                const auto hit=physics.raycast(scene,rayOrig,direction,range+.015f,true);
                const glm::vec3 surfPt=hit.hit ? hit.point : fallbackHit;
                const glm::vec3 surfNrm=hit.hit ? hit.normal : -direction;
                const glm::vec3 tapPalmW = surfPt + surfNrm * std::max(0.02f, m_charAnthro.indexTipFromPalm - pushIn);
                const glm::vec3 tgtW = glm::mix(rPalmW, tapPalmW, wTap);
                const glm::vec3 poleR = glm::normalize(charRightW * 0.55f - upRef * 0.80f - charFwdW * 0.22f);
                const glm::vec3 fR = glm::normalize(-surfNrm * 0.96f - upRef * 0.28f);
                const glm::vec3 nR = glm::normalize(-upRef * 0.96f + surfNrm * 0.28f);
                applyClaviclePreReach(skel, charRootM, false, tgtW, 0.22f);
                blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtW, poleR, fR, nR, wTap);
                rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, tgtW);
                rArmLocked = (wTap > 0.5f);
            }
        } else if (tact == cybr::motion::TacticalAction::LootPickup) {
            // Live downward raycast onto crate top + smooth 0.0 mm right-hand reach & continuous lift handoff!
            const f32 wGrab = smooth01(0.08f, 0.38f, actU);
            if (wGrab > 0.04f && actU < 0.38f) {
                glm::vec3 lootBase = m_cmdTactical.hasInteractTarget
                    ? m_cmdTactical.interactTargetW : (position + charFwdW * 0.40f + glm::vec3(0.0f, 0.58f, 0.0f));
                const PhysicsRayHit hTop = physics.raycast(scene, glm::vec3(lootBase.x, lootBase.y + 0.65f, lootBase.z), -upRef, 1.25f, true);
                const f32 surfY = hTop.hit ? hTop.point.y : lootBase.y;
                const f32 halfFlatZ = m_pistolMetrics.valid ? m_pistolMetrics.overallAabb.halfExtents().z : 0.018f;
                const glm::mat4 crateM = glm::translate(glm::mat4(1.0f), glm::vec3(lootBase.x, surfY + halfFlatZ + 0.002f, lootBase.z))
                                       * glm::rotate(glm::mat4(1.0f), glm::radians(32.0f), glm::vec3(0.0f, 1.0f, 0.0f))
                                       * glm::rotate(glm::mat4(1.0f), glm::radians(-90.0f), glm::vec3(1.0f, 0.0f, 0.0f));
                const glm::vec3 crateGripW = glm::vec3(crateM * glm::vec4(m_pistolMetrics.rightPalmLocal(m_charAnthro), 1.0f));
                const glm::vec3 tgtW = glm::mix(rPalmW, crateGripW, wGrab);
                const glm::vec3 poleR = glm::normalize(charRightW * 0.62f - upRef * 0.35f - charFwdW * 0.70f);
                const glm::vec3 fR = glm::normalize(charFwdW * 0.78f - upRef * 0.62f);
                const glm::vec3 nR = glm::normalize(-upRef * 0.78f - charFwdW * 0.62f);
                applyClaviclePreReach(skel, charRootM, false, tgtW, 0.18f);
                blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtW, poleR, fR, nR, wGrab);
                rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, tgtW);
                rArmLocked = (wGrab > 0.5f);
            }
        } else if (tact == cybr::motion::TacticalAction::RopeSwing && actU < 0.76f && !scene.actionRopeProp().entries.empty()) {
            // 0.0 mm 2-Hand Stacked Pendulum Rope Grip + SDF Finger Wrap synchronized 1:1 with articulated braided cyber rope!
            const f32 wRope = smooth01(0.04f, 0.16f, actU) * (1.0f - smooth01(0.70f, 0.76f, actU));
            const glm::vec3 ropeUp  = glm::normalize(glm::vec3(activeRopeM * glm::vec4(0.0f, 1.0f, 0.0f, 0.0f)));
            const glm::vec3 lGripW  = glm::vec3(activeRopeM * glm::vec4(0.0f, -2.42f, 0.0f, 1.0f)) - charRightW * 0.008f;
            const glm::vec3 rGripW  = glm::vec3(activeRopeM * glm::vec4(0.0f, -2.54f, 0.0f, 1.0f)) + charRightW * 0.008f;
            const glm::vec3 poleL   = glm::normalize(-charRightW * 0.96f + charFwdW * 0.28f - ropeUp * 0.08f);
            const glm::vec3 poleR   = glm::normalize(+charRightW * 0.96f + charFwdW * 0.28f - ropeUp * 0.08f);
            const glm::vec3 fL      = glm::normalize(charFwdW * 0.72f + charRightW * 0.68f);
            const glm::vec3 nL      = glm::normalize(charRightW * 0.76f - charFwdW * 0.62f);
            const glm::vec3 fR      = glm::normalize(charFwdW * 0.72f - charRightW * 0.68f);
            const glm::vec3 nR      = glm::normalize(-charRightW * 0.76f - charFwdW * 0.62f);
            const glm::vec3 tgtRopeL = glm::mix(lPalmW, lGripW, wRope);
            const glm::vec3 tgtRopeR = glm::mix(rPalmW, rGripW, wRope);
            applyClaviclePreReach(skel, charRootM, true,  tgtRopeL, 0.22f);
            applyClaviclePreReach(skel, charRootM, false, tgtRopeR, 0.22f);
            blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, tgtRopeL, poleL, fL, nL, wRope);
            blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtRopeR, poleR, fR, nR, wRope);
            Aabb3f ropeBox{}; ropeBox.expand({-0.016f, -0.055f, -0.016f}); ropeBox.expand({+0.016f, +0.055f, +0.016f});
            solveFingersToTargetObb(skel, charRootM, m_charAnthro, true,  glm::translate(glm::mat4(1.0f), lGripW), ropeBox, FingerGraspStyle::RimGrasp);
            solveFingersToTargetObb(skel, charRootM, m_charAnthro, false, glm::translate(glm::mat4(1.0f), rGripW), ropeBox, FingerGraspStyle::RimGrasp);
            lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, lGripW);
            rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, rGripW);
            if (wRope >= 0.995f) {
                m_colDebug.recordHandGripError(lPalmW, lGripW, "L_Hand vs Rope", stateLabel());
                m_colDebug.recordHandGripError(rPalmW, rGripW, "R_Hand vs Rope", stateLabel());
            }
            lArmLocked = rArmLocked = (wRope > 0.5f);
        } else if (tact == cybr::motion::TacticalAction::ZiplineRide && actU < 0.86f && !scene.actionZiplineProp().entries.empty()) {
            // 0.0 mm 2-Hand Overhead Zipline Handlebar Grip + SDF Finger Wrap synchronized 1:1 with sliding trolley prop!
            const f32 wZip = smooth01(0.04f, 0.16f, actU) * (1.0f - smooth01(0.78f, 0.86f, actU));
            if (wZip > 0.04f) {
                const glm::vec3 lBarW = glm::vec3(activeZipM * glm::vec4(0.0f, -0.014f, -0.155f, 1.0f));
                const glm::vec3 rBarW = glm::vec3(activeZipM * glm::vec4(0.0f, -0.014f, +0.155f, 1.0f));
                const glm::vec3 poleL = glm::normalize(-charRightW * 0.65f + charFwdW * 0.72f - upRef * 0.20f);
                const glm::vec3 poleR = glm::normalize(+charRightW * 0.65f + charFwdW * 0.72f - upRef * 0.20f);
                const glm::vec3 fBar  = glm::normalize(charFwdW * 0.86f + upRef * 0.50f);
                const glm::vec3 nBar  = glm::normalize(-upRef * 0.86f + charFwdW * 0.50f);
                const glm::vec3 tgtZipL = glm::mix(lPalmW, lBarW, wZip);
                const glm::vec3 tgtZipR = glm::mix(rPalmW, rBarW, wZip);
                applyClaviclePreReach(skel, charRootM, true,  tgtZipL, 0.22f);
                applyClaviclePreReach(skel, charRootM, false, tgtZipR, 0.22f);
                blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, tgtZipL, poleL, fBar, nBar, wZip);
                blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtZipR, poleR, fBar, nBar, wZip);
                Aabb3f barBox{}; barBox.expand({-0.018f, -0.018f, -0.055f}); barBox.expand({+0.018f, +0.018f, +0.055f});
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, true,  glm::translate(glm::mat4(1.0f), lBarW), barBox, FingerGraspStyle::RimGrasp);
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, false, glm::translate(glm::mat4(1.0f), rBarW), barBox, FingerGraspStyle::RimGrasp);
                lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, lBarW);
                rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, rBarW);
                if (wZip >= 0.995f) {
                    m_colDebug.recordHandGripError(lPalmW, lBarW, "L_Hand vs Zipline", stateLabel());
                    m_colDebug.recordHandGripError(rPalmW, rBarW, "R_Hand vs Zipline", stateLabel());
                }
                lArmLocked = rArmLocked = (wZip > 0.5f);
            }
        } else if (tact == cybr::motion::TacticalAction::LedgeHangMantle && m_cmdTactical.hasInteractTarget && actU >= 0.08f && actU <= 0.82f) {
            // 0.0 mm 2-Hand Ledge Lip Hang, Lateral Shimmy & Muscle Pull-Up Contact IK (elbows flared laterally clear of edge!)
            const f32 wLip  = smooth01(0.08f, 0.20f, actU) * (1.0f - smooth01(0.70f, 0.82f, actU));
            const f32 wShim = smooth01(0.18f, 0.44f, actU);
            if (wLip > 0.04f) {
                const glm::vec3 lipBase = m_cmdTactical.interactTargetW
                    + charRightW * (0.36f * wShim)
                    + charFwdW * 0.025f + upRef * (m_charAnthro.palmHalfThickness + 0.026f);
                const glm::vec3 lLipW = lipBase - charRightW * 0.24f;
                const glm::vec3 rLipW = lipBase + charRightW * 0.24f;
                const glm::vec3 poleL = glm::normalize(-charRightW * 0.90f - charFwdW * 0.22f - upRef * 0.36f);
                const glm::vec3 poleR = glm::normalize(+charRightW * 0.90f - charFwdW * 0.22f - upRef * 0.36f);
                const glm::vec3 fLip  = glm::normalize(charFwdW * 0.94f - upRef * 0.34f);
                const glm::vec3 nLip  = glm::normalize(-upRef * 0.94f - charFwdW * 0.34f);
                const glm::vec3 tgtLipL = glm::mix(lPalmW, lLipW, wLip);
                const glm::vec3 tgtLipR = glm::mix(rPalmW, rLipW, wLip);
                applyClaviclePreReach(skel, charRootM, true,  tgtLipL, 0.22f);
                applyClaviclePreReach(skel, charRootM, false, tgtLipR, 0.22f);
                blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, tgtLipL, poleL, fLip, nLip, wLip);
                blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtLipR, poleR, fLip, nLip, wLip);
                lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, lLipW);
                rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, rLipW);
                lArmLocked = rArmLocked = (wLip > 0.5f);
            }
        } else if ((tact == cybr::motion::TacticalAction::SeatedDrive ||
                   (tact == cybr::motion::TacticalAction::EnterCar && actU > 0.78f)) && m_cmdCarStageCourtyard) {
            const f32 wWheel = (tact == cybr::motion::TacticalAction::SeatedDrive) ? 1.0f : smooth01(0.78f, 0.94f, actU);
            if (wWheel > 0.04f) {
                glm::mat4 carM = glm::translate(glm::mat4(1.0f), m_carPos)
                               * glm::rotate(glm::mat4(1.0f), m_carYawRad, glm::vec3(0.0f, 1.0f, 0.0f))
                               * glm::rotate(glm::mat4(1.0f), m_carPitchRad, glm::vec3(0.0f, 0.0f, 1.0f));
                const f32 steer = std::clamp(m_cmdTactical.steerWheelRad, -0.65f, 0.65f);
                const glm::vec3 swC = m_carMetrics.steeringWheelLocal;
                const f32 rRim = m_carMetrics.steeringWheelRadius;
                const f32 angL = +0.55f + steer;
                const f32 angR = -0.55f + steer;
                const glm::vec3 lRimW = glm::vec3(carM * glm::vec4(swC.x - rRim * std::cos(angL) * 0.22f,
                                                                   swC.y + rRim * std::cos(angL) * 0.55f,
                                                                   swC.z + rRim * std::sin(angL), 1.0f));
                const glm::vec3 rRimW = glm::vec3(carM * glm::vec4(swC.x - rRim * std::cos(angR) * 0.22f,
                                                                   swC.y + rRim * std::cos(angR) * 0.55f,
                                                                   swC.z + rRim * std::sin(angR), 1.0f));
                const glm::vec3 cFwd  = glm::normalize(glm::mat3(carM) * glm::vec3(-1.0f, 0.0f, 0.0f));
                const glm::vec3 cLeft = glm::normalize(glm::mat3(carM) * glm::vec3(0.0f, 0.0f, 1.0f));
                const glm::vec3 cUp   = glm::normalize(glm::mat3(carM) * glm::vec3(0.0f, 1.0f, 0.0f));
                const glm::vec3 poleL = glm::normalize(cLeft * 0.68f - cUp * 0.66f - cFwd * 0.30f);
                const glm::vec3 poleR = glm::normalize(-cLeft * 0.68f - cUp * 0.66f - cFwd * 0.30f);
                const glm::vec3 fL = glm::normalize(cFwd * 0.72f - cLeft * 0.56f + cUp * 0.40f);
                const glm::vec3 nL = glm::normalize(-cLeft * 0.72f - cUp * 0.50f - cFwd * 0.48f);
                const glm::vec3 fR = glm::normalize(cFwd * 0.72f + cLeft * 0.56f + cUp * 0.40f);
                const glm::vec3 nR = glm::normalize(+cLeft * 0.72f - cUp * 0.50f - cFwd * 0.48f);
                blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, glm::mix(lPalmW, lRimW, wWheel), poleL, fL, nL, wWheel);
                blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, glm::mix(rPalmW, rRimW, wWheel), poleR, fR, nR, wWheel);
                // Contact-solve all 30 finger phalanges cleanly onto the 24mm steering wheel rim cross-section!
                Aabb3f rimBox{};
                rimBox.expand(glm::vec3(-0.012f, -0.055f, -0.012f));
                rimBox.expand(glm::vec3(+0.012f, +0.055f, +0.012f));
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, true,  glm::translate(glm::mat4(1.0f), lRimW), rimBox, FingerGraspStyle::RimGrasp);
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, false, glm::translate(glm::mat4(1.0f), rRimW), rimBox, FingerGraspStyle::RimGrasp);
                lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, lRimW);
                rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, rRimW);
                lArmLocked = rArmLocked = (wWheel > 0.5f);
            }
        }

        // Update 15-capsule anatomical body rig BEFORE weapon & arm continuous runtime depenetration!
        m_colDebug.rig.updateFromSkeleton(skel, charRootM, m_charAnthro);

        // Compute Back-Sling matrix from auto-measured Spine2 posterior torso+shirt depth + measured rifle half-width!
        // Positioned diagonally high over the right trapezius/shoulder so reaching for the stock/tang is 100% anatomical!
        auto computeBackSlingM = [&]() -> glm::mat4 {
            glm::vec3 spineW = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
            glm::vec3 neckW  = (m_neckJoint >= 0)   ? jointWorldPos(m_neckJoint)   : (spineW + upRef * 0.22f);
            glm::vec3 torsoUp = glm::normalize(neckW - spineW);
            glm::vec3 torsoR  = glm::normalize(glm::cross(charFwdW, torsoUp));
            glm::vec3 backN   = glm::normalize(glm::cross(torsoUp, torsoR)); // points forward (+fwd)
            glm::vec3 xAx = glm::normalize(-torsoUp * 0.84f - torsoR * 0.54f); // barrel down-left, upper stock/receiver high by right shoulder!
            glm::vec3 zAx = glm::normalize(-backN);                            // side flat against back
            glm::vec3 yAx = glm::normalize(glm::cross(zAx, xAx));
            zAx = glm::normalize(glm::cross(xAx, yAx));
            const f32 rifleHalfW = m_rifleMetrics.valid ? m_rifleMetrics.overallAabb.halfExtents().z : 0.030f;
            const f32 backOff = m_charAnthro.torsoBackDepth + rifleHalfW + 0.064f;
            glm::vec3 slingPos = spineW - backN * backOff + torsoUp * 0.07f + torsoR * 0.03f;
            glm::mat4 m(1.0f);
            m[0] = glm::vec4(xAx, 0.0f); m[1] = glm::vec4(yAx, 0.0f); m[2] = glm::vec4(zAx, 0.0f); m[3] = glm::vec4(slingPos, 1.0f);
            return m;
        };
        auto computeDropLegHolsterM = [&]() -> glm::mat4 {
            glm::mat4 holM(1.0f);
            const f32 pHalfW = m_pistolMetrics.valid ? m_pistolMetrics.gripAabb.halfExtents().z : 0.015f;
            // Exact outer thigh capsule surface (thighRadius * 0.72 matches CAP_R_THIGH -> ZERO 5.3cm floating air gap!)
            const f32 thR=std::max(.055f,m_charAnthro.thighRadius);
            const f32 holLat = thR + pHalfW + 0.016f;
            const f32 holDn  = 0.24f * m_charAnthro.thighLen;
            if (m_rUpLegJoint >= 0 && m_rLegJoint >= 0) {
                const glm::vec3 hipPos  = jointWorldPos(m_rUpLegJoint);
                const glm::vec3 kneePos = jointWorldPos(m_rLegJoint);
                glm::vec3 thighDn = kneePos - hipPos;
                const f32 tLen = glm::length(thighDn);
                thighDn = (tLen > 0.05f) ? (thighDn / tLen) : -upRef;
                glm::vec3 thighR = charRightW - thighDn * glm::dot(charRightW, thighDn);
                thighR = (glm::length(thighR) > 1e-4f) ? glm::normalize(thighR) : charRightW;
                const glm::vec3 thighFwd = glm::normalize(glm::cross(thighR, thighDn));
                const glm::vec3 xAx = thighDn;
                const glm::vec3 zAx = thighR;
                const glm::vec3 yAx = thighFwd;
                const glm::vec3 holPos = hipPos + thighDn * holDn + thighR * holLat + thighFwd * 0.015f;
                holM[0] = glm::vec4(xAx, 0.0f); holM[1] = glm::vec4(yAx, 0.0f); holM[2] = glm::vec4(zAx, 0.0f); holM[3] = glm::vec4(holPos, 1.0f);
            } else {
                glm::vec3 hipsW = (m_hipsJoint >= 0) ? jointWorldPos(m_hipsJoint) : (position + glm::vec3(0.0f, 0.92f, 0.0f));
                glm::vec3 xAx = glm::normalize(-upRef * 0.96f + charFwdW * 0.28f);
                glm::vec3 zAx = charRightW;
                glm::vec3 yAx = glm::normalize(glm::cross(zAx, xAx));
                glm::vec3 holPos = hipsW + charRightW * (m_charAnthro.hipRadius + pHalfW + 0.018f) - upRef * 0.06f + charFwdW * 0.02f;
                holM[0] = glm::vec4(xAx, 0.0f); holM[1] = glm::vec4(yAx, 0.0f); holM[2] = glm::vec4(zAx, 0.0f); holM[3] = glm::vec4(holPos, 1.0f);
            }
            const glm::vec3 holFwd = glm::normalize(glm::vec3(holM[1]));
            const glm::vec3 holUp  = glm::normalize(-glm::vec3(holM[0]));
            weapon_rig::depenetrateHolsteredPistol(scene, physics, m_colDebug, holM, m_pistolMetrics, holFwd, holUp);
            return holM;
        };

        // Compute live camera basis matching PhysicalCamera::updateBasis() bit-for-bit for 0.000 mm 1st-person optic ADS & 3rd-person reticle convergence!
        const bool street = (scene.activeShowcase() == ShowcaseSceneId::IslaVista || scene.activeShowcase() == ShowcaseSceneId::SimulatureForest);
        glm::vec3 camFwdW(std::sin(camYawRad), 0.0f, std::cos(camYawRad));
        glm::vec3 camRgtW(-camFwdW.z, 0.0f, camFwdW.x);
        glm::vec3 camUpW(0.0f, 1.0f, 0.0f);
        glm::vec3 camAimPointW = position + camFwdW * 40.0f + glm::vec3(0.0f, 1.45f, 0.0f);
        const bool hasCamBasis = (camera != nullptr);
        if (hasCamBasis) {
            const f32 cy = glm::radians(camera->yawDeg);
            const f32 cp = glm::radians(std::clamp(camera->pitchDeg, -89.0f, 89.0f));
            camFwdW = glm::normalize(glm::vec3(std::cos(cy) * std::cos(cp), std::sin(cp), std::sin(cy) * std::cos(cp)));
            camRgtW = glm::normalize(glm::cross(camFwdW, glm::vec3(0.0f, 1.0f, 0.0f)));
            camUpW  = glm::normalize(glm::cross(camRgtW, camFwdW));
            if (std::abs(camera->rollDeg) > 0.001f) {
                const f32 cr = glm::radians(camera->rollDeg);
                const glm::vec3 r0 = camRgtW, u0 = camUpW;
                camRgtW = glm::normalize(r0 * std::cos(cr) + u0 * std::sin(cr));
                camUpW  = glm::normalize(u0 * std::cos(cr) - r0 * std::sin(cr));
            }
            if (street) {
                const PhysicsRayHit aimHit = physics.raycast(scene, camera->position + camFwdW * 0.25f, camFwdW, 160.0f, true);
                const f32 aimD = aimHit.hit ? std::max(2.6f, aimHit.distance + 0.25f) : 160.0f;
                camAimPointW = camera->position + camFwdW * aimD;
            }
        }

        bool flashVisibleNow = false;
        bool activeMuzzleValid = false;
        glm::vec3 activeMuzzleTipW(0.0f);
        glm::mat4 activeMuzzleMat(1.0f);
        glm::vec3 activeMuzzleDirW(1.0f, 0.0f, 0.0f);
        glm::vec3 activeEjectW(0.0f);
        glm::vec3 activeWeaponRgtW = camRgtW;
        glm::vec3 activeWeaponUpW  = camUpW;

        auto isFiniteMat4 = [](const glm::mat4& m) -> bool {
            for (int c = 0; c < 4; ++c) {
                for (int r = 0; r < 4; ++r) {
                    if (!std::isfinite(m[c][r])) return false;
                }
            }
            return glm::length(glm::vec3(m[0])) > 0.5f;
        };
        auto safeNlerpMat3 = [](const glm::mat4& m0, const glm::mat4& m1, f32 a) -> glm::mat4 {
            const f32 u = std::clamp(a, 0.0f, 1.0f);
            glm::quat q0 = glm::normalize(glm::quat_cast(glm::mat3(m0)));
            glm::quat q1 = glm::normalize(glm::quat_cast(glm::mat3(m1)));
            if (glm::dot(q0, q1) < 0.0f) q1 = -q1;
            glm::quat q = q0 * (1.0f - u) + q1 * u;
            const f32 qn = glm::length(q);
            q = (qn > 1e-5f) ? (q / qn) : q1;
            return glm::mat4_cast(q);
        };
        scene.actionShotgunProp().animationWeight=glm::smoothstep(0.f,1.f,m_rifleBoltKick);
        const bool fpStreetViewmodel = street && firstPerson && hasCamBasis && !tel.isKo && !tel.isGetup;
        m_opticTelemetryValid = false;
        Scene::PathTracedOpticState ptOptic{};
        auto updateRifleMechanicalSubparts = [&](const glm::mat4& rifleRootM, bool vis, bool prevVis) {
            if (!scene.actionRifleBoltProp().entries.empty()) {
                const glm::mat4 boltM = rifleRootM * glm::translate(glm::mat4(1.0f), glm::vec3(-0.064f * m_rifleBoltKick, 0.0f, 0.0f));
                scene.setDynamicPropTransform(scene.actionRifleBoltProp(), vis ? boltM : hideM, vis, prevVis);
            }
            if (!scene.actionRifleG33Prop().entries.empty()) {
                const glm::vec3 g33Pin(0.038f, 0.0448f, 0.0225f);
                const glm::mat4 g33FlipM = glm::translate(glm::mat4(1.0f), g33Pin)
                                         * glm::rotate(glm::mat4(1.0f), glm::radians(98.0f * m_g33FlipSmooth), glm::vec3(1.0f, 0.0f, 0.0f))
                                         * glm::translate(glm::mat4(1.0f), -g33Pin);
                scene.setDynamicPropTransform(scene.actionRifleG33Prop(), vis ? (rifleRootM * g33FlipM) : hideM, vis, prevVis);
            }
        };
        auto updatePistolMechanicalSubparts = [&](const glm::mat4& pistolRootM, bool vis, bool prevVis, bool reloadingNow, f32 relU) {
            // Slide locks rearward (0.90) on empty magazine and slams forward crisply after fresh mag seats during reload!
            const bool slideLock = m_weaponAmmoEmpty && (!reloadingNow || relU < 0.78f);
            const f32 slideTravel = std::max(m_pistolSlideKick, slideLock ? 0.90f : 0.0f);
            if (!scene.actionPistolSlideProp().entries.empty()) {
                const glm::mat4 slideM = pistolRootM * glm::translate(glm::mat4(1.0f), glm::vec3(-0.042f * slideTravel, 0.0f, 0.0f));
                scene.setDynamicPropTransform(scene.actionPistolSlideProp(), vis ? slideM : hideM, vis, prevVis);
            }
            if (!scene.actionPistolMagProp().entries.empty()) {
                glm::mat4 pMagM = pistolRootM;
                if (reloadingNow && relU >= 0.16f && relU <= 0.74f) {
                    f32 dropOff = 0.0f;
                    if (relU < 0.44f) dropOff = smooth01(0.16f, 0.42f, relU) * 0.24f;
                    else              dropOff = (1.0f - smooth01(0.48f, 0.72f, relU)) * 0.24f;
                    // Follow real 18-deg 2011 grip angle downward out of magwell!
                    pMagM = pistolRootM * glm::translate(glm::mat4(1.0f), glm::vec3(-0.31f * dropOff, -0.95f * dropOff, 0.0f));
                }
                scene.setDynamicPropTransform(scene.actionPistolMagProp(), vis ? pMagM : hideM, vis, prevVis);
            }
            if (!scene.actionPistolTriggerProp().entries.empty()) {
                const glm::mat4 trigM = pistolRootM * glm::translate(glm::mat4(1.0f), glm::vec3(-0.0055f * m_triggerPullSmooth, 0.0f, 0.0f));
                scene.setDynamicPropTransform(scene.actionPistolTriggerProp(), vis ? trigM : hideM, vis, prevVis);
            }
            if (!scene.actionPistolHammerProp().entries.empty()) {
                const auto hamPin=m_animationPivot;
                const f32 hamDeg = -46.0f * std::max(m_pistolHammerKick, slideTravel * 0.75f);
                const glm::mat4 hamM = pistolRootM * glm::translate(glm::mat4(1.0f), hamPin)
                                     * glm::rotate(glm::mat4(1.0f), glm::radians(hamDeg), glm::vec3(0.0f, 0.0f, 1.0f))
                                     * glm::translate(glm::mat4(1.0f), -hamPin);
                scene.setDynamicPropTransform(scene.actionPistolHammerProp(), vis ? hamM : hideM, vis, prevVis);
            }
        };
        bool fpHandsTargetValid = false;
        glm::mat4 fpHandsWepM(1.0f);
        glm::mat4 fpHandsMagM(1.0f);
        const FirearmMetrics* fpHandsMetrics = nullptr;
        bool fpHandsPistol = false;
        bool fpHandsReloading = false;
        f32  fpHandsActU = 0.0f;

        // Close-wall compressed-ready barrel pullback probe (both 1P and 3P so barrels never clip through walls/hedges!)
        {
            f32 tgtWallPull = 0.0f;
            if (street && hasCamBasis && m_cmdWeapon.weaponType != cybr::motion::WeaponType::None && !isReloading) {
                const glm::vec3 probeOrig = firstPerson ? (camera->position + camFwdW * 0.12f)
                    : ((m_spine2Joint>=0?jointWorldPos(m_spine2Joint):position+glm::vec3(0,m_cmdCrouchHeld?.93f:1.38f,0))
                        + camRgtW*(.14f*m_shoulderSideSmooth));
                const f32 barrelNeed = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol) ? 0.54f : 0.78f;
                const PhysicsRayHit wh = physics.raycast(scene, probeOrig, camFwdW, barrelNeed, true);
                if (wh.hit && wh.distance < barrelNeed - 0.06f) {
                    tgtWallPull = std::clamp((barrelNeed - 0.06f - wh.distance) / 0.34f, 0.0f, 1.0f);
                }
            }
            // Return the view pose to neutral on release, including after a view swap.
            if(!std::isfinite(m_wallPullback))m_wallPullback=0;
            const float response=tgtWallPull>0?16.f:29.f;
            m_wallPullback += (tgtWallPull - m_wallPullback) * (1.0f - std::exp(-response * safeDt));
            if(tgtWallPull==0 && m_wallPullback<.002f)m_wallPullback=0;
        }

        if (fpStreetViewmodel) {
            // FULL-BODY 1ST-PERSON CAMERA-LOCKED VIEWMODEL + REAL HANDS IK + TRUE COLLIMATED OPTICAL ADS!
            const bool armedNow = (m_cmdWeapon.weaponType != cybr::motion::WeaponType::None) && !tel.weaponDropped;
            const bool useShotgun = armedNow && (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Shotgun) && !scene.actionShotgunProp().entries.empty();
            const bool usePistol  = armedNow && (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol) && !scene.actionPistolProp().entries.empty();
            const bool useRifle   = armedNow && !useShotgun && !usePistol && !scene.actionRifleProp().entries.empty();

            // Keep left-foregrip weight primed to 1.0 while in 1P so returning to 3P OTS NEVER pops the left hand off the gun!
            m_leftForegripSmooth = 1.0f;
            // Shift rendered character torso 0.09 m behind eye pivot in 1P (clamped clear of back walls so backing up never clips into geometry!)
            const glm::vec3 camFlatF = glm::normalize(glm::vec3(camFwdW.x, 0.0f, camFwdW.z) + glm::vec3(0.0f, 0.0f, 1e-6f));
            f32 fpBackShift = 0.09f;
            const auto lower=position+glm::vec3(0,.39f,0);
            const auto backWh=physics.sweepCamera(scene,lower,lower-camFlatF*fpBackShift,.25f,
                std::clamp(headWorldPos.y-position.y-.58f,.2f,1.18f));
            if(backWh.hit) fpBackShift=std::max(0.f,backWh.distance-.005f);
            charRootM[3] = glm::vec4(position - camFlatF * fpBackShift, 1.0f);
            scene.setCharacterRootTransform(skeletonId, charRootM, !m_firstPose);

            if (!useRifle && m_rifleWasVisible) {
                scene.setDynamicPropTransform(scene.actionRifleProp(), hideM, false, false);
                if (!scene.actionRifleMagProp().entries.empty()) scene.setDynamicPropTransform(scene.actionRifleMagProp(), hideM, false, false);
                updateRifleMechanicalSubparts(hideM, false, false);
                m_rifleWasVisible = false;
            }
            if (!useShotgun && m_shotgunWasVisible) {
                scene.setDynamicPropTransform(scene.actionShotgunProp(), hideM, false, false);
                m_shotgunWasVisible = false;
            }
            if (!usePistol && m_pistolWasVisible) {
                scene.setDynamicPropTransform(scene.actionPistolProp(), hideM, false, false);
                updatePistolMechanicalSubparts(hideM, false, false, false, 0.0f);
                m_pistolWasVisible = false;
            }

            if (useRifle || useShotgun || usePistol) {
                const FirearmMetrics& wm = useShotgun ? m_shotgunMetrics : (usePistol ? m_pistolMetrics : m_rifleMetrics);
                const f32 adsU=isReloading?0.f:glm::smoothstep(0.f,1.f,m_adsAlpha)*(1-glm::smoothstep(.12f,.46f,m_wallPullback));
                const f32 hipScale = 1.0f - 0.93f * adsU;
                const f32 spd01 = std::clamp(tel.speed / std::max(1.0f, walkSpeed), 0.0f, 1.55f);
                const f32 breathX = std::sin(m_ropeSimTime * 1.40f) * 0.0012f * hipScale;
                const f32 breathY = std::cos(m_ropeSimTime * 2.10f) * 0.0016f * hipScale;
                const f32 walkX   = std::cos(m_gaitPhase) * (usePistol ? 0.0068f : 0.0085f) * spd01 * hipScale;
                const f32 walkY   = -std::abs(std::sin(m_gaitPhase)) * (usePistol ? 0.0078f : 0.0095f) * spd01 * hipScale;

                const f32 swayScale   = 1.0f - 0.86f * adsU;
                const f32 swayYawRad  = -m_viewSwayX * glm::radians(usePistol ? 5.2f : 4.0f) * swayScale;
                const f32 swayPitchRad= -m_viewSwayY * glm::radians(usePistol ? 4.0f : 3.2f) * swayScale;
                const f32 swayRollRad = -m_viewSwayX * glm::radians(usePistol ? 6.5f : 4.8f) * swayScale
                                      + (usePistol ? (glm::radians(-7.5f) * hipScale + m_pistolWristRoll) : 0.0f);
                const bool sprintingHip = m_cmdSprint && tel.speed > 2.8f && !isReloading && !m_cmdWeapon.fire && adsU < 0.12f;
                m_sprintViewSmooth += ((sprintingHip ? 1.0f : 0.0f) - m_sprintViewSmooth) * (1.0f - std::exp(-12.0f * safeDt));
                const f32 sprintW = m_sprintViewSmooth * (1.0f - adsU);
                f32 relRoll = 0.0f, relPitch = 0.0f, relDrop = 0.0f;
                if (isReloading) {
                    const f32 wRel = smooth01(0.00f, 0.16f, actU) * (1.0f - smooth01(0.84f, 1.00f, actU));
                    // Tactical pistol reload cants +38 deg inward to expose magwell & brass-loaded mag insertion clearly!
                    relRoll  = glm::radians(usePistol ? +38.0f : -34.0f) * wRel;
                    relPitch = glm::radians(usePistol ? +18.0f : +13.0f) * wRel;
                    relDrop  = (usePistol ? -0.025f : -0.042f) * wRel;
                }
                const f32 sprintYaw   = glm::radians(usePistol ? +22.0f : +18.0f) * sprintW;
                const f32 sprintPitch = glm::radians(usePistol ? +16.0f : -11.0f) * sprintW + glm::radians(+24.0f) * m_wallPullback;
                const f32 sprintRoll  = glm::radians(usePistol ? -20.0f : -16.0f) * sprintW + glm::radians(-22.0f) * m_wallPullback;

                // Right-handed weapon basis (+X fwd, +Y up, +Z right): +angle around +Z (camRgtW) pitches muzzle UP!
                const glm::quat qMod = glm::angleAxis(swayYawRad + sprintYaw, camUpW)
                                     * glm::angleAxis(m_recoilFlipRad + swayPitchRad + relPitch + sprintPitch, camRgtW)
                                     * glm::angleAxis(swayRollRad + relRoll + sprintRoll, camFwdW);
                const glm::vec3 wx = glm::normalize(qMod * camFwdW);
                const glm::vec3 wy = glm::normalize(qMod * camUpW);
                const glm::vec3 wz = glm::normalize(glm::cross(wx, wy));

                const glm::vec3 retLoc = wm.opticReticleLocal();
                // ADS eyebox: puts the 3D AR-coated optical lens dead-center on camera axis at exact ergonomic eye relief!
                const f32 flipEyeKick = std::clamp(m_recoilFlipRad / glm::radians(12.0f), 0.0f, 1.0f) * 0.0035f;
                const f32 magReliefOff = (useRifle && m_g33FlipSmooth < 0.99f) ? (+0.024f * (1.0f - m_g33FlipSmooth)) : 0.0f;
                const glm::vec3 adsRetW = camera->position
                    + camFwdW * (wm.adsEyeReliefM() + magReliefOff - m_recoilKickM * 0.85f - 0.10f * m_wallPullback)
                    + camRgtW * (breathX * 0.25f)
                    + camUpW  * (breathY * 0.25f + flipEyeKick + 0.03f * m_wallPullback);
                // Ergonomic hip-fire stance (extended 2-hand competition pistol framing + sleek rifle/shotgun carry!)
                const f32 hipFwd = usePistol ? 0.355f : (useShotgun ? 0.245f : 0.260f);
                const f32 hipRgt = usePistol ? 0.112f : (useShotgun ? 0.118f : 0.122f);
                const f32 hipDn  = usePistol ? 0.122f : (useShotgun ? 0.122f : 0.128f);
                const glm::vec3 hipRetW = camera->position
                    + camFwdW * (hipFwd - m_recoilKickM - 0.11f * m_wallPullback)
                    + camRgtW * (hipRgt + walkX + breathX - m_viewSwayX * 0.011f - 0.025f * sprintW - 0.03f * m_wallPullback)
                    + camUpW  * (-hipDn + walkY + breathY + relDrop - m_viewSwayY * 0.009f - 0.022f * sprintW + 0.04f * m_wallPullback);

                const glm::vec3 retTargetW = glm::mix(hipRetW, adsRetW, adsU);
                const glm::vec3 wepOriginW = retTargetW - (wx * retLoc.x + wy * retLoc.y + wz * retLoc.z);

                glm::mat4 viewWepM(1.0f);
                viewWepM[0] = glm::vec4(wx, 0.0f);
                viewWepM[1] = glm::vec4(wy, 0.0f);
                viewWepM[2] = glm::vec4(wz, 0.0f);
                viewWepM[3] = glm::vec4(wepOriginW, 1.0f);

                // Protect 1P viewmodel near-plane margin (>= 0.045m ahead of camera eye) and clamp to dual-arm reach across +-60 deg pitch!
                if (wm.valid) {
                    const f32 backEndX = wm.hasStock && wm.stockAabb.valid ? wm.stockAabb.min.x : wm.overallAabb.min.x;
                    const glm::vec3 backPtW = glm::vec3(viewWepM * glm::vec4(backEndX, 0.0f, 0.0f, 1.0f));
                    const f32 camZMin = glm::dot(backPtW - camera->position, camFwdW);
                    if (camZMin < 0.045f) {
                        viewWepM[3] += glm::vec4(camFwdW * (0.045f - camZMin), 0.0f);
                    }
                    const glm::vec3 rSh1P = (m_rArmJoint >= 0) ? jointWorldPos(m_rArmJoint) : (camera->position - camUpW * 0.18f + camRgtW * 0.18f);
                    const glm::vec3 lSh1P = (m_lArmJoint >= 0) ? jointWorldPos(m_lArmJoint) : (camera->position - camUpW * 0.18f - camRgtW * 0.18f);
                    const glm::vec3 rG1P = wm.rightPalmLocal(m_charAnthro);
                    const glm::vec3 lG1P = usePistol ? wm.leftPistolSupportPalmLocal(m_charAnthro) : wm.leftForegripPalmLocal(m_charAnthro);
                    weapon_rig::clampWeaponToDualArmReach(viewWepM, rG1P, rSh1P, isReloading ? nullptr : &lG1P, isReloading ? nullptr : &lSh1P, m_charAnthro, 0.010f, 0.010f);
                    // Alternate the two projections for the coupled near plane and arm limits.
                    for(int k=0;k<6;++k){
                        const glm::vec3 tail(viewWepM*glm::vec4(backEndX,0,0,1));
                        const float gap=.045f-glm::dot(tail-camera->position,camFwdW);
                        if(gap<=.0001f) break;
                        viewWepM[3]+=glm::vec4(camFwdW*gap,0);
                        if(k<5) weapon_rig::clampWeaponToDualArmReach(viewWepM,rG1P,rSh1P,isReloading?nullptr:&lG1P,isReloading?nullptr:&lSh1P,m_charAnthro,.010f,.010f);
                    }
                    // Lock 1P ADS optic reticle cleanly onto camera optical axis even at steep up/down pitch!
                    if (adsU > 0.55f && !isReloading) {
                        const glm::vec3 retW = glm::vec3(viewWepM * glm::vec4(wm.opticReticleLocal(), 1.0f));
                        const glm::vec3 rel = retW - camera->position;
                        const f32 zAlong = std::max(0.08f, glm::dot(rel, camFwdW));
                        const glm::vec3 offAxis = rel - camFwdW * zAlong;
                        const f32 lockW = smooth01(0.55f, 0.92f, adsU);
                        viewWepM[3] -= glm::vec4(offAxis * lockW, 0.0f);
                    }
                }

                glm::mat4 magM = viewWepM;
                if (useRifle) {
                    scene.setDynamicPropTransform(scene.actionRifleProp(), viewWepM, true, m_rifleWasVisible);
                    updateRifleMechanicalSubparts(viewWepM, true, m_rifleWasVisible);
                    if (!scene.actionRifleMagProp().entries.empty()) {
                        if (isReloading && actU >= 0.20f && actU <= 0.74f) {
                            f32 dropOff = 0.0f;
                            if (actU < 0.44f) dropOff = smooth01(0.20f, 0.42f, actU) * 0.26f;
                            else              dropOff = (1.0f - smooth01(0.48f, 0.72f, actU)) * 0.26f;
                            magM[3] -= glm::vec4(wy * dropOff, 0.0f);
                        }
                        scene.setDynamicPropTransform(scene.actionRifleMagProp(), magM, true, m_rifleWasVisible);
                    }
                    m_rifleWasVisible = true;
                } else if (useShotgun) {
                    scene.setDynamicPropTransform(scene.actionShotgunProp(), viewWepM, true, m_shotgunWasVisible);
                    m_shotgunWasVisible = true;
                } else {
                    scene.setDynamicPropTransform(scene.actionPistolProp(), viewWepM, true, m_pistolWasVisible);
                    updatePistolMechanicalSubparts(viewWepM, true, m_pistolWasVisible, isReloading, actU);
                    if (isReloading && actU >= 0.16f && actU <= 0.74f) {
                        const f32 dropOff = (actU < 0.44f) ? smooth01(0.16f, 0.42f, actU) * 0.24f
                                                           : (1.0f - smooth01(0.48f, 0.72f, actU)) * 0.24f;
                        magM = viewWepM * glm::translate(glm::mat4(1.0f), glm::vec3(-0.31f * dropOff, -0.95f * dropOff, 0.0f));
                    }
                    m_pistolWasVisible = true;
                }

                // Publish live 3D world-space frame to the GPU path tracer (true AR glass + collimated reticle + 3x G33 lens!)
                const glm::vec3 muzTipW = glm::vec3(viewWepM * glm::vec4(wm.muzzleTipLocal(), 1.0f));
                m_opticTelemetryValid = !isReloading && (m_wallPullback < 0.30f);
                m_opticWindowCenterW  = glm::vec3(viewWepM * glm::vec4(retLoc, 1.0f));
                m_opticBoreTargetW    = muzTipW + wx * 120.0f;
                m_opticWindowRadiusM  = usePistol ? 0.0115f : (useShotgun ? 0.0155f : 0.0185f);

                const bool allowG33Mag = useRifle && adsU > 0.45f && !isReloading && (tel.parkourMode.empty());
                const f32 g33MagNow = allowG33Mag ? glm::mix(3.0f, 1.0f, m_g33FlipSmooth) : 1.0f;
                const bool sLock = m_weaponAmmoEmpty && (!isReloading || actU < 0.78f);
                const f32 sTravel = usePistol ? std::max(m_pistolSlideKick, sLock ? 0.90f : 0.0f) : 0.0f;
                glm::vec3 opticLensLocal = (useRifle && g33MagNow > 1.25f) ? glm::vec3(0.0084f, 0.0688f, 0.0f) : retLoc;
                if (usePistol) opticLensLocal.x -= 0.042f * sTravel;
                ptOptic.originWorld     = glm::vec3(viewWepM * glm::vec4(opticLensLocal, 1.0f));
                ptOptic.opticType       = usePistol ? 3.0f : (useShotgun ? 2.0f : 1.0f);
                ptOptic.fwdWorld        = wx;
                ptOptic.magnification   = g33MagNow;
                ptOptic.rightWorld      = wz;
                ptOptic.apertureRadiusM = (useRifle && g33MagNow > 1.25f) ? 0.0134f : m_opticWindowRadiusM;
                ptOptic.upWorld         = wy;
                ptOptic.glowIntensity   = isReloading ? 0.35f : 1.0f;

                // Record targets for authoritative post-inertializer 1st-person real hands/arms lock!
                fpHandsTargetValid = true;
                fpHandsWepM        = viewWepM;
                fpHandsMagM        = magM;
                fpHandsMetrics     = &wm;
                fpHandsPistol      = usePistol;
                fpHandsReloading   = isReloading;
                fpHandsActU        = actU;

                if (!isReloading) {
                    flashVisibleNow   = (m_muzzleFlashTimer > 0.001f);
                    activeMuzzleValid = true;
                    activeMuzzleMat   = viewWepM * glm::translate(glm::mat4(1.0f), wm.muzzleTipLocal());
                    activeMuzzleTipW  = muzTipW;
                    activeMuzzleDirW  = wx;
                    activeEjectW      = glm::vec3(viewWepM * glm::vec4(wm.ejectionPortLocal(), 1.0f));
                    activeWeaponRgtW  = wz;
                    activeWeaponUpW   = wy;
                }
            }
        } else {
        // 3RD-PERSON WORLD-SPACE FIREARM IK & CONVERGENCE

        if (!scene.actionRifleProp().entries.empty()) {
            const bool useShotgunProp  = carbineHeld && (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Shotgun) && !scene.actionShotgunProp().entries.empty();
            const FirearmMetrics& longMetrics = useShotgunProp ? m_shotgunMetrics : m_rifleMetrics;
            const bool showRifleInHand = carbineHeld || isDrawCarbine || isHolsterCarbine;
            // Stow back-slung MK18 cleanly BEFORE ducking through vehicle doorway and keep stowed until standing clear outside!
            const bool stowedInCar     = (tact == cybr::motion::TacticalAction::SeatedDrive) ||
                                         (tact == cybr::motion::TacticalAction::EnterCar && actU > 0.10f) ||
                                         (tact == cybr::motion::TacticalAction::ExitCar  && actU < 0.88f);
            const bool showRifleSlung  = m_cmdShowBackSlingRifle && !showRifleInHand && !stowedInCar;

            if (showRifleInHand) {
                const f32 aimYawW = charYawRad + m_cmdWeapon.aimYawRelRad;
                const f32 cpAim = std::cos(m_cmdWeapon.aimPitchRad);
                const f32 spAim = std::sin(m_cmdWeapon.aimPitchRad);
                const bool isRollWithRifle = (tel.parkourMode == "roll");
                const bool isLowCoverHide  = (m_cmdTactical.coverMode == cybr::motion::CoverMode::LowHide);
                glm::vec3 rawAimFwdW = glm::normalize(glm::vec3(cpAim * std::sin(aimYawW), spAim, cpAim * std::cos(aimYawW)));
                if (street && hasCamBasis && !isReloading && !isRollWithRifle && !isLowCoverHide && !isDrawCarbine && !isHolsterCarbine) {
                    const glm::vec3 shOriginW = (m_rArmJoint >= 0) ? jointWorldPos(m_rArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));
                    glm::vec3 toRet = camAimPointW - shOriginW;
                    if (glm::length(toRet) > 0.5f) {
                        toRet = glm::normalize(toRet);
                        // Clamp lateral yaw relative to character chest so fast 180-deg whips never twist the arms unnaturally
                        if (glm::dot(toRet, charFwdW) > 0.55f) rawAimFwdW = toRet;
                    }
                    // Authentic low-ready tactical dip + close-wall compressed-ready pullback!
                    const bool relaxedLowReady = (m_cmdWeapon.stance == cybr::motion::WeaponStance::LowReady) && !m_cmdWeapon.fire && (m_muzzleFlashTimer <= 0.001f);
                    const f32 pitchModRad = m_recoilFlipRad + (relaxedLowReady ? glm::radians(-9.5f) : 0.0f) + glm::radians(+26.0f) * m_wallPullback;
                    if (std::abs(pitchModRad) > 1e-4f) {
                        const glm::vec3 pitchAx = glm::normalize(glm::cross(rawAimFwdW, upRef));
                        rawAimFwdW = glm::normalize(glm::angleAxis(pitchModRad, pitchAx) * rawAimFwdW);
                    }
                }
                const glm::vec3 aimFwdW = (street || isReloading || isRollWithRifle || isLowCoverHide || isDrawCarbine || isHolsterCarbine)
                    ? rawAimFwdW : m_secondary.stepWeaponInertia(rawAimFwdW, safeDt);
                activeGazeAimW = aimFwdW;
                const f32  drawUE          = isDrawCarbine ? actU : (isHolsterCarbine ? (1.0f - actU) : 1.0f);
                const glm::vec3 rGripLoc   = longMetrics.rightPalmLocal(m_charAnthro);
                const glm::vec3 lForeLoc   = longMetrics.leftForegripPalmLocal(m_charAnthro);
                const glm::vec3 rShoulderW = (m_rArmJoint >= 0) ? jointWorldPos(m_rArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));
                const glm::vec3 lShoulderW = (m_lArmJoint >= 0) ? jointWorldPos(m_lArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));

                // Smoothly damped roll carry blend & left-foregrip attach weight (eliminates post-roll snaps & sling pulls!)
                m_rollRifleBlend += ((isRollWithRifle ? 1.0f : 0.0f) - m_rollRifleBlend) * (1.0f - std::exp(-(isRollWithRifle ? 18.0f : 11.0f) * safeDt));
                const bool wantLeftForegrip = !isRollWithRifle && (m_rollRifleBlend < 0.25f)
                    && !isHolsterCarbine
                    && (!isDrawCarbine || drawUE > 0.74f)
                    && (!isReloading || actU < 0.06f || actU > 0.90f);
                const f32 fgRate = wantLeftForegrip ? 8.5f : 14.0f;
                m_leftForegripSmooth += ((wantLeftForegrip ? 1.0f : 0.0f) - m_leftForegripSmooth) * (1.0f - std::exp(-fgRate * safeDt));

                glm::mat4 finalRifleM(1.0f);
                bool rightHandHoldingNow = true;
                bool keepRifleSmoothSeed = false;

                // Shared ergonomic Mode-C ready/ADS solver so DrawCarbine lands 0.0 mm on the EXACT ADS pose!
                auto computeModeCRifleM = [&]() -> glm::mat4 {
                    glm::vec3 xAxis = aimFwdW;
                    if (!isReloading && !isLowCoverHide && !isDrawCarbine && !isHolsterCarbine) {
                        glm::vec3 dGrip = lPalmW - rPalmW;
                        const f32 dLen = glm::length(dGrip);
                        if (dLen > 0.14f) {
                            const f32 spanRef = (longMetrics.hasForegrip && longMetrics.gripAabb.valid)
                                ? std::max(0.15f, longMetrics.foregripAabb.center().x - longMetrics.gripAabb.center().x) : 0.255f;
                            const glm::vec3 handLine = glm::normalize(dGrip - upRef * (0.028f * std::clamp(dLen / spanRef, 0.7f, 1.3f)));
                            const f32 alignDot = glm::dot(handLine, aimFwdW);
                            if (alignDot > 0.80f) {
                                xAxis = glm::normalize(glm::mix(aimFwdW, handLine, std::clamp((alignDot - 0.80f) / 0.16f, 0.0f, 1.0f) * 0.35f));
                            }
                        }
                    }
                    glm::mat4 rm = weapon_rig::buildBasisFromAim(xAxis, upRef, glm::vec3(0.0f));
                    if (isReloading) {
                        // Authentic collarbone-workspace cant (40 deg inboard + 14 deg muzzle-up) + physical strip/seat/bolt-slap jolts!
                        auto mj = [](f32 a, f32 b, f32 u) {
                            const f32 t = std::clamp((u - a) / std::max(b - a, 1e-4f), 0.0f, 1.0f);
                            return t * t * t * (10.0f + t * (-15.0f + 6.0f * t));
                        };
                        const f32 wWork = mj(0.00f, 0.14f, actU) * (1.0f - mj(0.86f, 1.00f, actU));
                        const f32 jStrip = std::sin(glm::pi<f32>() * std::clamp((actU - 0.22f) / 0.10f, 0.0f, 1.0f));
                        const f32 jSeat  = std::sin(glm::pi<f32>() * std::clamp((actU - 0.66f) / 0.09f, 0.0f, 1.0f));
                        const f32 jBolt  = std::sin(glm::pi<f32>() * std::clamp((actU - 0.78f) / 0.09f, 0.0f, 1.0f));
                        const f32 rollDeg  = -40.0f * wWork - 5.0f * jBolt;
                        const f32 pitchDeg = +14.0f * wWork - 4.5f * jStrip + 6.5f * jSeat;
                        const glm::quat qWork = glm::angleAxis(glm::radians(pitchDeg), glm::vec3(rm[2]))
                                              * glm::angleAxis(glm::radians(rollDeg),  glm::vec3(rm[0]));
                        const glm::vec3 tx = glm::normalize(qWork * glm::vec3(rm[0]));
                        const glm::vec3 ty = glm::normalize(qWork * glm::vec3(rm[1]));
                        rm[0] = glm::vec4(tx, 0.0f);
                        rm[1] = glm::vec4(ty, 0.0f);
                        rm[2] = glm::vec4(glm::normalize(glm::cross(tx, ty)), 0.0f);
                    }
                    const glm::vec3 rx = glm::vec3(rm[0]);
                    const glm::vec3 ry = glm::vec3(rm[1]);
                    const glm::vec3 rz = glm::vec3(rm[2]);
                    glm::vec3 gripAnchorW = rPalmW;
                    if (!isLowCoverHide && !isReloading) {
                        const glm::vec3 chestRefW = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
                        const f32 latCur = glm::dot(gripAnchorW - chestRefW, charRightW);
                        const f32 latMin = m_charAnthro.torsoBackDepth + 0.042f;
                        if (latCur < latMin) gripAnchorW += charRightW * (latMin - latCur);
                        const f32 stockMinX = longMetrics.hasStock && longMetrics.stockAabb.valid ? longMetrics.stockAabb.min.x : -0.30f;
                        const f32 buttX = glm::dot((gripAnchorW - rx * rGripLoc.x + rx * stockMinX) - rShoulderW, rx);
                        if (buttX < 0.025f) gripAnchorW += rx * (0.025f - buttX);
                    }
                    rm[3] = glm::vec4(gripAnchorW - rx * (rGripLoc.x + m_recoilKickM) - ry * rGripLoc.y - rz * rGripLoc.z, 1.0f);

                    weapon_rig::solveErgonomicCqbClearance(scene, physics, rm, longMetrics, rGripLoc, charFwdW, charRightW, upRef, isLowCoverHide);
                    const u32 rIgn = (1u << CAP_R_HAND) | (m_leftForegripSmooth > 0.35f ? (1u << CAP_L_HAND) : 0u);
                    m_colDebug.depenetrateWeaponFromBody(rm, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgn, 0.008f);
                    weapon_rig::clampWeaponToDualArmReach(
                        rm, rGripLoc, rShoulderW,
                        wantLeftForegrip ? &lForeLoc : nullptr, wantLeftForegrip ? &lShoulderW : nullptr,
                        m_charAnthro, 0.014f, 0.014f);
                    // Re-enforce body clearance AFTER reach clamp so dual-arm reach never pulls the stock/receiver back into Chest!
                    m_colDebug.depenetrateWeaponFromBody(rm, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgn, 0.008f);
                    if (!weapon_rig::isBarrelWorldClear(scene, physics, rm, longMetrics)) {
                        weapon_rig::solveErgonomicCqbClearance(scene, physics, rm, longMetrics, rGripLoc, charFwdW, charRightW, upRef, true);
                        m_colDebug.depenetrateWeaponFromBody(rm, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgn, 0.008f);
                        weapon_rig::clampWeaponToDualArmReach(
                            rm, rGripLoc, rShoulderW,
                            wantLeftForegrip ? &lForeLoc : nullptr, wantLeftForegrip ? &lShoulderW : nullptr,
                            m_charAnthro, 0.014f, 0.014f);
                        m_colDebug.depenetrateWeaponFromBody(rm, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgn, 0.008f);
                        for (int wb = 0; wb < 5 && !weapon_rig::isBarrelWorldClear(scene, physics, rm, longMetrics, 0.018f); ++wb) {
                            rm[3] -= glm::vec4(charFwdW * 0.030f, 0.0f);
                            m_colDebug.depenetrateWeaponFromBody(rm, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgn, 0.008f);
                        }
                    }
                    return rm;
                };

                // Local grab handle near upper receiver/stock tang (sits right above right trapezius when slung!)
                const glm::vec3 slingGrabLoc = glm::vec3(-0.16f, 0.02f, rGripLoc.z);
                glm::vec3 activeRGripLoc = rGripLoc;

                if (isRollWithRifle) {
                    // MODE A — TUCKED RIGHT-SIDE ROLL CARRY: MK18 stays locked in right hand along outer right side, horizontal-safe above floor!
                    glm::vec3 rollX = glm::normalize(charFwdW * 0.56f + charRightW * 0.80f + upRef * 0.22f);
                    finalRifleM = weapon_rig::buildBasisFromAim(rollX, upRef, glm::vec3(0.0f));
                    glm::vec3 origin = rPalmW - glm::mat3(finalRifleM) * rGripLoc;
                    const f32 floorY = m_ragdoll->lastFloorY();
                    origin.y = std::clamp(origin.y, floorY + 0.16f, rShoulderW.y + 0.04f);
                    finalRifleM[3] = glm::vec4(origin, 1.0f);
                    m_colDebug.depenetrateWeaponFromBody(finalRifleM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp, (1u << CAP_R_HAND), 0.008f);
                    weapon_rig::clampWeaponToDualArmReach(finalRifleM, rGripLoc, rShoulderW, nullptr, nullptr, m_charAnthro, 0.014f, 0.014f);
                    m_colDebug.depenetrateWeaponFromBody(finalRifleM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp, (1u << CAP_R_HAND), 0.008f);
                    m_hasHolsterStartRifle = false;
                } else if (isDrawCarbine || isHolsterCarbine) {
                    // MODE B — ANATOMICAL OVER-SHOULDER DRAW/HOLSTER (ZERO shoulder whip, ZERO 1-frame gun/wrist snap!):
                    const glm::mat4 slingM = computeBackSlingM();
                    glm::mat4 adsRefM = computeModeCRifleM();
                    if (isHolsterCarbine) {
                        if (!m_hasHolsterStartRifle || !isFiniteMat4(m_holsterStartRifleM)) {
                            m_holsterStartRifleM = (m_hasRifleSmooth && isFiniteMat4(m_rifleSmoothM)) ? m_rifleSmoothM : adsRefM;
                            m_hasHolsterStartRifle = true;
                        }
                        adsRefM = m_holsterStartRifleM;
                    } else {
                        m_hasHolsterStartRifle = false;
                    }
                    // Natural over-shoulder grab target strictly clear of neck & spine (0.0 mm seam at drawUE=0.34!)
                    const glm::vec3 slingGrabW = glm::vec3(slingM * glm::vec4(slingGrabLoc, 1.0f));
                    const glm::vec3 poleGrabR = glm::normalize(charRightW * 0.72f + charFwdW * 0.56f - upRef * 0.36f);
                    const glm::vec3 fGrabR    = glm::normalize(upRef * 0.74f - charFwdW * 0.52f - charRightW * 0.42f);
                    const glm::vec3 nGrabR    = glm::normalize(-charRightW * 0.85f + charFwdW * 0.50f);

                    if (drawUE < 0.34f) {
                        finalRifleM = slingM;
                        rightHandHoldingNow = false;
                        m_rifleSmoothM = slingM;
                        m_prevRifleChestW = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
                        m_hasRifleSmooth = true;
                        keepRifleSmoothSeed = true;
                        const f32 wReach = smooth01(0.02f, 0.34f, drawUE);
                        const f32 arcH   = std::sin(glm::pi<f32>() * wReach);
                        const f32 earlyOut = std::sin(glm::half_pi<f32>() * std::clamp(drawUE / 0.10f, 0.0f, 1.0f));
                        glm::vec3 tgtReachW = glm::mix(rPalmW, slingGrabW, wReach)
                            + charRightW * (0.20f * arcH + 0.085f * earlyOut) + charFwdW * (0.08f * arcH) + upRef * (0.06f * earlyOut);
                        const glm::vec3 dR = tgtReachW - rShoulderW;
                        const f32 maxR = (m_charAnthro.upperArmLen + m_charAnthro.foreArmLen) * 0.86f;
                        if (glm::length(dR) > maxR) tgtReachW = rShoulderW + glm::normalize(dR) * maxR;
                        applyClaviclePreReach(skel, charRootM, false, tgtReachW, 0.14f);
                        blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtReachW, poleGrabR, fGrabR, nGrabR, wReach);
                        rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, tgtReachW);
                        rArmLocked = (wReach > 0.5f);
                    } else {
                        const f32 sW = smooth01(0.34f, 0.92f, drawUE);
                        finalRifleM = safeNlerpMat3(slingM, adsRefM, sW);
                        const f32 arcW = std::sin(glm::pi<f32>() * sW);
                        const glm::vec3 arcOff = charRightW * (0.28f * arcW) + upRef * (0.22f * arcW) + charFwdW * (0.16f * arcW);
                        finalRifleM[3] = glm::vec4(glm::mix(glm::vec3(slingM[3]), glm::vec3(adsRefM[3]), sW) + arcOff, 1.0f);
                        activeRGripLoc = glm::mix(slingGrabLoc, rGripLoc, smooth01(0.34f, 0.72f, drawUE));
                        m_colDebug.depenetrateWeaponFromBody(finalRifleM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp, (1u << CAP_R_HAND), 0.012f);
                        weapon_rig::clampWeaponToDualArmReach(
                            finalRifleM, activeRGripLoc, rShoulderW,
                            wantLeftForegrip ? &lForeLoc : nullptr, wantLeftForegrip ? &lShoulderW : nullptr,
                            m_charAnthro, 0.014f, 0.014f);
                        m_colDebug.depenetrateWeaponFromBody(finalRifleM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp, (1u << CAP_R_HAND), 0.012f);
                    }
                } else {
                    m_hasHolsterStartRifle = false;
                    finalRifleM = computeModeCRifleM();
                }

                // True torso-relative temporal continuity & per-frame step/rot limit on MK18 transform!
                const glm::vec3 chestRefSm = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
                if (rightHandHoldingNow && m_hasRifleSmooth && isFiniteMat4(m_rifleSmoothM) && isFiniteMat4(finalRifleM)) {
                    const f32 posRate = (isDrawCarbine || isHolsterCarbine) ? 15.0f : ((isRollWithRifle || m_rollRifleBlend > 0.05f) ? 14.0f : 22.0f);
                    const f32 rotRate = (isDrawCarbine || isHolsterCarbine) ? 13.0f : ((isRollWithRifle || m_rollRifleBlend > 0.05f) ? 12.0f : 18.0f);
                    const f32 aPos = 1.0f - std::exp(-posRate * safeDt);
                    const f32 aRot = 1.0f - std::exp(-rotRate * safeDt);
                    const f32 maxRotRad = (isDrawCarbine || isHolsterCarbine || isLowCoverHide || isRollWithRifle) ? 0.16f : 0.24f;
                    const glm::quat qPrev = glm::normalize(glm::quat_cast(glm::mat3(m_rifleSmoothM)));
                    const glm::quat qTgt  = glm::normalize(glm::quat_cast(glm::mat3(finalRifleM)));
                    glm::quat qAim = (glm::dot(qPrev, qTgt) < 0.0f) ? -qTgt : qTgt;
                    glm::quat qStep = glm::slerp(qPrev, qAim, std::clamp(aRot, 0.0f, 1.0f));
                    const f32 angStep = 2.0f * std::acos(std::clamp(std::abs(glm::dot(qPrev, qStep)), 0.0f, 1.0f));
                    if (angStep > maxRotRad && angStep > 1e-4f) {
                        qStep = glm::slerp(qPrev, qStep, maxRotRad / angStep);
                    }
                    glm::mat4 smM(glm::mat3_cast(qStep));
                    const glm::vec3 prevRel = glm::vec3(m_rifleSmoothM[3]) - m_prevRifleChestW;
                    const glm::vec3 tgtRel  = glm::vec3(finalRifleM[3])    - chestRefSm;
                    glm::vec3 nextRel = glm::mix(prevRel, tgtRel, aPos);
                    const glm::vec3 dRel = nextRel - prevRel;
                    const f32 maxStepM = (isDrawCarbine || isHolsterCarbine) ? 0.085f : (isRollWithRifle ? 0.085f : 0.105f);
                    if (glm::length(dRel) > maxStepM) {
                        nextRel = prevRel + glm::normalize(dRel) * maxStepM;
                    }
                    smM[3] = glm::vec4(chestRefSm + nextRel, 1.0f);
                    const u32 rIgnSm = (1u << CAP_R_HAND) | (m_leftForegripSmooth > 0.35f ? (1u << CAP_L_HAND) : 0u);
                    m_colDebug.depenetrateWeaponFromBody(smM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgnSm, (isRollWithRifle || isDrawCarbine || isHolsterCarbine) ? 0.012f : 0.008f);
                    if (!isRollWithRifle && !isDrawCarbine && !isHolsterCarbine) {
                        for (int coup = 0; coup < 2; ++coup) {
                            weapon_rig::clampWeaponToDualArmReach(
                                smM, activeRGripLoc, rShoulderW,
                                wantLeftForegrip ? &lForeLoc : nullptr, wantLeftForegrip ? &lShoulderW : nullptr,
                                m_charAnthro, 0.012f, 0.008f);
                            m_colDebug.depenetrateWeaponFromBody(smM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgnSm, 0.008f);
                        }
                        if (wantLeftForegrip) {
                            // Keep foregrip strictly inside left arm reach without pulling back into Chest
                            weapon_rig::clampWeaponToDualArmReach(
                                smM, activeRGripLoc, rShoulderW,
                                &lForeLoc, &lShoulderW,
                                m_charAnthro, 0.012f, 0.006f);
                        }
                        if (!weapon_rig::isBarrelWorldClear(scene, physics, smM, longMetrics, 0.016f)) {
                            for (int upStep = 0; upStep < 4 && !weapon_rig::isBarrelWorldClear(scene, physics, smM, longMetrics, 0.016f); ++upStep) {
                                smM[3] += glm::vec4(upRef * 0.025f - charFwdW * 0.018f, 0.0f);
                                m_colDebug.depenetrateWeaponFromBody(smM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgnSm, 0.009f);
                            }
                        }
                    }
                    // Final post-depenetration chest-relative step limiter (ZERO Weapon-Snap on rolls, low-cover, or footwork!)
                    {
                        const glm::vec3 postRel = glm::vec3(smM[3]) - chestRefSm;
                        const glm::vec3 dPost = postRel - prevRel;
                        const f32 maxPostStep = 0.115f;
                        if (glm::length(dPost) > maxPostStep) {
                            smM[3] = glm::vec4(chestRefSm + prevRel + glm::normalize(dPost) * maxPostStep, 1.0f);
                        }
                        if (!isRollWithRifle && !isDrawCarbine && !isHolsterCarbine) {
                            if (!weapon_rig::isBarrelWorldClear(scene, physics, smM, longMetrics, 0.018f)) {
                                for (int upStep = 0; upStep < 5 && !weapon_rig::isBarrelWorldClear(scene, physics, smM, longMetrics, 0.018f); ++upStep) {
                                    smM[3] += glm::vec4(upRef * 0.025f - charFwdW * 0.018f, 0.0f);
                                }
                            }
                        }
                        m_colDebug.depenetrateWeaponFromBody(smM, longMetrics, useShotgunProp ? "M4" : "MK18", !useShotgunProp && !isReloading, rIgnSm, isLowCoverHide ? 0.014f : 0.008f);
                        if (!isRollWithRifle && !isDrawCarbine && !isHolsterCarbine && wantLeftForegrip) {
                            weapon_rig::clampWeaponToDualArmReach(
                                smM, activeRGripLoc, rShoulderW,
                                &lForeLoc, &lShoulderW,
                                m_charAnthro, 0.012f, 0.006f);
                        }
                    }
                    if (isFiniteMat4(smM)) {
                        finalRifleM = smM;
                    }
                }
                if (rightHandHoldingNow) {
                    if (isFiniteMat4(finalRifleM)) {
                        m_rifleSmoothM = finalRifleM;
                        m_prevRifleChestW = chestRefSm;
                        m_hasRifleSmooth = true;
                    } else {
                        AETHER_WARN("WeaponRig", "Non-finite MK18 transform rejected");
                        m_hasRifleSmooth = false;
                    }
                } else if (!keepRifleSmoothSeed) {
                    m_hasRifleSmooth = false;
                }

                // SINGLE COUPLED ARM IK + 6-DOF WRIST + SDF FINGER PASS ON FINAL REACH-CLAMPED RIFLE TRANSFORM!
                const f32 rGripTargetW = rightHandHoldingNow ? 1.0f : 0.0f;
                m_rifleRightIkSmooth += (rGripTargetW - m_rifleRightIkSmooth) * (1.0f - std::exp(-(rightHandHoldingNow ? 18.0f : 22.0f) * safeDt));
                const glm::vec3 xAxis = glm::normalize(glm::vec3(finalRifleM[0]));
                const glm::vec3 yAxis = glm::normalize(glm::vec3(finalRifleM[1]));
                const glm::vec3 zAxis = glm::normalize(glm::vec3(finalRifleM[2]));
                const u32 rIgnMask = (rightHandHoldingNow ? (1u << CAP_R_HAND) : 0u)
                                   | (m_leftForegripSmooth > 0.35f ? (1u << CAP_L_HAND) : 0u);
                m_lowHidePoleBlend += ((isLowCoverHide ? 1.0f : 0.0f) - m_lowHidePoleBlend) * (1.0f - std::exp(-12.0f * safeDt));
                if (rightHandHoldingNow) {
                    const glm::vec3 rGripW = glm::vec3(finalRifleM * glm::vec4(activeRGripLoc, 1.0f));
                    const glm::vec3 poleStandAdsR = glm::normalize(zAxis * 0.90f - yAxis * 0.40f - xAxis * 0.14f);
                    const glm::vec3 poleLowHideR  = glm::normalize(charRightW * 0.56f - upRef * 0.78f - charFwdW * 0.26f);
                    const glm::vec3 poleAdsR = glm::normalize(glm::mix(poleStandAdsR, poleLowHideR, m_lowHidePoleBlend));
                    const glm::vec3 nAdsR    = glm::normalize(-zAxis * 0.88f + xAxis * 0.47f);
                    const glm::vec3 thAdsR   = glm::normalize( yAxis * 0.94f - xAxis * 0.34f);
                    const glm::vec3 fAdsR    = glm::normalize(glm::cross(nAdsR, thAdsR));

                    // Smoothly slerp elbow pole & palm orientation from shoulder-grab -> ADS across Draw/Holster (ZERO 150-deg wrist flip!)
                    glm::vec3 poleR = poleAdsR;
                    glm::vec3 nR    = nAdsR;
                    glm::vec3 fR    = fAdsR;
                    if (isDrawCarbine || isHolsterCarbine) {
                        const f32 wOrient = smooth01(0.34f, 0.76f, drawUE);
                        const glm::vec3 poleGrabR = glm::normalize(charRightW * 0.72f + charFwdW * 0.56f - upRef * 0.36f);
                        const glm::vec3 fGrabR    = glm::normalize(upRef * 0.74f - charFwdW * 0.52f - charRightW * 0.42f);
                        const glm::vec3 nGrabR    = glm::normalize(-charRightW * 0.85f + charFwdW * 0.50f);
                        poleR = glm::normalize(glm::mix(poleGrabR, poleAdsR, wOrient));
                        fR    = glm::normalize(glm::mix(fGrabR,    fAdsR,    wOrient));
                        nR    = glm::normalize(glm::mix(nGrabR,    nAdsR,    wOrient));
                    }
                    const f32 effRBlend = 1.0f;
                    blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, rGripW, poleR, fR, nR, effRBlend);
                    rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, rGripW);
                    rArmLocked = true;
                    if (effRBlend >= 0.995f && (!isDrawCarbine && !isHolsterCarbine || drawUE > 0.74f)) {
                        m_colDebug.recordHandGripError(rPalmW, rGripW, "R_Hand vs MK18_Grip", stateLabel());
                    }
                    if (longMetrics.gripAabb.valid) {
                        const glm::vec3 trigW = glm::vec3(finalRifleM * glm::vec4(longMetrics.triggerAabb.center(), 1.0f));
                        solveFingersToTargetObb(skel, charRootM, m_charAnthro, false, finalRifleM,
                                                longMetrics.gripAabb, FingerGraspStyle::WrapGrip,
                                                longMetrics.triggerAabb.valid ? &trigW : nullptr, m_triggerPullSmooth);
                    }
                }
                if (m_leftForegripSmooth > 0.05f) {
                    const glm::vec3 foregripW = glm::vec3(finalRifleM * glm::vec4(lForeLoc, 1.0f));
                    const glm::vec3 tgtLW     = glm::mix(lPalmW, foregripW, m_leftForegripSmooth);
                    const glm::vec3 poleL     = glm::normalize(-zAxis * 0.88f - yAxis * 0.44f - xAxis * 0.14f);
                    const glm::vec3 fL        = glm::normalize(zAxis * 0.78f + xAxis * 0.52f - yAxis * 0.34f);
                    const glm::vec3 nL        = glm::normalize(yAxis * 0.70f + zAxis * 0.55f - xAxis * 0.45f);
                    applyClaviclePreReach(skel, charRootM, true, tgtLW, 0.30f * m_leftForegripSmooth);
                    blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, tgtLW, poleL, fL, nL, m_leftForegripSmooth);
                    if (m_leftForegripSmooth > 0.75f && longMetrics.foregripAabb.valid) {
                        solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, finalRifleM,
                                                longMetrics.foregripAabb, FingerGraspStyle::ThumbForward);
                    }
                    lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, tgtLW);
                    if (m_leftForegripSmooth >= 0.995f) {
                        m_colDebug.recordHandGripError(lPalmW, tgtLW, useShotgunProp ? "L_Hand vs M4_Forend" : "L_Hand vs MK18_Foregrip", stateLabel());
                    }
                    lArmLocked = true;
                } else if (isReloading && actU >= 0.16f && actU <= 0.88f) {
                    alignHandAndForearmTwist(skel, charRootM, m_lArmJoint, m_lForeJoint, m_lHandJoint, xAxis, zAxis);
                    lPalmW = palmWorld(m_lHandJoint, m_lMidJoint, lPalmW);
                    lArmLocked = true;
                }

                if (useShotgunProp) {
                    hasAuditRifle = true; auditLongIsShotgun = true; auditRifleHasMag = false; auditRifleM = finalRifleM; auditRifleMask = rIgnMask;
                    auditRifleInHand = rightHandHoldingNow; auditRifleSlung = !rightHandHoldingNow; auditRifleGripLoc = activeRGripLoc;
                    if (m_rifleWasVisible) {
                        scene.setDynamicPropTransform(scene.actionRifleProp(), hideM, false, false);
                        if (!scene.actionRifleMagProp().entries.empty()) scene.setDynamicPropTransform(scene.actionRifleMagProp(), hideM, false, false);
                        updateRifleMechanicalSubparts(hideM, false, false);
                        m_rifleWasVisible = false;
                    }
                } else {
                    if (m_shotgunWasVisible) {
                        scene.setDynamicPropTransform(scene.actionShotgunProp(), hideM, false, false);
                        m_shotgunWasVisible = false;
                    }
                    hasAuditRifle = true; auditLongIsShotgun = false; auditRifleHasMag = !isReloading; auditRifleM = finalRifleM; auditRifleMask = rIgnMask;
                    auditRifleInHand = rightHandHoldingNow; auditRifleSlung = !rightHandHoldingNow; auditRifleGripLoc = activeRGripLoc;
                    auditRifleIsReloading = isReloading; auditRifleActU = actU;

                    // Live Detachable 3D FDE PMAG: strip spent mag downward -> clean drop/clear -> draw fresh mag from left belt pouch -> slam seat!
                    glm::mat4 magM = finalRifleM;
                    if (!scene.actionRifleMagProp().entries.empty()) {
                        if (isReloading && actU >= 0.22f && actU <= 0.72f) {
                            const glm::vec3 lMagLoc = m_rifleMetrics.leftMagPalmLocal(m_charAnthro);
                            glm::vec3 magHandOrigin = lPalmW - xAxis * lMagLoc.x - yAxis * lMagLoc.y - zAxis * lMagLoc.z;
                            if (actU < 0.34f) {
                                const f32 uS = std::clamp((actU - 0.22f) / 0.08f, 0.0f, 1.0f);
                                magM[3] = glm::vec4(glm::mix(glm::vec3(finalRifleM[3]), magHandOrigin, uS), 1.0f);
                            } else if (actU < 0.48f) {
                                const f32 uDrop = std::clamp((actU - 0.34f) / 0.14f, 0.0f, 1.0f);
                                const glm::vec3 dropPos = magHandOrigin - upRef * (0.55f * uDrop * uDrop);
                                magM = glm::translate(glm::mat4(1.0f), dropPos)
                                     * glm::mat4(glm::mat3(finalRifleM))
                                     * glm::scale(glm::mat4(1.0f), glm::vec3(std::max(0.05f, 1.0f - uDrop)));
                            } else {
                                const f32 uAppear = std::clamp((actU - 0.48f) / 0.05f, 0.0f, 1.0f);
                                const f32 uSeat   = std::clamp((0.72f - actU) / 0.07f, 0.0f, 1.0f);
                                const glm::vec3 pFresh = glm::mix(glm::vec3(finalRifleM[3]), magHandOrigin, uSeat);
                                magM = glm::translate(glm::mat4(1.0f), pFresh)
                                     * glm::mat4(glm::mat3(finalRifleM))
                                     * glm::scale(glm::mat4(1.0f), glm::vec3(std::max(0.05f, uAppear)));
                            }
                            if (m_rifleMetrics.magAabb.valid && (actU < 0.34f || actU >= 0.48f)) {
                                solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, magM,
                                                        m_rifleMetrics.magAabb, FingerGraspStyle::MagBeerCan);
                            }
                        }
                    }
                    auditRifleMagM = magM;
                }

                if (carbineHeld && !isReloading) {
                    flashVisibleNow   = (m_muzzleFlashTimer > 0.001f);
                    activeMuzzleValid = true;
                    activeMuzzleMat   = finalRifleM * glm::translate(glm::mat4(1.0f), longMetrics.muzzleTipLocal());
                    activeMuzzleTipW  = glm::vec3(activeMuzzleMat[3]);
                    activeMuzzleDirW  = glm::vec3(finalRifleM[0]);
                    activeEjectW      = glm::vec3(finalRifleM * glm::vec4(longMetrics.ejectionPortLocal(), 1.0f));
                    activeWeaponRgtW  = glm::vec3(finalRifleM[2]);
                    activeWeaponUpW   = glm::vec3(finalRifleM[1]);
                }
            } else if (showRifleSlung) {
                m_rifleRightIkSmooth = 0.0f;
                if (m_shotgunWasVisible) {
                    scene.setDynamicPropTransform(scene.actionShotgunProp(), hideM, false, false);
                    m_shotgunWasVisible = false;
                }
                glm::mat4 slingM = computeBackSlingM();
                // Auto-depenetrate back-slung rifle outside Spine/Chest/Arms/Pelvis during flips, dives & dances!
                m_colDebug.depenetrateWeaponFromBody(slingM, m_rifleMetrics, "MK18_Sling", true, 0u, 0.008f);
                // Keep m_rifleSmoothM seeded on the back sling so DrawCarbine has 0.0 mm seam on frame 0!
                m_rifleSmoothM = slingM;
                m_prevRifleChestW = m_colDebug.rig.caps[CAP_CHEST].valid
                    ? 0.5f * (m_colDebug.rig.caps[CAP_CHEST].a + m_colDebug.rig.caps[CAP_CHEST].b)
                    : ((m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f)));
                m_hasRifleSmooth = true;
                hasAuditRifle = true; auditLongIsShotgun = false; auditRifleHasMag = true; auditRifleM = slingM; auditRifleMagM = slingM; auditRifleMask = 0u;
                auditRifleInHand = false; auditRifleSlung = true;
            } else if (m_rifleWasVisible || m_shotgunWasVisible) {
                m_hasRifleSmooth = false;
                m_rifleRightIkSmooth = 0.0f;
                if (m_rifleWasVisible) {
                    scene.setDynamicPropTransform(scene.actionRifleProp(), hideM, false, false);
                    updateRifleMechanicalSubparts(hideM, false, false);
                    if (!scene.actionRifleMagProp().entries.empty()) {
                        scene.setDynamicPropTransform(scene.actionRifleMagProp(), hideM, false, false);
                    }
                    m_rifleWasVisible = false;
                }
                if (m_shotgunWasVisible) {
                    scene.setDynamicPropTransform(scene.actionShotgunProp(), hideM, false, false);
                    m_shotgunWasVisible = false;
                }
            } else {
                m_hasRifleSmooth = false;
                m_rifleRightIkSmooth = 0.0f;
            }
        }

        // 3. Real 3D CYBR-2011 Competition Pistol — 100% auto-measured surface contacts, contact-solved fingers & thigh holster!
        if (!scene.actionPistolProp().entries.empty()) {
            const u8 effPMode = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol && !tel.isKo && !tel.isGetup)
                ? 2u : m_cmdPistolMode; // Hidden is explicit. Only rigs requesting a carrier use mode 4.
            auto computeCratePistolM = [&]() -> glm::mat4 {
                glm::vec3 restPos(-4.96f, 0.56f, 5.40f);
                if (tact == cybr::motion::TacticalAction::LootPickup && m_cmdTactical.hasInteractTarget) {
                    restPos = m_cmdTactical.interactTargetW;
                }
                const PhysicsRayHit hTop = physics.raycast(scene, glm::vec3(restPos.x, restPos.y + 0.65f, restPos.z), -upRef, 1.25f, true);
                const f32 surfY = hTop.hit ? hTop.point.y : 0.56f;
                const f32 halfFlatZ = m_pistolMetrics.valid ? m_pistolMetrics.overallAabb.halfExtents().z : 0.018f;
                return glm::translate(glm::mat4(1.0f), glm::vec3(restPos.x, surfY + halfFlatZ + 0.002f, restPos.z))
                     * glm::rotate(glm::mat4(1.0f), glm::radians(32.0f), glm::vec3(0.0f, 1.0f, 0.0f))
                     * glm::rotate(glm::mat4(1.0f), glm::radians(-90.0f), glm::vec3(1.0f, 0.0f, 0.0f));
            };
            if (effPMode == 1) {
                glm::mat4 crateM = computeCratePistolM();
                m_pistolSmoothM = crateM;
                m_previousChest=m_spine2Joint>=0?jointWorldPos(m_spine2Joint):position+glm::vec3(0,1.24f,0);
                m_hasPistolSmooth = true;
                m_hasHolsterStartPistol = false;
                scene.setDynamicPropTransform(scene.actionPistolProp(), crateM, true, m_pistolWasVisible);
                updatePistolMechanicalSubparts(crateM, true, m_pistolWasVisible, false, 0.0f);
                m_pistolWasVisible = true;
            } else if (effPMode == 2 || effPMode == 3) {
                const bool isLootLift = (tact == cybr::motion::TacticalAction::LootPickup);
                const bool isPistolHolsterOrDraw = (tact == cybr::motion::TacticalAction::HolsterPistol ||
                                                    tact == cybr::motion::TacticalAction::DrawPistol);
                const f32 aimYawW = charYawRad + m_cmdWeapon.aimYawRelRad;
                const f32 cpAim = std::cos(m_cmdWeapon.aimPitchRad);
                const f32 spAim = std::sin(m_cmdWeapon.aimPitchRad);
                glm::vec3 xAxis = glm::normalize(glm::vec3(cpAim * std::sin(aimYawW), spAim, cpAim * std::cos(aimYawW)));
                if (street && hasCamBasis && effPMode == 2 && !isLootLift && !isPistolHolsterOrDraw) {
                    const glm::vec3 shOriginW = (m_rArmJoint >= 0) ? jointWorldPos(m_rArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));
                    glm::vec3 toRet = camAimPointW - shOriginW;
                    if (glm::length(toRet) > 0.5f) {
                        toRet = glm::normalize(toRet);
                        if (glm::dot(toRet, charFwdW) > 0.55f) xAxis = toRet;
                    }
                    const bool relaxedLow = (m_cmdWeapon.stance == cybr::motion::WeaponStance::LowReady) && !m_cmdWeapon.fire && (m_muzzleFlashTimer <= 0.001f);
                    const f32 pMod = m_recoilFlipRad + (relaxedLow ? glm::radians(-8.0f) : 0.0f) + glm::radians(+22.0f) * m_wallPullback;
                    if (std::abs(pMod) > 1e-4f) {
                        const glm::vec3 pitchAx = glm::normalize(glm::cross(xAxis, upRef));
                        xAxis = glm::normalize(glm::angleAxis(pMod, pitchAx) * xAxis);
                    }
                }
                glm::vec3 zAxis = glm::normalize(glm::cross(xAxis, upRef));
                glm::vec3 yAxis = glm::normalize(glm::cross(zAxis, xAxis));

                if (effPMode == 3) {
                    const f32 sweep = std::sin(glm::two_pi<f32>() * std::clamp((actU - 0.10f) / 0.80f, 0.0f, 1.0f));
                    glm::quat qInsp = glm::angleAxis(glm::radians(24.0f * sweep - 16.0f), upRef)
                                    * glm::angleAxis(glm::radians(24.0f * sweep), xAxis);
                    xAxis = glm::normalize(qInsp * xAxis);
                    yAxis = glm::normalize(qInsp * yAxis);
                    zAxis = glm::normalize(glm::cross(xAxis, yAxis));
                }

                // Exact 6-DOF Right Hand & Forearm Pronation Alignment on pistol grip!
                if (!isLootLift && !isPistolHolsterOrDraw) {
                    const glm::vec3 nR     = glm::normalize(-zAxis * 0.88f + xAxis * 0.47f);
                    const glm::vec3 thumbR = glm::normalize( yAxis * 0.94f - xAxis * 0.34f);
                    const glm::vec3 fR     = glm::normalize(glm::cross(nR, thumbR));
                    alignHandAndForearmTwist(skel, charRootM, m_rArmJoint, m_rForeJoint, m_rHandJoint, fR, nR);
                    rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, rPalmW);
                }

                // Anchor pistol using AUTO-MEASURED right palm surface contact (gripMaxZ + char.palmHalfThickness)!
                const glm::vec3 pGripLoc = m_pistolMetrics.rightPalmLocal(m_charAnthro);
                glm::vec3 pistolOrigin = rPalmW
                    - xAxis * (pGripLoc.x + m_recoilKickM)
                    - yAxis * pGripLoc.y
                    - zAxis * pGripLoc.z;
                // Enforce minimum forward chest clearance during ADS / Inspect so Left Forearm NEVER grazes Chest on transitions!
                if (!isLootLift && !isPistolHolsterOrDraw) {
                    const glm::vec3 chestW = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
                    const f32 fwdDist = glm::dot(pistolOrigin - chestW, charFwdW);
                    const f32 minFwd  = m_charAnthro.torsoBackDepth + ((effPMode == 3) ? 0.28f : 0.25f);
                    if (fwdDist < minFwd) {
                        pistolOrigin += charFwdW * (minFwd - fwdDist);
                    }
                }
                glm::mat4 pistolM(1.0f);
                pistolM[0] = glm::vec4(xAxis, 0.0f);
                pistolM[1] = glm::vec4(yAxis, 0.0f);
                pistolM[2] = glm::vec4(zAxis, 0.0f);
                pistolM[3] = glm::vec4(pistolOrigin, 1.0f);

                const glm::vec3 pRShW = (m_rArmJoint >= 0) ? jointWorldPos(m_rArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));
                const glm::vec3 pLShW = (m_lArmJoint >= 0) ? jointWorldPos(m_lArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));
                const glm::vec3 lPMatLoc = (effPMode == 3)
                    ? m_pistolMetrics.leftInspectCradlePalmLocal(m_charAnthro)
                    : m_pistolMetrics.leftPistolSupportPalmLocal(m_charAnthro);
                const bool pistolTwoHand = (effPMode == 2 && !isLootLift && !isPistolHolsterOrDraw) || (effPMode == 3);
                const u32 pIgnMask = (1u << CAP_R_HAND) | (pistolTwoHand ? (1u << CAP_L_HAND) : 0u);
                const glm::vec3 lPFingW = (effPMode == 3)
                    ? glm::normalize(glm::cross(glm::normalize(yAxis * 0.88f + zAxis * 0.47f), -glm::normalize(xAxis * 0.90f - zAxis * 0.30f)))
                    : glm::normalize(glm::cross(glm::normalize(zAxis * 0.94f + yAxis * 0.24f - xAxis * 0.24f), -glm::normalize(xAxis * 0.85f + yAxis * 0.52f)));
                f32 rGripWeight = 1.0f;
                if (isLootLift) {
                    m_hasHolsterStartPistol = false;
                    // Smooth 0.0 mm lift from resting Crate pose -> upright Inspect-ready pose!
                    const glm::mat4 crateM = computeCratePistolM();
                    const glm::quat qInsp0 = glm::angleAxis(glm::radians(-16.0f), upRef);
                    const glm::vec3 xReady = glm::normalize(qInsp0 * charFwdW);
                    const glm::vec3 zReady = glm::normalize(glm::cross(xReady, upRef));
                    const glm::vec3 yReady = glm::normalize(glm::cross(zReady, xReady));
                    const glm::vec3 chestW = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
                    glm::mat4 readyM(1.0f);
                    readyM[0] = glm::vec4(xReady, 0.0f);
                    readyM[1] = glm::vec4(yReady, 0.0f);
                    readyM[2] = glm::vec4(zReady, 0.0f);
                    readyM[3] = glm::vec4(chestW + charFwdW * (m_charAnthro.torsoBackDepth + 0.28f) + charRightW * 0.10f - upRef * 0.04f, 1.0f);
                    const f32 uLift = smooth01(0.38f, 0.92f, actU);
                    pistolM = safeNlerpMat3(crateM, readyM, uLift);
                    const glm::vec3 liftArc = upRef * (0.08f * std::sin(glm::pi<f32>() * uLift)) + charRightW * (0.05f * std::sin(glm::pi<f32>() * uLift));
                    pistolM[3] = glm::vec4(glm::mix(glm::vec3(crateM[3]), glm::vec3(readyM[3]), uLift) + liftArc, 1.0f);
                    xAxis = glm::normalize(glm::vec3(pistolM[0]));
                    yAxis = glm::normalize(glm::vec3(pistolM[1]));
                    zAxis = glm::normalize(glm::vec3(pistolM[2]));
                } else if (isPistolHolsterOrDraw) {
                    if (!m_hasHolsterStartPistol || !isFiniteMat4(m_holsterStartPistolM)) {
                        m_holsterStartPistolM = (m_hasPistolSmooth && isFiniteMat4(m_pistolSmoothM)) ? m_pistolSmoothM : pistolM;
                        m_hasHolsterStartPistol = true;
                    }
                    const glm::mat4 holM = computeDropLegHolsterM();
                    const f32 hU = (tact == cybr::motion::TacticalAction::HolsterPistol)
                        ? smooth01(0.06f, 0.88f, actU) : (1.0f - smooth01(0.06f, 0.88f, actU));
                    pistolM = safeNlerpMat3(m_holsterStartPistolM, holM, hU);
                    const glm::vec3 outArc = charRightW * (0.07f * std::sin(glm::pi<f32>() * hU));
                    pistolM[3] = glm::vec4(glm::mix(glm::vec3(m_holsterStartPistolM[3]), glm::vec3(holM[3]), hU) + outArc, 1.0f);
                    if (tact == cybr::motion::TacticalAction::HolsterPistol) {
                        rGripWeight = 1.0f - smooth01(0.94f, 1.00f, actU);
                    } else {
                        rGripWeight = smooth01(0.04f, 0.24f, actU);
                    }
                    xAxis = glm::normalize(glm::vec3(pistolM[0]));
                    yAxis = glm::normalize(glm::vec3(pistolM[1]));
                    zAxis = glm::normalize(glm::vec3(pistolM[2]));
                } else {
                    m_hasHolsterStartPistol = false;
                }
                const f32 pReachMargin = isPistolHolsterOrDraw ? 0.045f : 0.014f;
                const glm::vec3 pistolShift = m_colDebug.depenetrateWeaponFromBody(
                    pistolM, m_pistolMetrics, "2011", false, pIgnMask, 0.005f);
                const bool pistolReachClamped = !isLootLift &&
                    weapon_rig::clampWeaponToDualArmReach(
                        pistolM, pGripLoc, pRShW,
                        pistolTwoHand ? &lPMatLoc : nullptr, pistolTwoHand ? &pLShW : nullptr,
                        m_charAnthro, pReachMargin, 0.014f, &lPFingW);
                const bool pistolMoved = pistolReachClamped || isLootLift || isPistolHolsterOrDraw || (glm::length(pistolShift) > 0.001f) || (glm::length(glm::vec3(pistolM[3]) - (rPalmW - xAxis * (pGripLoc.x + m_recoilKickM) - yAxis * pGripLoc.y - zAxis * pGripLoc.z)) > 0.002f);
                if (m_hasPistolSmooth && isFiniteMat4(m_pistolSmoothM) && isFiniteMat4(pistolM)) {
                    const f32 aPos = 1.0f - std::exp(-(isLootLift ? 18.0f : 22.0f) * safeDt);
                    const f32 aRot = 1.0f - std::exp(-(isLootLift ? 16.0f : 20.0f) * safeDt);
                    glm::mat4 smP = safeNlerpMat3(m_pistolSmoothM, pistolM, aRot);
                    const glm::vec3 chestRefSm=m_spine2Joint>=0?jointWorldPos(m_spine2Joint):position+glm::vec3(0,1.24f,0);
                    const auto followed=glm::vec3(m_pistolSmoothM[3])+chestRefSm-m_previousChest;
                    const auto delta=(glm::vec3(pistolM[3])-followed)*aPos;
                    const auto nextPos=followed+delta*std::min(1.f,.09f/std::max(.00001f,glm::length(delta)));
                    smP[3] = glm::vec4(nextPos, 1.0f);
                    if (!isLootLift) {
                        weapon_rig::clampWeaponToDualArmReach(
                            smP, pGripLoc, pRShW,
                            pistolTwoHand ? &lPMatLoc : nullptr, pistolTwoHand ? &pLShW : nullptr,
                            m_charAnthro, pReachMargin, 0.014f, &lPFingW);
                    }
                    if (isFiniteMat4(smP)) pistolM = smP;
                    xAxis = glm::normalize(glm::vec3(pistolM[0]));
                    yAxis = glm::normalize(glm::vec3(pistolM[1]));
                    zAxis = glm::normalize(glm::vec3(pistolM[2]));
                }
                if (isFiniteMat4(pistolM)) {
                    m_pistolSmoothM = pistolM;
                    m_previousChest=m_spine2Joint>=0?jointWorldPos(m_spine2Joint):position+glm::vec3(0,1.24f,0);
                    m_hasPistolSmooth = true;
                } else {
                    m_hasPistolSmooth = false;
                }
                if ((pistolMoved || m_hasPistolSmooth) && rGripWeight > 0.04f) {
                    const glm::vec3 newPGripW = glm::vec3(pistolM * glm::vec4(pGripLoc, 1.0f));
                    glm::vec3 poleR = glm::normalize(zAxis * 0.65f - yAxis * 0.72f - xAxis * 0.22f);
                    glm::vec3 nR    = glm::normalize(-zAxis * 0.88f + xAxis * 0.47f);
                    glm::vec3 thR   = glm::normalize( yAxis * 0.94f - xAxis * 0.34f);
                    glm::vec3 fR    = glm::normalize(glm::cross(nR, thR));
                    if (isLootLift) {
                        const f32 wOrient = smooth01(0.42f, 0.88f, actU);
                        const glm::vec3 poleLow = glm::normalize(charRightW * 0.62f - upRef * 0.35f - charFwdW * 0.70f);
                        const glm::vec3 fLow    = glm::normalize(charFwdW * 0.78f - upRef * 0.62f);
                        const glm::vec3 nLow    = glm::normalize(-upRef * 0.78f - charFwdW * 0.62f);
                        poleR = glm::normalize(glm::mix(poleLow, poleR, wOrient));
                        fR    = glm::normalize(glm::mix(fLow,    fR,    wOrient));
                        nR    = glm::normalize(glm::mix(nLow,    nR,    wOrient));
                    } else if (isPistolHolsterOrDraw) {
                        const f32 hU = (tact == cybr::motion::TacticalAction::HolsterPistol)
                            ? smooth01(0.06f, 0.88f, actU) : (1.0f - smooth01(0.06f, 0.88f, actU));
                        const glm::vec3 poleHol = glm::normalize(charRightW * 0.88f - upRef * 0.22f - charFwdW * 0.38f);
                        poleR = glm::normalize(glm::mix(poleR, poleHol, hU));
                    }
                    blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, newPGripW, poleR, fR, nR, rGripWeight);
                    rPalmW = palmWorld(m_rHandJoint, m_rMidJoint, newPGripW);
                }
                if (rGripWeight > 0.5f) rArmLocked = true;

                // Contact-solve all 15 right-hand finger phalanges directly onto real grip_module AABB + live flat_trigger!
                if (m_pistolMetrics.gripAabb.valid && rGripWeight > 0.4f) {
                    const glm::vec3 trigW = glm::vec3(pistolM * glm::vec4(m_pistolMetrics.triggerAabb.center(), 1.0f));
                    solveFingersToTargetObb(skel, charRootM, m_charAnthro, false, pistolM,
                                            m_pistolMetrics.gripAabb, FingerGraspStyle::WrapGrip,
                                            m_pistolMetrics.triggerAabb.valid ? &trigW : nullptr, effTrig);
                }

                if (effPMode == 2 && tact != cybr::motion::TacticalAction::LootPickup &&
                    tact != cybr::motion::TacticalAction::HolsterPistol && tact != cybr::motion::TacticalAction::DrawPistol) {
                    m_pistolIkSmooth += (1.0f - m_pistolIkSmooth) * (1.0f - std::exp(-16.0f * safeDt));
                    // Auto-measured Thumbs-Forward 2-Hand Isosceles Support Grip + contact-solved left fingers wrapping outside right fingers!
                    const glm::vec3 lSupLoc = m_pistolMetrics.leftPistolSupportPalmLocal(m_charAnthro);
                    const glm::vec3 supportW = glm::vec3(pistolM * glm::vec4(lSupLoc, 1.0f));
                    const glm::vec3 poleL = glm::normalize(-zAxis * 0.92f - yAxis * 0.36f + xAxis * 0.08f);
                    const glm::vec3 nL = glm::normalize(zAxis * 0.94f + yAxis * 0.24f - xAxis * 0.24f);
                    const glm::vec3 thumbL = glm::normalize(xAxis * 0.85f + yAxis * 0.52f);
                    const glm::vec3 fL = glm::normalize(glm::cross(nL, -thumbL));
                    blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, supportW, poleL, fL, nL, m_pistolIkSmooth);
                    if (m_pistolMetrics.gripAabb.valid) {
                        // Inflate grip SDF by measured right finger thickness -> left fingers stop 0.0 mm OUTSIDE right fingers!
                        solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, pistolM,
                                                m_pistolMetrics.gripAabb, FingerGraspStyle::ThumbForward,
                                                nullptr, 0.0f, m_charAnthro.fingerRadius[1][2] * 1.15f);
                    }
                    lArmLocked = true;
                } else if (effPMode == 3) {
                    m_pistolIkSmooth += (1.0f - m_pistolIkSmooth) * (1.0f - std::exp(-16.0f * safeDt));
                    // Auto-measured InspectItem 2-Hand Cradle underneath measured wml_body/wml_bezel weapon light!
                    const glm::vec3 lCradleLoc = m_pistolMetrics.leftInspectCradlePalmLocal(m_charAnthro);
                    const glm::vec3 cradleW = glm::vec3(pistolM * glm::vec4(lCradleLoc, 1.0f));
                    const glm::vec3 poleL = glm::normalize(-zAxis * 0.78f - yAxis * 0.60f - xAxis * 0.16f);
                    const glm::vec3 nL = glm::normalize(yAxis * 0.88f + zAxis * 0.47f);
                    const glm::vec3 thumbL = glm::normalize(xAxis * 0.90f - zAxis * 0.30f);
                    const glm::vec3 fL = glm::normalize(glm::cross(nL, -thumbL));
                    blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, cradleW, poleL, fL, nL, m_pistolIkSmooth);
                    if (m_pistolMetrics.hasUnderbarrel && m_pistolMetrics.underbarrelAabb.valid) {
                        solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, pistolM,
                                                m_pistolMetrics.underbarrelAabb, FingerGraspStyle::ThumbForward);
                    }
                    lArmLocked = true;
                } else {
                    m_pistolIkSmooth *= std::exp(-20.0f * safeDt);
                }

                hasAuditPistol = true; auditPistolM = pistolM; auditPistolMask = pIgnMask;
                auditPistolInHand = (rGripWeight > 0.70f); auditPistolHolstered = false; auditPistolGripLoc = pGripLoc;
                auditPistolIsReloading = isReloading; auditPistolActU = actU;
                if (!(tact == cybr::motion::TacticalAction::LootPickup && actU < 0.56f)) {
                    const glm::vec3 curRP = palmWorld(m_rHandJoint, m_rMidJoint, rPalmW);
                    const glm::vec3 expRP = glm::vec3(pistolM * glm::vec4(pGripLoc, 1.0f));
                    m_colDebug.recordHandGripError(curRP, expRP, "R_Hand vs 2011_Grip", stateLabel());
                    if (effPMode == 2 && pistolTwoHand && m_pistolIkSmooth >= 0.995f) {
                        const glm::vec3 curLP = palmWorld(m_lHandJoint, m_lMidJoint, lPalmW);
                        const glm::vec3 expLP = glm::vec3(pistolM * glm::vec4(m_pistolMetrics.leftPistolSupportPalmLocal(m_charAnthro), 1.0f));
                        m_colDebug.recordHandGripError(curLP, expLP, "L_Hand vs 2011_Support", stateLabel());
                    } else if (effPMode == 3 && m_pistolIkSmooth >= 0.995f) {
                        const glm::vec3 curLP = palmWorld(m_lHandJoint, m_lMidJoint, lPalmW);
                        const glm::vec3 expLP = glm::vec3(pistolM * glm::vec4(m_pistolMetrics.leftInspectCradlePalmLocal(m_charAnthro), 1.0f));
                        m_colDebug.recordHandGripError(curLP, expLP, "L_Hand vs 2011_Cradle", stateLabel());
                    }
                }

                if (effPMode == 2 && m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol) {
                    flashVisibleNow   = (m_muzzleFlashTimer > 0.001f);
                    activeMuzzleValid = true;
                    activeMuzzleMat   = pistolM * glm::translate(glm::mat4(1.0f), m_pistolMetrics.muzzleTipLocal());
                    activeMuzzleTipW  = glm::vec3(activeMuzzleMat[3]);
                    activeMuzzleDirW  = xAxis;
                    activeEjectW      = glm::vec3(pistolM * glm::vec4(m_pistolMetrics.ejectionPortLocal(), 1.0f));
                    activeWeaponRgtW  = zAxis;
                    activeWeaponUpW   = yAxis;
                }
            } else if (effPMode == 4) {
                m_hasPistolSmooth = false;
                m_pistolIkSmooth = 0.0f;
                const glm::mat4 holM = computeDropLegHolsterM();
                hasAuditPistol = true; auditPistolM = holM; auditPistolMask = 0u;
                auditPistolInHand = false; auditPistolHolstered = true;
                auditPistolIsReloading = false; auditPistolActU = 0.0f;
            } else if (m_pistolWasVisible || (street && m_firstPose)) {
                m_hasPistolSmooth = false;
                m_pistolIkSmooth = 0.0f;
                scene.setDynamicPropTransform(scene.actionPistolProp(), hideM, false, false);
                updatePistolMechanicalSubparts(hideM, false, false, false, 0.0f);
                m_pistolWasVisible = false;
            } else {
                m_hasPistolSmooth = false;
                m_pistolIkSmooth = 0.0f;
            }
        }

        } // end 3rd-person weapon placement (!fpStreetViewmodel)
        scene.setPathTracedOptic(ptOptic);

        // SHARED AAA BALLISTICS, IMPACT SPARKS, BRASS SHELL EJECTION, MUZZLE FLASH, SUPERSONIC TRACER & MUZZLE LIGHT!
        if (m_shotFiredPending) {
            m_shotFiredPending = false;
            if (activeMuzzleValid) {
                auto& fx=m_effects[m_effectCursor++%m_effects.size()];
                fx={};
                fx.angle=static_cast<float>(tel.weaponShotsFired)*1.93f;
                auto nextVfxRand = [&]() -> f32 {
                    m_shotRng = m_shotRng * 1664525u + 1013904223u;
                    return static_cast<f32>((m_shotRng >> 8) & 0xFFFFu) * (1.0f / 65535.0f);
                };
                const auto wt = m_cmdWeapon.weaponType;
                const bool isShotgun = (wt == cybr::motion::WeaponType::Shotgun);
                const bool isPistol  = (wt == cybr::motion::WeaponType::Pistol);
                const int pellets = isShotgun ? 7 : 1;
                const f32 spreadDeg = isShotgun
                    ? glm::mix(4.2f, 2.2f, m_adsAlpha)
                    : (isPistol ? glm::mix(1.5f, 0.22f, m_adsAlpha) : glm::mix(1.1f, 0.14f, m_adsAlpha));

                const glm::vec3 camRayOrig = (street && hasCamBasis)
                    ? (camera->position + camFwdW * 0.28f)
                    : activeMuzzleTipW;
                const glm::vec3 camDir = (street && hasCamBasis) ? camFwdW : activeMuzzleDirW;
                const glm::vec3 camRgt = (street && hasCamBasis) ? camRgtW : activeWeaponRgtW;
                const glm::vec3 camUp  = (street && hasCamBasis) ? camUpW  : activeWeaponUpW;

                // Reconcile reticle ray against real muzzle bore trajectory (with close-cover muzzle guard!)
                const PhysicsRayHit aimWorldH = physics.raycast(scene, camRayOrig, camDir, 165.0f, true,nullptr,0,false,false,!m_vehicles);
                const VehicleRayHit aimVehH = m_vehicles ? m_vehicles->raycastVehicles(camRayOrig, camDir, 165.0f) : VehicleRayHit{};
                f32 aimTargetDist = 140.0f;
                if (aimWorldH.hit) aimTargetDist = std::min(aimTargetDist, aimWorldH.distance);
                if (aimVehH.hit) aimTargetDist = std::min(aimTargetDist, aimVehH.distance);
                const glm::vec3 aimTargetW = camRayOrig + camDir * std::max(1.2f, aimTargetDist);
                const glm::vec3 muzzleToTarget = aimTargetW - activeMuzzleTipW;
                const f32 mDist = glm::length(muzzleToTarget);
                const glm::vec3 boreAimDir = (mDist > 0.25f && glm::dot(muzzleToTarget / mDist, camDir) > 0.65f)
                    ? (muzzleToTarget / mDist)
                    : camDir;
                const PhysicsRayHit muzzleBlock = physics.raycast(scene, activeMuzzleTipW - activeMuzzleDirW * 0.14f, activeMuzzleDirW, 0.85f, true);
                const bool blockedCover = muzzleBlock.hit && (muzzleBlock.distance < mDist * 0.72f);
                // One world-space segment for the gameplay query and visible streak.
                const glm::vec3 rayOrigin=blockedCover?activeMuzzleTipW-activeMuzzleDirW*.14f:activeMuzzleTipW;
                const glm::vec3 baseDir=blockedCover?activeMuzzleDirW:boreAimDir;
                const auto side=camRgt-baseDir*glm::dot(camRgt,baseDir);
                const auto baseRgt=glm::normalize(glm::length(side)>.001f?side:glm::cross(camUp,baseDir));
                const auto baseUp=glm::normalize(glm::cross(baseDir,baseRgt));

                PhysicsRayHit bestHit{};
                bestHit.distance = 180.0f;
                glm::vec3 leadEndW = rayOrigin + baseDir * 95.0f;

                for (int pi = 0; pi < pellets; ++pi) {
                    const f32 rad = (pi == 0 && !isShotgun)
                        ? (glm::radians(spreadDeg) * (0.25f + 0.75f * m_reticleSpread) * std::sqrt(nextVfxRand()))
                        : (glm::radians(spreadDeg) * std::sqrt(nextVfxRand()));
                    const f32 ang = nextVfxRand() * glm::two_pi<f32>();
                    const glm::vec3 pDir = glm::normalize(
                        baseDir + (baseRgt * std::cos(ang) + baseUp * std::sin(ang)) * std::tan(rad));
                    const PhysicsRayHit hit = physics.raycast(scene, rayOrigin, pDir, 165.0f, true,nullptr,0,false,false,!m_vehicles);
                    const VehicleRayHit vHit = m_vehicles ? m_vehicles->raycastVehicles(rayOrigin, pDir, 165.0f) : VehicleRayHit{};
                    const bool useVehicleHit = vHit.hit && (!hit.hit || vHit.distance < hit.distance);
                    float limit=useVehicleHit?vHit.distance:hit.hit?hit.distance:165.f;
                    if(m_people && m_people->contact(rayOrigin,pDir,limit)){
                        if(pi==0) leadEndW=rayOrigin+pDir*limit;
                        continue;
                    }
                    if (useVehicleHit) {
                        if (pi == 0) leadEndW = vHit.point;
                        if (!bestHit.hit || vHit.distance < bestHit.distance) {
                            bestHit.hit = true;
                            bestHit.entity = INVALID_ENTITY;
                            bestHit.doorIndex = -1;
                            bestHit.distance = vHit.distance;
                            bestHit.point = vHit.point;
                            bestHit.normal = vHit.normal;
                        }
                        m_vehicles->onBulletHitVehicle(vHit, pDir, static_cast<u8>(wt), scene, m_weaponAudio, m_destruction);
                    } else if (hit.hit) {
                        if (pi == 0) leadEndW = hit.point;
                        if (!bestHit.hit || hit.distance < bestHit.distance) bestHit = hit;
                        // Gunshot breach on interactive architectural doors!
                        if (hit.doorIndex >= 0 && scene.breachInteractiveDoor(static_cast<u32>(hit.doorIndex), pDir)) {
                            m_weaponAudio.playDoorBreach();
                        }
                        // Impart real ballistic momentum to any dynamic RigidBody target!
                        if (hit.entity != INVALID_ENTITY && scene.registry().has<RigidBody>(hit.entity)) {
                            auto& rb = scene.registry().get<RigidBody>(hit.entity);
                            if (!rb.isStatic && !rb.isKinematic) {
                                const f32 imp = isShotgun ? 2.8f : (isPistol ? 3.2f : 4.6f);
                                rb.velocity += pDir * imp + glm::vec3(0.0f, 0.45f, 0.0f);
                                rb.angularVelocity += glm::vec3(-pDir.z, 0.35f, pDir.x) * (imp * 0.8f);
                            }
                        }
                        // Real zero-TLAS-rebuild destructive bullet holes, shattering glass & flying debris!
                        if (m_destruction) {
                            m_destruction->onBulletHit(scene, physics, m_weaponAudio, hit, pDir, static_cast<u8>(wt), m_vehicles);
                        }
                    }
                }

                if (bestHit.hit) {
                    fx.m_impactPos      = bestHit.point + bestHit.normal * 0.008f;
                    fx.m_impactNorm     = (glm::length(bestHit.normal) > 0.1f) ? glm::normalize(bestHit.normal) : upRef;
                    fx.m_impactDur      = isShotgun ? 0.135f : 0.105f;
                    // Always fire crisp visible ballistic impact sparks (fixes disabled impact sparks when m_destruction is active!)
                    fx.m_impactTimer    = fx.m_impactDur;
                    fx.m_impactScale    = isShotgun ? 1.55f : (isPistol ? 0.92f : 1.18f);
                    m_hitMarkerTimer = 0.14f;
                    if (!m_destruction) m_weaponAudio.playImpact(bestHit.distance);
                }

                // Launch supersonic ballistic tracer from real 3D muzzle straight to impact point (never penetrates walls!)
                const glm::vec3 toEnd = leadEndW - rayOrigin;
                const f32 trDist = glm::length(toEnd);
                fx.m_tracerOrigin = rayOrigin;
                fx.m_tracerDir    = (trDist > 0.25f) ? (toEnd / trDist) : baseDir;
                fx.m_tracerDist   = std::max(0.5f, trDist);
                fx.m_tracerDur    = std::clamp(fx.m_tracerDist / 230.0f, 0.032f, 0.078f);
                fx.m_tracerTimer  = fx.m_tracerDur;

                // Eject spinning brass shell casing from real ejection port with realistic bounce lifetime!
                if (!scene.shellCasingProp().entries.empty()) {
                    fx.m_shellPos   = activeEjectW;
                    fx.m_shellVel   = activeWeaponRgtW * (1.75f + 0.65f * nextVfxRand())
                                 + activeWeaponUpW  * (1.25f + 0.50f * nextVfxRand())
                                 - activeMuzzleDirW * (0.40f + 0.35f * nextVfxRand())
                                 + velocity * 0.45f;
                    fx.m_shellEuler = glm::vec3(nextVfxRand() * 6.28f, nextVfxRand() * 6.28f, nextVfxRand() * 6.28f);
                    fx.m_shellSpin  = glm::vec3(16.0f + 12.0f * nextVfxRand(), 22.0f + 14.0f * nextVfxRand(), 28.0f + 16.0f * nextVfxRand());
                    fx.m_shellTimer = 2.15f;
                }
            }
        }

        const glm::mat4 vfxParkM = hideM * glm::scale(glm::mat4(1.0f), glm::vec3(0.001f));
        if (flashVisibleNow && activeMuzzleValid && !scene.muzzleFlashProp().entries.empty()) {
            const auto wt = m_cmdWeapon.weaponType;
            const f32 maxDur  = (wt == cybr::motion::WeaponType::Shotgun) ? 0.072f : ((wt == cybr::motion::WeaponType::Pistol) ? 0.048f : 0.056f);
            const f32 life01  = std::clamp(m_muzzleFlashTimer / std::max(0.01f, maxDur), 0.0f, 1.0f);
            const f32 spinRad = static_cast<f32>(tel.weaponShotsFired) * 1.31f + m_muzzleFlashTimer * 42.0f;
            const f32 baseS   = (wt == cybr::motion::WeaponType::Shotgun) ? 1.38f : ((wt == cybr::motion::WeaponType::Pistol) ? 0.62f : 0.92f);
            const f32 fpTight = (firstPerson && m_adsAlpha > 0.5f) ? 0.78f : 1.0f;
            const f32 fScale  = baseS * fpTight * (0.48f + 0.65f * life01);
            glm::mat4 flashM = activeMuzzleMat
                * glm::rotate(glm::mat4(1.0f), spinRad, glm::vec3(1.0f, 0.0f, 0.0f))
                * glm::scale(glm::mat4(1.0f), glm::vec3(fScale));
            scene.setDynamicPropTransform(scene.muzzleFlashProp(), flashM, true, false);
        } else if (!scene.muzzleFlashProp().entries.empty()) {
            scene.setDynamicPropTransform(scene.muzzleFlashProp(), vfxParkM, street, false);
        }

        for(size_t slot=0;slot<m_effects.size();++slot){
            auto& fx=m_effects[slot];
            auto& geometry=scene.effects[slot];
            auto& line=slot?geometry.line:scene.tracerBoltProp();
            auto& burst=slot?geometry.burst:scene.bulletImpactProp();
            auto& fragment=slot?geometry.fragment:scene.shellCasingProp();
            if (fx.m_tracerTimer > 0.001f && fx.m_tracerDist > 1.0f && !line.entries.empty()) {
                const f32 uTr = 1.0f - std::clamp(fx.m_tracerTimer / std::max(0.01f, fx.m_tracerDur), 0.0f, 1.0f);
                const f32 travel = std::min(fx.m_tracerDist - 0.38f, 0.55f + uTr * std::min(fx.m_tracerDist, 42.0f));
                const glm::vec3 trPos = fx.m_tracerOrigin + fx.m_tracerDir * std::max(0.45f, travel);
                glm::vec3 tx = glm::normalize(fx.m_tracerDir);
                glm::vec3 refUp = (std::abs(glm::dot(tx, upRef)) > 0.96f) ? glm::vec3(1.0f, 0.0f, 0.0f) : upRef;
                glm::vec3 tz = glm::normalize(glm::cross(tx, refUp));
                glm::vec3 ty = glm::normalize(glm::cross(tz, tx));
                glm::mat4 trM(1.0f);
                trM[0] = glm::vec4(tx, 0.0f); trM[1] = glm::vec4(ty, 0.0f); trM[2] = glm::vec4(tz, 0.0f); trM[3] = glm::vec4(trPos, 1.0f);
                scene.setDynamicPropTransform(line, trM, true, false);
            } else if (!line.entries.empty()) {
                scene.setDynamicPropTransform(line, vfxParkM, street, false);
            }

            if (fx.m_impactTimer > 0.001f && !burst.entries.empty()) {
                const f32 uImp = 1.0f - std::clamp(fx.m_impactTimer / std::max(0.01f, fx.m_impactDur), 0.0f, 1.0f);
                const glm::vec3 iy = glm::normalize(fx.m_impactNorm);
                const glm::vec3 refX = (std::abs(iy.y) > 0.95f) ? glm::vec3(1.0f, 0.0f, 0.0f) : glm::vec3(0.0f, 1.0f, 0.0f);
                const glm::vec3 iz = glm::normalize(glm::cross(refX, iy));
                const glm::vec3 ix = glm::normalize(glm::cross(iy, iz));
                const f32 impScale = fx.m_impactScale * (0.58f + 0.85f * uImp) * (1.0f - 0.45f * uImp * uImp);
                const f32 impSpin  = fx.angle;
                glm::mat4 impM(1.0f);
                impM[0] = glm::vec4(ix, 0.0f); impM[1] = glm::vec4(iy, 0.0f); impM[2] = glm::vec4(iz, 0.0f); impM[3] = glm::vec4(fx.m_impactPos, 1.0f);
                impM = impM * glm::rotate(glm::mat4(1.0f), impSpin, glm::vec3(0.0f, 1.0f, 0.0f))
                            * glm::scale(glm::mat4(1.0f), glm::vec3(std::max(0.05f, impScale)));
                scene.setDynamicPropTransform(burst, impM, true, false);
            } else if (!burst.entries.empty()) {
                scene.setDynamicPropTransform(burst, vfxParkM, street, false);
            }

            if (fx.m_shellTimer > 0.001f && !fragment.entries.empty()) {
                fx.m_shellTimer = std::max(0.0f, fx.m_shellTimer - safeDt);
                fx.m_shellVel.y -= 9.81f * safeDt;
                const auto end=fx.m_shellPos+fx.m_shellVel*safeDt;
                const auto contact=physics.sweepCamera(scene,fx.m_shellPos,end,.009f);
                fx.m_shellEuler += fx.m_shellSpin * safeDt;
                if(!contact.hit) fx.m_shellPos=end;
                else {
                    const auto n=contact.normal;
                    fx.m_shellPos+=glm::normalize(end-fx.m_shellPos+glm::vec3(0,1e-9f,0))*contact.distance+n*.0005f;
                    const float vn=glm::dot(fx.m_shellVel,n);
                    if(vn<0) fx.m_shellVel=.65f*(fx.m_shellVel-vn*n)-.38f*vn*n;
                    fx.m_shellSpin  *= 0.55f;
                }
                glm::mat4 shM = glm::translate(glm::mat4(1.0f), fx.m_shellPos)
                              * glm::mat4_cast(glm::quat(fx.m_shellEuler));
                scene.setDynamicPropTransform(fragment, fx.m_shellTimer > 0.001f ? shM : vfxParkM, street || fx.m_shellTimer > 0.001f, !fx.fresh && fx.m_shellTimer>.001f);
            } else if (!fragment.entries.empty()) {
                scene.setDynamicPropTransform(fragment, vfxParkM, street, false);
            }

            fx.fresh=false;
        }
        const i32 mlIdx = scene.muzzleLightIndex();
        if (mlIdx >= 0 && static_cast<std::size_t>(mlIdx) < scene.dynamicLights().size()) {
            auto& dl = scene.dynamicLights()[static_cast<std::size_t>(mlIdx)];
            const bool emitLight = flashVisibleNow && activeMuzzleValid;
            // On IslaVista daylight, keep intensity <= 23000 cd (< 0.25 * sunIntensity) so SPEC_FAST_PATH stays ON (0 ReSTIR_DI_Init cost!)
            const f32 peakCd = street ? 22500.0f : 96000.0f;
            dl.posRadius      = glm::vec4(emitLight ? (activeMuzzleTipW + activeMuzzleDirW * 0.14f) : glm::vec3(0.0f, -10.0f, 0.0f), 0.09f);
            dl.colorIntensity = glm::vec4(1.00f, 0.64f, 0.18f, emitLight ? (peakCd * std::clamp(m_muzzleFlashTimer / 0.060f, 0.0f, 1.0f)) : 0.0f);
        }

        // 3B. CONTINUOUS RUNTIME BODY SELF-CLIPPING GUARD (PROGRESSIVE SMOOTH BLEND, ORIENTATION-PRESERVING PASSES!):
        //     Unlocked arms smoothly blend depenetration outward (ZERO threshold pops!); LOCKED arms smoothly flare elbows outward!
        if (!tel.isKo) {
            bool anyArmFixed = false;
            const glm::vec3 chestC = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
            const f32 preArmMargin = tel.isGetup ? 0.032f : 0.018f;
            for (int armPass = 0; armPass < 8; ++armPass) {
                m_colDebug.rig.updateFromSkeleton(skel, charRootM, m_charAnthro);
                bool moved = false;
                {
                    const glm::vec3 pushL = m_colDebug.computeArmSelfDepenetration(true, !lArmLocked, preArmMargin);
                    const f32 pLenL = glm::length(pushL);
                    const f32 threshL = lArmLocked ? 0.012f : 0.002f;
                    const f32 wDepL = smooth01(threshL, threshL + 0.018f, pLenL);
                    if (wDepL > 0.02f) {
                        const glm::vec3 curL = palmWorld(m_lHandJoint, m_lMidJoint, lPalmW);
                        glm::vec3 outElbL = (m_lForeJoint >= 0) ? (jointWorldPos(m_lForeJoint) - chestC) : (-charRightW);
                        if (glm::length(outElbL) < 0.05f) outElbL = -charRightW;
                        const glm::vec3 tgtL = lArmLocked ? curL : (curL + pushL);
                        const glm::vec3 poleOutL = lArmLocked
                            ? glm::normalize(-charRightW * 0.88f + glm::normalize(pushL) * 0.48f)
                            : glm::normalize(glm::normalize(outElbL) * 0.60f + glm::normalize(pushL) * 0.40f);
                        glm::vec3 fSavedL(0.0f), nSavedL(0.0f);
                        if (m_lHandJoint >= 0) {
                            const glm::mat3 hw = glm::mat3(charRootM) * orthonormalMat3(skel.joints[static_cast<std::size_t>(m_lHandJoint)].worldMatrix);
                            fSavedL = hw[1]; nSavedL = hw[2];
                        }
                        if (lArmLocked) {
                            blendArmAndHand(m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, tgtL, poleOutL, fSavedL, nSavedL, wDepL);
                        } else {
                            const glm::quat qArm0  = skel.joints[static_cast<std::size_t>(m_lArmJoint)].localRotation;
                            const glm::quat qFore0 = skel.joints[static_cast<std::size_t>(m_lForeJoint)].localRotation;
                            solveTwoBoneArmIK(skel, charRootM, m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, tgtL, poleOutL, nullptr);
                            if (wDepL < 0.99f) {
                                auto slerpS = [wDepL](const glm::quat& a, glm::quat b) {
                                    if (glm::dot(a, b) < 0.0f) b = -b;
                                    return glm::normalize(glm::slerp(a, b, wDepL));
                                };
                                skel.joints[static_cast<std::size_t>(m_lArmJoint)].localRotation  = slerpS(qArm0,  skel.joints[static_cast<std::size_t>(m_lArmJoint)].localRotation);
                                skel.joints[static_cast<std::size_t>(m_lForeJoint)].localRotation = slerpS(qFore0, skel.joints[static_cast<std::size_t>(m_lForeJoint)].localRotation);
                                skel.updateWorldFromLocalPose();
                            }
                        }
                        moved = anyArmFixed = true;
                    }
                }
                {
                    const glm::vec3 pushR = m_colDebug.computeArmSelfDepenetration(false, !rArmLocked, preArmMargin);
                    const f32 pLenR = glm::length(pushR);
                    const f32 threshR = rArmLocked ? 0.012f : 0.002f;
                    const f32 wDepR = smooth01(threshR, threshR + 0.018f, pLenR);
                    if (wDepR > 0.02f) {
                        const glm::vec3 curR = palmWorld(m_rHandJoint, m_rMidJoint, rPalmW);
                        glm::vec3 outElbR = (m_rForeJoint >= 0) ? (jointWorldPos(m_rForeJoint) - chestC) : (+charRightW);
                        if (glm::length(outElbR) < 0.05f) outElbR = +charRightW;
                        const glm::vec3 tgtR = rArmLocked ? curR : (curR + pushR);
                        const glm::vec3 poleOutR = rArmLocked
                            ? glm::normalize(+charRightW * 0.88f + glm::normalize(pushR) * 0.48f)
                            : glm::normalize(glm::normalize(outElbR) * 0.60f + glm::normalize(pushR) * 0.40f);
                        glm::vec3 fSavedR(0.0f), nSavedR(0.0f);
                        if (m_rHandJoint >= 0) {
                            const glm::mat3 hw = glm::mat3(charRootM) * orthonormalMat3(skel.joints[static_cast<std::size_t>(m_rHandJoint)].worldMatrix);
                            fSavedR = hw[1]; nSavedR = hw[2];
                        }
                        if (rArmLocked) {
                            blendArmAndHand(m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtR, poleOutR, fSavedR, nSavedR, wDepR);
                        } else {
                            const glm::quat qArm0  = skel.joints[static_cast<std::size_t>(m_rArmJoint)].localRotation;
                            const glm::quat qFore0 = skel.joints[static_cast<std::size_t>(m_rForeJoint)].localRotation;
                            solveTwoBoneArmIK(skel, charRootM, m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, tgtR, poleOutR, nullptr);
                            if (wDepR < 0.99f) {
                                auto slerpS = [wDepR](const glm::quat& a, glm::quat b) {
                                    if (glm::dot(a, b) < 0.0f) b = -b;
                                    return glm::normalize(glm::slerp(a, b, wDepR));
                                };
                                skel.joints[static_cast<std::size_t>(m_rArmJoint)].localRotation  = slerpS(qArm0,  skel.joints[static_cast<std::size_t>(m_rArmJoint)].localRotation);
                                skel.joints[static_cast<std::size_t>(m_rForeJoint)].localRotation = slerpS(qFore0, skel.joints[static_cast<std::size_t>(m_rForeJoint)].localRotation);
                                skel.updateWorldFromLocalPose();
                            }
                        }
                        moved = anyArmFixed = true;
                    }
                }
                if (!moved) break;
            }
            if (anyArmFixed) ++m_colDebug.autoDepenArmFrames;
        }

        // Temporal finger joint quaternion damper (eliminates ALL 1-frame finger preset & OBB grasp pops!)
        {
            const f32 aFing = 1.0f - std::exp(-20.0f * safeDt);
            for (int side = 0; side < 2; ++side) {
                const auto& table = (side == 0) ? m_lFingerJoints : m_rFingerJoints;
                for (int fi = 0; fi < 5; ++fi) {
                    for (int pi = 0; pi < 3; ++pi) {
                        const i32 ji = table[fi][pi];
                        if (ji < 0 || static_cast<std::size_t>(ji) >= skel.joints.size()) continue;
                        glm::quat qTgt = glm::normalize(skel.joints[static_cast<std::size_t>(ji)].localRotation);
                        if (m_hasPrevFingers) {
                            glm::quat qPrev = m_prevFingerRot[side][fi][pi];
                            if (glm::dot(qPrev, qTgt) < 0.0f) qTgt = -qTgt;
                            qTgt = glm::normalize(glm::slerp(qPrev, qTgt, aFing));
                            skel.joints[static_cast<std::size_t>(ji)].localRotation = qTgt;
                        }
                        m_prevFingerRot[side][fi][pi] = qTgt;
                    }
                }
            }
            m_hasPrevFingers = true;
            skel.updateWorldFromLocalPose();
        }

        // Pillar #4: 3D Eye-Lead Gaze Saccades (Eye_L_eyeball & Eye_R_eyeball look toward active interaction/aim target)
        {
            const glm::vec3 headW = (m_headJoint >= 0) ? jointWorldPos(m_headJoint) : headWorldPos;
            glm::vec3 gazeTargetW = headW + activeGazeAimW * 6.5f;
            if (tact == cybr::motion::TacticalAction::TerminalInteract) {
                gazeTargetW = m_cmdTactical.hasInteractTarget
                    ? m_cmdTactical.interactTargetW
                    : (position + charFwdW * 1.1f + glm::vec3(0.0f, 1.32f, 0.0f));
            } else if (tact == cybr::motion::TacticalAction::LootPickup) {
                gazeTargetW = m_cmdTactical.hasInteractTarget
                    ? m_cmdTactical.interactTargetW
                    : (position + charFwdW * 0.9f + glm::vec3(0.0f, 0.62f, 0.0f));
            } else if (tact == cybr::motion::TacticalAction::InspectItem) {
                gazeTargetW = (hasAuditPistol ? glm::vec3(auditPistolM[3]) : rPalmW);
            } else if (isReloading && hasAuditRifle) {
                gazeTargetW = glm::mix(glm::vec3(auditRifleM[3]), lPalmW, 0.45f);
            } else if (tact == cybr::motion::TacticalAction::RopeSwing ||
                       tact == cybr::motion::TacticalAction::ZiplineRide ||
                       tact == cybr::motion::TacticalAction::LedgeHangMantle) {
                gazeTargetW = (lPalmW + rPalmW) * 0.5f + upRef * 0.16f;
            } else if (tact == cybr::motion::TacticalAction::SeatedDrive) {
                const glm::vec3 carFwdW(-std::cos(m_carYawRad), 0.08f, std::sin(m_carYawRad));
                gazeTargetW = headW + carFwdW * 8.0f;
            } else if (tact == cybr::motion::TacticalAction::EnterCar || tact == cybr::motion::TacticalAction::ExitCar) {
                gazeTargetW = chargerDoorWaitWorld() + upRef * 1.15f;
            }
            m_secondary.stepEyeGaze(skel, charRootM, gazeTargetW, safeDt);
            skel.updateWorldFromLocalPose();
        }

        const auto& bpSnap = m_ragdoll->session().latestBodyPose();
        const f32 lFlY = bpSnap.valid ? bpSnap.leftGroundY  : m_ragdoll->lastFloorY();
        const f32 rFlY = bpSnap.valid ? bpSnap.rightGroundY : m_ragdoll->lastFloorY();
        const bool isSeatedOrAir = tel.isAirborne || tel.isKo || tel.isGetup || tel.isSliding ||
            tel.parkourMode == "ladder" || tel.parkourMode == "mantle" || tel.parkourMode == "vault" || tel.parkourMode == "roll" ||
            tact == cybr::motion::TacticalAction::EnterCar || tact == cybr::motion::TacticalAction::SeatedDrive ||
            tact == cybr::motion::TacticalAction::ExitCar || tact == cybr::motion::TacticalAction::AcroBackFlip ||
            tact == cybr::motion::TacticalAction::AcroFrontFlip || tact == cybr::motion::TacticalAction::AcroSideCartwheel ||
            tact == cybr::motion::TacticalAction::WallRunLeft || tact == cybr::motion::TacticalAction::WallRunRight ||
            tact == cybr::motion::TacticalAction::LedgeHangMantle || tact == cybr::motion::TacticalAction::RopeSwing ||
            tact == cybr::motion::TacticalAction::ZiplineRide || tact == cybr::motion::TacticalAction::DiveShoot;

        // 3B-KINETIC: Smooth command-driven turn-banking, sprint drive, landing knee absorption & idle breath (zero 50 Hz finite-diff jitter!)
        {
            const f32 spdXZ = std::clamp(tel.speed, 0.0f, 6.5f);
            const f32 yawRateCmd = std::clamp(m_cmdWzTgt, -4.5f, 4.5f);
            const f32 cmdSpdTgt  = std::hypot(m_cmdVTgt, m_cmdVyTgt);
            const f32 accelDriveRaw = std::clamp((cmdSpdTgt - spdXZ) * 2.2f, -6.0f, 6.0f);
            m_prevMoveYawRad = charYawRad;
            m_prevMoveVelXZ  = glm::vec2(velocity.x, velocity.z);
            m_hasPrevMoveYaw = true;
            const f32 aYaw = 1.0f - std::exp(-9.0f * safeDt);
            const f32 aAcc = 1.0f - std::exp(-8.0f * safeDt);
            m_yawRateSmooth  += (yawRateCmd    - m_yawRateSmooth)  * aYaw;
            m_accelFwdSmooth += (accelDriveRaw - m_accelFwdSmooth) * aAcc;
            const bool landing=m_wasAirborneAnim && !isSeatedOrAir && m_prevAirVelY<-.8f;
            const int foot=m_footContact.tick(tel.leftFootGrfN,tel.rightFootGrfN,safeDt,
                                               !isSeatedOrAir,spdXZ,landing);
            if(foot>=0 && (scene.activeShowcase()==ShowcaseSceneId::IslaVista || scene.activeShowcase()==ShowcaseSceneId::SimulatureForest)){
                const int joint=foot==0?m_lFootJoint:m_rFootJoint;
                const auto at=joint>=0 ? jointWorldPos(joint) : position;
                const auto hit=physics.raycast(scene,at+glm::vec3(0,.15f,0),glm::vec3(0,-1,0),.54f,true);
                if(hit.hit && hit.normal.y>.55f) {
                    unsigned material=0;
                    if(scene.activeShowcase()==ShowcaseSceneId::SimulatureForest){
                        f32 creekDist = 999.0f;
                        const f32 waterY = simulature_forest::creekWaterHeightWorld(hit.point.x, hit.point.z, creekDist);
                        if(creekDist < 3.4f && hit.point.y < waterY + 0.08f) {
                            material = 5; // Alpine stream water splash!
                        } else if(hit.entity!=INVALID_ENTITY && scene.registry().has<MeshRenderer>(hit.entity)) {
                            const auto mid=scene.registry().get<MeshRenderer>(hit.entity).materialId;
                            if(mid<scene.materials().size()){
                                const auto& surface=scene.materials()[mid].name;
                                if(surface.find("Timber")!=std::string::npos || surface.find("Bark")!=std::string::npos || surface.find("Deadwood")!=std::string::npos) material=1; // Wood bridge/logs
                                else if(surface.find("Granite")!=std::string::npos) material=7; // Granite boulders/gravel
                                else material=4; // Soft Sierra pine-duff & forest earth
                            }
                        } else {
                            material = 4;
                        }
                    } else if(hit.entity!=INVALID_ENTITY && scene.registry().has<MeshRenderer>(hit.entity)){
                        const auto mid=scene.registry().get<MeshRenderer>(hit.entity).materialId;
                        if(mid<scene.materials().size()){
                            const auto& mat=scene.materials()[mid].gpu;
                            const unsigned tag=(mat.gltfAuthored>>8u)&255u;
                            material=tag==12?1:mat.metallic>.6f?3:
                                     (tag==9 || tag==10 || tag==16 || tag==17)?2:0;
                            const auto& surface=scene.materials()[mid].name;
                            if(surface.find("sand")!=std::string::npos || surface.find("Sand")!=std::string::npos)material=4;
                            else if(surface.find("Rug")!=std::string::npos || surface.find("Carpet")!=std::string::npos)material=6;
                            else if(surface.find("gravel")!=std::string::npos || surface.find("Gravel")!=std::string::npos)material=7;
                            else if(!material && scene.runtimeRainIntensity()>.08f &&
                                    !physics.raycast(scene,hit.point+glm::vec3(0,.04f,0),glm::vec3(0,1,0),30.f,true).hit)material=5;
                        }
                    }
                    m_weaponAudio.playFootstep(material,landing?.25f-.055f*m_prevAirVelY:
                                                .09f+.053f*spdXZ,foot==0);
                }
            }
            if (tel.isAirborne) {
                m_prevAirVelY = std::min(m_prevAirVelY, velocity.y);
            } else {
                if (m_wasAirborneAnim && !tel.isKo && !tel.isGetup) {
                    const f32 impact = std::clamp((-m_prevAirVelY - 0.8f) * 0.012f, 0.0f, 0.048f);
                    m_landCompressVel += impact * 14.0f;
                }
                m_prevAirVelY = 0.0f;
            }
            m_wasAirborneAnim = tel.isAirborne;
            settleLanding(m_landCompress,m_landCompressVel,safeDt);
            if (!isSeatedOrAir && spdXZ > 0.30f) {
                // Sync gait phase smoothly to real skeleton foot stride differential so hip sway & 1P weapon bob stay 100% locked to planted foot!
                if (m_lFootJoint >= 0 && m_rFootJoint >= 0) {
                    const glm::vec3 lfW = jointWorldPos(m_lFootJoint);
                    const glm::vec3 rfW = jointWorldPos(m_rFootJoint);
                    const f32 dFwd = glm::dot(lfW - rfW, charFwdW);
                    const f32 dUp  = (lfW.y - rfW.y) * 2.4f;
                    if (std::hypot(dFwd, dUp) > 0.03f) {
                        const f32 measPhase = std::atan2(dUp, dFwd);
                        const f32 err = wrapAnglePi(measPhase - m_gaitPhase);
                        m_gaitPhase = wrapAnglePi(m_gaitPhase + err * (1.0f - std::exp(-16.0f * safeDt)));
                    }
                } else {
                    const f32 stepHz = std::clamp(1.35f + spdXZ * 0.42f, 1.4f, 3.2f);
                    m_gaitPhase = std::fmod(m_gaitPhase + glm::two_pi<f32>() * stepHz * safeDt, glm::two_pi<f32>());
                }
            }
            const bool isAimStance = (m_cmdWeapon.weaponType != cybr::motion::WeaponType::None) &&
                                     (m_cmdWeapon.stance == cybr::motion::WeaponStance::Ads);
            const bool allowKinetic = !isSeatedOrAir && !isAimStance &&
                                      (tact == cybr::motion::TacticalAction::None) &&
                                      (m_cmdTactical.coverMode == cybr::motion::CoverMode::None);
            const f32 armedAtten = (m_cmdWeapon.weaponType != cybr::motion::WeaponType::None) ? 0.35f : 1.0f;
            const f32 speedNorm = std::clamp((spdXZ - 0.35f) / 3.85f, 0.0f, 1.0f);
            const f32 tgtBank   = allowKinetic
                ? std::clamp(-m_yawRateSmooth * std::min(spdXZ, 4.4f) * 0.022f, -glm::radians(7.2f), glm::radians(7.2f)) * armedAtten
                : 0.0f;
            // Hard-stop braking knee sink (absorbs sprint->stop momentum visibly!) + start-push lunge!
            m_stopBrakeCooldown = std::max(0.0f, m_stopBrakeCooldown - safeDt);
            if (allowKinetic && m_accelFwdSmooth < -1.8f && spdXZ > 0.95f && cmdSpdTgt < 0.25f && m_stopBrakeCooldown <= 0.0f) {
                m_landCompressVel += std::clamp(spdXZ * 0.0055f, 0.008f, 0.022f) * 14.0f;
                m_stopBrakeCooldown = 0.32f;
            }
            const f32 sprintDrive = smooth01(2.2f, 4.3f, spdXZ) * glm::radians(4.4f);
            const f32 startPush   = (cmdSpdTgt > 0.8f && m_accelFwdSmooth > 0.8f)
                ? std::clamp((m_accelFwdSmooth - 0.8f) * 0.015f, 0.0f, glm::radians(4.8f)) : 0.0f;
            const f32 accelDrive  = std::clamp(m_accelFwdSmooth * 0.012f, -glm::radians(4.2f), glm::radians(4.6f)) * std::max(speedNorm, 0.35f);
            const f32 idleBreath  = (1.0f - speedNorm) * std::sin(m_secondary.breathPhase()) * glm::radians(0.65f);
            const f32 tgtPitch    = allowKinetic ? ((sprintDrive + accelDrive + startPush) * armedAtten + idleBreath) : 0.0f;
            // Sequential turn lead: Eyes -> Head -> Neck -> Shoulders lead naturally into turns!
            const f32 tgtTurnLead = allowKinetic
                ? std::clamp(m_yawRateSmooth * 0.055f, -glm::radians(16.0f), glm::radians(16.0f)) * armedAtten : 0.0f;
            const f32 aPosture = 1.0f - std::exp(-11.0f * safeDt);
            m_bankRollSmooth    += (tgtBank     - m_bankRollSmooth)    * aPosture;
            m_drivePitchSmooth  += (tgtPitch    - m_drivePitchSmooth)  * aPosture;
            m_turnLeadYawSmooth += (tgtTurnLead - m_turnLeadYawSmooth) * aPosture;
            if (allowKinetic && (std::abs(m_bankRollSmooth) > 1e-4f || std::abs(m_drivePitchSmooth) > 1e-4f ||
                                 std::abs(m_turnLeadYawSmooth) > 1e-4f || m_landCompress > 1e-4f)) {
                const glm::mat3 invRoot3 = glm::mat3(glm::inverse(charRootM));
                const glm::vec3 fwdC = glm::normalize(invRoot3 * charFwdW);
                const glm::vec3 rgtC = glm::normalize(invRoot3 * charRightW);
                const glm::vec3 upC  = glm::normalize(invRoot3 * upRef);
                auto applyJointTwist = [&](i32 ji, f32 rollRad, f32 pitchRad, f32 yawRad) {
                    if (ji < 0 || static_cast<std::size_t>(ji) >= skel.joints.size()) return;
                    if (std::abs(rollRad) < 1e-5f && std::abs(pitchRad) < 1e-5f && std::abs(yawRad) < 1e-5f) return;
                    const glm::quat dq = glm::angleAxis(yawRad, upC) * glm::angleAxis(rollRad, fwdC) * glm::angleAxis(-pitchRad, rgtC);
                    const i32 par = skel.joints[static_cast<std::size_t>(ji)].parentIndex;
                    const glm::quat qCur = glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(ji)].worldMatrix)));
                    const glm::quat qPar = (par >= 0)
                        ? glm::normalize(glm::quat_cast(orthonormalMat3(skel.joints[static_cast<std::size_t>(par)].worldMatrix)))
                        : glm::quat(1.0f, 0.0f, 0.0f, 0.0f);
                    skel.joints[static_cast<std::size_t>(ji)].localRotation =
                        glm::normalize(glm::inverse(qPar) * glm::normalize(dq * qCur));
                    skel.updateWorldFromLocalPose();
                };
                if (m_spineJoint  >= 0) applyJointTwist(m_spineJoint,  m_bankRollSmooth * 0.36f, m_drivePitchSmooth * 0.38f, m_turnLeadYawSmooth * 0.14f);
                if (m_spine1Joint >= 0) applyJointTwist(m_spine1Joint, m_bankRollSmooth * 0.34f, m_drivePitchSmooth * 0.34f, m_turnLeadYawSmooth * 0.18f);
                if (m_spine2Joint >= 0) applyJointTwist(m_spine2Joint, m_bankRollSmooth * 0.30f, m_drivePitchSmooth * 0.28f, m_turnLeadYawSmooth * 0.24f);
                if (m_neckJoint   >= 0) applyJointTwist(m_neckJoint,  -m_bankRollSmooth * 0.35f, -m_drivePitchSmooth * 0.30f, m_turnLeadYawSmooth * 0.34f);
                if (m_headJoint   >= 0) applyJointTwist(m_headJoint,  -m_bankRollSmooth * 0.30f, -m_drivePitchSmooth * 0.25f, m_turnLeadYawSmooth * 0.45f);
                if (m_landCompress > 0.0008f && m_hipsJoint >= 0 && static_cast<std::size_t>(m_hipsJoint) < skel.joints.size()) {
                    const i32 par = skel.joints[static_cast<std::size_t>(m_hipsJoint)].parentIndex;
                    const glm::mat4 parW = (par >= 0) ? (charRootM * skel.joints[static_cast<std::size_t>(par)].worldMatrix) : charRootM;
                    const glm::vec3 pelW = glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(m_hipsJoint)].worldMatrix[3]);
                    skel.joints[static_cast<std::size_t>(m_hipsJoint)].localTranslation =
                        glm::vec3(glm::inverse(parW) * glm::vec4(pelW - glm::vec3(0.0f, m_landCompress, 0.0f), 1.0f));
                    skel.updateWorldFromLocalPose();
                }
            }
        }

        // 3B-POST1: Post-Retarget 2-Bone Leg Floor-Lock IK + Foot-Roll + Curb Step-Up Anticipation!
        if (!isSeatedOrAir) {
            solveTwoBoneLegFloorIK(skel, charRootM, lFlY, rFlY, charFwdW, &physics, &scene, tel.speed, m_gaitPhase, safeDt);
        }

        // Only exempt genuine downward Newtonian free-fall (skydeck plunge, vy < -4.2 m/s) from pelvis vertical continuity clamp!
        const bool isTrueFreeFall = tel.isAirborne && (velocity.y < -4.2f) &&
            tel.parkourMode != "mantle" && tel.parkourMode != "roll" && tel.parkourMode != "vault" && tel.parkourMode != "ladder" &&
            tact != cybr::motion::TacticalAction::LedgeHangMantle &&
            tact != cybr::motion::TacticalAction::ZiplineRide &&
            tact != cybr::motion::TacticalAction::RopeSwing &&
            tact != cybr::motion::TacticalAction::WallRunLeft &&
            tact != cybr::motion::TacticalAction::WallRunRight;

        // Track pre-inertializer pelvis Y and chest so post-inertializer floor lift respects the combined 1-frame pelvis budget!
        const bool hadPrevPelvisForBudget = m_hasPrevInertPelvis && !tel.isKo;
        const f32  prevPelvisYForBudget   = m_prevInertPelvisLocal.y;
        const glm::vec3 chestPreInert = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
        // 3B-POST2: Universal Post-Retarget Cubic Inertializer & Biomechanical Continuity Guard (eliminates ALL state-switch pops!)
        applyUniversalSkeletonInertializer(skel, charRootM, stateLabel(), tel.isKo, isTrueFreeFall, safeDt);

        // 3B-POST3: Post-inertializer curb/step floor lock + smooth arm self-clipping guard (guarantees 0.0 mm Foot-vs-Floor & 0.0 mm Self-Clip while preserving 0 Joint-Snap!)
        if (!isSeatedOrAir) {
            auto clampPostLegRot = [&](f32 maxLegDeg) {
                const f32 maxRad = glm::radians(maxLegDeg);
                for (const auto& sl : m_inertJoints) {
                    if (sl.hasPrev && (sl.index == m_lUpLegJoint || sl.index == m_lLegJoint || sl.index == m_lFootJoint ||
                                       sl.index == m_rUpLegJoint || sl.index == m_rLegJoint || sl.index == m_rFootJoint)) {
                        glm::quat qNow = glm::normalize(skel.joints[static_cast<std::size_t>(sl.index)].localRotation);
                        if (glm::dot(sl.prevRot, qNow) < 0.0f) qNow = -qNow;
                        const f32 ang = 2.0f * std::acos(std::clamp(glm::dot(sl.prevRot, qNow), -1.0f, 1.0f));
                        if (ang > maxRad && ang > 1e-4f) {
                            skel.joints[static_cast<std::size_t>(sl.index)].localRotation =
                                glm::normalize(glm::slerp(sl.prevRot, qNow, maxRad / ang));
                        }
                    }
                }
                skel.updateWorldFromLocalPose();
            };
            solveTwoBoneLegFloorIK(skel, charRootM, lFlY, rFlY, charFwdW);
            clampPostLegRot(std::clamp(1200.f*safeDt,1.f,35.f));
            // Final world-Y floor lift guard respecting combined 1-frame Pelvis-Snap budget (<= 112 mm -> 0 non-freefall Pelvis-Snap & 0.0 mm Foot-vs-Floor!)
            if (m_hipsJoint >= 0 && m_lFootJoint >= 0 && m_rFootJoint >= 0) {
                auto jW2 = [&](i32 idx) -> glm::vec3 {
                    return glm::vec3(charRootM * skel.joints[static_cast<std::size_t>(idx)].worldMatrix * glm::vec4(0.0f, 0.0f, 0.0f, 1.0f));
                };
                auto computeRemSink = [&]() -> f32 {
                    f32 minLY = jW2(m_lFootJoint).y - 0.028f;
                    if (m_lToeJoint >= 0) minLY = std::min(minLY, jW2(m_lToeJoint).y - 0.028f);
                    f32 minRY = jW2(m_rFootJoint).y - 0.028f;
                    if (m_rToeJoint >= 0) minRY = std::min(minRY, jW2(m_rToeJoint).y - 0.028f);
                    return std::max((lFlY + 0.004f) - minLY, (rFlY + 0.004f) - minRY);
                };
                const f32 remS = computeRemSink();
                if (remS > 0.0005f) {
                    const i32 par = skel.joints[static_cast<std::size_t>(m_hipsJoint)].parentIndex;
                    const glm::mat4 parW = (par >= 0) ? (charRootM * skel.joints[static_cast<std::size_t>(par)].worldMatrix) : charRootM;
                    const glm::vec3 curW = jW2(m_hipsJoint);
                    const f32 usedY = hadPrevPelvisForBudget ? (curW.y - prevPelvisYForBudget) : 0.0f;
                    const f32 budgetY = hadPrevPelvisForBudget ? std::max(0.0f, 0.112f - usedY) : 0.12f;
                    const f32 liftY = std::min(remS, budgetY);
                    if (liftY > 0.0005f) {
                        skel.joints[static_cast<std::size_t>(m_hipsJoint)].localTranslation =
                            glm::vec3(glm::inverse(parW) * glm::vec4(curW + glm::vec3(0.0f, liftY, 0.0f), 1.0f));
                        skel.updateWorldFromLocalPose();
                    }
                    // If pelvis budget capped liftY, absorb any residual sink cleanly in knee bend + fallback lift so Foot-vs-Floor stays 0.0 mm!
                    if (remS - liftY > 0.001f) {
                        solveTwoBoneLegFloorIK(skel, charRootM, lFlY, rFlY, charFwdW);
                        clampPostLegRot(34.0f);
                        const f32 remS2 = computeRemSink();
                        if (remS2 > 0.0005f) {
                            const glm::vec3 curW2 = jW2(m_hipsJoint);
                            skel.joints[static_cast<std::size_t>(m_hipsJoint)].localTranslation =
                                glm::vec3(glm::inverse(parW) * glm::vec4(curW2 + glm::vec3(0.0f, std::min(remS2, 0.26f), 0.0f), 1.0f));
                            skel.updateWorldFromLocalPose();
                        }
                    }
                }
                m_prevInertPelvisLocal = jW2(m_hipsJoint);
            }
        }
        // Post-inertializer self-clipping depenetration pass (fixes residual torso/thigh graze while honoring tight 20/22 deg caps -> ZERO 55-deg forearm whips!)
        if (!tel.isKo) {
            const bool isRollLoose = (tel.parkourMode == "roll");
            const glm::vec3 chestC2 = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f));
            for (int p2 = 0; p2 < 8; ++p2) {
                m_colDebug.rig.updateFromSkeleton(skel, charRootM, m_charAnthro);
                bool moved2 = false;
                auto depenPostArm = [&](bool isLeft, bool locked, i32 iArm, i32 iFore, i32 iHand, i32 iMid, const glm::vec3& fallbackP) {
                    const glm::vec3 pushRaw = m_colDebug.computeArmSelfDepenetration(isLeft, !locked, tel.isGetup ? 0.014f : 0.008f);
                    const f32 pLen = glm::length(pushRaw);
                    if (pLen <= 0.002f) return false;
                    const glm::vec3 push = (pLen > 0.065f) ? (pushRaw * (0.065f / pLen)) : pushRaw;
                    const glm::vec3 curP = palmWorld(iHand, iMid, fallbackP);
                    glm::vec3 outElb = (iFore >= 0) ? (jointWorldPos(iFore) - chestC2) : (isLeft ? -charRightW : charRightW);
                    if (glm::length(outElb) < 0.05f) outElb = isLeft ? -charRightW : charRightW;
                    const glm::vec3 tgtP = (locked && !isRollLoose) ? curP : curP+push;
                    const glm::vec3 poleO = (pLen > 0.025f)
                        ? glm::normalize(glm::normalize(push) * 0.85f + (isLeft ? -charRightW : charRightW) * 0.15f)
                        : glm::normalize(glm::normalize(outElb) * 0.45f + glm::normalize(push) * 0.55f);
                    const glm::quat qA0 = skel.joints[static_cast<std::size_t>(iArm)].localRotation;
                    const glm::quat qF0 = skel.joints[static_cast<std::size_t>(iFore)].localRotation;
                    solveTwoBoneArmIK(skel, charRootM, iArm, iFore, iHand, iMid, tgtP, poleO, nullptr);
                    // Strictly respect tight biomechanical angular cap against PREVIOUS FRAME's final rotation -> 0 Shoulder-Whip & 0 55-deg ForeArm snaps!
                    auto clampToPrevFrame = [&](i32 ji, const glm::quat& fallbackQ, f32 maxRad) {
                        glm::quat qRef = fallbackQ;
                        for (const auto& sl : m_inertJoints) {
                            if (sl.index == ji && sl.hasPrev) { qRef = sl.prevRot; break; }
                        }
                        glm::quat qNow = glm::normalize(skel.joints[static_cast<std::size_t>(ji)].localRotation);
                        if (glm::dot(qRef, qNow) < 0.0f) qNow = -qNow;
                        const f32 ang = 2.0f * std::acos(std::clamp(glm::dot(qRef, qNow), -1.0f, 1.0f));
                        if (ang > maxRad && ang > 1e-4f) {
                            qNow = glm::normalize(glm::slerp(qRef, qNow, maxRad / ang));
                            skel.joints[static_cast<std::size_t>(ji)].localRotation = qNow;
                        }
                    };
                    clampToPrevFrame(iArm,  qA0, glm::radians(20.0f));
                    clampToPrevFrame(iFore, qF0, glm::radians(22.0f));
                    skel.updateWorldFromLocalPose();
                    return true;
                };
                if (depenPostArm(true,  lArmLocked, m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, lPalmW)) moved2 = true;
                if (depenPostArm(false, rArmLocked, m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, rPalmW)) moved2 = true;
                if (!moved2) break;
            }
        }
        // Authoritative 0.000 mm 1st-Person Real Hands & Forearms Lock onto Camera-Locked Firearm (runs post-inertializer -> ZERO mouse-flick lag,
        // and BEFORE committing m_inertJoints history so 1P -> 3P OTS transitions start seamlessly from the rifle grip with ZERO arm drop!)
        if (fpHandsTargetValid && fpHandsMetrics != nullptr && m_rArmJoint >= 0 && m_lArmJoint >= 0) {
            const glm::vec3 wx = glm::normalize(glm::vec3(fpHandsWepM[0]));
            const glm::vec3 wy = glm::normalize(glm::vec3(fpHandsWepM[1]));
            const glm::vec3 wz = glm::normalize(glm::vec3(fpHandsWepM[2]));
            const glm::vec3 rGripW = glm::vec3(fpHandsWepM * glm::vec4(fpHandsMetrics->rightPalmLocal(m_charAnthro), 1.0f));
            glm::vec3 lGripW = fpHandsPistol
                ? glm::vec3(fpHandsWepM * glm::vec4(fpHandsMetrics->leftPistolSupportPalmLocal(m_charAnthro), 1.0f))
                : glm::vec3(fpHandsWepM * glm::vec4(fpHandsMetrics->leftForegripPalmLocal(m_charAnthro), 1.0f));
            if (fpHandsReloading && !fpHandsPistol && fpHandsActU >= 0.16f && fpHandsActU <= 0.78f) {
                // Left hand reaches smoothly to magwell and rides the magazine down & back in!
                const f32 wMag = smooth01(0.16f, 0.28f, fpHandsActU) * (1.0f - smooth01(0.68f, 0.78f, fpHandsActU));
                const glm::vec3 magHoldW = glm::vec3(fpHandsMagM * glm::vec4(fpHandsMetrics->leftMagPalmLocal(m_charAnthro), 1.0f));
                lGripW = glm::mix(lGripW, magHoldW, wMag);
            }
            // Match outward-downward anatomical elbow poles identically to 3P OTS so forearms never fold inward!
            const glm::vec3 rPoleW = glm::normalize(camRgtW * 0.84f - camUpW * 0.48f - camFwdW * 0.22f);
            const glm::vec3 lPoleW = glm::normalize(-camRgtW * 0.65f - camUpW * 0.72f - camFwdW * 0.20f);
            const glm::vec3 rFingW = glm::normalize(wx * 0.86f - wy * 0.50f);
            const glm::vec3 rNormW = -wz;
            glm::vec3 lNormW = fpHandsPistol
                ? glm::normalize(wz * 0.94f + wy * 0.24f - wx * 0.24f)
                : glm::normalize(wy * 0.70f + wz * 0.55f - wx * 0.45f);
            glm::vec3 lFingW = fpHandsPistol
                ? glm::normalize(glm::cross(lNormW, -glm::normalize(wx * 0.85f + wy * 0.52f)))
                : glm::normalize(wz * 0.78f + wx * 0.52f - wy * 0.34f);
            if (fpHandsReloading) {
                if (fpHandsPistol && fpHandsActU >= 0.16f && fpHandsActU <= 0.74f) {
                    const f32 wMag = smooth01(0.16f, 0.28f, fpHandsActU) * (1.0f - smooth01(0.66f, 0.76f, fpHandsActU));
                    const f32 dropOff = (fpHandsActU < 0.44f) ? smooth01(0.16f, 0.42f, fpHandsActU) * 0.24f
                                                              : (1.0f - smooth01(0.48f, 0.72f, fpHandsActU)) * 0.24f;
                    const glm::vec3 pMagOriginW = glm::vec3(fpHandsWepM * glm::vec4(-0.31f * dropOff, -0.95f * dropOff, 0.0f, 1.0f));
                    const glm::vec3 magBaseW = pMagOriginW + wx * (fpHandsMetrics->gripAabb.center().x) + wy * (fpHandsMetrics->gripAabb.min.y - 0.02f);
                    lGripW = glm::mix(lGripW, magBaseW, wMag);
                    lNormW = glm::normalize(glm::mix(lNormW, wy * 0.75f + wz * 0.65f, wMag));
                }
            }
            applyClaviclePreReach(skel, charRootM, false, rGripW, 0.24f);
            applyClaviclePreReach(skel, charRootM, true,  lGripW, 0.28f);
            solveTwoBoneArmIK(skel, charRootM, m_rArmJoint, m_rForeJoint, m_rHandJoint, m_rMidJoint, rGripW, rPoleW, &rFingW);
            alignHandAndForearmTwist(skel, charRootM, m_rArmJoint, m_rForeJoint, m_rHandJoint, rFingW, rNormW);
            solveTwoBoneArmIK(skel, charRootM, m_lArmJoint, m_lForeJoint, m_lHandJoint, m_lMidJoint, lGripW, lPoleW, &lFingW);
            alignHandAndForearmTwist(skel, charRootM, m_lArmJoint, m_lForeJoint, m_lHandJoint, lFingW, lNormW);
            if (fpHandsMetrics->gripAabb.valid) {
                const glm::vec3 trigW = glm::vec3(fpHandsWepM * glm::vec4(fpHandsMetrics->triggerAabb.center(), 1.0f));
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, false, fpHandsWepM,
                                        fpHandsMetrics->gripAabb, FingerGraspStyle::WrapGrip,
                                        fpHandsMetrics->triggerAabb.valid ? &trigW : nullptr, m_triggerPullSmooth);
            } else {
                applyProceduralHandFingers(skel, false, HandFingerPreset::PistolGrip, m_triggerPullSmooth);
            }
            if (fpHandsReloading && fpHandsMetrics->magAabb.valid && fpHandsActU >= 0.18f && fpHandsActU <= 0.76f) {
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, fpHandsMagM,
                                        fpHandsMetrics->magAabb, FingerGraspStyle::MagBeerCan);
            } else if (!fpHandsPistol && fpHandsMetrics->foregripAabb.valid) {
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, fpHandsWepM,
                                        fpHandsMetrics->foregripAabb, FingerGraspStyle::ThumbForward);
            } else if (fpHandsPistol && fpHandsMetrics->gripAabb.valid) {
                solveFingersToTargetObb(skel, charRootM, m_charAnthro, true, fpHandsWepM,
                                        fpHandsMetrics->gripAabb, FingerGraspStyle::ThumbForward,
                                        nullptr, 0.0f, m_charAnthro.fingerRadius[1][2] * 1.15f);
            } else {
                applyProceduralHandFingers(skel, true, fpHandsPistol ? HandFingerPreset::SupportWrap : HandFingerPreset::ForegripWrap, 0.0f);
            }
            skel.updateWorldFromLocalPose();
        }

        // Commit final frame local rotations to inertializer history (ONLY here, once per frame, after ALL 1P & 3P IK & depenetration!)
        for (auto& sl : m_inertJoints) {
            if (sl.index >= 0 && static_cast<std::size_t>(sl.index) < skel.joints.size()) {
                sl.prevRot = glm::normalize(skel.joints[static_cast<std::size_t>(sl.index)].localRotation);
                sl.hasPrev = true;
            }
        }

        // Re-sync live body capsules after inertializer + floor IK, and ensure held/slung weapons stay 0.0 mm clear of body & world & anchored!
        m_colDebug.rig.updateFromSkeleton(skel, charRootM, m_charAnthro);
        const glm::vec3 chestFinal = m_colDebug.rig.caps[CAP_CHEST].valid
            ? 0.5f * (m_colDebug.rig.caps[CAP_CHEST].a + m_colDebug.rig.caps[CAP_CHEST].b)
            : ((m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : (position + glm::vec3(0.0f, 1.24f, 0.0f)));
        const glm::vec3 chestPostInert = (m_spine2Joint >= 0) ? jointWorldPos(m_spine2Joint) : chestPreInert;
        const glm::vec3 chestInertDelta = chestPostInert - chestPreInert;
        const glm::vec3 rPalmFinalW = palmWorld(m_rHandJoint, m_rMidJoint, rPalmW);
        const glm::vec3 rShFinalW   = (m_rArmJoint >= 0) ? jointWorldPos(m_rArmJoint) : (position + glm::vec3(0.0f, 1.38f, 0.0f));
        if (hasAuditRifle && (auditLongIsShotgun ? !scene.actionShotgunProp().entries.empty() : !scene.actionRifleProp().entries.empty())) {
            const FirearmMetrics& longAuditM = auditLongIsShotgun ? m_shotgunMetrics : m_rifleMetrics;
            const char* longTag = auditLongIsShotgun ? "M4" : "MK18";
            const glm::mat4 preRifleM = auditRifleM;
            const bool isRollRifleActive = (tel.parkourMode == "roll" || m_rollRifleBlend > 0.04f);
            if (auditRifleInHand && isRollRifleActive) {
                // During CombatDodgeRoll & its inertialized rise-out: lock long gun directly onto FINAL post-inertializer right hand!
                const f32 handDrop = rShFinalW.y - rPalmFinalW.y;
                const f32 lowCarryW = std::max(m_rollRifleBlend, smooth01(0.08f, 0.28f, handDrop));
                if (lowCarryW > 0.01f) {
                    const glm::vec3 safeRollX = glm::normalize(charFwdW * 0.56f + charRightW * 0.80f + upRef * 0.22f);
                    const glm::mat4 lowM = weapon_rig::buildBasisFromAim(safeRollX, upRef, glm::vec3(0.0f));
                    auditRifleM = safeNlerpMat3(auditRifleM, lowM, std::clamp(lowCarryW, 0.0f, 1.0f));
                }
                const glm::vec3 newGripW = glm::vec3(auditRifleM * glm::vec4(auditRifleGripLoc, 1.0f));
                auditRifleM[3] += glm::vec4(rPalmFinalW - newGripW, 0.0f);
                const f32 floorY = m_ragdoll->lastFloorY();
                if (auditRifleM[3].y < floorY + 0.16f) auditRifleM[3].y = floorY + 0.16f;
                m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.009f);
                if (!weapon_rig::isBarrelWorldClear(scene, physics, auditRifleM, longAuditM, 0.018f)) {
                    for (int wStep = 0; wStep < 8 && !weapon_rig::isBarrelWorldClear(scene, physics, auditRifleM, longAuditM, 0.018f); ++wStep) {
                        auditRifleM[3] += glm::vec4(upRef * 0.032f - charFwdW * 0.015f, 0.0f);
                        m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.009f);
                    }
                }
            } else {
                if (auditRifleSlung && !isDrawCarbine && !isHolsterCarbine) {
                    auditRifleM = computeBackSlingM();
                } else {
                    auditRifleM[3] += glm::vec4(chestInertDelta, 0.0f);
                }
                m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.010f);
                if (!weapon_rig::isBarrelWorldClear(scene, physics, auditRifleM, longAuditM, 0.018f)) {
                    for (int wStep = 0; wStep < 5 && !weapon_rig::isBarrelWorldClear(scene, physics, auditRifleM, longAuditM, 0.018f); ++wStep) {
                        auditRifleM[3] += glm::vec4(upRef * 0.028f - charFwdW * 0.020f, 0.0f);
                        m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.009f);
                    }
                }
            }
            if (!auditRifleSlung || isDrawCarbine || isHolsterCarbine) {
                glm::quat qCur = glm::normalize(glm::quat_cast(glm::mat3(auditRifleM)));
                if (g_snapState.hasRifleRotPrev) {
                    glm::quat qPrev = g_snapState.rifleRotPrev;
                    if (glm::dot(qPrev, qCur) < 0.0f) qCur = -qCur;
                    const f32 angR = 2.0f * std::acos(std::clamp(glm::dot(qPrev, qCur), -1.0f, 1.0f));
                    const f32 maxR = glm::radians(21.0f);
                    if (angR > maxR && angR > 1e-4f) {
                        const glm::vec3 gripPivotW = glm::vec3(auditRifleM * glm::vec4(auditRifleGripLoc, 1.0f));
                        qCur = glm::normalize(glm::slerp(qPrev, qCur, maxR / angR));
                        auditRifleM = glm::mat4_cast(qCur);
                        auditRifleM[3] = glm::vec4(gripPivotW - glm::mat3(auditRifleM) * auditRifleGripLoc, 1.0f);
                        m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.008f);
                    }
                }
                if (g_snapState.hasRifleRelPrev) {
                    const glm::vec3 curRel = glm::vec3(auditRifleM[3]) - chestFinal;
                    glm::vec3 dpRel = curRel - g_snapState.rifleRelPrev;
                    if (g_snapState.hasRifleRelVelPrev) {
                        const glm::vec3 dvRel = dpRel - g_snapState.rifleRelVelPrev;
                        const f32 dvLen = glm::length(dvRel);
                        const f32 maxRelJerk = isRollRifleActive ? 0.072f : 0.055f;
                        if (dvLen > maxRelJerk && dvLen > 1e-4f) {
                            dpRel = g_snapState.rifleRelVelPrev + dvRel * (maxRelJerk / dvLen);
                        }
                    }
                    const f32 dpLen = glm::length(dpRel);
                    const f32 maxRelStep = isRollRifleActive ? 0.115f : 0.095f;
                    if (dpLen > maxRelStep && dpLen > 1e-4f) {
                        dpRel *= (maxRelStep / dpLen);
                    }
                    glm::vec3 newPosW = chestFinal + g_snapState.rifleRelPrev + dpRel;
                    // Tether rifle grip cleanly to right palm in ALL 3P states (fixes hand detachment during turns/landings/wall pushes!)
                    if (auditRifleInHand) {
                        const glm::vec3 gripNowW = newPosW + glm::mat3(auditRifleM) * auditRifleGripLoc;
                        const glm::vec3 gErr = gripNowW - rPalmFinalW;
                        const f32 gLen = glm::length(gErr);
                        const f32 maxDrift = isRollRifleActive ? 0.075f : 0.018f;
                        if (gLen > maxDrift) {
                            newPosW -= gErr * ((gLen - maxDrift) / gLen);
                        }
                    }
                    auditRifleM[3] = glm::vec4(newPosW, 1.0f);
                    m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.008f);
                    if (!weapon_rig::isBarrelWorldClear(scene, physics, auditRifleM, longAuditM, 0.016f)) {
                        for (int wStep = 0; wStep < 4 && !weapon_rig::isBarrelWorldClear(scene, physics, auditRifleM, longAuditM, 0.016f); ++wStep) {
                            auditRifleM[3] += glm::vec4(upRef * 0.025f - charFwdW * 0.015f, 0.0f);
                            m_colDebug.depenetrateWeaponFromBody(auditRifleM, longAuditM, longTag, auditRifleHasMag, auditRifleMask, 0.008f);
                        }
                    }
                }
                const glm::vec3 finalRel = glm::vec3(auditRifleM[3]) - chestFinal;
                if (g_snapState.hasRifleRelPrev) {
                    g_snapState.rifleRelVelPrev = finalRel - g_snapState.rifleRelPrev;
                    g_snapState.hasRifleRelVelPrev = true;
                }
                g_snapState.rifleRelPrev = finalRel;
                g_snapState.hasRifleRelPrev = true;
                g_snapState.rifleRotPrev = glm::normalize(glm::quat_cast(glm::mat3(auditRifleM)));
                g_snapState.hasRifleRotPrev = true;
            } else {
                const glm::vec3 finalRel = glm::vec3(auditRifleM[3]) - chestFinal;
                g_snapState.rifleRelPrev = finalRel;
                g_snapState.hasRifleRelPrev = true;
                g_snapState.hasRifleRelVelPrev = false;
                g_snapState.rifleRotPrev = glm::normalize(glm::quat_cast(glm::mat3(auditRifleM)));
                g_snapState.hasRifleRotPrev = true;
            }
            m_prevBakedRifleRel = glm::vec3(auditRifleM[3]) - chestFinal;
            m_hasPrevBakedRifleRel = true;
            if (auditLongIsShotgun) {
                scene.setDynamicPropTransform(scene.actionShotgunProp(), auditRifleM, true, m_shotgunWasVisible);
                m_shotgunWasVisible = true;
            } else {
                scene.setDynamicPropTransform(scene.actionRifleProp(), auditRifleM, true, m_rifleWasVisible);
                updateRifleMechanicalSubparts(auditRifleM, true, m_rifleWasVisible);
                if (!scene.actionRifleMagProp().entries.empty()) {
                    glm::mat4 magFinalM = auditRifleIsReloading
                        ? (auditRifleM * glm::inverse(preRifleM) * auditRifleMagM)
                        : auditRifleM;
                    scene.setDynamicPropTransform(scene.actionRifleMagProp(), magFinalM, true, m_rifleWasVisible);
                }
                m_rifleWasVisible = true;
            }
        } else {
            m_hasPrevBakedRifleRel = false;
            g_snapState.hasRifleRotPrev = false;
            g_snapState.hasRifleRelPrev = false;
            g_snapState.hasRifleRelVelPrev = false;
        }
        if (hasAuditPistol && !scene.actionPistolProp().entries.empty()) {
            m_colDebug.depenetrateWeaponFromBody(auditPistolM, m_pistolMetrics, "2011", false, auditPistolMask, 0.008f);
            // Only apply chest-relative continuity clamp when pistol is IN HAND (holstered pistol rides rigidly on R_Thigh during 360 rolls!)
            const bool pistolInHandNow = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol || m_cmdPistolMode == 2 || m_cmdPistolMode == 3)
                                      && !tel.isKo && !tel.isGetup;
            if (pistolInHandNow && g_snapState.hasPistolRelPrev) {
                const glm::vec3 curP = glm::vec3(auditPistolM[3]) - chestFinal;
                glm::vec3 dP = curP - g_snapState.pistolRelPrev;
                if (g_snapState.hasPistolRelVelPrev) {
                    const glm::vec3 dvP = dP - g_snapState.pistolRelVelPrev;
                    const f32 dvLen = glm::length(dvP);
                    if (dvLen > 0.055f && dvLen > 1e-4f) {
                        dP = g_snapState.pistolRelVelPrev + dvP * (0.055f / dvLen);
                    }
                }
                const f32 dLen = glm::length(dP);
                if (dLen > 0.095f && dLen > 1e-4f) {
                    dP *= (0.095f / dLen);
                }
                auditPistolM[3] = glm::vec4(chestFinal + g_snapState.pistolRelPrev + dP, 1.0f);
                m_colDebug.depenetrateWeaponFromBody(auditPistolM, m_pistolMetrics, "2011", false, auditPistolMask, 0.008f);
            }
            const glm::vec3 finalPRel = glm::vec3(auditPistolM[3]) - chestFinal;
            if (pistolInHandNow && g_snapState.hasPistolRelPrev) {
                g_snapState.pistolRelVelPrev = finalPRel - g_snapState.pistolRelPrev;
                g_snapState.hasPistolRelVelPrev = true;
            } else {
                g_snapState.hasPistolRelVelPrev = false;
            }
            g_snapState.pistolRelPrev = finalPRel;
            g_snapState.hasPistolRelPrev = pistolInHandNow;
            m_prevBakedPistolRel = finalPRel;
            m_hasPrevBakedPistolRel = pistolInHandNow;
            scene.setDynamicPropTransform(scene.actionPistolProp(), auditPistolM, true, m_pistolWasVisible);
            updatePistolMechanicalSubparts(auditPistolM, true, m_pistolWasVisible, auditPistolIsReloading, auditPistolActU);
            m_pistolWasVisible = true;
        } else {
            m_hasPrevBakedPistolRel = false;
            g_snapState.hasPistolRelPrev = false;
            g_snapState.hasPistolRelVelPrev = false;
        }

        // Bake our single-pass post-retarget 2-bone arm IK + Leg Floor IK + Inertializer + 30-bone fingers + Eye Gaze for GPU skinning!
        scene.markCharacterSkeletonDirty(skeletonId);

        // 3C. EVERY-FRAME QUANTITATIVE COLLISION & JOINT-CONTINUITY AUDIT (Pure Read-Only Verification on Final Baked Pose!)
        m_colDebug.auditSkeletonJointContinuity(skel, stateLabel(), tel.isKo);

        // Pillar #4: Unified Coastal Ocean Breeze Hair XPBD + Shirt Cloth + Inverted-Stunt Zero-Clip Guards!
        const bool isInvertedStuntNow =
            (tel.parkourMode == "roll") ||
            (tact == cybr::motion::TacticalAction::AcroBackFlip) ||
            (tact == cybr::motion::TacticalAction::AcroFrontFlip) ||
            (tact == cybr::motion::TacticalAction::AcroSideCartwheel) ||
            (tact == cybr::motion::TacticalAction::RopeSwing);
        const glm::vec3 oceanWindW = (scene.activeShowcase() == ShowcaseSceneId::IslaVista)
            ? isla_vista::sampleWindVelocity(headWorldPos, m_ropeSimTime)
            : glm::vec3(0.0f);
        m_secondary.stepHairXPBD(scene, skel, charRootM, m_colDebug.rig, safeDt, oceanWindW, velocity, m_ropeSimTime, isInvertedStuntNow);
        scene.secondaryClothParams() = m_secondary.stepShirtCloth(position, velocity, charYawRad, tel.speed, safeDt, oceanWindW, m_ropeSimTime, isInvertedStuntNow, &m_colDebug.rig, &charRootM);
        const FirearmMetrics& longAuditMetrics = auditLongIsShotgun ? m_shotgunMetrics : m_rifleMetrics;
        m_colDebug.auditFrame(
            scene, physics, lFlY, rFlY, stateLabel(),
            hasAuditRifle  ? &auditRifleM  : nullptr, &longAuditMetrics, auditRifleHasMag, auditRifleMask,
            hasAuditPistol ? &auditPistolM : nullptr, &m_pistolMetrics, auditPistolMask,
            isSeatedOrAir);
    } else if (headlessPhysics) {
        // Headless-physics fast quantitative audit directly from cybr::motion 19-body world pose!
        const auto& bpSnap = m_ragdoll->session().latestBodyPose();
        m_colDebug.rig.updateFromBodyPose(bpSnap, m_charAnthro);
        const f32 lFlY = bpSnap.valid ? bpSnap.leftGroundY  : m_ragdoll->lastFloorY();
        const f32 rFlY = bpSnap.valid ? bpSnap.rightGroundY : m_ragdoll->lastFloorY();
        const bool isSeatedOrAir = tel.isAirborne || tel.isKo || tel.isGetup || tel.isSliding ||
            tel.parkourMode == "ladder" || tel.parkourMode == "mantle" || tel.parkourMode == "vault" || tel.parkourMode == "roll" ||
            tact == cybr::motion::TacticalAction::EnterCar || tact == cybr::motion::TacticalAction::SeatedDrive ||
            tact == cybr::motion::TacticalAction::ExitCar || tact == cybr::motion::TacticalAction::AcroBackFlip ||
            tact == cybr::motion::TacticalAction::AcroFrontFlip || tact == cybr::motion::TacticalAction::AcroSideCartwheel ||
            tact == cybr::motion::TacticalAction::WallRunLeft || tact == cybr::motion::TacticalAction::WallRunRight ||
            tact == cybr::motion::TacticalAction::LedgeHangMantle || tact == cybr::motion::TacticalAction::RopeSwing ||
            tact == cybr::motion::TacticalAction::ZiplineRide || tact == cybr::motion::TacticalAction::DiveShoot;
        m_colDebug.auditFrame(
            scene, physics, lFlY, rFlY, stateLabel(),
            nullptr, nullptr, false, 0u,
            nullptr, nullptr, 0u,
            isSeatedOrAir);
    }

    // 4. Articulated 1969 Dodge Charger R/T (Mode A: Courtyard Enter/Drive/Exit, OR Mode B: Action Boulevard Impact!)
    if (m_cmdCarStageCourtyard) {
        glm::mat4 carM = glm::translate(glm::mat4(1.0f), m_carPos)
                       * glm::rotate(glm::mat4(1.0f), m_carYawRad, glm::vec3(0.0f, 1.0f, 0.0f))
                       * glm::rotate(glm::mat4(1.0f), m_carPitchRad, glm::vec3(0.0f, 0.0f, 1.0f));
        updateChargerArticulated(scene, carM, m_carDoorRad, m_carWheelSpinRad, true);
    } else if (m_carActive) {
        f32 targetPitchRad = 0.0f;
        if (!m_carBraking) {
            m_carSpeed = std::min(10.6f, m_carSpeed + 6.4f * safeDt);
            targetPitchRad = (m_carSpeed < 9.8f) ? glm::radians(-1.35f) : glm::radians(-0.25f);
        } else {
            // Hard ABS emergency stop (-26.0 m/s^2) + dramatic nose-dive so Charger NEVER rolls over/through the downed character!
            m_carSpeed = std::max(0.0f, m_carSpeed - 26.0f * safeDt);
            targetPitchRad = (m_carSpeed > 0.35f) ? glm::radians(3.10f) : 0.0f;
        }
        const f32 frontBumperOffX = m_carMetrics.bodyAabb.valid ? m_carMetrics.bodyAabb.min.x : -2.47f;
        const f32 dDist = m_carSpeed * safeDt;
        f32 nextCarX = m_carPos.x - dDist;
        // Hard forward-only bumper clearance invariant after impact (NEVER moves car backward; halts smoothly >= 0.85 m clear of character!)
        if (m_carHitDone && std::abs(position.z - m_carPos.z) < 1.45f) {
            const f32 minSafeCarX = position.x - frontBumperOffX + 0.85f;
            if (nextCarX < minSafeCarX) {
                nextCarX = std::min(m_carPos.x, minSafeCarX);
                m_carSpeed = 0.0f;
            }
        }
        m_carPos.x = nextCarX;
        m_carWheelSpinRad += (m_carSpeed * safeDt) / std::max(0.18f, m_carMetrics.wheelRadius);
        m_carPitchRad += (targetPitchRad - m_carPitchRad) * (1.0f - std::exp(-11.0f * safeDt));

        const f32 bumperX = m_carPos.x + frontBumperOffX;
        if (!m_carHitDone && !tel.isKo && !tel.isGetup &&
            bumperX <= position.x + 0.42f && bumperX >= position.x - 1.20f &&
            std::abs(position.z - m_carPos.z) < 1.38f) {
            m_carHitDone = true;
            m_carBraking = true;
            // Glancing forward-and-sideways knock-aside impulse -> throws character cleanly clear of Charger's chassis lane!
            m_ragdoll->queueImpulse(0 /* pelvis */, glm::vec3(-880.0f, 250.0f, -580.0f), true, 0.16f);
            AETHER_INFO("ActionCar", "IMPACT! 1969 Dodge Charger bumper (x=%.2f, v=%.1f m/s) struck character at (%.2f, %.2f) -> 0.0N EUPHORIA RAGDOLL!",
                        bumperX, m_carSpeed, position.x, position.z);
        } else if (!m_carBraking && m_carPos.x <= 36.2f) {
            m_carBraking = true;
        }

        glm::mat4 carM = glm::translate(glm::mat4(1.0f), m_carPos)
                       * glm::rotate(glm::mat4(1.0f), m_carPitchRad, glm::vec3(0.0f, 0.0f, 1.0f));
        updateChargerArticulated(scene, carM, 0.0f, m_carWheelSpinRad, true);
    }
}

void PlayableCharacterController::updateCameraRig(Scene& scene, const PhysicsWorld& physics, PhysicalCamera& camera, f32 safeDt) {
    const auto tel = ragdollTelemetry();
    const bool downState = isRagdollRunning() && (tel.isKo || tel.isGetup);
    const bool isSliding = isRagdollRunning() && tel.isSliding;
    const bool isAirborne = isRagdollRunning() && tel.isAirborne;
    if (isAirborne) {
        m_slideCamHold = 0.0f; // Never stay pinned in low-slide framing on Slide-Jumps or rooftop drops!
    } else if (isSliding) {
        m_slideCamHold = 0.38f; // Brief ease after slide; 11-point ceiling probe handles overhead beams cleanly
    } else if (m_slideCamHold > 0.0f) {
        m_slideCamHold = std::max(0.0f, m_slideCamHold - safeDt);
    }
    const bool lowSlideCam = isSliding || (m_slideCamHold > 0.0f);

    const bool isVehicleCam = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EnterCar ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::SeatedDrive ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::ExitCar);
    const bool isInspectCam = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::InspectItem);
    const bool isEmoteCam   = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EmoteWave ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EmoteSalute ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EmoteDanceGroove ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EmoteTauntBringIt ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::EmoteVictoryCheer);
    const bool isStuntCam   = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::AcroBackFlip ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::AcroFrontFlip ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::AcroSideCartwheel ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::WallRunLeft ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::WallRunRight ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::LedgeHangMantle ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::RopeSwing ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::ZiplineRide ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::DiveShoot);
    const bool isLowPosture = (m_cmdTactical.coverMode == cybr::motion::CoverMode::LowHide ||
                               m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::LootPickup ||
                               (m_cmdCrouchHeld && tel.speed < 2.2f));
    const bool isAdsCam     = (m_cmdWeapon.weaponType != cybr::motion::WeaponType::None) &&
                              (m_cmdWeapon.stance == cybr::motion::WeaponStance::Ads) && !downState;
    const bool isReloadCam  = (m_cmdTactical.tacticalAction == cybr::motion::TacticalAction::ReloadWeapon);
    const bool isClimbCam   = (tel.parkourMode == "ladder" || tel.parkourMode == "mantle");

    // Dynamic AAA pitch control: eye-level horizon keeping head + feet comfortably inside vertical frustum!
    const bool street = (scene.activeShowcase() == ShowcaseSceneId::IslaVista || scene.activeShowcase() == ShowcaseSceneId::SimulatureForest);
    const f32 targetPitchRad = (firstPerson || street)
        ? camPitchRad
        : (isVehicleCam
            ? -0.080f
            : ((isStuntCam || isClimbCam)
                ? -0.008f
                : ((isAdsCam || isReloadCam || isInspectCam) ? -0.022f : -0.026f)));
    m_camPitchSmooth += (targetPitchRad - m_camPitchSmooth) * (1.0f - std::exp(-5.0f * safeDt));
    const f32 effPitchRad = (firstPerson || street) ? camPitchRad : m_camPitchSmooth;
    // Clamp the final, smoothed pose too. A center ray can miss a window
    // reveal that intersects the near plane during an orbit.
    auto protectEye = [&](glm::vec3 pivot, glm::vec3 eye) {
        if (!street) return eye;
        if(glm::distance(pivot,eye)<.0001f) return pivot;
        const auto hit = physics.sweepCamera(scene, pivot, eye, eyeClearance);
        if (!hit.hit) return eye;
        return pivot + glm::normalize(eye - pivot) * std::max(.0f, hit.distance - .006f);
    };

    const f32 shotYawRad   = street ? wrapAnglePi(camYawRad - glm::radians(m_recoilYawDeg)) : camYawRad;
    const f32 shotPitchRad = street ? std::clamp(effPitchRad + glm::radians(m_recoilPitchDeg), glm::radians(-65.0f), glm::radians(65.0f)) : effPitchRad;
    glm::vec3 camFlatFwd(std::sin(shotYawRad), 0.0f, std::cos(shotYawRad));
    glm::vec3 camLookDir(
        std::sin(shotYawRad) * std::cos(shotPitchRad),
        std::sin(shotPitchRad),
        std::cos(shotYawRad) * std::cos(shotPitchRad)
    );
    camLookDir = glm::normalize(camLookDir);
    glm::vec3 camRight = glm::normalize(glm::cross(camLookDir, glm::vec3(0.0f, 1.0f, 0.0f)));

    // Street camera. Use a single swept volume from the current pose rather
    // than integrating a second, independent world-space camera trajectory.
    if (street) {
        const bool aim = isAdsCam && !isStuntCam;
        const bool armed = m_cmdWeapon.weaponType != cybr::motion::WeaponType::None;
        const float ease = 1.f-std::exp(-18.f*safeDt);
        m_shoulderSideSmooth += (m_shoulderSideTarget - m_shoulderSideSmooth) * (1.f - std::exp(-12.f * safeDt));
        const float tgtMagZoom = (firstPerson && armed && m_cmdWeapon.weaponType == cybr::motion::WeaponType::Carbine && m_opticZoom3x && aim) ? 1.f : 0.f;
        m_opticZoomSmooth += (tgtMagZoom - m_opticZoomSmooth) * (1.f - std::exp(-16.f * safeDt));
        const float pitch = (isLowPosture || lowSlideCam) ? .92f : (isStuntCam ? 1.12f : 1.29f);
        // Clean AAA Over-The-Shoulder ADS framing (clearer upper-right sightline + X shoulder swap, returns identically on 1P->3P exit!)
        const float pivotHeight = downState ? .68f : (aim ? 1.50f : (armed ? 1.36f : pitch));
        const float shoulder = (isStuntCam || downState) ? .18f : ((aim ? .56f : armed ? .54f : .46f) * m_shoulderSideSmooth);
        const float arm = aim ? 1.28f : std::max(1.9f,springArmDist-.98f)
            + (isStuntCam ? .77f : std::clamp((tel.speed-2.f)*.074f,0.f,.34f));
        const bool reset = !m_camAnchorInit ||
            glm::distance(position, m_camAnchorSmooth)>4.0f;
        const float follow = reset ? 1.f : ease;
        m_camShoulderSmooth += follow*(shoulder-m_camShoulderSmooth);
        m_sprintZoomSmooth += follow*(arm-m_sprintZoomSmooth);
        glm::vec3 pivot = position + glm::vec3(0,pivotHeight,0);
        if(!reset) {
            pivot.y = glm::mix(m_camAnchorSmooth.y,pivot.y,1.f-std::exp(-14.f*safeDt));
            if(!aim && !firstPerson) {
                const float xzEase = 1.f-std::exp(-30.f*safeDt);
                pivot.x = glm::mix(m_camAnchorSmooth.x,pivot.x,xzEase);
                pivot.z = glm::mix(m_camAnchorSmooth.z,pivot.z,xzEase);
            }
        }
        m_camAnchorSmooth = pivot;
        m_camAnchorInit = true;
        const bool freeGaitCam = !aim && !firstPerson && !isStuntCam && !downState && !reset;
        m_camRollSmooth = 0.0f;
        glm::vec3 camPivot = pivot;
        // Use horizontal velocity only. Sweeping the anchor before the arm
        // prevents the lead from slipping through a jamb when strafing.
        const auto lead=freeGaitCam?glm::vec3(velocity.x,0,velocity.z)*.085f:glm::vec3(0);
        m_gaitLead=reset?glm::vec3(0):glm::mix(m_gaitLead,lead,1-std::exp(-8.f*safeDt));
        if (freeGaitCam) {
            camPivot=protectEye(pivot,pivot+m_gaitLead*(.39f/std::max(.39f,glm::length(m_gaitLead))));
            camPivot.y -= m_landCompress * 0.22f;
        }
        if(firstPerson) {
            // Rock-steady smoothed 1st-person eye height (zero 50 Hz ragdoll head jitter!);
            // updateActionProps locks the 3D firearm & holographic optic dead-center onto this exact final camera pose!
            const f32 tgtEyeY = position.y + ((isLowPosture || lowSlideCam) ? 1.12f : 1.56f);
            if (!m_fpEyeHeightInit || reset) {
                m_fpEyeHeightSmooth = tgtEyeY;
                m_fpEyeHeightInit = true;
            } else {
                m_fpEyeHeightSmooth += (tgtEyeY - m_fpEyeHeightSmooth) * (1.0f - std::exp(-18.0f * safeDt));
            }
            const glm::vec3 eyePivot(position.x, position.y + ((isLowPosture || lowSlideCam) ? 0.96f : 1.38f), position.z);
            const glm::vec3 eye = glm::vec3(position.x, m_fpEyeHeightSmooth, position.z) + camFlatFwd * 0.06f;
            camera.position = protectEye(eyePivot, eye);
            m_streetArmFrac = 1.0f;
        } else {
            // Smooth wall-proximity shoulder glide (slides camera gently away from nearby walls on BOTH right & left shoulders!)
            f32 tgtWallShift = 0.0f;
            if (!aim && !isStuntCam && !downState) {
                const f32 sideSign = (m_shoulderSideSmooth >= 0.0f) ? 1.0f : -1.0f;
                const f32 probeLen = std::abs(m_camShoulderSmooth) + 0.36f;
                const PhysicsRayHit rWall = physics.raycast(scene, camPivot, camRight * sideSign, probeLen, true);
                if (rWall.hit) {
                    const f32 squeeze = std::clamp((probeLen - rWall.distance) / 0.36f, 0.0f, 1.0f);
                    tgtWallShift = -0.26f * squeeze * sideSign;
                }
            }
            m_wallShoulderShift += (tgtWallShift - m_wallShoulderShift) * (reset ? 1.0f : (1.0f - std::exp(-12.0f * safeDt)));
            const glm::vec3 desired = camPivot + camRight * (m_camShoulderSmooth + m_wallShoulderShift) - camLookDir * m_sprintZoomSmooth;
            const glm::vec3 swept = protectEye(camPivot, desired);
            const f32 desLen = glm::length(desired - camPivot);
            const f32 hitFrac = (desLen > 1e-4f) ? std::clamp(glm::length(swept - camPivot) / desLen, 0.0f, 1.0f) : 1.0f;
            if (reset || hitFrac <= m_streetArmFrac) {
                m_streetArmFrac = hitFrac;
            } else {
                m_streetArmFrac += (hitFrac - m_streetArmFrac) * (1.0f - std::exp(-10.0f * safeDt));
            }
            camera.position = protectEye(camPivot, glm::mix(camPivot, desired, m_streetArmFrac));
        }
        if(reset || aim || isStuntCam || downState) m_blendEye=0;
        else if(m_previousEye!=firstPerson){
            m_viewOffset=m_camPosSmooth-pivot;
            m_blendEye=.24f;
        }
        m_previousEye=firstPerson;
        if(m_blendEye>0){
            m_blendEye=std::max(0.f,m_blendEye-safeDt);
            auto path=glm::mix(camera.position,pivot+m_viewOffset,glm::smoothstep(0.f,.24f,m_blendEye));
            camera.position=protectEye(pivot,protectEye(m_camPosSmooth,path));
        }
        m_camPosSmooth = camera.position;
        m_camPosSmoothInit = true;
        camera.focusDistance = aim ? 11.f : 5.f;
        camera.orbitTarget = camera.position+camLookDir*camera.focusDistance;
        camera.yawDeg = glm::degrees(std::atan2(camLookDir.z,camLookDir.x));
        camera.pitchDeg = glm::degrees(shotPitchRad);
        camera.rollDeg = m_camRollSmooth + m_recoilRollDeg;
        // Subtle dynamic sprint FOV breath (widens slightly at full sprint, settles cleanly back on walk/ADS!)
        const f32 tgtSprintFov = (!aim && !downState && m_cmdSprint && tel.speed > 2.3f)
            ? std::clamp((tel.speed - 2.3f) / 3.2f, 0.0f, 1.0f) * 0.068f : 0.0f;
        m_sprintFovSmooth += (tgtSprintFov - m_sprintFovSmooth) * (reset ? 1.0f : (1.0f - std::exp(-7.5f * safeDt)));
        f32 lensMult = 0.86f - m_sprintFovSmooth;
        if (firstPerson && armed) {
            // Keep peripheral camera FOV natural even when G33 3x magnifier flips inline —
            // true 3.0x optical magnification happens INSIDE the 3D G33 glass lens in the path tracer!
            const f32 mk18Zoom = glm::mix(1.24f, 1.48f, m_opticZoomSmooth);
            const f32 opticZoom = (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Pistol)  ? 1.18f
                                : (m_cmdWeapon.weaponType == cybr::motion::WeaponType::Shotgun) ? 1.22f
                                : mk18Zoom;
            lensMult = glm::mix(0.86f - m_sprintFovSmooth, opticZoom, m_adsAlpha);
        } else if (aim) {
            lensMult = 1.12f;
        }
        const float lens = camera.sensorHeightMm * std::max(0.68f, lensMult - m_recoilFovKick);
        camera.focalLengthMm = glm::mix(camera.focalLengthMm,lens,follow);
        camera.markMoved();
        return;
    }

    // Organic momentum-lagged AAA 3rd-person action camera:
    // center-of-mass framing (NO cropped legs or empty sky!) + silky velocity lead + heroic stunt orbit!
    glm::vec3 velXZ(velocity.x, 0.0f, velocity.z);
    f32 vxzLen = glm::length(velXZ);
    glm::vec3 velLead = (vxzLen > 0.25f && !downState && !isVehicleCam && !isEmoteCam)
        ? (velXZ / vxzLen) * std::min(vxzLen * 0.075f, 0.28f)
        : glm::vec3(0.0f);
    f32 jumpVertBreath = (!downState && !lowSlideCam && !isVehicleCam) ? std::clamp(velocity.y * 0.025f, -0.05f, 0.20f) : 0.0f;
    glm::vec3 targetAnchor = downState
        ? glm::vec3(headWorldPos.x, std::max(position.y + 0.54f, headWorldPos.y - 0.14f), headWorldPos.z)
        : (isVehicleCam
            ? glm::vec3(m_carPos.x, m_carPos.y + 0.95f, m_carPos.z)
            : (isInspectCam
                ? glm::vec3(position.x, position.y + 1.22f, position.z)
                : (isEmoteCam
                    ? glm::vec3(position.x, position.y + 1.06f, position.z)
                    : (isStuntCam
                        ? glm::vec3(position.x + velLead.x * 0.6f, std::max(position.y + 0.98f, headWorldPos.y - 0.52f), position.z + velLead.z * 0.6f)
                        : (lowSlideCam
                            ? glm::vec3(position.x + velLead.x * 0.5f, position.y + 0.60f, position.z + velLead.z * 0.5f)
                            : (isLowPosture
                                ? glm::vec3(position.x + velLead.x * 0.4f, position.y + 0.80f, position.z + velLead.z * 0.4f)
                                : (position + velLead + glm::vec3(0.0f, (isAirborne ? 1.12f : 0.96f) + jumpVertBreath, 0.0f))))))));
    if (!m_camAnchorInit) {
        m_camAnchorSmooth = targetAnchor;
        m_camAnchorInit = true;
    } else {
        f32 xzRate = isVehicleCam ? 9.0f : (isStuntCam ? 10.5f : (downState ? 6.0f : (lowSlideCam ? 8.0f : 6.5f)));
        f32 yRate  = (isAirborne || isStuntCam) ? 14.0f : (isSliding ? 10.0f : (lowSlideCam ? 6.0f : (downState ? 6.0f : 7.0f)));
        f32 aXZ = 1.0f - std::exp(-xzRate * safeDt);
        f32 aY  = 1.0f - std::exp(-yRate  * safeDt);
        m_camAnchorSmooth.x += (targetAnchor.x - m_camAnchorSmooth.x) * aXZ;
        m_camAnchorSmooth.z += (targetAnchor.z - m_camAnchorSmooth.z) * aXZ;
        m_camAnchorSmooth.y += (targetAnchor.y - m_camAnchorSmooth.y) * aY;
    }

    // Full-body AAA spring-arm distance (head-to-toe clear framing, never zoomed into torso/hips!)
    f32 targetSprintZoom = (!firstPerson)
        ? (downState
            ? (m_carActive ? 0.90f : 0.25f)
            : (isVehicleCam
                ? (1.85f + m_cmdCamZoomBias)
                : (isInspectCam
                    ? (-1.35f + m_cmdCamZoomBias)
                    : (isEmoteCam
                        ? (0.10f + m_cmdCamZoomBias)
                        : (isStuntCam
                            ? (1.15f + m_cmdCamZoomBias)
                            : ((isAdsCam
                                ? -0.08f
                                : (std::clamp((tel.speed - 1.55f) * 0.24f, 0.0f, 0.72f) +
                                   (isAirborne ? 0.45f : 0.0f) +
                                   (isClimbCam ? 0.75f : 0.0f) +
                                   (m_carActive ? 0.90f : 0.0f))) + m_cmdCamZoomBias))))))
        : 0.0f;
    m_sprintZoomSmooth += (targetSprintZoom - m_sprintZoomSmooth) * (1.0f - std::exp(-5.0f * safeDt));

    if (firstPerson) {
        glm::vec3 eyePos = m_camAnchorSmooth + glm::vec3(0.0f, 0.42f, 0.0f) + camFlatFwd * 0.14f;
        if (street) eyePos = protectEye(headWorldPos, headWorldPos + camFlatFwd * .085f);
        camera.position = eyePos;
        camera.orbitTarget = eyePos + camLookDir * 6.0f;
        camera.focusDistance = 6.0f;
    } else {
        glm::vec3 headAnchor = m_camAnchorSmooth;
        // AAA Overhead Beam / Low-Doorway Camera Duck:
        f32 minCeilRel = 2.80f;
        const f32 probeBaseY = position.y + 1.05f;
        for (int pi = 0; pi < 11; ++pi) {
            const f32 sOff = 0.80f - static_cast<f32>(pi) * 0.40f;
            const glm::vec3 pp(position.x + camFlatFwd.x * sOff, probeBaseY, position.z + camFlatFwd.z * sOff);
            PhysicsRayHit ch = physics.raycast(scene, pp, glm::vec3(0.0f, 1.0f, 0.0f), 1.75f, true);
            if (ch.hit) {
                f32 ceilRel = (pp.y + ch.distance) - position.y;
                if (ceilRel > 1.18f && ceilRel < minCeilRel) {
                    minCeilRel = ceilRel;
                }
            }
        }
        const f32 ceilRate = (minCeilRel < m_overheadCeilSmooth) ? 22.0f : (isAirborne ? 14.0f : 8.5f);
        m_overheadCeilSmooth += (minCeilRel - m_overheadCeilSmooth) * (1.0f - std::exp(-ceilRate * safeDt));
        const f32 maxSafeCamY = position.y + std::max(0.84f, m_overheadCeilSmooth - 0.36f);
        if (headAnchor.y > maxSafeCamY) {
            headAnchor.y = maxSafeCamY;
        }

        const f32 targetShoulder = downState ? 0.10f : ((isInspectCam || isEmoteCam || isStuntCam) ? 0.06f : (isReloadCam ? 0.14f : (isAdsCam ? 0.34f : 0.22f)));
        const f32 targetCamLift  = lowSlideCam ? -0.18f : (isLowPosture ? -0.08f : 0.02f);
        const f32 aCamBias = 1.0f - std::exp(-6.5f * safeDt);
        m_camShoulderSmooth += (targetShoulder - m_camShoulderSmooth) * aCamBias;
        m_camLiftSmooth     += (targetCamLift  - m_camLiftSmooth)     * aCamBias;
        glm::vec3 shoulderPivot = headAnchor + camRight * m_camShoulderSmooth;
        f32 desiredArm = std::max(2.05f, springArmDist + m_sprintZoomSmooth);
        glm::vec3 idealCamPos = shoulderPivot - camLookDir * desiredArm + glm::vec3(0.0f, m_camLiftSmooth, 0.0f);
        if (idealCamPos.y > maxSafeCamY) {
            idealCamPos.y = maxSafeCamY;
        }
        glm::vec3 toCam = idealCamPos - headAnchor;
        f32 idealLen = glm::length(toCam);
        f32 targetDist = idealLen;
        bool centerWallClose = false;
        bool hitLowCoverWall = false;
        f32 targetDodgeYaw = 0.0f;
        auto isCamRayClearAt = [&](const glm::vec3& anchorP, const glm::vec3& dirN, f32 distM) -> bool {
            const glm::vec3 endP = anchorP + dirN * distM;
            const PhysicsRayHit h0 = physics.raycast(scene, anchorP, dirN, distM, true);
            if (h0.hit && h0.distance < distM - 0.04f) return false;
            // Reverse ray catches camera starting INSIDE single-sided wall/box geometry!
            const PhysicsRayHit hRev = physics.raycast(scene, endP, -dirN, distM - 0.15f, true);
            if (hRev.hit && hRev.distance < distM - 0.20f) return false;
            const PhysicsRayHit h1 = physics.raycast(scene, anchorP + glm::vec3(0.0f, 0.16f, 0.0f), dirN, distM, true);
            if (h1.hit && h1.distance < distM - 0.04f) return false;
            // 4-direction horizontal radius probe around camera lens (0.36m buffer -> never clips wall/pillar face!)
            static constexpr glm::vec3 kDirs[4] = {{1,0,0},{-1,0,0},{0,0,1},{0,0,-1}};
            for (const glm::vec3& kd : kDirs) {
                const PhysicsRayHit hk = physics.raycast(scene, endP, kd, 0.36f, true);
                if (hk.hit && hk.distance < 0.34f) return false;
            }
            return true;
        };
        const glm::vec3 horizVel(velocity.x, 0.0f, velocity.z);
        const f32 horizSpd = glm::length(horizVel);
        const glm::vec3 lookAhead1 = (horizSpd > 0.5f) ? (headAnchor + horizVel * 0.30f) : headAnchor;
        const glm::vec3 lookAhead2 = (horizSpd > 0.5f) ? (headAnchor + horizVel * 0.62f) : headAnchor;
        auto isCamRayClearLookAhead = [&](const glm::vec3& dirN, f32 distM) -> bool {
            if (!isCamRayClearAt(headAnchor, dirN, distM)) return false;
            if (horizSpd > 0.6f) {
                if (!isCamRayClearAt(lookAhead1, dirN, distM)) return false;
                if (!isCamRayClearAt(lookAhead2, dirN, distM)) return false;
            }
            return true;
        };
        bool foundClearDodge = false;
        if (idealLen > 0.1f && !isClimbCam) {
            const glm::vec3 baseDir = toCam / idealLen;
            // Velocity-predictive consistent-sign pillar dodge (capped at +/-32 deg -> dodges pillars 10+ frames EARLY!)
            const f32 prefSign = (g_snapState.camDodgeYaw < -0.02f) ? -1.0f : 1.0f;
            const bool blockedNowOrSoon = !isCamRayClearLookAhead(baseDir, idealLen);
            if (!blockedNowOrSoon) {
                const f32 preTest[2] = { 0.18f * prefSign, -0.18f * prefSign };
                for (f32 preAng : preTest) {
                    const f32 cA = std::cos(preAng), sA = std::sin(preAng);
                    const glm::vec3 dPre = glm::normalize(glm::vec3(baseDir.x * cA - baseDir.z * sA, baseDir.y, baseDir.x * sA + baseDir.z * cA));
                    if (!isCamRayClearLookAhead(dPre, idealLen * 0.94f)) {
                        targetDodgeYaw = (preAng > 0.0f) ? -0.28f : 0.28f;
                        break;
                    }
                }
            }
            if (blockedNowOrSoon) {
                const PhysicsRayHit h0 = physics.raycast(scene, headAnchor, baseDir, idealLen, true);
                if (h0.hit && h0.point.y < headAnchor.y + 0.72f) {
                    hitLowCoverWall = true;
                } else {
                    const f32 kMags[3] = { 0.28f, 0.42f, 0.56f };
                    for (f32 mag : kMags) {
                        for (f32 sgn : { prefSign, -prefSign }) {
                            const f32 ang = mag * sgn;
                            const f32 cA = std::cos(ang), sA = std::sin(ang);
                            const glm::vec3 dTest = glm::normalize(glm::vec3(baseDir.x * cA - baseDir.z * sA, baseDir.y, baseDir.x * sA + baseDir.z * cA));
                            if (isCamRayClearLookAhead(dTest, idealLen)) {
                                targetDodgeYaw = ang;
                                foundClearDodge = true;
                                break;
                            }
                        }
                        if (foundClearDodge) break;
                    }
                }
            }
        }
        // Hold dodge yaw for 0.35s after passing a pillar so the camera never ping-pongs!
        if (std::abs(targetDodgeYaw) > 0.05f) {
            g_snapState.camDodgeHoldTimer = 0.35f;
            g_snapState.camDodgeHoldVal   = targetDodgeYaw;
        } else if (g_snapState.camDodgeHoldTimer > 0.0f) {
            g_snapState.camDodgeHoldTimer = std::max(0.0f, g_snapState.camDodgeHoldTimer - safeDt);
            targetDodgeYaw = g_snapState.camDodgeHoldVal;
        }
        const f32 dodgeRate = (std::abs(targetDodgeYaw) > std::abs(g_snapState.camDodgeYaw)) ? 11.5f : 4.2f;
        const f32 nextDodge = g_snapState.camDodgeYaw + (targetDodgeYaw - g_snapState.camDodgeYaw) * (1.0f - std::exp(-dodgeRate * safeDt));
        const f32 maxDodgeStep = 0.095f; // <= 5.4 deg/frame -> fast pillar avoidance with ZERO CamLook whip!
        g_snapState.camDodgeYaw += std::clamp(nextDodge - g_snapState.camDodgeYaw, -maxDodgeStep, maxDodgeStep);
        if (std::abs(g_snapState.camDodgeYaw) > 1e-3f && idealLen > 0.1f) {
            const f32 cA = std::cos(g_snapState.camDodgeYaw), sA = std::sin(g_snapState.camDodgeYaw);
            toCam = glm::vec3(toCam.x * cA - toCam.z * sA, toCam.y, toCam.x * sA + toCam.z * cA);
            idealCamPos = headAnchor + toCam;
        }
        bool anyObstacleAhead = false;
        if (idealLen > 0.1f) {
            const glm::vec3 camUp(0.0f, 1.0f, 0.0f);
            const glm::vec3 offsets[5] = {
                glm::vec3(0.0f),
                camRight * 0.22f,
                -camRight * 0.22f,
                camUp * 0.18f,
                -camUp * 0.10f,
            };
            // Probe BOTH current headAnchor AND velocity look-ahead anchors so pillars pull smoothly 10+ frames BEFORE impact!
            const int nAnchors = (horizSpd > 0.6f) ? 3 : 1;
            const glm::vec3 probeAnchors[3] = { headAnchor, lookAhead1, lookAhead2 };
            for (int ai = 0; ai < nAnchors; ++ai) {
                const glm::vec3& aP = probeAnchors[ai];
                const glm::vec3 aEndBase = aP + toCam;
                for (int oi = 0; oi < 5; ++oi) {
                    const glm::vec3& off = offsets[oi];
                    const glm::vec3 rayStart = aP + off * 0.25f;
                    const glm::vec3 rayEnd   = aEndBase + off;
                    const glm::vec3 dVec     = rayEnd - rayStart;
                    const f32 dLen           = glm::length(dVec);
                    if (dLen > 0.1f) {
                        PhysicsRayHit wallHit = physics.raycast(scene, rayStart, dVec / dLen, dLen, true);
                        if (wallHit.hit && wallHit.distance < dLen) {
                            const f32 frac = std::clamp((wallHit.distance - 0.34f) / dLen, 0.0f, 1.0f);
                            const f32 rawDist = idealLen * frac;
                            if (wallHit.point.y < aP.y + 0.72f) {
                                hitLowCoverWall = true;
                            } else {
                                const f32 hitDist = std::max(0.85f, rawDist);
                                targetDist = std::min(targetDist, hitDist);
                                anyObstacleAhead = true;
                                if (ai == 0 && oi == 0) centerWallClose = (hitDist < currArmDist - 0.15f);
                            }
                        }
                    }
                }
            }
        }
        // Pull-in hold hysteresis (0.40s) prevents thin pillars from ping-ponging camera distance in-and-out!
        if (anyObstacleAhead && targetDist < idealLen - 0.15f) {
            if (g_snapState.camPullHoldTimer <= 0.0f || targetDist < g_snapState.camPullHoldDist) {
                g_snapState.camPullHoldDist = targetDist;
            }
            g_snapState.camPullHoldTimer = 0.40f;
        } else if (g_snapState.camPullHoldTimer > 0.0f) {
            g_snapState.camPullHoldTimer = std::max(0.0f, g_snapState.camPullHoldTimer - safeDt);
            targetDist = std::min(targetDist, g_snapState.camPullHoldDist);
        } else {
            g_snapState.camPullHoldDist = idealLen;
        }
        const f32 armRate = centerWallClose ? 14.0f : ((targetDist < currArmDist) ? 10.0f : 3.8f);
        f32 nextDist = currArmDist + (targetDist - currArmDist) * (1.0f - std::exp(-armRate * safeDt));
        const f32 maxPullStep = (centerWallClose ? 8.0f : 5.5f) * safeDt;
        const f32 maxExpandStep = 4.0f * safeDt;
        if (currArmDist - nextDist > maxPullStep) nextDist = currArmDist - maxPullStep;
        if (nextDist - currArmDist > maxExpandStep) nextDist = currArmDist + maxExpandStep;
        currArmDist = nextDist;
        glm::vec3 finalCamPos = headAnchor + (toCam / std::max(0.01f, idealLen)) * currArmDist;
        bool hitLotusSightline = hitLowCoverWall;
        if (!isVehicleCam) {
            auto segHitsAabb = [](const glm::vec3& p0, const glm::vec3& p1, const glm::vec3& bMin, const glm::vec3& bMax) -> bool {
                const glm::vec3 d = p1 - p0;
                f32 tMin = 0.0f, tMax = 1.0f;
                for (int ax = 0; ax < 3; ++ax) {
                    if (std::abs(d[ax]) < 1e-5f) {
                        if (p0[ax] < bMin[ax] || p0[ax] > bMax[ax]) return false;
                    } else {
                        f32 t1 = (bMin[ax] - p0[ax]) / d[ax];
                        f32 t2 = (bMax[ax] - p0[ax]) / d[ax];
                        if (t1 > t2) std::swap(t1, t2);
                        tMin = std::max(tMin, t1);
                        tMax = std::min(tMax, t2);
                        if (tMin > tMax) return false;
                    }
                }
                return true;
            };
            if (segHitsAabb(headAnchor, finalCamPos, {31.1f, 0.0f, 11.2f}, {32.9f, 1.15f, 14.7f})) {
                hitLotusSightline = true;
            }
            if (m_carActive) {
                const f32 cY = std::abs(std::cos(m_carYawRad));
                const f32 sY = std::abs(std::sin(m_carYawRad));
                const f32 hx = 2.80f * cY + 1.18f * sY;
                const f32 hz = 2.80f * sY + 1.18f * cY;
                const glm::vec3 carMin(m_carPos.x - hx, m_carPos.y - 0.10f, m_carPos.z - hz);
                const glm::vec3 carMax(m_carPos.x + hx, m_carPos.y + 1.65f, m_carPos.z + hz);
                if (segHitsAabb(headAnchor, finalCamPos, carMin, carMax)) {
                    hitLotusSightline = true;
                }
            }
        }
        m_camLotusLiftSmooth += ((hitLotusSightline ? 1.0f : 0.0f) - m_camLotusLiftSmooth) * (1.0f - std::exp(-10.0f * safeDt));
        if (m_camLotusLiftSmooth > 0.005f && finalCamPos.y < 2.45f) {
            finalCamPos.y = glm::mix(finalCamPos.y, 2.45f, m_camLotusLiftSmooth);
        }
        if (finalCamPos.y > maxSafeCamY) {
            finalCamPos.y = maxSafeCamY;
        }
        // Smooth velocity-continuous camera motion (tracks character/car translation cleanly while bounding relative jerk!)
        // AND two-tier anti-black-frame lens guard (ZERO solid-black frames AND ZERO 3.7m pillar teleports -> 0 Camera-Snap!)
        if (m_camPosSmoothInit) {
            const glm::vec3 headDp = g_snapState.hasPrevHeadAnchor ? (headAnchor - g_snapState.prevHeadAnchor) : glm::vec3(0.0f);
            glm::vec3 dpCam = finalCamPos - m_camPosSmooth;
            if (g_snapState.hasCamVel) {
                const glm::vec3 dvCam = dpCam - g_snapState.camVel;
                const f32 dvLen = glm::length(dvCam);
                const f32 maxAccel = anyObstacleAhead ? 0.140f : 0.082f;
                if (dvLen > maxAccel && dvLen > 1e-4f) {
                    dpCam = g_snapState.camVel + dvCam * (maxAccel / dvLen);
                }
            }
            // Allow camera to match high-speed DriveCar / Zipline translation + bounded relative pull, strictly < 330 mm/f!
            const f32 maxStep = std::clamp(glm::length(headDp) + 0.18f, 0.24f, 0.325f);
            const f32 dpLen = glm::length(dpCam);
            if (dpLen > maxStep) {
                dpCam *= (maxStep / dpLen);
            }
            finalCamPos = m_camPosSmooth + dpCam;

            // Two-tier obstacle & anti-black-frame lens guard (NEVER teleports > 330mm in 1 frame!)
            const glm::vec3 rayD = finalCamPos - headAnchor;
            const f32 rayLen = glm::length(rayD);
            if (rayLen > 0.30f) {
                const glm::vec3 rayDirN = rayD / rayLen;
                const PhysicsRayHit hFinal = physics.raycast(scene, headAnchor, rayDirN, rayLen, true);
                const PhysicsRayHit hRev   = physics.raycast(scene, finalCamPos, -rayDirN, rayLen - 0.15f, true);
                const bool rayBlocked = (hFinal.hit && hFinal.distance < rayLen - 0.04f) || (hRev.hit && hRev.distance < rayLen - 0.20f);
                if (rayBlocked) {
                    const f32 safeD = hFinal.hit ? std::max(0.75f, hFinal.distance - 0.30f)
                                                 : std::max(0.75f, rayLen - hRev.distance - 0.30f);
                    const glm::vec3 idealSafePos = headAnchor + rayDirN * safeD;
                    // Check if the LENS ITSELF is inside/grazing a solid mesh (what actually causes a solid-black frame!)
                    bool lensInsideSolid = (hRev.hit && hRev.distance < 0.45f) ||
                                           (hFinal.hit && (rayLen - hFinal.distance) < 0.55f);
                    if (!lensInsideSolid) {
                        static constexpr glm::vec3 kLensDirs[4] = {{1,0,0},{-1,0,0},{0,0,1},{0,0,-1}};
                        for (const glm::vec3& kd : kLensDirs) {
                            const PhysicsRayHit hl = physics.raycast(scene, finalCamPos, kd, 0.22f, true);
                            if (hl.hit && hl.distance < 0.18f) { lensInsideSolid = true; break; }
                        }
                    }
                    // Two-tier safety:
                    // - If LENS ITSELF is inside/grazing solid geometry (causes black frame!): immediately push cleanly outside the wall/pillar face!
                    // - If a distant thin post is merely between head & lens: pull smoothly <= 325mm/f (ZERO 3.7m pillar teleports!)
                    glm::vec3 wantPos = idealSafePos;
                    if (lensInsideSolid) {
                        const glm::vec3 camSide = glm::normalize(glm::cross(rayDirN, glm::vec3(0.0f, 1.0f, 0.0f)));
                        const glm::vec3 escapes[6] = {
                            camSide * 0.38f, -camSide * 0.38f, glm::vec3(0.0f, 0.42f, 0.0f),
                            -rayDirN * 0.45f, camSide * 0.65f, -camSide * 0.65f
                        };
                        bool foundCleanEscape = false;
                        for (const glm::vec3& esc : escapes) {
                            const glm::vec3 cand = finalCamPos + esc;
                            const glm::vec3 cd = cand - headAnchor;
                            const f32 cLen = glm::length(cd);
                            if (cLen > 0.65f && isCamRayClearAt(headAnchor, cd / cLen, cLen)) {
                                wantPos = cand;
                                foundCleanEscape = true;
                                break;
                            }
                        }
                        // Guarantee ZERO solid-black frames even when entering a 0.6m pillar/wall!
                        finalCamPos = foundCleanEscape ? wantPos : idealSafePos;
                    } else {
                        glm::vec3 dFix = wantPos - m_camPosSmooth;
                        const f32 fixLen = glm::length(dFix);
                        const f32 maxFixStep = 0.325f;
                        if (fixLen > maxFixStep) dFix *= (maxFixStep / fixLen);
                        finalCamPos = m_camPosSmooth + dFix;
                    }
                    // Sync currArmDist + hold timer so camera stays smoothly pulled in instead of snapping back out!
                    currArmDist = std::min(currArmDist, std::max(0.80f, glm::length(finalCamPos - headAnchor)));
                    g_snapState.camPullHoldDist = std::min(g_snapState.camPullHoldDist, safeD);
                    g_snapState.camPullHoldTimer = 0.45f;
                }
            }
            g_snapState.camVel = finalCamPos - m_camPosSmooth;
            g_snapState.hasCamVel = true;
        }
        g_snapState.prevHeadAnchor = headAnchor;
        g_snapState.hasPrevHeadAnchor = true;
        finalCamPos = protectEye(headAnchor, finalCamPos);
        m_camPosSmooth = finalCamPos;
        m_camPosSmoothInit = true;

        camera.position = finalCamPos;
        const f32 closeW = std::clamp((2.2f - glm::length(finalCamPos - headAnchor)) / 1.2f, 0.0f, 1.0f);
        const f32 dodgeCenterW = std::max(closeW, std::clamp(std::abs(g_snapState.camDodgeYaw) / 0.32f, 0.0f, 1.0f));
        camera.orbitTarget = glm::mix(shoulderPivot + camLookDir * 4.0f, headAnchor, dodgeCenterW);
        camera.focusDistance = std::max(1.2f, glm::length(headAnchor - finalCamPos) + 0.3f);
    }

    glm::vec3 aimFwd = glm::distance(camera.orbitTarget, camera.position) < 1e-4f ? camLookDir : glm::normalize(camera.orbitTarget - camera.position);
    camera.yawDeg = glm::degrees(std::atan2(aimFwd.z, aimFwd.x));
    camera.pitchDeg = glm::degrees(std::asin(std::clamp(aimFwd.y, -0.99f, 0.99f)));
    camera.markMoved();
    const f32 fovYRad = 2.0f * std::atan(camera.sensorHeightMm / (2.0f * std::max(10.0f, camera.focalLengthMm)));
    const bool isCloseOrVeh = isInspectCam || isVehicleCam || firstPerson;
    m_colDebug.recordCameraStep(camera.position, camera.orbitTarget, camYawRad, fovYRad, headWorldPos, position, isCloseOrVeh, stateLabel());
}

const char* PlayableCharacterController::stateLabel() const {
    if (isRagdollRunning()) {
        m_stateLabelCache = m_ragdoll->telemetry().phaseLabel;
        return m_stateLabelCache.c_str();
    }
    switch (animState) {
    case CharacterAnimState::Idle:     return "Idle";
    case CharacterAnimState::Walk:     return "Walk";
    case CharacterAnimState::Sprint:   return "Sprint";
    case CharacterAnimState::Airborne: return "Jump";
    case CharacterAnimState::Wave:     return "Wave";
    }
    return "Idle";
}

} // namespace aether
