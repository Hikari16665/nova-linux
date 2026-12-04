#pragma once

#include <memory>
#include <utility>
#include <cairo.h>
#include <pango/pango-layout.h>
#include <nova_ui.h>

namespace nova {

class ClassicPanel {
public:
    ClassicPanel();
    void reset();
    std::pair<int, int> update(const NovaUIContent &content,
                               PangoContext *context, bool dark);
    bool visible() const { return layout_ != nullptr; }
    void paint(cairo_t *canvas, PangoContext *context) const;
    const NovaUIHit *hit(int x, int y) const;
    bool hover(int x, int y);

private:
    using Theme = std::unique_ptr<NovaUITheme, decltype(&nova_ui_theme_free)>;
    using Layout = std::unique_ptr<NovaUILayout, decltype(&nova_ui_layout_free)>;

    static Theme loadTheme(const char *filename);
    NovaUITheme *activeTheme() const { return dark_ ? darkTheme_.get() : lightTheme_.get(); }

    Theme darkTheme_;
    Theme lightTheme_;
    Layout layout_{nullptr, nova_ui_layout_free};
    bool dark_ = true;
    const NovaUIHit *hovered_ = nullptr;
};

} // namespace nova
