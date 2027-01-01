"""Frozen launcher and explicit offline dependency/GUI self-check."""
import json
import os
import sys
import tempfile
import traceback
from pathlib import Path


def self_test(output):
    report = {'version': '2.5', 'frozen': bool(getattr(sys, 'frozen', False)), 'platform': sys.platform, 'ok': False}
    root = manager = None
    old_appdata = os.environ.get('APPDATA')
    try:
        import tkinter as tk
        from PIL import Image, ImageTk, __version__ as pillow_version
        from app import Manager, ASSETS
        report['python'] = sys.version.split()[0]
        report['pillow'] = pillow_version
        if sys.platform == 'win32':
            import pythoncom, pywintypes, win32api
            import win32com.client.gencache, win32com.client.makepy
            report['pywin32_import'] = 'OK'
        else:
            report['pywin32_import'] = 'not tested (non-Windows)'
        for name in ('stk_logo.png', 'stk_icon.png', 'ui_assets/pattern.png'):
            if not (ASSETS / name).is_file():
                raise FileNotFoundError(name)
        with tempfile.TemporaryDirectory(prefix='stk_portable_check_') as folder:
            os.environ['APPDATA'] = folder
            root = tk.Tk()
            errors = []
            root.report_callback_exception = lambda *exc: errors.append(''.join(traceback.format_exception(*exc)))
            manager = Manager(root)
            root.update()
            manager.cancel_pattern()
            manager.resize_pattern()
            root.update_idletasks()
            report['tk'] = str(root.tk.call('info', 'patchlevel'))
            report['backup_default_off'] = not manager.backup.get()
            report['auto_transfer_default_on'] = bool(manager.auto_transfer.get())
            if errors or not report['backup_default_off'] or not report['auto_transfer_default_on']:
                raise RuntimeError(str(errors) or 'Unexpected defaults')
            manager.close()
            root = None
        report['ok'] = True
    except Exception:
        report['error'] = traceback.format_exc()
    finally:
        if root is not None:
            try: root.destroy()
            except Exception: pass
        if old_appdata is None: os.environ.pop('APPDATA', None)
        else: os.environ['APPDATA'] = old_appdata
        Path(output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        raise SystemExit(self_test(sys.argv[2]))
    from app import main
    main()
