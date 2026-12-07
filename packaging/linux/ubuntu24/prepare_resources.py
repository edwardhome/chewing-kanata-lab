#!/usr/bin/env python3
"""Stage exactly the runtime data used by both validation and packaging."""
from pathlib import Path
import shutil
import sys
sys.dont_write_bytecode = True

def copy_resources(repo, target):
    repo, target = Path(repo), Path(target)
    target.mkdir(parents=True, exist_ok=True)
    if any(target.iterdir()):
        raise ValueError('Resource destination must be empty')
    shutil.copy2(repo / 'policy-core/resources/engineering-terms.json', target)
    shutil.copytree(repo / 'policy-core/resources/common-english', target / 'common-english')
    shutil.copytree(repo / 'packaging/linux/ubuntu24/kimpanel', target / 'kimpanel')
    for item in (repo / 'packaging/linux/ubuntu24/resources').iterdir():
        if item.is_file() and item.suffix in ('.py', '.json', '.txt'):
            shutil.copy2(item, target / item.name)
    for name in ['check_update.py', 'test-caret-terminal.sh', 'CARET_SETUP.txt']:
        shutil.copy2(repo / 'packaging/linux/ubuntu24' / name, target)
    for name in ['runtime_capabilities.py']:
        shutil.copy2(repo / 'adapters/fcitx5/ubuntu' / name, target)
    managed = repo / 'packaging/linux/ubuntu24/ai_chewing_lexicon.py'
    if managed.exists():
        shutil.copy2(managed, target)
    (target / 'VERSION').write_text('1.5.2-dev.ubuntu.1\n')

if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: prepare_resources.py <new-empty-target>')
    copy_resources(Path(__file__).resolve().parents[3], sys.argv[1])
