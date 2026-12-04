#!/usr/bin/env python3
"""Probe installed libchewing with a new disposable dictionary, never the user's."""
import argparse
import ctypes
import ctypes.util
import json
from pathlib import Path
import tempfile

LAYOUTS = {
    'Default Keyboard':'KB_DEFAULT','Hsu\'s Keyboard':'KB_HSU',
    'IBM Keyboard':'KB_IBM','Gin-Yieh Keyboard':'KB_GIN_YIEH','ETen Keyboard':'KB_ET',
    'ETen26 Keyboard':'KB_ET26','Dvorak Keyboard':'KB_DVORAK',
    'Dvorak Keyboard with Hsu\'s support':'KB_DVORAK_HSU',
    'DACHEN_CP26 Keyboard':'KB_DACHEN_CP26','Han-Yu PinYin Keyboard':'KB_HANYU_PINYIN',
    'Carpalx Keyboard':'KB_CARPALX','THL Pinyin Keyboard':'KB_THL_PINYIN',
    'MPS2 Pinyin Keyboard':'KB_MPS2_PINYIN','Colemak Keyboard':'KB_COLEMAK',
    'Colemak DH ANSI Keyboard':'KB_COLEMAK_DH_ANSI',
    'Colemak DH Orth Keyboard':'KB_COLEMAK_DH_ORTH','Workman Keyboard':'KB_WORKMAN',
}

def probe(root):
    root = Path(root).resolve(strict=True)
    library = ctypes.util.find_library('chewing')
    if not library:
        raise RuntimeError('libchewing was not found')
    lib = ctypes.CDLL(library)
    lib.chewing_new2.argtypes = [ctypes.c_char_p,ctypes.c_char_p,ctypes.c_void_p,ctypes.c_void_p]
    lib.chewing_new2.restype = ctypes.c_void_p
    lib.chewing_delete.argtypes = [ctypes.c_void_p]
    lib.chewing_KBStr2Num.argtypes = [ctypes.c_char_p]
    lib.chewing_KBStr2Num.restype = ctypes.c_int
    with tempfile.TemporaryDirectory(prefix='ai-chewing-capabilities-',dir=root) as tmp:
        context = lib.chewing_new2(None,str(Path(tmp)/'probe-dictionary.dat').encode(),None,None)
        if not context:
            raise RuntimeError('Unable to open disposable libchewing probe context')
        try:
            has = getattr(lib,'chewing_config_has_option',None)
            if has:
                has.argtypes=[ctypes.c_void_p,ctypes.c_char_p]
                has.restype=ctypes.c_int
            supported = lambda option: bool(has and has(context,option.encode())==1)
            return {'schema':1,'library':library,
                'options':{
                    'SortCandidatesByFrequency':supported('chewing.sort_candidates_by_frequency'),
                    'ConversionEngine':supported('chewing.conversion_engine'),
                },
                'layouts':{label:(name=='KB_DEFAULT' or lib.chewing_KBStr2Num(name.encode())>0)
                           for label,name in LAYOUTS.items()},
                'fallbacks':{'ConversionEngine':1,'SortCandidatesByFrequency':False},
            }
        finally:
            lib.chewing_delete(context)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--probe-root',required=True,help='Existing writable scratch directory')
    args=parser.parse_args()
    print(json.dumps(probe(args.probe_root),ensure_ascii=False,indent=2))
