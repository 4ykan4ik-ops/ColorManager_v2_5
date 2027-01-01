"""Fixed workspace tests. Run with an available desktop (Linux: xvfb-run)."""
import os
import tempfile
import unittest
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from unittest.mock import patch
from core import Part, ole, source_plan
from app import Manager, THEMES

class Backend:
    title='Сборка.a3d'
    warnings=[]
    def __init__(self,rows): self.rows=rows; self.transfers=[]
    def scan(self,nested): return self.rows
    def read(self,p): return p.color,p.use_color
    def write(self,p,color,use): p.color=color; p.use_color=use
    def rebuild(self): pass
    def transfer_source(self,path,color,folder,bodies): self.transfers.append((path,color,folder,bodies)); return 'OK',None

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.env=patch.dict(os.environ,{'APPDATA':self.tmp.name}); self.env.start(); self.addCleanup(self.env.stop)
        self.root=tk.Tk(); self.addCleanup(self.root.destroy); self.errors=[]; self.root.report_callback_exception=lambda *e:self.errors.append(e)
        self.m=Manager(self.root); self.root.update()
    def test_theme_contrast(self):
        def lum(color):
            rgb=[int(color[i:i+2],16)/255 for i in (1,3,5)]
            return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),rgb))
        for name,c in THEMES.items():
            for fg,bg in [('text','panel'),('muted','panel'),('text','entry'),('ink','accent'),('select_text','select'),('error','entry'),('ok','entry'),('warning','entry'),('secondary','panel')]:
                x,y=sorted([lum(c[fg]),lum(c[bg])]); self.assertGreaterEqual((y+.05)/(x+.05),4.5,(name,fg,bg))
    def test_fixed_layout(self):
        m=self.m
        def walk(w):
            yield w
            for child in w.winfo_children(): yield from walk(child)
        for geometry in ('1500x920','1200x760'):
            self.root.geometry(geometry); self.root.update()
            panels=[m.panels[k] for k in ('navigator','components','settings')]
            self.assertTrue(all(p.winfo_ismapped() for p in panels+[m.panels['log']]))
            self.assertEqual(len({(p.winfo_y(),p.winfo_height()) for p in panels}),1)
            self.assertEqual([int(p.grid_info()['column']) for p in panels],[0,1,2])
            self.assertEqual(int(m.apply_btn.master.grid_info()['row']),1)
            self.assertEqual(int(m.panels['log'].grid_info()['row']),2)
            self.assertLessEqual(m.panels['log'].winfo_rooty()+m.panels['log'].winfo_height(),self.root.winfo_rooty()+self.root.winfo_height())
            self.assertFalse(any(isinstance(w,(ttk.Panedwindow,tk.PanedWindow)) for w in walk(self.root)))
            self.assertFalse(any(isinstance(w,ttk.Combobox) for p in m.panel_headers.values() for w in walk(p)))
        self.assertFalse(self.errors,self.errors)
    def test_dark_nav(self):
        m=self.m; m.rows=[Part((0,0),'A',color=ole('#AAAAAA')),Part((0,1),'B'),Part((1,),'C')]; m.preview(); self.root.update()
        self.assertEqual(list(THEMES),['Тёмная']); self.assertFalse(hasattr(m,'theme_name')); self.assertEqual(m.log_widget.cget('background'),THEMES['Тёмная']['entry'])
        m.nav.selection_set('1'); m.nav_select(); self.root.update(); self.assertEqual(len(m.tree.get_children()),2); m.clear_nav(); self.root.update(); self.assertEqual(len(m.tree.get_children()),3)
        self.assertFalse(self.errors,self.errors)
    def test_commands_independent(self):
        m=self.m; old=ole('#AAAAAA'); p=Part((0,),'A',file=r'C:\parts\a.m3d',color=old); m.rows=[p]; m.backend=Backend(m.rows); m.preview(); self.root.update(); expected=m.proposed[p.key]
        m.auto_transfer.set(False); m.apply_btn.invoke(); self.assertEqual(p.color,expected); self.assertEqual(m.backend.transfers,[])
        # Change proposed palette; transfer must still use the color already applied.
        m.single_rgb.set('#123456'); m.choose_single(); self.assertNotEqual(m.proposed[p.key],p.color)
        m.backup.set(False); m.backup_state(); self.assertEqual(str(m.backup_entry.cget('state')),'readonly')
        with patch('app.source_plan',lambda parts:source_plan(parts,True)):
            m.source_btn.invoke()
        self.assertEqual(m.backend.transfers,[(p.file,expected,None,True)])
        m.undo_btn.invoke(); self.assertEqual(p.color,old); self.assertFalse(self.errors,self.errors)
    def test_no_reports_and_copy(self):
        m=self.m; m.rows=[Part((0,),'A')]; m.preview(); m.addlog('Тест'); m.log_widget.focus_force(); self.root.update(); m.log_widget.tag_add('sel','1.0','end-1c'); m.log_widget.event_generate('<Control-c>'); self.root.update(); self.assertIn('Тест',self.root.clipboard_get())
        self.assertFalse(any(hasattr(m,a) for a in ('export','report_path','output_dir','copy_log'))); self.assertEqual(list(Path(self.tmp.name).glob('*.csv')),[])
    def test_two_color_cells_and_popup(self):
        m=self.m; m.rows=[Part((i,),f'Деталь {i}',color=ole('#123456')) for i in range(60)]; m.preview(); self.root.update()
        self.assertEqual(tuple(map(str,m.tree['show'])),('headings',)); self.assertEqual(m.tree['columns'][:2],('old','new')); self.assertEqual(m.tree.set('1','old'),''); self.assertEqual(m.tree.set('1','new'),'')
        self.assertEqual(m.cell_widgets[('1','old')].swatch_hex,'#123456')
        m.cell_widgets[('1','new')].event_generate('<Button-1>',x=5,y=5); self.root.update(); pop=m.palette_popup; self.assertIsNotNone(pop)
        def walk(w):
            yield w
            for c in w.winfo_children(): yield from walk(c)
        sw=next(w for w in walk(pop) if isinstance(w,tk.Label) and getattr(w,'swatch_hex',None)=='#000000'); sw.event_generate('<Button-1>',x=2,y=2); self.root.update(); self.assertIsNone(m.palette_popup); self.assertEqual(m.proposed['1'],ole('#000000')); self.assertEqual(m.rows[0].color,ole('#123456')); self.assertEqual(m.cell_widgets[('1','new')].swatch_hex,'#000000')
        m.tree.yview_moveto(.9); self.root.update(); self.assertNotIn(('1','old'),m.cell_widgets); self.assertTrue(any(int(r)>40 for r,c in m.cell_widgets)); self.assertFalse(self.errors,self.errors)
        m.tree.yview_moveto(0); self.root.update(); m.tree.selection_set('1'); m.copy_tree(m.tree); self.assertTrue(self.root.clipboard_get().startswith('#123456\t#000000'))
        m.open_color_popup('1'); self.root.update(); pop=m.palette_popup; entry=next(w for w in walk(pop) if isinstance(w,ttk.Entry)); entry.delete(0,'end'); entry.insert(0,'#ABCDEF'); next(w for w in walk(pop) if isinstance(w,ttk.Button) and w.cget('text')=='+ Свой цвет').invoke(); self.root.update(); self.assertIn('#ABCDEF',m.user_colors); self.assertEqual(m.proposed['1'],ole('#ABCDEF')); self.assertFalse(self.errors,self.errors)

    def test_defaults_palette_override_and_auto_transfer(self):
        m=self.m; self.assertFalse(m.backup.get()); self.assertTrue(m.auto_transfer.get()); self.assertEqual(len(m.palette_colors()),106)
        p=Part((0,),'A',file=r'C:\parts\a.m3d',color=ole('#AAAAAA')); m.rows=[p]; m.backend=Backend(m.rows); m.preview(); self.root.update()
        m.color_target=(p.key,p.signature); m.swatch_choose('#123456'); self.assertEqual(m.proposed[p.key],ole('#123456'))
        with patch('app.source_plan',lambda parts:source_plan(parts,True)):
            m.apply_btn.invoke()
        self.assertEqual(m.backend.transfers,[(p.file,ole('#123456'),None,True)])
    def test_compact_palette_and_brand(self):
        m=self.m; self.assertEqual(len(m.swatches.winfo_children()),16); m.toggle_palette(); self.assertEqual(len(m.swatches.winfo_children()),106); m.toggle_palette(); self.assertEqual(len(m.swatches.winfo_children()),16)
        m.palette.set('Фирменная СТК'); m.preview(); self.assertIn('#002147',m.palette_colors()); self.assertIn('#43CA2B',m.palette_colors()); self.assertEqual(len(m.swatches.winfo_children()),7)
    def test_native_scrollbar_drag(self):
        m=self.m; m.rows=[Part((i,),f'Деталь {i}') for i in range(100)]; m.preview(); self.root.update()
        parent=m.tree.master; v=next(w for w in parent.winfo_children() if isinstance(w,ttk.Scrollbar) and str(w.cget('orient'))=='vertical'); x=v.winfo_width()//2; y=next(y for y in range(v.winfo_height()) if 'thumb' in v.identify(x,y))
        v.event_generate('<ButtonPress-1>',x=x,y=y+2); v.event_generate('<B1-Motion>',x=x,y=v.winfo_height()-10); v.event_generate('<ButtonRelease-1>',x=x,y=v.winfo_height()-10); self.root.update(); self.assertGreater(m.tree.yview()[0],0.2)
    def test_user_backup_folder(self):
        m=self.m; self.assertFalse(m.backup.get())
        with patch('app.filedialog.askdirectory',return_value=self.tmp.name): m.choose_backup_dir()
        self.assertEqual(m.backup_dir.get(),self.tmp.name); self.assertEqual(m.read_config()['backup_dir'],self.tmp.name)
    def test_large_assembly_reuses_cells_and_selection_does_not_rebuild(self):
        m=self.m
        m.rows=[Part((i,),f'Деталь {i}',file=f'part{i}.m3d',color=(i*7919)&0xffffff) for i in range(5000)]
        m.preview(); self.root.update()
        self.assertEqual(len(m.tree.get_children()),5000)
        initial_palette=tuple(m.swatches.winfo_children())
        with patch.object(m,'preview',wraps=m.preview) as preview, patch.object(m,'render',wraps=m.render) as render:
            for i in range(20):
                m.tree.selection_set(str(i+1)); self.root.update()
            self.assertEqual(preview.call_count,0); self.assertEqual(render.call_count,0)
        self.assertEqual(tuple(m.swatches.winfo_children()),initial_palette)
        for i in range(20):
            m.tree.yview_moveto(i/20); self.root.update()
        self.assertLessEqual(len(m.cell_widgets)+len(m.cell_pool),2*(m.tree.winfo_height()//20+3))
        self.assertEqual(len(m.tree.get_children()),5000)
        self.assertFalse(self.errors,self.errors)

    def test_pattern_fits_window_and_reuses_image(self):
        m=self.m
        for geometry in ('1500x920','1920x1080','1200x760'):
            self.root.geometry(geometry); self.root.update()
            self.root.after(220,self.root.quit); self.root.mainloop()
            expected=(m.pattern_label.winfo_width(),m.pattern_label.winfo_height())
            self.assertEqual(m.pattern_size,expected)
            self.assertTrue(m.pattern_images)
            self.assertEqual(len(m.pattern_images),len(m.pattern_rects))
            self.assertEqual([(im.width(),im.height()) for im in m.pattern_images],[(r-x,t-y) for x,y,r,t in m.pattern_rects])
            self.assertLess(sum(im.width()*im.height() for im in m.pattern_images),expected[0]*expected[1]//3)
            images=tuple(m.pattern_images); m.resize_pattern(); self.assertEqual(images,tuple(m.pattern_images))
        m.schedule_pattern(); self.assertIsNotNone(m.pattern_job)
        m.cancel_pattern(); self.assertIsNone(m.pattern_job)
        self.assertFalse(self.errors,self.errors)

    def test_checkbox_state_and_scroll_colors(self):
        m=self.m
        def walk(w):
            yield w
            for child in w.winfo_children(): yield from walk(child)
        checks=[w for w in walk(self.root) if isinstance(w,ttk.Checkbutton)]
        self.assertEqual(len(checks),5); self.assertEqual(len(m.check_images),9)
        backup=next(w for w in checks if 'резервной' in w.cget('text'))
        self.assertFalse(m.backup.get()); backup.invoke(); self.assertTrue(m.backup.get()); backup.invoke(); self.assertFalse(m.backup.get())
        style=ttk.Style(self.root)
        self.assertEqual(style.lookup('Vertical.TScrollbar','background'),m.ui['scroll'])
        self.assertEqual(style.lookup('Horizontal.TScrollbar','troughcolor'),m.ui['scroll_track'])
        self.assertFalse(self.errors,self.errors)

    def test_preview_preserves_scroll_and_palette_widgets(self):
        m=self.m; m.rows=[Part((i,),f'Деталь {i}',color=i) for i in range(1000)]
        m.preview(); self.root.update(); m.tree.yview_moveto(.6); self.root.update()
        y=m.tree.yview()[0]; palette=tuple(m.swatches.winfo_children())
        m.shuffle(); self.root.update()
        self.assertAlmostEqual(m.tree.yview()[0],y,places=3)
        self.assertEqual(tuple(m.swatches.winfo_children()),palette)
        self.assertFalse(self.errors,self.errors)

    def test_pattern_partition_exact(self):
        rects=Manager.uncovered_rects(100,100,[(10,10,90,90),(0,0,20,20)])
        points=[(x,y) for l,u,r,t in rects for x in range(l,r) for y in range(u,t)]
        expected={(x,y) for x in range(100) for y in range(100) if not (10<=x<90 and 10<=y<90) and not (x<20 and y<20)}
        self.assertEqual(set(points),expected); self.assertEqual(len(points),len(expected))

    def test_log_single_storage_and_limit(self):
        m=self.m
        for i in range(2300): m.addlog(f'OK запись {i}')
        text=m.log_widget.get('1.0','end-1c')
        self.assertFalse(hasattr(m,'log')); self.assertLessEqual(len(text.splitlines()),2000)
        self.assertIn('OK запись 2299',text); self.assertNotIn('OK запись 0\n',text)

    def test_undo_does_not_keep_com_object(self):
        m=self.m; obj=object(); p=Part((0,),'A',color=ole('#AAAAAA'),obj=obj)
        m.rows=[p]; m.backend=Backend(m.rows); m.auto_transfer.set(False); m.preview(); m.apply()
        self.assertIsNone(m.undo[0][0].obj); self.assertIs(p.obj,obj)
        m.restore(); self.assertEqual(p.color,ole('#AAAAAA'))

if __name__=='__main__': unittest.main()
