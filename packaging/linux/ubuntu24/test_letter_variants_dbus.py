#!/usr/bin/env python3
"""Save real GTK letter drafts through a private Fcitx D-Bus session."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import time
sys.dont_write_bytecode = True
module = Path(os.environ['APP_TEST_MODULE'])
out = Path(os.environ['APP_TEST_OUTPUT'])
sys.path.insert(0, str(module.parent / 'resources'))
from ai_chewing_settings import Fcitx, Preferences, Gtk, GLib
from gi.repository import Gdk
import letter_variants as variants
import settings_store as store

count = 0
def check(condition, description):
    global count
    assert condition, description
    count += 1
    print('PASS', description, flush=True)

for attempt in range(50):
    try:
        backend = Fcitx()
        before, schema = backend.get()
        break
    except Exception:
        time.sleep(.1)
else:
    raise RuntimeError('private Fcitx failed to start')
window = Preferences(backend)
window.show_all()
page = window.letter_variants_page
window.notebook.set_current_page(page.page_index)
check(page.document == variants.load_defaults(), 'real D-Bus GTK page loads bundled letter defaults')
check(not variants.config_path().exists(), 'opening the page does not create a user file')
page.selector.set_active_id('a')
page.change(['Å', 'α', 'a'])
errors = []
def add_candidate():
    dialog = next(item for item in Gtk.Window.list_toplevels()
                  if isinstance(item, Gtk.Dialog) and item.get_visible())
    try:
        dialog.candidate_entry.set_text('Æx')
    except Exception as error:
        errors.append(error)
    dialog.response(Gtk.ResponseType.CANCEL if errors else Gtk.ResponseType.OK)
    return False
GLib.timeout_add(40, add_candidate)
page.add()
if errors:
    raise errors[0]
page.selector.set_active_id('l')
page.change(['Λ', 'λ', 'l'])
page.enabled.set_active(True)
check(page.document['letters']['a'] == ['Å', 'α', 'a', 'Æx'], 'real GTK candidate dialog updates ordered A draft')
check(not variants.config_path().exists(), 'editing A and L remains unsaved until dedicated Save')
expected = copy.deepcopy(page.document)
page.save()
saved = store.read_bytes(variants.config_path())
check(variants.decode(saved) == expected, 'dedicated Save persists exact 26-key document and reload succeeds')
check(not page.dirty(), 'successful Save accepts its file revision')
after, after_schema = backend.get()
check(before == after and schema == after_schema, 'letter Save preserves native options and schema')
page.enabled.set_active(False)
window.apply()
check(store.read_bytes(variants.config_path()) == saved and page.dirty(),
      'global Apply leaves a pending letter draft and its saved bytes unchanged')
page.enabled.set_active(True)
window.destroy()
reopened = Preferences(backend)
check(reopened.letter_variants_page.document == expected, 'new real D-Bus GUI restores saved A/L order')
reopened.destroy()
fixture = out / 'gui-saved-letter-variants.json'
fixture.write_bytes(saved)
(out / 'gui-saved-letter-variants.expected.json').write_text(json.dumps({
    'sha256': hashlib.sha256(saved).hexdigest(),
    'source': str(variants.config_path()),
    'enabled': True,
    'A': variants.preview_candidates(expected, 'a', 'A'),
    'L': variants.preview_candidates(expected, 'l', 'L')
}, ensure_ascii=False, indent=2) + '\n')
print('SHARED_FIXTURE', str(fixture), flush=True)
print(f'PASS {count} private D-Bus/GTK letter Save checks', flush=True)
