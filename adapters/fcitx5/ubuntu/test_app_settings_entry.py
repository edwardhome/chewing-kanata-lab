#!/usr/bin/env python3
"""Exercise the compiled External command resolver with unusual module paths."""
import ctypes
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
if len(sys.argv) != 2:
    raise SystemExit("Usage: test_app_settings_entry.py NEW_PROJECT_TEST_DIRECTORY")
base = Path(sys.argv[1]).resolve()
base.mkdir(parents=True, exist_ok=False)
os.environ["TMPDIR"] = str(base)
patch = Path(__file__).resolve().parent / "patch_app_settings_entry.py"
spec = importlib.util.spec_from_file_location("settings_entry_patch", patch)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
replacements = []
module.apply(lambda path, old, new: replacements.append((path, old, new)))
function = next(new for path, old, new in replacements
                if old == "std::string aiChewingLocaleDir() {")
function = function[:function.index("std::string aiChewingLocaleDir() {")]
source = "#include <string>\n#include <filesystem>\n#include <dlfcn.h>\n" + function
source += '\nextern "C" const char *command() { static std::string value; value=aiChewingSettingsCommand(); return value.c_str(); }\n'
(base / "entry_command.cpp").write_text(source)
case = base / 'module path with spaces and "quotes"'
(case / "resources").mkdir(parents=True)
script = case / "resources/ai_chewing_settings.py"
script.write_text("# inert test resource\n")
subprocess.run(["c++", "-std=c++17", "-shared", "-fPIC", str(base / "entry_command.cpp"),
                "-ldl", "-o", str(case / "probe.so")], check=True)
library = ctypes.CDLL(str(case / "probe.so"))
library.command.restype = ctypes.c_char_p
expected = '/usr/bin/python3 -B "' + str(script).replace('"', '"""') + '"'
assert library.command().decode() == expected
print("PASS compiled resolver quotes spaces and literal double quotes for QProcess")
script.unlink()
assert library.command() == b""
print("PASS missing module resource returns empty without another-version fallback")
print("PASS 2 compiled External settings command checks")
