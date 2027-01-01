"""Run only on an approved Windows x64 build computer with Python 3.12/3.13.
Dependencies must already be installed in the build venv. No elevation.
"""
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = 'KOMPAS_Assembly_Color_Manager'
RELEASE = ROOT / 'release'
FOLDER = RELEASE / (NAME + '_v2.5_Portable')


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    if sys.platform != 'win32' or struct.calcsize('P') != 8 or platform.machine().lower() not in ('amd64','x86_64'):
        raise SystemExit('Build requires native Windows x64.')
    if sys.version_info[:2] not in ((3, 12), (3, 13)):
        raise SystemExit('Use Python 3.12 or 3.13 x64.')
    import tkinter, pythoncom, pywintypes, win32com.client, PIL, PyInstaller
    RELEASE.mkdir(exist_ok=True)
    cmd = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir', '--windowed', '--noupx',
           '--name', NAME, '--icon', str(ROOT/'stk.ico'), '--distpath', str(ROOT/'dist'),
           '--workpath', str(ROOT/'build'), '--specpath', str(ROOT/'build'),
           '--add-data', str(ROOT/'stk_logo.png')+';.', '--add-data', str(ROOT/'stk_icon.png')+';.',
           '--add-data', str(ROOT/'ui_assets')+';ui_assets', '--hidden-import', 'pythoncom',
           '--hidden-import', 'pywintypes', '--hidden-import', 'win32com.client.gencache',
           '--hidden-import', 'win32com.client.makepy', '--collect-submodules', 'win32com.client',
           str(ROOT/'portable_entry.py')]
    subprocess.run(cmd, check=True, cwd=ROOT)
    source = ROOT/'dist'/NAME
    exe = source/(NAME+'.exe')
    if not exe.is_file() or not (source/'_internal').is_dir():
        raise RuntimeError('Missing onedir EXE or _internal directory.')
    # Verify the actual frozen executable, not the source interpreter.
    result = ROOT/'build'/'frozen_self_test.json'
    result.unlink(missing_ok=True)
    subprocess.run([str(exe), '--self-test', str(result)], check=True, timeout=120, cwd=source)
    check = json.loads(result.read_text(encoding='utf-8'))
    if not (check.get('ok') and check.get('frozen') and check.get('pywin32_import') == 'OK'):
        raise RuntimeError('Frozen self-test did not pass: '+str(check))
    # Publish only after successful frozen self-test. A previous release stays intact until then.
    stage = RELEASE/(FOLDER.name+'.staging')
    if stage.exists(): shutil.rmtree(stage)
    shutil.copytree(source, stage)
    shutil.copy2(ROOT/'README_PORTABLE_RU.txt', stage/'README_RU.txt')
    shutil.copy2(ROOT/'Check_Portable.bat', stage/'Check_Portable.bat')
    shutil.copy2(result, stage/'BUILD_SELF_TEST.json')
    deps = subprocess.check_output([sys.executable,'-m','pip','freeze','--all'], text=True, encoding='utf-8')
    (stage/'DEPENDENCIES_BUILD.txt').write_text('Python '+sys.version+'\n'+deps,encoding='utf-8')
    licenses = stage/'licenses'; licenses.mkdir(exist_ok=True)
    for dist_name in ('pywin32','Pillow','PyInstaller','pyinstaller-hooks-contrib','altgraph','packaging','pefile','pywin32-ctypes'):
        try: dist = md.distribution(dist_name)
        except md.PackageNotFoundError: continue
        for f in dist.files or []:
            if any(k in f.name.lower() for k in ('license','copying','notice')) and '.dist-info' in str(f):
                origin = Path(dist.locate_file(f))
                if origin.is_file():
                    dest = licenses/dist_name/Path(str(f)).name
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(origin,dest)
    for origin in (Path(sys.base_prefix)/'LICENSE.txt',Path(sys.base_prefix)/'LICENSE'):
        if origin.is_file(): shutil.copy2(origin,licenses/'Python-LICENSE.txt'); break
    sums = [f'{sha(p)}  {p.relative_to(stage).as_posix()}' for p in sorted(stage.rglob('*')) if p.is_file()]
    (stage/'SHA256SUMS.txt').write_text('\n'.join(sums)+'\n',encoding='utf-8')
    if FOLDER.exists(): shutil.rmtree(FOLDER)
    stage.rename(FOLDER)
    archive = RELEASE/(FOLDER.name+'.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(FOLDER.rglob('*')):
            if p.is_file(): z.write(p,p.relative_to(RELEASE))
    (RELEASE/(archive.name+'.sha256')).write_text(f'{sha(archive)}  {archive.name}\n',encoding='ascii')
    print('Portable build:', archive)
    print('Copy the ENTIRE folder or ZIP through the approved IT process.')


if __name__ == '__main__': main()
