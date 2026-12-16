{ head -20 driver/src/loader/loader_dri_helper.c; echo '#include <stdbool.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#include <c11/threads.h>
#include "util/macros.h"
#include "loader_dri_helper_screen.h"'; sed -n '103,281p' driver/src/loader/loader_dri_helper.c; } >driver/src/loader/o3_screen.c
sed -i '/^# X11 O3/,$d' driver/src/loader/meson.build
cat >>driver/src/loader/meson.build <<'MESON'
# X11 O3
if with_platform_x11
  libloader = static_library('loader', 'o3_screen.c',
    gnu_symbol_visibility : 'hidden',
    include_directories : [inc_include, inc_src, inc_util, inc_gallium],
    dependencies : [idep_mesautil, dep_libdrm, dep_thread, dep_xcb, dep_xcb_xrandr])
endif
MESON
