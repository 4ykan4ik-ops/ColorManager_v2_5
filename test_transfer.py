import unittest
import tempfile
from pathlib import Path
from types import SimpleNamespace as Obj
from core import Kompas, Part, ole, source_plan

class Model:
    def __init__(self, color, use=0):
        self.Color=color; self.UseColor=use; self.Detail=True; self.updates=0
    def Update(self): self.updates+=1; return True

class Document:
    def __init__(self,path,top):
        self.PathName=str(path); self.TopPart=top; self.ReadOnly=False; self.Changed=False; self.closed=False; self.saves=0
    def Save(self):
        self.saves+=1; self.Changed=False; Path(self.PathName).write_text(str(self.TopPart.Color))
    def Close(self,mode): self.closed=True; return True

class Documents:
    def __init__(self,doc,opened): self.doc=doc; self.opened=opened
    @property
    def Count(self): return int(self.opened)
    def Item(self,index):
        if self.opened: return self.doc
        raise LookupError(index)
    def Open(self,path,visible,readonly): self.opened=True; return self.doc

class FakeKompas(Kompas):
    def __init__(self,doc,opened=False):
        self.doc=Obj(Active=True); self.app=Obj(Documents=Documents(doc,opened)); self.warnings=[]
    def cast(self,obj,name): return obj
    def write(self,p,color,use,**kw):
        super().write(p,color,use,**kw); self.app.Documents.doc.Changed=True

class Tests(unittest.TestCase):
    def test_plan_actual_and_conflict(self):
        a=Part((0,),'A',file=r'C:\parts\a.m3d',color=ole('#123456'))
        b=Part((1,),'B',file=r'C:\parts\a.m3d',color=ole('#123456'))
        self.assertEqual(source_plan([a,b],True)[0],[(a.file,a.color)])
        b.color=ole('#654321'); self.assertFalse(source_plan([a,b],True)[0])
    def run_case(self,body_enabled=True,backup=True,opened=False,dirty=False):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'p.m3d'; path.write_text('original'); folder=Path(d)/'copies'; folder.mkdir()
            top=Model(1); body=Model(2,2); top.ResultBodies=body # single VT_DISPATCH
            doc=Document(path,top); doc.Changed=dirty; k=FakeKompas(doc,opened)
            target=ole('#123456')
            if dirty:
                with self.assertRaisesRegex(RuntimeError,'уже изменён'): k.transfer_source(str(path),target,str(folder),body_enabled)
                self.assertEqual(doc.saves,0); self.assertFalse(doc.closed); return
            result,copy=k.transfer_source(str(path),target,str(folder) if backup else None,body_enabled)
            self.assertEqual(top.Color,target); self.assertEqual(body.Color,target if body_enabled else 2)
            self.assertEqual(doc.saves,1); self.assertEqual(doc.closed,not opened)
            if backup: self.assertEqual(Path(copy).read_text(),'original')
            else: self.assertIsNone(copy); self.assertFalse(list(folder.iterdir()))
    def test_bodies_and_backup(self): self.run_case()
    def test_root_only_no_backup(self): self.run_case(False,False,True)
    def test_dirty_document_not_saved(self): self.run_case(opened=True,dirty=True)
    def test_root_already_correct_body_not(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'p.m3d'; path.write_text('original'); target=ole('#123456'); top=Model(target); body=Model(2); top.ResultBodies=(body,); doc=Document(path,top); k=FakeKompas(doc)
            k.transfer_source(str(path),target,None); self.assertEqual(body.Color,target); self.assertEqual(doc.saves,1)
    def test_imported_faces_and_operation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'imported.m3d'; path.write_text('original'); top=Model(1); body=Model(2); operation=Model(3); face1=Model(4); face2=Model(5,2)
            top.ResultBodies=(body,); top.Objects=lambda kind:(operation,) if kind==79 else (); body.ModelObjects=lambda kind:(face1,face2) if kind==6 else ()
            doc=Document(path,top); k=FakeKompas(doc); target=ole('#FFAA33')
            result,_=k.transfer_source(str(path),target,None)
            self.assertTrue(result.startswith('Сохранено')); self.assertEqual(doc.saves,1)
            for obj in (top,body,operation,face1,face2): self.assertEqual((obj.Color,obj.UseColor),(target,0))
    def test_unknown_root_mode_valid_rgb(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'p.m3d'; path.write_text('original'); top=Model(1,-1); top.ResultBodies=Model(2); doc=Document(path,top); k=FakeKompas(doc)
            result,_=k.transfer_source(str(path),ole('#112233'),None)
            self.assertTrue(result.startswith('Сохранено')); self.assertEqual(top.UseColor,-1); self.assertEqual(top.Color,ole('#112233'))
    def test_root_rejected_geometry_verified_partial(self):
        class RejectRoot(Model):
            def Update(self): self.Color=1; return True
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'p.m3d'; path.write_text('original'); top=RejectRoot(1); body=Model(2); top.ResultBodies=body; doc=Document(path,top); k=FakeKompas(doc)
            result,_=k.transfer_source(str(path),ole('#112233'),None)
            self.assertTrue(result.startswith('ЧАСТИЧНО')); self.assertEqual(body.Color,ole('#112233')); self.assertEqual(doc.saves,1)
    def test_failed_face_does_not_save(self):
        class RejectFace(Model):
            def Update(self): self.Color=1; return True
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'p.m3d'; path.write_text('original'); top=Model(1); body=Model(2); op=Model(3); face=RejectFace(1); top.ResultBodies=body; top.Objects=lambda kind:op; body.ModelObjects=lambda kind:face; doc=Document(path,top); k=FakeKompas(doc)
            with self.assertRaisesRegex(RuntimeError,'Грань'): k.transfer_source(str(path),ole('#112233'),None)
            self.assertEqual(doc.saves,0); self.assertEqual(path.read_text(),'original')
if __name__=='__main__': unittest.main()
