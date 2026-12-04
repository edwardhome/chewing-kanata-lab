// SPDX-License-Identifier: MIT
#include "fcitx5_shortcuts.h"
#include <xkbcommon/xkbcommon.h>
#include <cassert>
#include <iostream>
using namespace chewing_kanata;
int main() {
    auto key=shortcutKey("Control+F12");assert(key);
    assert(shortcutMatches({*key,"text",""},fcitx::Key(FcitxKey_F12,fcitx::KeyState::Ctrl)));
    assert(!shortcutMatches({*key,"text",""},fcitx::Key(FcitxKey_F12,fcitx::KeyStates{fcitx::KeyState::Ctrl,fcitx::KeyState::Shift})));
    assert(!shortcutKey("Ctrl"));assert(!shortcutKey("Ctrl+garbage"));assert(!shortcutKey("a+b"));
    assert(!simulatedEnglish(1,0,false,false,"dbus"));assert(!simulatedEnglish(1,24,false,false,"unknown"));
    assert(!simulatedEnglish(0,24,false,false,"dbus"));assert(!simulatedEnglish(1,999,false,false,"ibus"));
    xkb_context *ctx=xkb_context_new(XKB_CONTEXT_NO_FLAGS);assert(ctx);
    const char *variants[]={"","dvorak","carpalx","colemak","colemak_dh","colemak_dh_ortho","workman"};
    int checks=0;
    for(int layout=1;layout<=6;++layout){
        xkb_rule_names names{};names.rules="evdev";names.model="pc105";names.layout="us";names.variant=variants[layout];
        auto *map=xkb_keymap_new_from_names(ctx,&names,XKB_KEYMAP_COMPILE_NO_FLAGS);assert(map);
        auto *state=xkb_state_new(map);assert(state);
        for(int code=9;code<90;++code)for(bool shifted:{false,true})for(bool caps:{false,true}){
            auto expected=simulatedEnglish(layout,code,shifted,caps,"dbus");if(!expected)continue;
            const auto shiftIndex=xkb_keymap_mod_get_index(map,XKB_MOD_NAME_SHIFT);
            const auto capsIndex=xkb_keymap_mod_get_index(map,XKB_MOD_NAME_CAPS);
            xkb_state_update_mask(state,shifted?1U<<shiftIndex:0,0,caps?1U<<capsIndex:0,0,0,0);
            auto actual=xkb_state_key_get_utf32(state,code);
            if(actual!=static_cast<unsigned char>(*expected)){std::cerr<<layout<<" "<<code<<" "<<shifted<<" "<<caps<<" expected "<<*expected<<" actual "<<actual<<std::endl;return 1;}
            ++checks;
        }
        xkb_state_unref(state);xkb_keymap_unref(map);
    }
    xkb_context_unref(ctx);
    std::cout<<"PASS parser, exact modifiers, unknown-code/frontend safeguards; "<<checks<<" independent XKB physical-layout comparisons"<<std::endl;
}
