"""Color planning and KOMPAS API 7 adapter; Windows COM imported lazily."""
from dataclasses import dataclass, field
import ntpath
import random
import os
import sys
import shutil
import json
import hashlib
import colorsys
import xml.etree.ElementTree as ET

PALETTES = {
    'Инженерная': ['#3976BD','#489969','#C44D4D','#E99A42','#8864BA','#38A9AD','#DFCA55','#929CA8','#987259','#76B6DD','#D889AE','#48505C'],
    'Пастельная': ['#9CC5E8','#A8D8BA','#F2B5B5','#F6CF9C','#C7B5E8','#98D9D5','#E9DB9C','#BFC8D2'],
    'Высокий контраст': ['#0072B2','#E69F00','#009E73','#CC79A7','#D55E00','#56B4E9','#F0E442','#5B606B'],
    'Монохромная': ['#49596B','#6C7C8D','#8B9BAE','#ADBCC9','#C9D4DC','#E4E9ED'],
}
def spectrum_palette():
    # Original RGB spectrum, inspired by the organization of graphics-editor palettes.
    gray = ['#%02X%02X%02X' % (v,v,v) for v in (0,32,64,96,128,160,192,224,240,255)]
    colors=[]
    for saturation,value in ((.82,.92),(.60,.72),(.40,.96),(.82,.48)):
        for hue in range(0,360,15):
            rgb=colorsys.hsv_to_rgb(hue/360,saturation,value)
            colors.append('#%02X%02X%02X' % tuple(round(x*255) for x in rgb))
    return colors+gray

PALETTES['Спектр RGB (106)']=spectrum_palette()
MODES = ['По файлу и обозначению','По каждому вхождению','По материалу','По подсборке','Один цвет']

def ole(hex_color):
    s = hex_color.lstrip('#')
    if len(s) != 6: raise ValueError('Неверный RGB-цвет')
    r,g,b = (int(s[i:i+2],16) for i in (0,2,4))
    return r | g << 8 | b << 16

def hexcolor(n):
    n = int(n) & 0xffffff
    return f'#{n&255:02X}{(n>>8)&255:02X}{(n>>16)&255:02X}'

@dataclass(slots=True)
class Part:
    path: tuple
    name: str
    marking: str = ''
    file: str = ''
    material: str = ''
    local: bool = False
    standard: bool = False
    detail: bool = True
    color: int = 0
    use_color: int = 0
    obj: object = field(default=None, repr=False)
    error: str = ''
    section: str = ''
    note: str = ''

    _key: str = field(init=False, repr=False, compare=False)

    def __post_init__(self):
        self._key = '.'.join(str(i+1) for i in self.path)

    @property
    def key(self): return self._key
    @property
    def signature(self): return (self.path,self.name,self.marking,self.file,self.detail,self.local,self.standard,self.material)


def plan(parts, mode, palette, single='#3976BD', skip_standard=True, nested=False, seed=0):
    colors = list(palette)
    if not colors: raise ValueError('Палитра пуста')
    if seed: random.Random(seed).shuffle(colors)
    groups = {}; result = {}
    for p in parts:
        if p.error or (skip_standard and p.standard) or (not nested and len(p.path)>1) or (nested and not p.detail): continue
        if mode == MODES[0]:
            key = (ntpath.normcase(ntpath.normpath(p.file)),p.marking) if p.file and not p.local else ('local',p.path)
        elif mode == MODES[1]: key = p.path
        elif mode == MODES[2]: key = p.material.strip().casefold() or '(не задан)'
        elif mode == MODES[3]: key = p.path[:1]
        elif mode == MODES[4]: result[p.key] = ole(single); continue
        else: raise ValueError('Неизвестный режим')
        if key not in groups: groups[key] = ole(colors[len(groups)%len(colors)])
        result[p.key] = groups[key]
    return result


