// SPDX-License-Identifier: MIT
#ifndef FCITX5_SHORTCUTS_H
#define FCITX5_SHORTCUTS_H
#include "fcitx5_json.h"
#include "fcitx5_user_dict_policy.h"
#include <chewing.h>
#include <fcitx-utils/key.h>
#include <algorithm>
#include <fstream>
#include <filesystem>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace chewing_kanata {
inline std::optional<int> nativeCandidateSpanStart(ChewingContext *context, int length) {
    const int count = chewing_get_phoneSeqLen(context);
    if (length <= 0 || count != chewing_buffer_Len(context) || chewing_cand_TotalChoice(context) <= 0) return {};
    int begin = chewing_cursor_Current(context);
    // Supported distribution pair: C 0.6 exposes selection start; Rust 0.11
    // exposes its inclusive cursor. Symbols have no public phone-index map.
    if (detectUserDictBackend() == UserDictBackend::TrieBuf && chewing_get_phraseChoiceRearward(context))
        begin -= length - 1;
    if (begin < 0 || begin + length > count) return {};
    return begin;
}
struct Shortcut { fcitx::Key key; std::string action; std::string param; };
inline std::optional<fcitx::Key> shortcutKey(const std::string &text) {
    fcitx::KeyStates modifiers;
    std::string token; std::istringstream input(text); fcitx::KeySym sym=FcitxKey_None;
    while (std::getline(input,token,'+')) {
        token.erase(0,token.find_first_not_of(" \t"));
        auto last=token.find_last_not_of(" \t"); if(last!=std::string::npos)token.erase(last+1);
        std::string lower=token;std::transform(lower.begin(),lower.end(),lower.begin(),[](unsigned char c){return std::tolower(c);});
        if(lower=="ctrl"||lower=="control")modifiers|=fcitx::KeyState::Ctrl;
        else if(lower=="shift")modifiers|=fcitx::KeyState::Shift;
        else if(lower=="alt"||lower=="opt"||lower=="option")modifiers|=fcitx::KeyState::Alt;
        else if(lower=="super"||lower=="cmd"||lower=="command")modifiers|=fcitx::KeyState::Super;
        else {
            if(sym!=FcitxKey_None)return {};
            if(token=="Esc")token="Escape";
            if(token=="Enter")token="Return";
            if(token=="Space")token="space";
            if(token=="Backspace")token="BackSpace";
            if(token=="CapsLock")token="Caps_Lock";
            sym=fcitx::Key::keySymFromString(token);
            if(sym==FcitxKey_None)return {};
        }
    }
    if(sym==FcitxKey_None)return {};
    return fcitx::Key(sym,modifiers);
}
inline bool shortcutMatches(const Shortcut &binding,const fcitx::Key &key) {
    const fcitx::KeyStates mask{fcitx::KeyState::Ctrl,fcitx::KeyState::Shift,fcitx::KeyState::Alt,fcitx::KeyState::Super};
    return binding.key.sym()==key.sym() && (binding.key.states()&mask)==(key.states()&mask);
}
inline std::vector<Shortcut> loadShortcuts(const std::string &path) {
    std::ifstream input(path);
    if (!input) {
        std::error_code error;
        if (std::filesystem::exists(path, error) || error) return {};
        return {{*shortcutKey("Ctrl+F12"),"toggle_simplified_chinese",""},
                {*shortcutKey("Ctrl+Delete"),"selecting_unlearn_phrase",""}};
    }
    std::string data(65537,'\0');input.read(data.data(),data.size());data.resize(input.gcount());
    auto root=parseJson(data,65536);
    if(!root||!root->isObject())return {};
    auto version=root->get("version"),bindings=root->get("bindings");
    if(!version||version->asInt()!=1||!bindings||!bindings->isArray()||bindings->asArray()->size()>64)return {};
    std::vector<Shortcut> result;
    for(const auto &item:*bindings->asArray()) {
        auto k=item.get("key"),a=item.get("action"),p=item.get("param");
        if(!k||!a||!p||!k->isString()||!a->isString()||!p->isString())return {};
        auto key=shortcutKey(*k->asString());const auto &action=*a->asString();
        if(!key||p->asString()->size()>4096||p->asString()->find('\0')!=std::string::npos ||
           (action!="text"&&action!="toggle_simplified_chinese"&&action!="toggle_hsu_keyboard"&&action!="selecting_unlearn_phrase"))return {};
        for(const auto &old:result)if(shortcutMatches(old,*key))return {};
        result.push_back({*key,action,*p->asString()});
    }
    return result;
}

// Physical rows use XKB keycodes. Layout data transcribed from xkeyboard-config
// symbols/us (Expat license); accompanying XKEYBOARD-CONFIG-COPYRIGHT.txt retained.
inline std::optional<char> simulatedEnglish(int layout,int code,bool shift,bool caps,const std::string &frontend) {
    if(layout<1||layout>6||code==0||
       (frontend!="dbus"&&frontend!="ibus"&&frontend!="xim"&&frontend!="wayland_v2"))return {};
    static const char *rows[][3]={
        {"qwertyuiop[]","asdfghjkl;'","zxcvbnm,./"},
        {"',.pyfgcrl/=","aoeuidhtns-",";qjkxbmwvz"},
        {"qgmlwyfub;[]","dstnriaeoh'","zxcvjkp,./"},
        {"qwfpgjluy;[]","arstdhneio'","zxcvbkm,./"},
        {"qwfpbjluy;[]","arstgmneio'","xcdvzkh,./"},
        {"qwfpbjluy;[]","arstgmneio'","zxcdvkh,./"},
        {"qdrwbjfup;[]","ashtgyneoi'","zxmcvkl,./"}
    };
    char ch=0;
    if(code>=24&&code<=35)ch=rows[layout][0][code-24];
    else if(code>=38&&code<=48)ch=rows[layout][1][code-38];
    else if(code>=52&&code<=61)ch=rows[layout][2][code-52];
    else if(code>=10&&code<=19)ch="1234567890"[code-10];
    else if(code==20)ch=layout==1?'[':'-';
    else if(code==21)ch=layout==1?']':'=';
    else if(code==49)ch='`';else if(code==51)ch='\\';else if(code==65)ch=' ';
    if(!ch)return {};
    if(ch>='a'&&ch<='z'){if(shift!=caps)ch=ch-'a'+'A';}
    else if(shift){
        std::string plain="`1234567890-=[]\\;',./",upper="~!@#$%^&*()_+{}|:\"<>?";
        auto pos=plain.find(ch);if(pos!=std::string::npos)ch=upper[pos];
    }
    return ch;
}
}
#endif
