add_library(rime-nova-lm-objs OBJECT "${NOVA_UPSTREAM}/nova-lm/nova_lm.cc")
target_link_libraries(rime-nova-lm-objs PRIVATE ggml::ggml)
target_compile_features(rime-nova-lm-objs PRIVATE cxx_std_17)
target_compile_definitions(rime-nova-lm-objs PRIVATE NOVA_EMBEDDED_GGML)

set(plugin_name rime-nova-lm PARENT_SCOPE)
set(plugin_objs $<TARGET_OBJECTS:rime-nova-lm-objs> PARENT_SCOPE)
set(plugin_deps ggml::ggml ${CMAKE_DL_LIBS} PARENT_SCOPE)
set(plugin_modules nova_lm PARENT_SCOPE)