def source_plan(parts, demo=False):
    """Transfer only explicit occurrence colors. One target per physical path."""
    groups = {}; skipped = []
    for p in parts:
        reason = ''
        if p.error: reason = p.error
        elif not p.detail or p.local or p.standard: reason = 'Не внешний нестандартный файл детали'
        elif p.use_color != 0: reason = 'Цвет не собственный (наследуется)'
        elif not p.file or ntpath.splitext(p.file)[1].lower() != '.m3d': reason = 'Нет файла .m3d'
        elif not demo and (not ntpath.isabs(p.file) or not ntpath.splitdrive(p.file)[0] or not os.path.isfile(p.file)): reason = 'Нет доступного абсолютного пути .m3d'
        if reason:
            skipped.append(f'{p.key} {p.name}: {reason}'); continue
        path = ntpath.normpath(p.file) if demo else os.path.realpath(p.file)
        key = ntpath.normcase(path)
        groups.setdefault(key, (path, []))[1].append(p)
    targets = []
    for path, rows in groups.values():
        colors = {r.color & 0xffffff for r in rows}
        if len(colors) != 1:
            skipped.append(f'{path}: конфликт цветов ({", ".join(sorted(hexcolor(c) for c in colors))})')
        else: targets.append((path, colors.pop()))
    return targets, skipped


def backup_source(path, folder):
    # Unique backup per canonical source; no overwrites. Record original location before editing.
    digest = hashlib.sha256(os.path.normcase(path).encode('utf-8')).hexdigest()[:20]
    backup_dir = os.path.join(folder, digest)
    os.makedirs(backup_dir, exist_ok=False)
    backup = os.path.join(backup_dir, os.path.basename(path))
    shutil.copy2(path, backup)
    with open(os.path.join(backup_dir, 'source.json'), 'x', encoding='utf-8') as f:
        json.dump({'source': path, 'backup': backup}, f, ensure_ascii=False, indent=2)
    return backup

