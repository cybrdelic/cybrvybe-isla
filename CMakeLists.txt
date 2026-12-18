cmake_minimum_required(VERSION 3.24)
project(cybrvybe_isla VERSION 0.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Locate cybrvybe-engine (submodule deps/cybrvybe-engine, sibling ../cybrvybe-engine, or explicit override)
set(_default_engine_dir "${CMAKE_CURRENT_SOURCE_DIR}/deps/cybrvybe-engine")
if(NOT EXISTS "${_default_engine_dir}/CMakeLists.txt")
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../cybrvybe-engine/CMakeLists.txt")
        set(_default_engine_dir "${CMAKE_CURRENT_SOURCE_DIR}/../cybrvybe-engine")
    endif()
endif()
set(CYBRVYBE_ENGINE_DIR "${_default_engine_dir}" CACHE PATH "Path to cybrvybe-engine repository")
if(NOT EXISTS "${CYBRVYBE_ENGINE_DIR}/CMakeLists.txt")
    message(FATAL_ERROR "cybrvybe-engine not found at ${CYBRVYBE_ENGINE_DIR}. Run 'git submodule update --init' or set -DCYBRVYBE_ENGINE_DIR=<path>.")
endif()

# Prefer standalone sibling cybr-motion when available
if(NOT CYBR_MOTION_DIR AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../cybr-motion/CMakeLists.txt")
    set(CYBR_MOTION_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../cybr-motion" CACHE PATH "Path to cybr-motion library")
endif()

# Embed standalone world-agnostic cybrvybe-engine (library-only mode)
set(AETHER_BUILD_APPS OFF CACHE BOOL "" FORCE)
add_subdirectory("${CYBRVYBE_ENGINE_DIR}" "${CMAKE_BINARY_DIR}/_deps/cybrvybe-engine-build")

# Compile Isla Vista world plugin once as a shared OBJECT library for all app targets
add_library(isla_vista_world OBJECT
    src/isla_vista/module.cpp
    src/isla_vista/world_module.cpp
    src/isla_vista/world_upgrade.cpp
    src/isla_vista/live_host.cpp
)
target_include_directories(isla_vista_world PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/src"
)
target_compile_definitions(isla_vista_world PUBLIC
    CYBRVYBE_WORLD_ROOT_DIR="${CMAKE_CURRENT_SOURCE_DIR}"
)
target_link_libraries(isla_vista_world PUBLIC aether_core)
if(MSVC)
    target_compile_options(isla_vista_world PRIVATE /W3 /O2 /MP /EHsc)
endif()

set(_isla_rc "")
if(WIN32 AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/assets/aether.rc")
    set(_isla_rc "${CMAKE_CURRENT_SOURCE_DIR}/assets/aether.rc")
endif()

# Primary Isla Vista CLI / offline / self-test executable
add_executable(cybrvybe_isla
    src/main.cpp
    $<TARGET_OBJECTS:isla_vista_world>
    ${_isla_rc}
)
target_include_directories(cybrvybe_isla PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_link_libraries(cybrvybe_isla PRIVATE isla_vista_world aether_core)

# Compatibility CLI executable name for existing Isla scripts & tooling
add_executable(cybrvybe_engine
    src/main.cpp
    $<TARGET_OBJECTS:isla_vista_world>
    ${_isla_rc}
)
target_include_directories(cybrvybe_engine PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_link_libraries(cybrvybe_engine PRIVATE isla_vista_world aether_core)

# GUI Studio executable (matches Windows Desktop shortcut 'Isla Vista - ThreeRT.lnk')
if(WIN32)
    add_executable(cybrvybe_studio WIN32
        src/main.cpp
        $<TARGET_OBJECTS:isla_vista_world>
        ${_isla_rc}
    )
    if(MSVC)
        target_link_options(cybrvybe_studio PRIVATE /ENTRY:mainCRTStartup)
    endif()
else()
    add_executable(cybrvybe_studio
        src/main.cpp
        $<TARGET_OBJECTS:isla_vista_world>
    )
endif()
target_include_directories(cybrvybe_studio PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_link_libraries(cybrvybe_studio PRIVATE isla_vista_world aether_core)

foreach(_tgt cybrvybe_isla cybrvybe_engine cybrvybe_studio)
    if(MSVC)
        target_compile_options(${_tgt} PRIVATE /W3 /O2 /MP /EHsc)
        target_link_options(${_tgt} PRIVATE /INCREMENTAL)
    endif()
    aether_stage_runtime_deps(${_tgt})
endforeach()
