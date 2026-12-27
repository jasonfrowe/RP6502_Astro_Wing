cmake_minimum_required(VERSION 3.28)

include(${CMAKE_CURRENT_LIST_DIR}/tools/rp6502.cmake)

project(RP6502_Astro_Wing C CXX ASM)

find_package(Python3 REQUIRED COMPONENTS Interpreter)

add_executable(RP6502_Astro_Wing)
rp6502_align(RP6502_Astro_Wing "XRAM_(OPL|PSG)")

rp6502_asset(RP6502_Astro_Wing help src/help.txt)

# The pictures, from tools/gen_art.py. They're committed: a build needs only Python's standard library.
rp6502_asset(RP6502_Astro_Wing XRAM(XRAM_PAL) images/pals.bin)
rp6502_asset(RP6502_Astro_Wing XRAM(XRAM_FONT) images/text.bin)
rp6502_asset(RP6502_Astro_Wing XRAM(XRAM_STARS) images/stars.bin)
foreach(f art banners sector1 sector2 sector3 sector4 sector5 sector6 pic_hero pic_flagship pic_action)
    rp6502_asset(RP6502_Astro_Wing ${f}.bin images/${f}.bin)
endforeach()

# Music for the OPL2: VGMs from tools/gen_music.py, packed for src/music.c.
foreach(song Title Picket Patrol Belt Boss Over Clear Victory)
    set(out ${CMAKE_CURRENT_BINARY_DIR}/${song}.opl)
    add_custom_command(
        OUTPUT ${out}
        COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/mkopl.py ${CMAKE_CURRENT_SOURCE_DIR}/music/${song}.vgm ${out}
        DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/mkopl.py ${CMAKE_CURRENT_SOURCE_DIR}/music/${song}.vgm
        VERBATIM
    )
    rp6502_asset(RP6502_Astro_Wing ${song}.opl ${out})
endforeach()

# Sound effects, from tools/gen_sfx.py: streams for the PSG, and samples.
rp6502_asset(RP6502_Astro_Wing XRAM(XRAM_SFX_DATA) music/sfx.bin)
# In the order of src/gen/sfx_ids.h
set(pcm boom blow wreck doom warp clang hurt)
list(TRANSFORM pcm PREPEND ${CMAKE_CURRENT_SOURCE_DIR}/music/pcm/)
list(TRANSFORM pcm APPEND .wav)
add_custom_command(
    OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/pcm.bin
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/tools/mkpcm.py ${CMAKE_CURRENT_BINARY_DIR}/pcm.bin ${pcm}
    DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/mkpcm.py ${pcm}
    VERBATIM
)
rp6502_asset(RP6502_Astro_Wing pcm.bin ${CMAKE_CURRENT_BINARY_DIR}/pcm.bin)

rp6502_executable(RP6502_Astro_Wing DATA default RESET default)
# db: without one, the web player keeps no high scores.
rp6502_web(RP6502_Astro_Wing CONFIG [[
    title: 'Astro Wing',
    db: 'RP6502_Astro_Wing',
]])

target_include_directories(RP6502_Astro_Wing PRIVATE src)
target_compile_options(RP6502_Astro_Wing PRIVATE $<$<COMPILE_LANGUAGE:C>:-Oz -fno-unroll-loops -Wall -Wextra>)
target_link_options(RP6502_Astro_Wing PRIVATE -Oz)

target_sources(RP6502_Astro_Wing PRIVATE
    src/main.c
    src/game.c
    src/boss.c
    src/screens.c
    src/gfx.c
    src/hud.c
    src/input.c
    src/save.c
    src/music.c
    src/opl.c
    src/sfx.c
)