class Kompas:
    def __init__(self):
        import pythoncom
        from win32com.client import GetActiveObject, gencache
        self.pc = pythoncom
        if getattr(sys, 'frozen', False):
            # Generate KOMPAS wrappers from the installed SDK on the target PC.
            import win32com
            import win32com.gen_py
            cache = os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'KOMPASColorManager', 'gen_py')
            os.makedirs(cache, exist_ok=True)
            win32com.__gen_path__ = cache
            win32com.gen_py.__path__ = [cache]
            gencache.is_readonly = False
            gencache.Rebuild(verbose=0)
        self.api = gencache.EnsureModule('{69AC2981-37C0-4379-84FD-5DD2F3C0A520}',0,1,0)
        self.app = self.cast(GetActiveObject('Kompas.Application.7'), 'IApplication')
        self.doc = self.app.ActiveDocument
        if self.doc is None: raise RuntimeError('Откройте сборку .a3d в КОМПАС-3D.')
        self.doc3d = self.cast(self.doc, 'IKompasDocument3D')
        self.top = self.cast(self.doc3d.TopPart, 'IPart7')
        if self.top.Detail: raise RuntimeError('Активный документ — деталь, а не сборка .a3d.')
        self.title = str(self.doc.Name or 'Сборка')
        self.warnings = []

    def cast(self, obj, name):
        if obj is None: raise RuntimeError(f'Интерфейс {name} недоступен')
        cls = getattr(self.api, name)
        return cls(obj._oleobj_.QueryInterface(cls.CLSID, self.pc.IID_IDispatch))

    def ensure_active(self):
        active = self.app.ActiveDocument
        if active is None or active._oleobj_.QueryInterface(self.pc.IID_IUnknown) != self.doc._oleobj_.QueryInterface(self.pc.IID_IUnknown):
            raise RuntimeError('Активная сборка изменилась. Вернитесь к исходной сборке или подключитесь заново.')

    def read(self, p):
        cp = self.cast(p.obj, 'IColorParam7')
        color=int(cp.Color)&0xffffff
        try: mode=int(cp.UseColor)
        except Exception:
            if p.name!='TopPart' or p.path: raise
            mode=-1
        return color,mode

    @staticmethod
    def color_matches(state, color, use, root=False):
        # Standalone models have no selectable color source in the UI. Some
        # servers return -1 for unsupported mode, even when RGB is valid.
        return state[0] == (int(color)&0xffffff) and (state[1] == int(use) or (root and use == 0 and state[1] == -1))

    def write(self, p, color, use, root=False):
        color=int(color)&0xffffff; use=int(use)
        errors=[]
        for reverse in (False,True):
            try:
                cp=self.cast(p.obj,'IColorParam7')
                if root:
                    # TopPart only has a model color; do not require the
                    # setter for an inapplicable/unknown inheritance mode.
                    try: mode=int(cp.UseColor)
                    except Exception: mode=-1
                    if mode not in (0,-1): cp.UseColor=0
                    cp.Color=color
                elif (use == 0) != reverse:
                    cp.UseColor=use; cp.Color=color
                else:
                    cp.Color=color; cp.UseColor=use
                if p.obj.Update() is False: raise RuntimeError('Update() вернул False')
                state=self.read(p)
                if self.color_matches(state,color,use,root): return
                errors.append(f'RGB {hexcolor(state[0])}, UseColor={state[1]}')
            except Exception as e: errors.append(str(e))
        raise RuntimeError(f'ожидалось RGB {hexcolor(color)}, UseColor={use}; фактически: '+ ' / '.join(errors))

    @staticmethod
    def array(raw):
        return [] if raw is None else list(raw) if isinstance(raw,(tuple,list)) else [raw]

    def property_text(self, obj, number):
        # System property IDs: 5 name, 7 note, 20 specification section.
        try:
            mgr=self.cast(self.app,'IPropertyMng'); keeper=self.cast(obj,'IPropertyKeeper')
            try:
                from win32com.client import VARIANT
                prop=mgr.GetProperty(VARIANT(self.pc.VT_EMPTY,None),float(number))
            except Exception: prop=mgr.GetProperty(None,float(number))
            if prop is None: return ''
            try:
                result=keeper.GetPropertyValue(prop,'',True)
                if isinstance(result,tuple) and len(result)>=2 and bool(result[0]):
                    if result[1] is not None and str(result[1]): return str(result[1])
            except Exception: pass
            try:
                raw=keeper.GetComplexPropertyValue(prop,False)
                if isinstance(raw,tuple): raw=next((v for v in raw if isinstance(v,str)), '')
                if raw:
                    node=ET.fromstring(raw)
                    return node.get('value') or ' '.join(x.get('value','') for x in node.iter('property')).strip() or ''.join(node.itertext()).strip()
            except Exception: pass
        except Exception: pass
        return ''

    def scan(self, nested=False):
        self.ensure_active(); self.warnings=[]; rows=[]
        def walk(parent, path, owner_file):
            if len(path)>50: self.warnings.append(f'{path}: превышена глубина 50'); return
            try:
                coll = self.cast(parent.Parts,'IParts7')
                count = int(coll.Count)
            except Exception as e:
                self.warnings.append(f'{path or "Корень"}: {e}'); return
            for i in range(count):
                pp=path+(i,)
                try:
                    try: raw=coll.Part(i)
                    except (AttributeError,TypeError): raw=coll.GetPart(i)
                    obj=self.cast(raw,'IPart7')
                    def opt(k,default=''):
                        try: return getattr(obj,k)
                        except Exception: return default
                    p=Part(pp,str(opt('Name','Компонент') or 'Компонент'),str(opt('Marking') or ''),str(opt('FileName') or ''),str(opt('Material') or ''),bool(obj.IsLocal),bool(obj.Standard),bool(obj.Detail),obj=obj)
                    p.section=self.property_text(obj,20); p.note=self.property_text(obj,7)
                    if p.file and not p.local and not ntpath.isabs(p.file) and not ntpath.splitdrive(p.file)[0] and owner_file:
                        candidate = ntpath.normpath(ntpath.join(ntpath.dirname(owner_file), p.file))
                        if os.path.isfile(candidate): p.file = candidate
                    # In recursive mode color leaf details; otherwise color top-level insertions including subassemblies.
                    try: p.color,p.use_color=self.read(p)
                    except Exception as e: p.error=str(e)
                    rows.append(p)
                    if nested and not p.detail: walk(obj,pp,p.file if p.file and ntpath.isabs(p.file) else owner_file)
                except Exception as e:
                    rows.append(Part(pp,'Недоступный компонент',error=str(e)))
        walk(self.top,(),str(self.doc.PathName or ""))
        return rows

    def source_objects(self, top, paint_bodies):
        objects = [Part((), 'TopPart', obj=top)]
        if not paint_bodies: return objects
        feature = self.cast(top, 'IFeature7')
        bodies=self.array(feature.ResultBodies)
        for i,item in enumerate(bodies):
            objects.append(Part((i,), f'Тело {i+1}', obj=self.cast(item,'IBody7')))
        # SDK v25: o3d_UnHistoried=79, o3d_face=6. Query the model
        # container, not the regular history tree, for imported operations.
        try: container=self.cast(top,'IModelContainer')
        except Exception as e: raise RuntimeError(f'Контейнер модели недоступен: {e}') from e
        if hasattr(container,'Objects'):
            ops=self.array(container.Objects(79))
        elif hasattr(container,'GetObjects'):
            ops=self.array(container.GetObjects(79))
        else:
            # Only used by lightweight test adapters; real COM must expose SDK method.
            if hasattr(self,'pc'): raise RuntimeError('IModelContainer.Objects недоступен')
            ops=[]
        for i,item in enumerate(ops):
            op=self.cast(item,'IModelObject')
            objects.append(Part((i,),f'Операция без истории {i+1}',obj=op))
        if ops:
            # Imported STEP/IGES geometry may carry per-face overrides.
            # Work on result-body faces, or operation faces if no bodies.
            owners=bodies or ops
            for i,owner in enumerate(owners):
                feat=self.cast(owner,'IFeature7')
                faces=self.array(feat.ModelObjects(6))
                if not faces: raise RuntimeError(f'Нет доступных граней импортированной геометрии {i+1}')
                for j,raw in enumerate(faces):
                    objects.append(Part((i,j),f'Грань {i+1}.{j+1}',obj=self.cast(raw,'IModelObject')))
        return objects

    def find_document(self, documents, path):
        # Item(path) can raise COM error if the document is absent. Enumerate to
        # establish ownership rather than closing an already-open user document.
        try:
            raw = documents.Item(path)
            if raw is not None: return raw
        except Exception:
            pass
        for i in range(int(documents.Count)):
            raw = documents.Item(i)
            if raw is None: continue
            doc = self.cast(raw, 'IKompasDocument')
            actual = str(doc.PathName or '')
            if actual and os.path.isfile(actual) and os.path.samefile(actual,path): return raw
        return None

    def transfer_source(self, path, color, backup_folder, paint_bodies=True):
        """Persist the actual occurrence RGB to TopPart and optional result bodies."""
        stage = 'открытие'; doc = None; new_document = False; backup = None; mutated = False
        try:
            if not os.path.isfile(path): raise RuntimeError('Файл исчез или недоступен')
            documents = self.cast(self.app.Documents, 'IDocuments')
            raw = self.find_document(documents,path)
            new_document = raw is None
            if new_document: raw = documents.Open(path, True, False)
            doc = self.cast(raw,'IKompasDocument')
            stage = 'проверка файла'
            actual = str(doc.PathName or '')
            if not actual or not os.path.samefile(actual,path):
                raise RuntimeError('Открыт другой файл; изменения запрещены')
            if doc.ReadOnly: raise RuntimeError('Документ только для чтения')
            if doc.Changed: raise RuntimeError('Документ уже изменён; сохраните или отмените изменения отдельно')
            doc3d = self.cast(doc,'IKompasDocument3D')
            top = self.cast(doc3d.TopPart,'IPart7')
            if not top.Detail: raise RuntimeError('Источник не является деталью')
            stage = 'активация исходного документа'
            if hasattr(doc,'Active') and not doc.Active: doc.Active=True
            stage = 'чтение TopPart, тел и импортированной геометрии'
            objects = self.source_objects(top,paint_bodies)
            old = [(p,self.read(p)) for p in objects]
            target = (int(color)&0xffffff,0)
            def matches(p,state): return self.color_matches(state,*target,root=p.name=='TopPart')
            changes=[(p,state) for p,state in old if not matches(p,state)]
            detail=f'RGB {hexcolor(color)}; тел {sum(p.name.startswith("Тело") for p in objects)}, операций без истории {sum(p.name.startswith("Операция") for p in objects)}, граней {sum(p.name.startswith("Грань") for p in objects)}'
            if not changes: return f'Уже задано ({detail})',None
            stage='резервирование'
            backup=backup_source(path,backup_folder) if backup_folder is not None else None
            before=os.stat(path); mutated=True; failures=[]
            # A TopPart failure must not prevent attempts on imported geometry.
            # Each individual failure is recorded and verified again before save.
            for p,state in changes:
                stage=f'изменение {p.name} ({hexcolor(state[0])} → {hexcolor(color)})'
                try:
                    if p.name=='TopPart': self.write(p,*target,root=True)
                    else: self.write(p,*target)
                except Exception as e: failures.append(f'{p.name}: {e}')
            stage='проверка перед сохранением'
            check=self.source_objects(self.cast(doc3d.TopPart,'IPart7'),paint_bodies)
            if len(check)!=len(objects): raise RuntimeError('Изменилось количество объектов')
            mismatches=[p.name for p in check if not matches(p,self.read(p))]
            partial=mismatches==['TopPart'] and len(check)>1
            if mismatches and not partial:
                raise RuntimeError('Не подтверждены: '+', '.join(mismatches[:12])+'; '+ ' | '.join(failures[:6])+'; файл не сохранён')
            if partial: self.warnings.append(f'{path}: TopPart не подтверждён; сохранены только подтверждённые цвета геометрии. '+ ' | '.join(failures[:6]))
            stage = 'Save()'
            if doc.Save() is False: raise RuntimeError('API Save() вернул False')
            if doc.Changed: raise RuntimeError('После Save документ всё ещё изменён')
            stage = 'контроль после сохранения'
            check = self.source_objects(self.cast(doc3d.TopPart,'IPart7'),paint_bodies)
            if len(check)!=len(objects) or any(not matches(p,self.read(p)) for p in check if not (partial and p.name=='TopPart')):
                raise RuntimeError('После Save параметры отличаются')
            after = os.stat(path)
            disk = 'файл обновлён' if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size) else 'метка файла не изменилась; проверьте повторным открытием'
            return f'{"ЧАСТИЧНО: TopPart не подтверждён, геометрия сохранена" if partial else "Сохранено"} ({detail}; {disk})',backup
        except Exception as e:
            raise RuntimeError(f'{stage}: {e}; копия: {backup or "нет"}. '+('Проверьте состояние открытого документа.' if mutated else 'Цвет источника не изменялся.')) from e
        finally:
            # Close only documents opened here and only if clean. Failed dirty
            # documents are intentionally left open for manual recovery.
            if doc is not None and new_document:
                try:
                    if not doc.Changed and not doc.Close(0): self.warnings.append(f'{path}: не удалось закрыть документ')
                except Exception as e: self.warnings.append(f'{path}: закрытие: {e}')
            try:
                if not self.doc.Active: self.doc.Active = True
            except Exception as e: self.warnings.append(f'Возврат к сборке: {e}')

    def rebuild(self):
        self.ensure_active()
        if not self.doc3d.RebuildDocument(): raise RuntimeError('Перестроение вернуло False; проверьте модель в КОМПАС.')
