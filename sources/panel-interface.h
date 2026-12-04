#pragma once

#include <memory>
#include <string>
#include <fcitx/addoninstance.h>
#include <nova_ui.h>

namespace fcitx {
class InputContext;
}

FCITX_ADDON_DECLARE_FUNCTION(Nova, content,
                             std::shared_ptr<const NovaUIContent>(fcitx::InputContext *));
FCITX_ADDON_DECLARE_FUNCTION(Nova, panelAction,
                             void(fcitx::InputContext *, NovaUIActionKind, int));
FCITX_ADDON_DECLARE_FUNCTION(Nova, page, void(fcitx::InputContext *, bool));
FCITX_ADDON_DECLARE_FUNCTION(Nova, modelReady, bool(fcitx::InputContext *));

FCITX_ADDON_DECLARE_FUNCTION(Nova, themePath, std::string());
