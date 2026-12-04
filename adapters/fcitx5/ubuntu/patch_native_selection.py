"""Select a native candidate using libchewing's actual page width."""

def apply_native_selection(source):
    path = source / 'src/eim.cpp'
    text = path.read_text()
    start = text.index('        auto pageSize = engine_->instance()->globalConfig().defaultPageSize();')
    end = text.index('\n        if (chewing_keystroke_CheckAbsorb(ctx))', start)
    text = text[:start] + """        auto ctx = engine_->context();
        // The list already contains the current native page. Send its local
        // selection key; neither Fcitx's global width nor a second page offset
        // belongs here. This also preserves libchewing's key handling behavior.
        if (index_ < 0 || index_ >= chewing_get_candPerPage(ctx)) {
            return;
        }
        chewing_handle_Default(ctx, builtin_selectkeys[static_cast<int>(
                                        *engine_->config().SelectionKey)][index_]);

""" + text[end:]
    path.write_text(text)
