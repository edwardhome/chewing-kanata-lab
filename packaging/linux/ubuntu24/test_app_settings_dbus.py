#!/usr/bin/env python3
"""Private Fcitx D-Bus and real GTK APP configuration smoke test."""
import sys
if len(sys.argv) > 1 and sys.argv[1] == "--setup":
 import os
 from pathlib import Path
 data=Path(os.environ['XDG_DATA_HOME'])
 config=Path(os.environ['XDG_CONFIG_HOME'])
 module=Path(os.environ['APP_TEST_MODULE'])
 (data/'fcitx5/addon/ai-chewing.conf').write_text(f'[Addon]\nName=AI Chewing Private Test\nCategory=InputMethod\nType=SharedLibrary\nOnDemand=False\nConfigurable=True\nLibrary={str(module)[:-3]}\n\n[Addon/OptionalDependencies]\n0=chttrans\n')
 (data/'fcitx5/inputmethod/ai-chewing.conf').write_text('[InputMethod]\nName=AI Chewing\nUniqueName=ai-chewing\nIcon=fcitx-chewing\nLangCode=zh_TW\nAddon=ai-chewing\nConfigurable=True\n')
 (config/'fcitx5/profile').write_text('[Groups/0]\nName=Default\nDefault Layout=us\nDefaultIM=ai-chewing\n\n[Groups/0/Items/0]\nName=ai-chewing\nLayout=\n\n[GroupOrder]\n0=Default\n')
 for id,name,exe,kind in [('com.mitchellh.ghostty','Ghostty','ghostty','TerminalEmulator'),('org.gnome.Ptyxis','終端機','ptyxis','TerminalEmulator'),('org.gnome.Nautilus','檔案','nautilus','FileManager')]:
  (data/'applications'/f'{id}.desktop').write_text(f'[Desktop Entry]\nType=Application\nName={name}\nExec={exe}\nCategories={kind};\n')
 sys.exit(0)

import os,sys,time,json
from pathlib import Path
repo=Path(os.environ['APP_TEST_REPO']); out=Path(os.environ['APP_TEST_OUTPUT'])
sys.path.insert(0,str(Path(os.environ['APP_TEST_MODULE']).parent/'resources'))
from ai_chewing_settings import Preferences,Fcitx,Gtk,GLib
from gi.repository import Gdk
import app_rules
checks=0
def check(condition,message):
 global checks
 assert condition,message
 checks+=1; print('PASS',message,flush=True)
for attempt in range(50):
 try:
  backend=Fcitx(); values,schema=backend.get()
  break
 except Exception: time.sleep(.1)
else: raise RuntimeError('private Fcitx failed')
check('Layout' in values and 'EnableAppInputRules' in values, 'actual native D-Bus GetConfig schema preserved')
external=[option for _,options in schema for option in options if option[0]=='OpenCompleteSettings']
check(len(external)==1 and external[0][1]=='External','native settings exposes complete settings External button')
command=external[0][4]['External']
expected=str(Path(os.environ['APP_TEST_MODULE']).parent/'resources/ai_chewing_settings.py')
check(command.startswith('/usr/bin/python3 -B "') and expected in command, 'External command resolves loaded module resources')
check('OpenCompleteSettings' not in values,'External command is not a writable persisted option')
window=Preferences(backend); window.show_all(); window.notebook.set_current_page(2)
def pump():
 while Gtk.events_pending(): Gtk.main_iteration_do(False)
def screenshot(widget,name):
 pump(); w,h=widget.get_size()
 check(w<=1366 and h<=768,name+' fits private 1366x768 screen')
 Gdk.pixbuf_get_from_window(widget.get_window(),0,0,w,h).savev(str(out/name),'png',[],[])
pump(); screenshot(window,'applications.png')
errors=[]
def choose(category,query,expected_id,filename):
 def interact():
  try:
   dialog=next(w for w in Gtk.Window.list_toplevels() if isinstance(w,Gtk.Dialog) and w.get_visible())
   dialog.application_search.set_text(query); pump()
   ids=[row[0] for row in dialog.application_filter]
   check(expected_id in ids,category+' quick picker supports Chinese search')
   index=ids.index(expected_id); dialog.application_tree.get_selection().select_path(index)
   dialog.mode_combo.set_active_id('english')
   screenshot(dialog,filename)
   dialog.response(Gtk.ResponseType.OK)
  except BaseException as exc:
   errors.append(exc)
   for d in Gtk.Window.list_toplevels():
    if isinstance(d,Gtk.Dialog): d.response(Gtk.ResponseType.CANCEL)
  return False
 GLib.timeout_add(150,interact)
 window.add_app(category=category)
 if errors: raise errors.pop()
choose('terminal','終端機 ghostty','com.mitchellh.ghostty','terminal-picker.png')
choose('files','檔案總管','org.gnome.nautilus','files-picker.png')
check(not app_rules.config_path().exists(),'dialog confirmation alone leaves user file untouched')
# Explicit change ensures defaults are saved by the same real Apply path.
window.rules=app_rules.update_application(window.rules,'com.mitchellh.ghostty','bopomofo','Ghostty',applications=window.applications)
window.refresh_apps()
window.app_rules_toggle.set_active(True); window.apply()
saved=json.loads(app_rules.config_path().read_text())
modes={r['app_id']:r['mode'] for r in saved['rules']}
check(modes['ghostty']==modes['com.mitchellh.ghostty']=='bopomofo','actual Apply saves whole selected app alias group')
check(modes['nautilus']==modes['org.gnome.nautilus']=='english','actual Apply saves file manager alias group')
window.app_rules_toggle.set_active(False); window.apply()
actual,_=backend.get()
check(actual['EnableAppInputRules']=='False','APP toggle reaches actual Fcitx SetConfig')
window.app_rules_toggle.set_active(True); window.widgets['EnableCapsLock'].set_active(True)
check(not window.app_rules_toggle.get_sensitive(),'Caps Lock priority disables APP toggle')
window.apply(); window.destroy()
reopened=Preferences(backend)
check(reopened.app_rules_toggle.get_active() and not reopened.app_rules_toggle.get_sensitive(),'actual saved settings restore toggle and Caps sensitivity')
check({r['app_id']:r['mode'] for r in reopened.rules['rules']}==modes,'GUI reload restores grouped rules')
reopened.destroy(); backend.reload()
_, reloaded_schema = backend.get()
check(reloaded_schema == schema,'Apply and ReloadAddonConfig preserve complete schema and External URI')
print(f'PASS {checks} private D-Bus/GTK checks; no live session connected',flush=True)
