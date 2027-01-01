# -*- coding: utf-8 -*-
import json
import tempfile
import os
import sys
from pathlib import Path
from datetime import datetime
from dataclasses import replace
import traceback
import tkinter as tk
from tkinter import ttk, font as tkfont, filedialog, colorchooser
from PIL import Image, ImageTk
from core import Kompas, PALETTES, MODES, plan, hexcolor, ole, source_plan

# STK corporate dark UI. HEX tokens from brand guide, with derived dark surfaces.
THEMES={'Тёмная': dict(bg='#091A30',head='#002147',panel='#102842',entry='#0C223B',row2='#112B46',border='#34536D',text='#EEF2F4',muted='#B0C3D0',ink='#002147',error='#FF9D9D',ok='#43CA2B',warning='#F4C47C',accent='#43CA2B',accent_active='#65E14F',accent_pressed='#33B522',secondary='#A9C5D6',tertiary='#B0C3D0',select='#234C70',button='#245578',hover='#32688D',pressed='#19405F',disabled='#23384C',disabled_text='#A0B1BF',heading='#183B59',scroll='#607F96',scroll_hover='#7595AD',scroll_pressed='#526E84',scroll_track='#172D43',focus='#43CA2B',select_text='#FFFFFF')}
BRAND_COLORS=['#002147','#43CA2B','#7496AA','#00B2F5','#EEF2F4','#000AFF','#00F5A5']

ASSETS=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
TARGET_HINT='Нажмите «Новый цвет» в таблице.'
class Manager:
    def __init__(self, root):
        self.root=root; self.backend=None; self.rows=[]; self.proposed={}; self.undo=[]; self.undo_nested=False; self.loaded_nested=True; self.seed=0; self.single='#3976BD'
        self.nested=tk.BooleanVar(value=True); self.skip=tk.BooleanVar(value=True)
        self.backup=tk.BooleanVar(value=False); self.auto_transfer=tk.BooleanVar(value=True); self.paint_bodies=tk.BooleanVar(value=True); self.backup_dir=tk.StringVar(value=str(Path.home() / 'KOMPAS_Color_Backups')); self.single_rgb=tk.StringVar(value=self.single)
        self.mode=tk.StringVar(value=MODES[0]); self.palette=tk.StringVar(value='Спектр RGB (106)'); self.search=tk.StringVar(); self.status=tk.StringVar(value='Нет подключения'); self.summary=tk.StringVar(value='Откройте сборку и подключите КОМПАС.'); self.custom=None; self.palette_expanded=False; self.user_colors=[]; self.overrides={}; self.color_target=None; self.target_text=tk.StringVar(value=TARGET_HINT)
        self.config_file=Path(os.environ.get('APPDATA',str(Path.home()))) / 'KOMPAS_Color_Manager' / 'workspace_v25.json'
        self.config=self.read_config()
        for c in self.config.get('user_colors',[]) if isinstance(self.config.get('user_colors'),list) else []:
            try: self.user_colors.append(hexcolor(ole(c)))
            except Exception: pass
        if isinstance(self.config.get('backup_dir'),str): self.backup_dir.set(self.config['backup_dir'])
        
        self.panels={}; self.panel_headers={}; self.nav_prefix=''; self.nav_building=False; self.nav_signature=None
        root.title('KOMPAS Assembly Color Manager | v2.5 / СТК PORTABLE'); root.geometry('1500x920'); root.minsize(1200,760)
        families={name.casefold():name for name in tkfont.families(root)}
        self.font_family=next((families[n] for n in ('montserrat','arial','segoe ui','noto sans','dejavu sans') if n in families),tkfont.nametofont('TkDefaultFont').actual('family'))
        self.font_available='montserrat' in families
        self.font_medium=families.get('montserrat medium',self.font_family)
        self.font_semibold=self.font_medium
        self.font_extra=families.get('montserrat extrabold',families.get('montserrat extra bold',self.font_family))
        self.fonts={
            'body':(self.font_family,9),
            'small':(self.font_family,8),
            'medium':(self.font_medium,9),
            'section':(self.font_semibold,10,'normal' if self.font_semibold!=self.font_family else 'bold'),
            'panel':(self.font_semibold,13,'normal' if self.font_semibold!=self.font_family else 'bold'),
            'title':(self.font_extra,17,'normal' if self.font_extra!=self.font_family else 'bold'),
            'command':(self.font_semibold,10,'normal' if self.font_semibold!=self.font_family else 'bold'),
            'heading':(self.font_semibold,9,'normal' if self.font_semibold!=self.font_family else 'bold'),
        }
        for name in ('TkDefaultFont','TkTextFont','TkMenuFont','TkHeadingFont','TkCaptionFont','TkSmallCaptionFont','TkIconFont','TkTooltipFont'):
            try: tkfont.nametofont(name).configure(family=self.font_family,size=9)
            except tk.TclError: pass
        self.ui = self.setup_theme()
        C=self.ui
        root.configure(bg=C['bg'])
        # Corporate dark command surface; fixed layout.
        header=ttk.Frame(root,padding=(20,7),style='Header.TFrame'); header.pack(fill='x')
        brand=ttk.Frame(header,style='Header.TFrame'); brand.pack(side='left')
        self.brand_logo=tk.PhotoImage(file=str(ASSETS/'stk_logo.png'))
        self.app_icon=tk.PhotoImage(file=str(ASSETS/'stk_icon.png'))
        root.iconphoto(True,self.app_icon)
        ttk.Label(brand,image=self.brand_logo,style='Title.TLabel').pack(side='left',padx=(0,18))
        labels=ttk.Frame(brand,style='Header.TFrame'); labels.pack(side='left')
        ttk.Label(labels,text='KOMPAS Assembly Color Manager',style='Title.TLabel').pack(anchor='w')
        ttk.Label(labels,text='СТК / Инженерные инструменты  ·  КОМПАС-3D v25 / API 7',style='Subtitle.TLabel').pack(anchor='w')
        ttk.Label(header,text='СТК PORTABLE   /   2.5',style='Subtitle.TLabel').pack(side='right')
        self.brand_line=tk.PhotoImage(file=str(ASSETS/'ui_assets'/'brand_line.png'))
        line=tk.Canvas(root,height=3,bg=C['bg'],highlightthickness=0,bd=0); line.pack(fill='x'); line.create_image(0,0,image=self.brand_line,anchor='nw')
        ttk.Separator(root,orient='horizontal').pack(fill='x')
        toolbar=ttk.Frame(root,padding=(18,4),style='Header.TFrame'); toolbar.pack(fill='x')
        ttk.Button(toolbar,style='HeaderPrimary.TButton',text='Подключить КОМПАС',command=self.connect).pack(side='left',padx=(0,8))
        ttk.Button(toolbar,style='HeaderNormal.TButton',text='Обновить состав',command=self.reload).pack(side='left',padx=(0,12))
        ttk.Label(toolbar,textvariable=self.status,style='HeaderStatus.TLabel',wraplength=650).pack(side='left',fill='x',expand=True)
        # Fixed layout: no splitters, floating panels or drag/drop positions.
        work=ttk.Frame(root,padding=(16,12,16,12)); work.pack(fill='both',expand=True); self.work=work
        # A single pre-muted raster; fit only after the workspace settles.
        with Image.open(ASSETS/'ui_assets'/'pattern.png') as source:
            self.pattern_source=source.convert('RGB')
        self.pattern_images=[]; self.pattern_job=None; self.pattern_size=None; self.pattern_layout=None; self.pattern_rects=()
        self.pattern_label=tk.Canvas(work,bg=C['bg'],bd=0,highlightthickness=0)
        self.pattern_label.place(x=0,y=0,relwidth=1,relheight=1,bordermode='ignore'); self.root.tk.call("lower", self.pattern_label._w)
        work.bind('<Configure>',self.schedule_pattern,add='+')
        work.bind('<Destroy>',self.cancel_pattern,add='+')
        self.schedule_pattern()
        work.columnconfigure(0,weight=0,minsize=255)
        work.columnconfigure(1,weight=1,minsize=460)
        work.columnconfigure(2,weight=0,minsize=355)
        work.rowconfigure(0,weight=1,minsize=250)
        work.rowconfigure(1,weight=0)
        work.rowconfigure(2,weight=0)
        commands=ttk.Frame(work,padding=(0,2)); commands.grid(row=1,column=0,columnspan=3,sticky='ew',pady=(8,8))
        commands.columnconfigure((0,1,2),weight=1,uniform='commands')
        self.apply_btn=ttk.Button(commands,image=self.icons['play'],compound='left',text='Применить цвета в сборке',style='CommandPrimary.TButton',command=self.apply); self.apply_btn.grid(row=0,column=0,sticky='ew',padx=(0,5))
        self.source_btn=ttk.Button(commands,image=self.icons['layers'],compound='left',text='Применить цвета в деталях',style='Transfer.TButton',command=self.transfer_sources); self.source_btn.grid(row=0,column=1,sticky='ew',padx=5)
        self.undo_btn=ttk.Button(commands,image=self.icons['restore'],compound='left',text='Восстановить',style='Restore.TButton',command=self.restore); self.undo_btn.grid(row=0,column=2,sticky='ew',padx=(5,0))
        side_shell=self.make_panel('settings','03','Настройки'); side_shell.columnconfigure(0,weight=1); side_shell.rowconfigure(0,weight=1)
        self.settings_canvas=settings_canvas=tk.Canvas(side_shell,bg=C['panel'],highlightthickness=0,width=310,height=400)
        settings_canvas.grid(row=0,column=0,sticky='nsew'); side_scroll=ttk.Scrollbar(side_shell,orient='vertical',command=settings_canvas.yview); side_scroll.grid(row=0,column=1,sticky='ns'); settings_canvas.configure(yscrollcommand=side_scroll.set)
        side=ttk.Frame(settings_canvas,style='Panel.TFrame',padding=(2,0,6,0)); side.columnconfigure(0,weight=1)
        side_window=settings_canvas.create_window((0,0),window=side,anchor='nw')
        side.bind('<Configure>',lambda e:settings_canvas.configure(scrollregion=settings_canvas.bbox('all')))
        settings_canvas.bind('<Configure>',lambda e:settings_canvas.itemconfigure(side_window,width=e.width))
        def scroll_settings(e):
            settings_canvas.yview_scroll(-1 if getattr(e,'delta',0)>0 or getattr(e,'num',0)==4 else 1,'units')
        def bind_scroll(widget):
            # Leave comboboxes and entries free for their native keyboard/mouse behavior.
            if not isinstance(widget,(ttk.Combobox,ttk.Entry)):
                for event in ('<MouseWheel>','<Button-4>','<Button-5>'): widget.bind(event,scroll_settings,add='+')
            for child in widget.winfo_children(): bind_scroll(child)
        settings_canvas.bind('<MouseWheel>',scroll_settings); settings_canvas.bind('<Button-4>',scroll_settings); settings_canvas.bind('<Button-5>',scroll_settings)
        self.section(side,'01','Окрашивание').grid(row=0,column=0,sticky='ew',pady=(0,8))
        ttk.Label(side,text='Группировка',style='Muted.TLabel').grid(row=1,column=0,sticky='w')
        modes=ttk.Combobox(side,textvariable=self.mode,values=MODES,state='readonly',width=25); modes.grid(row=2,column=0,sticky='ew',pady=(2,5)); modes.bind('<<ComboboxSelected>>',lambda e:self.preview())
        palette_header=ttk.Frame(side,style='Panel.TFrame'); palette_header.grid(row=3,column=0,sticky='ew'); palette_top=ttk.Frame(palette_header,style='Panel.TFrame'); palette_top.pack(fill='x'); ttk.Label(palette_top,text='Цветовая палитра',style='Muted.TLabel').pack(side='left'); ttk.Button(palette_top,text='+ Цвет',width=7,command=self.add_custom_color).pack(side='right'); self.expand_palette_btn=ttk.Button(palette_top,text='Все цвета',width=10,command=self.toggle_palette); self.expand_palette_btn.pack(side='right',padx=4); ttk.Label(palette_header,textvariable=self.target_text,style='Muted.TLabel',wraplength=300,justify='left').pack(anchor='w')
        self.palbox=ttk.Combobox(side,textvariable=self.palette,values=list(PALETTES)+['Фирменная СТК','Своя палитра'],state='readonly'); self.palbox.grid(row=4,column=0,sticky='ew',pady=(2,3)); self.palbox.bind('<<ComboboxSelected>>',lambda e:self.preview())
        self.swatches=tk.Frame(side,bg=C['panel']); self.swatches.grid(row=5,column=0,sticky='ew',pady=(2,4))
        palette_actions=ttk.Frame(side,style='Panel.TFrame'); palette_actions.grid(row=6,column=0,sticky='ew'); palette_actions.columnconfigure((0,1),weight=1)
        ttk.Button(palette_actions,text='Свои цвета',command=self.edit_palette).grid(row=0,column=0,sticky='ew',padx=(0,4)); ttk.Button(palette_actions,text='Перемешать',command=self.shuffle).grid(row=0,column=1,sticky='ew',padx=(4,0))
        self.editor=ttk.Frame(side,style='Panel.TFrame'); self.editor.grid(row=7,column=0,sticky='ew',pady=(6,0)); self.editor.grid_remove(); self.palette_text=tk.StringVar()
        ttk.Label(self.editor,text='HEX-коды через пробел (до 256)' ,style='Muted.TLabel').pack(anchor='w'); ttk.Entry(self.editor,textvariable=self.palette_text).pack(fill='x',pady=4)
        editor_actions=ttk.Frame(self.editor,style='Panel.TFrame'); editor_actions.pack(fill='x'); ttk.Button(editor_actions,text='Применить палитру',command=self.save_palette).pack(side='left'); ttk.Button(editor_actions,text='Закрыть',command=self.editor.grid_remove).pack(side='right')
        rgb=ttk.Frame(side,style='Panel.TFrame'); rgb.grid(row=8,column=0,sticky='ew',pady=(5,3)); ttk.Label(rgb,text='Один цвет',style='Muted.TLabel').pack(side='left'); ttk.Button(rgb,text='Выбрать',command=self.choose_single).pack(side='right'); ttk.Entry(rgb,textvariable=self.single_rgb,width=10).pack(side='right',padx=6)
        ttk.Checkbutton(side,text='  Детали внутри подсборок',variable=self.nested,command=self.change_nested).grid(row=15,column=0,sticky='w')
        ttk.Checkbutton(side,text='  Исключать стандартные изделия',variable=self.skip,command=self.preview).grid(row=16,column=0,sticky='w')
        self.section(side,'02','Исходные файлы').grid(row=9,column=0,sticky='ew',pady=(7,4))
        ttk.Checkbutton(side,text='  Переносить цвета в файлы .m3d',variable=self.auto_transfer).grid(row=10,column=0,sticky='w',pady=(0,3))
        ttk.Checkbutton(side,text='  Окрашивать также тела в .m3d',variable=self.paint_bodies).grid(row=11,column=0,sticky='w')
        ttk.Checkbutton(side,text='  Сохранение резервной копии',variable=self.backup,command=self.backup_state).grid(row=12,column=0,sticky='w')
        ttk.Label(side,text='Папка резервных копий',style='Muted.TLabel').grid(row=13,column=0,sticky='w',pady=(5,2)); backup_line=ttk.Frame(side,style='Panel.TFrame'); backup_line.grid(row=14,column=0,sticky='ew'); self.backup_entry=ttk.Entry(backup_line,textvariable=self.backup_dir,width=18); self.backup_entry.pack(side='left',fill='x',expand=True); self.backup_button=ttk.Button(backup_line,text='Обзор…',command=self.choose_backup_dir); self.backup_button.pack(side='right',padx=(4,0))
        self.backup_state()
        ttk.Button(side,text='Сбросить ручные цвета',command=self.clear_overrides).grid(row=17,column=0,sticky='ew')
        bind_scroll(side)
        tablebox=self.make_panel('components','02','Состав сборки')
        filt=ttk.Frame(tablebox,style='Panel.TFrame'); filt.pack(fill='x',pady=(0,6)); ttk.Label(filt,text='Поиск',style='Muted.TLabel').pack(side='left'); ttk.Entry(filt,textvariable=self.search,width=20).pack(side='left',fill='x',expand=True,padx=7); self.search.trace_add('write',lambda *a:self.schedule_search())
        selectbar=ttk.Frame(tablebox,style='Panel.TFrame'); selectbar.pack(fill='x',pady=(0,8)); ttk.Button(selectbar,text='Выделить видимые',command=self.select_all).pack(side='left',padx=(0,5)); ttk.Button(selectbar,text='Снять выделение',command=self.clear_selection).pack(side='left'); ttk.Button(selectbar,text='Копировать',command=lambda:self.copy_tree(self.tree)).pack(side='left',padx=5)
        area=ttk.Frame(tablebox,style='Panel.TFrame'); area.pack(fill='both',expand=True); area.columnconfigure(0,weight=1); area.rowconfigure(0,weight=1)
        cols=('old','new','path','name','mark','material','kind','state')
        self.tree=ttk.Treeview(area,columns=cols,show='headings',selectmode='extended')
        for c,t,w in zip(cols,['Текущий цвет','Новый цвет','Поз.','Наименование','Обозначение','Материал','Тип','Статус'],[112,106,48,164,120,90,90,90]):
            self.tree.heading(c,text=t); self.tree.column(c,width=w,minwidth=w if c in ('old','new') else 48,stretch=c in ('name','mark','material','state'),anchor='center' if c in ('path','old','new') else 'w')
        self.tree.grid(row=0,column=0,sticky='nsew'); v=ttk.Scrollbar(area,orient='vertical',command=self.tree.yview); v.grid(row=0,column=1,sticky='ns'); h=ttk.Scrollbar(area,orient='horizontal',command=self.tree.xview); h.grid(row=1,column=0,sticky='ew')
        self.cell_widgets={}; self.cell_pool=[]; self.cell_job=None; self.visible_keys=(); self.palette_signature=None; self.search_job=None; self.palette_popup=None; self.row_lookup={}; self.cells_closed=False
        self.tree.bind('<Destroy>',self.cancel_cells,add='+')
        self.tree.configure(yscrollcommand=lambda *args:(v.set(*args),self.schedule_cells()),xscrollcommand=lambda *args:(h.set(*args),self.schedule_cells()))
        self.tree.bind('<<TreeviewSelect>>',self.selection_changed); self.tree.bind('<ButtonRelease-1>',self.rgb_click,add='+'); self.tree.bind('<ButtonRelease-1>',lambda e:self.schedule_cells(),add='+'); self.tree.bind('<Configure>',lambda e:self.schedule_cells()); self.tree.bind('<Return>',lambda e:self.open_color_popup(self.tree.focus())); self.tree.bind('<Control-c>',lambda e:self.copy_tree(self.tree)); self.tree.bind('<Button-3>',lambda e:self.copy_cell(e,self.tree))
        self.tree.tag_configure('odd',background=C['row2']); self.tree.tag_configure('error',foreground=C['error']); self.tree.tag_configure('skip',foreground=C['muted']); self.selected=set(); self.rendering=False
        stats=ttk.Label(tablebox,textvariable=self.summary,style='Muted.TLabel',wraplength=780); stats.pack(side='bottom',fill='x',pady=(7,0),before=area); tablebox.bind('<Configure>',lambda e:stats.configure(wraplength=max(300,e.width-24)))
        logbox=self.make_panel('log','04','Журнал операций')
        logarea=ttk.Frame(logbox,style='Panel.TFrame'); logarea.pack(fill='both',expand=True)
        self.log_widget=tk.Text(logarea,height=4,wrap='word',state='disabled',font=self.fonts['body'],bg=C['entry'],fg=C['text'],insertbackground=C['text'],selectbackground=C['select'],selectforeground=C['text'],relief='flat',highlightthickness=0,padx=10,pady=8); self.log_widget.pack(side='left',fill='both',expand=True); sb=ttk.Scrollbar(logarea,command=self.log_widget.yview); sb.pack(side='right',fill='y'); self.log_widget.configure(yscrollcommand=sb.set); self.bind_copy_text(self.log_widget)
        for tag,col in [('error',C['error']),('warning',C['warning']),('ok',C['ok'])]: self.log_widget.tag_configure(tag,foreground=col)
        nav=self.make_panel('navigator','01','Навигатор')
        ttk.Label(nav,text='Структура по позициям',style='Muted.TLabel').pack(anchor='w',pady=(0,4))
        navarea=ttk.Frame(nav,style='Panel.TFrame'); navarea.pack(fill='both',expand=True)
        self.nav=ttk.Treeview(navarea,show='tree',selectmode='browse',height=7); self.nav.column('#0',width=160,minwidth=80); self.nav.pack(side='left',fill='both',expand=True); ns=ttk.Scrollbar(navarea,command=self.nav.yview); ns.pack(side='right',fill='y'); self.nav.configure(yscrollcommand=ns.set); self.nav.bind('<<TreeviewSelect>>',self.nav_select)
        ttk.Button(nav,text='Весь состав',command=self.clear_nav).pack(fill='x',pady=(5,7))
        self.section(nav,'05','Свойства').pack(fill='x',pady=(2,6))
        self.detail=tk.StringVar(value='Выберите компонент в таблице.'); detail_area=ttk.Frame(nav,style='Panel.TFrame'); detail_area.pack(fill='x'); self.detail_label=tk.Text(detail_area,width=1,height=12,wrap='word',state='disabled',font=self.fonts['small'],bg=C['entry'],fg=C['text'],relief='flat',padx=5,pady=5,selectbackground=C['select'],selectforeground=C['select_text']); self.detail_label.pack(side='left',fill='both',expand=True); detail_scroll=ttk.Scrollbar(detail_area,orient='vertical',command=self.detail_label.yview); detail_scroll.pack(side='right',fill='y'); self.detail_label.configure(yscrollcommand=detail_scroll.set); self.detail.trace_add('write',lambda *a:self.set_detail()); self.set_detail(); self.bind_copy_text(self.detail_label); self.nav.bind('<Control-c>',lambda e:self.copy_tree(self.nav)); self.nav.bind('<Button-3>',lambda e:self.copy_cell(e,self.nav))
        footer=ttk.Frame(root,padding=(16,6),style='Panel.TFrame'); footer.pack(side='bottom',fill='x',before=work)
        ttk.Label(footer,text='Сборку .a3d сохраняйте вручную. Восстановление — только цвета в сборке.',style='Muted.TLabel').pack(side='left')
        ttk.Label(footer,text='СТК Portable 2.5  ·  API 7',style='Muted.TLabel').pack(side='right')
        # Grid geometry can change even if the outer window does not.
        for child in work.grid_slaves(): child.bind('<Configure>',self.schedule_pattern,add='+')
        self.enable_label_copy(self.root); self.root.protocol('WM_DELETE_WINDOW',self.close); self.preview()
        if not self.font_available: self.addlog('ИНФО: Montserrat не установлен. Временно используется '+self.font_family+'. Установка шрифта для работы не требуется.')

    def schedule_pattern(self,event=None):
        # Coalesce maximize/restore/drag events. Never run on table scrolling.
        if self.pattern_job is not None:
            self.root.after_cancel(self.pattern_job)
        self.pattern_job=self.root.after(150,self.resize_pattern)

    def cancel_pattern(self,event=None):
        if self.pattern_job is not None:
            self.root.after_cancel(self.pattern_job); self.pattern_job=None

    @staticmethod
    def uncovered_rects(width,height,covered):
        """Partition the visible backdrop, excluding opaque widgets."""
        rects=[(0,0,width,height)]
        for a,b,c,d in covered:
            rest=[]
            for x,y,r,t in rects:
                l,u,h,v=max(x,a),max(y,b),min(r,c),min(t,d)
                if l>=h or u>=v: rest.append((x,y,r,t)); continue
                rest.extend(q for q in ((x,y,r,u),(x,v,r,t),(x,u,l,v),(h,u,r,v)) if q[0]<q[2] and q[1]<q[3])
            rects=rest
        return tuple(rects)

    def resize_pattern(self):
        self.pattern_job=None
        canvas=self.pattern_label
        size=(canvas.winfo_width(),canvas.winfo_height())
        if min(size)<2: return
        width,height=size
        # Every direct grid child is opaque. Only the uncovered gaps need pixels.
        covered=tuple((w.winfo_x()-canvas.winfo_x(),w.winfo_y()-canvas.winfo_y(),w.winfo_x()-canvas.winfo_x()+w.winfo_width(),w.winfo_y()-canvas.winfo_y()+w.winfo_height()) for w in self.work.grid_slaves() if w.winfo_ismapped())
        layout=(size,covered)
        if layout==self.pattern_layout: return
        rects=self.uncovered_rects(width,height,covered)
        sw,sh=self.pattern_source.size
        scale=max(width/sw,height/sh)
        ox=(sw-width/scale)/2; oy=(sh-height/scale)/2
        # Release old Tk rasters BEFORE building the new ones. No full-screen raster.
        canvas.delete('pattern'); self.pattern_images.clear()
        for x,y,r,t in rects:
            box=(max(0,ox+x/scale),max(0,oy+y/scale),min(sw,ox+r/scale),min(sh,oy+t/scale))
            with self.pattern_source.resize((r-x,t-y),Image.Resampling.BILINEAR,box=box) as strip:
                image=ImageTk.PhotoImage(strip,master=self.root)
            self.pattern_images.append(image)
            canvas.create_image(x,y,image=image,anchor='nw',tags=('pattern',))
        self.pattern_rects=rects; self.pattern_size=size; self.pattern_layout=layout

    def read_config(self):
        try:
            path=self.config_file if self.config_file.exists() else next((self.config_file.with_name(n) for n in ('workspace_v24.json','workspace_v23.json','workspace_v22.json','workspace_v21.json','workspace_v20.json','workspace_v19.json','workspace_v18.json') if self.config_file.with_name(n).exists()), self.config_file)
            c=json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(c,dict): return {}
            return c
        except (OSError,ValueError,TypeError): return {}

    def save_config(self):
        try:
            self.config_file.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.config_file.with_suffix('.tmp'); tmp.write_text(json.dumps({'user_colors':self.user_colors,'backup_dir':self.backup_dir.get()},ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(self.config_file)
        except OSError as e: self.addlog('ПРЕДУПРЕЖДЕНИЕ: настройки UI не сохранены: '+str(e))

    def make_panel(self,key,num,title):
        frame=ttk.Frame(self.work,style='Card.TFrame',padding=(12,11)); self.panels[key]=frame
        positions={'navigator':(0,0,1),'components':(0,1,1),'settings':(0,2,1),'log':(2,0,3)}
        row,col,span=positions[key]
        frame.grid(row=row,column=col,columnspan=span,sticky='nsew',padx=(0,12) if key in ('navigator','components') else 0)
        header=ttk.Frame(frame,style='DockHead.TFrame'); header.pack(fill='x',pady=(0,6)); self.panel_headers[key]=header
        ttk.Label(header,image=self.icons[key],style='DockTitle.TLabel').pack(side='left',padx=(0,8)); ttk.Label(header,text=title,style='DockTitle.TLabel').pack(side='left')
        ttk.Separator(frame,orient='horizontal').pack(fill='x',pady=(0,8))
        content=ttk.Frame(frame,style='Panel.TFrame'); content.pack(fill='both',expand=True); return content

    def update_nav(self):
        sig=tuple((p.key,p.name) for p in self.rows)
        if sig==self.nav_signature: return
        self.nav_signature=sig; self.nav_building=True
        try:
            self.nav.delete(*self.nav.get_children()); self.nav.insert('','end',iid='all',text='Вся сборка',open=True)
            for p in self.rows:
                parent='all'; bits=p.key.split('.')
                for i in range(len(bits)):
                    key='.'.join(bits[:i+1])
                    if not self.nav.exists(key): self.nav.insert(parent,'end',iid=key,text=(key+'  '+p.name if i==len(bits)-1 else 'Подсборка '+key),open=i<1)
                    elif i==len(bits)-1: self.nav.item(key,text=key+'  '+p.name)
                    parent=key
            if not self.nav.exists(self.nav_prefix): self.nav_prefix=''
            self.nav.selection_set(self.nav_prefix or 'all')
        finally: self.nav_building=False

    def nav_select(self,e=None):
        if self.nav_building: return
        sel=self.nav.selection(); key=sel[0] if sel and sel[0]!='all' else ''
        if key==self.nav_prefix: return
        self.nav_prefix=key; self.render()
    def clear_nav(self):
        self.nav_prefix=''; self.nav.selection_set('all'); self.render()
    def update_inspector(self):
        if len(self.selected)>1: self.detail.set(f'Выбрано: {len(self.selected)} компонентов'); return
        key=next(iter(self.selected),self.nav_prefix)
        p=self.row_lookup.get(key)
        if p is None: self.detail.set('Выберите компонент в таблице.'); return
        proposed=self.proposed.get(p.key)
        self.detail.set(f'{p.key}  {p.name}\n\nОбозначение: {p.marking or "—"}\nНаименование: {p.name or "—"}\nРаздел спецификации: {p.section or "—"}\nПримечание: {p.note or "—"}\nМатериал: {p.material or "—"}\nТекущий RGB: {hexcolor(p.color) if not p.error else "—"}\nНовый RGB: {hexcolor(proposed) if proposed is not None else "—"}\n\nФайл: {p.file or "—"}')

    def icon(self,name,fg):
        # Small native raster line icons; no external files or font glyph dependency.
        im=tk.PhotoImage(master=self.root,width=20,height=20)
        paths={
          'play':[[(5,3),(16,10),(5,17),(5,3)]],
          'layers':[[(2,7),(10,2),(18,7),(10,12),(2,7)],[(2,11),(10,16),(18,11)],[(2,14),(10,19),(18,14)]],
          'restore':[[(4,6),(8,3),(13,3),(17,7),(17,12),(13,17),(7,17),(3,13)],[(4,2),(4,7),(9,7)]],
          'navigator':[[(10,2),(18,6),(18,14),(10,18),(2,14),(2,6),(10,2)],[(2,6),(10,10),(18,6)],[(10,10),(10,18)]],
          'components':[[(3,3),(17,3),(17,17),(3,17),(3,3)],[(3,8),(17,8)],[(3,13),(17,13)],[(9,3),(9,17)]],
          'settings':[[(3,5),(17,5)],[(3,10),(17,10)],[(3,15),(17,15)],[(7,3),(7,7)],[(13,8),(13,12)],[(8,13),(8,17)]],
          'properties':[[(4,2),(16,2),(16,18),(4,18),(4,2)],[(7,6),(13,6)],[(7,10),(13,10)],[(7,14),(13,14)]],
          'color':[[(10,2),(17,5),(18,12),(14,18),(6,18),(2,12),(3,5),(10,2)],[(6,7),(7,7)],[(12,6),(13,6)],[(14,11),(15,11)],[(7,13),(8,13)]],
          'files':[[(3,5),(8,5),(10,7),(18,7),(18,17),(3,17),(3,5)],[(3,5),(3,3),(9,3),(11,5),(16,5)]],
          'log':[[(4,2),(13,2),(17,6),(17,18),(4,18),(4,2)],[(13,2),(13,6),(17,6)],[(7,9),(14,9)],[(7,12),(14,12)],[(7,15),(12,15)]]}
        for path in paths[name]:
            for (x,y),(xx,yy) in zip(path,path[1:]):
                n=max(abs(xx-x),abs(yy-y),1)
                for k in range(n+1): im.put(fg,(round(x+(xx-x)*k/n),round(y+(yy-y)*k/n)))
        return im

    def setup_theme(self):
        C=THEMES['Тёмная']
        s=ttk.Style(self.root); s.theme_use('clam')
        s.configure('.',font=self.fonts['body'],background=C['panel'],foreground=C['text'],bordercolor=C['border'],lightcolor=C['border'],darkcolor=C['border'],focuscolor=C['focus'],troughcolor=C['entry'],fieldbackground=C['entry'],selectbackground=C['select'],selectforeground=C['select_text'])
        s.configure('TFrame',background=C['bg']); s.configure('Panel.TFrame',background=C['panel']); s.configure('Header.TFrame',background=C['head']); s.configure('TLabel',background=C['panel'],foreground=C['text']); s.configure('Muted.TLabel',foreground=C['muted']); s.configure('Status.TLabel',foreground=C['muted'],font=self.fonts['body'])
        s.configure('Title.TLabel',background=C['head'],foreground=C['text'],font=self.fonts['title']); s.configure('Subtitle.TLabel',background=C['head'],foreground=C['muted'],font=self.fonts['body'])
        s.configure('TButton',font=self.fonts['medium'],background=C['button'],foreground=C['text'],padding=(10,4),borderwidth=1,relief='flat'); s.map('TButton',background=[('disabled',C['disabled']),('pressed',C['pressed']),('active',C['hover'])],foreground=[('disabled',C['disabled_text'])],bordercolor=[('focus',C['focus'])])
        s.configure('Action.TButton',font=self.fonts['command'],padding=(14,5))
        s.configure('Muted.TLabel',font=self.fonts['small'])
        for name in ('Accent.TButton','Primary.TButton','HeaderPrimary.TButton','CommandPrimary.TButton'):
            s.configure(name,background=C['accent'],foreground=C['ink'],font=self.fonts['command'],padding=(14,5),borderwidth=1); s.map(name,background=[('disabled',C['disabled']),('pressed',C['accent_pressed']),('active',C['accent_active'])],foreground=[('disabled',C['disabled_text']),('!disabled',C['ink'])],bordercolor=[('focus',C['focus'])])
        
        self.icons={name:self.icon(name,C['ink'] if name=='play' else C['tertiary'] if name in ('layers','navigator','components','settings','log') else C['text']) for name in ('play','layers','restore','navigator','components','settings','log','properties','color','files')}
        # Native clam controls, except cached nine-slice button backgrounds.
        s.configure('Card.TFrame',background=C['panel'],borderwidth=1,relief='solid')
        for name,base,fg,hot in [('Transfer.TButton','#133A50',C['text'],'#1B5369'),('Restore.TButton','#1B3047',C['text'],'#294B62')]:
            s.configure(name,background=base,foreground=fg,font=self.fonts['command'],padding=(12,5),relief='flat',borderwidth=1)
            s.map(name,background=[('disabled',C['disabled']),('pressed',C['pressed']),('active',hot)],foreground=[('disabled',C['disabled_text']),('!disabled',fg)])
        s.configure('HeaderNormal.TButton',font=self.fonts['medium'],padding=(10,4))
        self.install_rounded_buttons(s)
        s.configure('TCheckbutton',background=C['panel'],foreground=C['text'],padding=(1,2),indicatorbackground=C['entry'],indicatorforeground=C['ink'])
        s.map('TCheckbutton',background=[('active',C['panel'])],foreground=[('disabled',C['muted'])])
        self.install_checkbuttons(s)
        s.configure('HeaderStatus.TLabel',background=C['head'],foreground=C['muted'])
        s.configure('TEntry',padding=4,insertcolor=C['text'],fieldbackground=C['entry']); s.map('TEntry',fieldbackground=[('disabled',C['disabled'])],foreground=[('disabled',C['disabled_text'])],bordercolor=[('focus',C['focus'])])
        s.configure('TCombobox',padding=4,arrowsize=13,arrowcolor=C['muted'],background=C['button']); s.map('TCombobox',fieldbackground=[('readonly',C['entry'])],foreground=[('readonly',C['text'])],selectbackground=[('readonly',C['entry'])],selectforeground=[('readonly',C['text'])],bordercolor=[('focus',C['focus'])],background=[('active',C['hover'])])
        self.root.option_add('*TCombobox*Listbox.font',self.fonts['body']); self.root.option_add('*TCombobox*Listbox.background',C['entry']); self.root.option_add('*TCombobox*Listbox.foreground',C['text']); self.root.option_add('*TCombobox*Listbox.selectBackground',C['select']); self.root.option_add('*TCombobox*Listbox.selectForeground',C['select_text'])
        s.configure('Treeview',background=C['entry'],fieldbackground=C['entry'],foreground=C['text'],rowheight=32,borderwidth=0); s.map('Treeview',background=[('selected',C['select'])],foreground=[('selected',C['select_text'])]); s.configure('Treeview.Heading',background=C['heading'],foreground=C['text'],font=self.fonts['heading'],padding=(5,9),relief='flat'); s.map('Treeview.Heading',background=[('active',C['hover'])])
        for orient in ('Vertical','Horizontal'):
            s.configure(orient+'.TScrollbar',background=C['scroll'],troughcolor=C['scroll_track'],arrowcolor=C['muted'],lightcolor=C['scroll'],darkcolor=C['scroll'],bordercolor=C['scroll_track'],borderwidth=0,arrowsize=14,gripcount=0); s.map(orient+'.TScrollbar',background=[('pressed',C['scroll_pressed']),('active',C['scroll_hover'])],lightcolor=[('pressed',C['scroll_pressed']),('active',C['scroll_hover'])],darkcolor=[('pressed',C['scroll_pressed']),('active',C['scroll_hover'])])
        s.configure('Treeview',font=self.fonts['body'])
        s.configure('TSeparator',background=C['border'],bordercolor=C['border'],lightcolor=C['border'],darkcolor=C['border']); s.configure('Dock.TLabel',foreground=C['muted'],font=self.fonts['heading']); s.configure('DockHead.TFrame',background=C['panel']); s.configure('DockTitle.TLabel',foreground=C['text'],font=self.fonts['panel']); s.configure('Section.TLabel',foreground=C['secondary'],font=self.fonts['section']); return C

    def install_checkbuttons(self,style):
        # Cached anti-aliased check marks; native ttk keyboard and mouse binding.
        states=('off','on','off_hover','on_hover','off_focus','on_focus','off_disabled','on_disabled','alternate')
        self.check_images={state:tk.PhotoImage(master=self.root,file=str(ASSETS/'ui_assets'/f'check_{state}.png')) for state in states}
        im=self.check_images
        style.element_create('STK.Check.indicator','image',im['off'],
            ('disabled','selected',im['on_disabled']),('disabled',im['off_disabled']),
            ('alternate',im['alternate']),('selected','focus',im['on_focus']),
            ('focus',im['off_focus']),('selected','active',im['on_hover']),
            ('active',im['off_hover']),('selected',im['on']),sticky='w')
        style.layout('TCheckbutton',[('Checkbutton.padding',{'sticky':'nswe','children':[
            ('STK.Check.indicator',{'side':'left','sticky':'w'}),
            ('Checkbutton.label',{'side':'left','sticky':'nswe'})]})])

    def install_rounded_buttons(self,style):
        # Shared immutable images; ttk handles hover/press/focus and stretching natively.
        self.button_images={}
        for kind,names in {'normal':('TButton','Action.TButton'),'primary':('Accent.TButton','Primary.TButton'),'header_normal':('HeaderNormal.TButton',),'header_primary':('HeaderPrimary.TButton',),'command_primary':('CommandPrimary.TButton',),'transfer':('Transfer.TButton',),'restore':('Restore.TButton',)}.items():
            images={state:tk.PhotoImage(master=self.root,file=str(ASSETS/'ui_assets'/f'{kind}_{state}.png')) for state in ('normal','active','pressed','disabled','focus')}
            self.button_images[kind]=images
            element=f'STK.{kind}.border'
            style.element_create(element,'image',images['normal'],('disabled',images['disabled']),('pressed',images['pressed']),('focus',images['focus']),('active',images['active']),border=(7,7,7,7),sticky='nsew')
            layout=[(element,{'sticky':'nsew','children':[('Button.padding',{'sticky':'nsew','children':[('Button.label',{'sticky':'nsew'})]})]})]
            for name in names: style.layout(name,layout)

    def section(self,parent,num,title):
        frame=ttk.Frame(parent,style='Panel.TFrame'); ttk.Label(frame,image=self.icons[{'01':'color','02':'files','05':'properties'}[num]],style='Section.TLabel').pack(side='left',padx=(0,5)); ttk.Label(frame,text=title,style='Section.TLabel').pack(side='left'); ttk.Separator(frame,orient='horizontal').pack(side='left',fill='x',expand=True,padx=(10,0)); return frame

    def addlog(self,text):
        line=f'{datetime.now():%H:%M:%S}  {text}'
        self.log_widget.configure(state='normal'); self.log_widget.insert('end',line+'\n', 'error' if 'ОШИБКА' in text.upper() else 'warning' if any(k in text.upper() for k in ('ПРЕДУПРЕЖДЕНИЕ','ПРОПУСК')) else 'ok' if text.startswith(('OK ', 'Восстановлено:')) else ()); 
        count=int(self.log_widget.index('end-1c').split('.')[0]);
        if count>2001: self.log_widget.delete('1.0',f'{count-2000}.0')
        self.log_widget.see('end'); self.log_widget.configure(state='disabled')
    def fail(self,e): self.addlog('ОШИБКА: '+str(e)); self.status.set('Ошибка — см. журнал')
    def backup_state(self):
        self.backup_entry.configure(state='normal' if self.backup.get() else 'readonly')
        self.backup_button.configure(state='normal')
    def choose_backup_dir(self):
        base=Path(self.backup_dir.get()).expanduser()
        path=filedialog.askdirectory(parent=self.root,initialdir=str(base if base.is_dir() else Path.home()),title='Папка резервных копий',mustexist=True)
        if path: self.backup_dir.set(path); self.save_config()
    def clipboard(self,text):
        if text: self.root.clipboard_clear(); self.root.clipboard_append(str(text))
        return 'break'
    def bind_copy_text(self,w):
        def select_all(e): w.tag_add('sel','1.0','end-1c'); return 'break'
        def copy(e):
            try: value=w.get('sel.first','sel.last')
            except tk.TclError: value=w.get('1.0','end-1c')
            return self.clipboard(value)
        w.bind('<Control-a>',select_all); w.bind('<Control-c>',copy); w.bind('<Button-3>',copy)
        # Disabled text widgets do not always acquire keyboard focus on click.
        w.bind('<Button-1>',lambda e:w.focus_set(),add='+')
    def set_detail(self):
        self.detail_label.configure(state='normal'); self.detail_label.delete('1.0','end'); self.detail_label.insert('1.0',self.detail.get()); self.detail_label.configure(state='disabled')
    def enable_label_copy(self,w):
        if isinstance(w,ttk.Label):
            def copy(e):
                v=w.cget('textvariable'); return self.clipboard(w.getvar(v) if v else w.cget('text'))
            w.bind('<Button-3>',copy)
        for child in w.winfo_children(): self.enable_label_copy(child)
    def cell_color(self,row,col):
        p=self.row_lookup.get(row)
        if p is None or p.error: return None
        if col=='old': return hexcolor(p.color)
        new=self.proposed.get(row)
        return hexcolor(new) if new is not None else None

    def copy_tree(self,w):
        rows=w.selection() or ((w.focus(),) if w.focus() else ())
        if w is self.tree:
            return self.clipboard('\n'.join('\t'.join([self.cell_color(k,'old') or '—',self.cell_color(k,'new') or '—',*map(str,w.item(k,'values')[2:])]) for k in rows))
        return self.clipboard('\n'.join(w.item(k,'text') for k in rows))
    def copy_cell(self,e,w):
        row=w.identify_row(e.y); col=w.identify_column(e.x)
        if not row: return 'break'
        if col=='#0': return self.clipboard(w.item(row,'text'))
        if not col: return 'break'
        name=w['columns'][int(col[1:])-1]
        return self.clipboard((self.cell_color(row,name) or '—') if w is self.tree and name in ('old','new') else w.set(row,name))

    def connect(self):
        self.status.set('Подключение к КОМПАС и чтение состава…'); self.root.update_idletasks()
        try:
            b=Kompas(); rows=b.scan(self.nested.get())
        except Exception as e:
            self.fail(f'Не удалось подключиться. Откройте КОМПАС-3D и сборку .a3d. {e}'); return
        if self.undo: self.addlog('История восстановления предыдущего подключения сброшена.')
        self.backend=b; self.overrides={}; self.color_target=None; self.target_text.set(TARGET_HINT); self.rows=rows; self.loaded_nested=self.nested.get(); self.undo=[]; self.selected=set(); self.nav_prefix=''; self.nav_signature=None; self.search.set(''); self.status.set(b.title); self.addlog(f'Подключение: {b.title}'); self.scan_warnings(); self.preview()
    def scan_warnings(self):
        for w in self.backend.warnings: self.addlog('ПРЕДУПРЕЖДЕНИЕ: '+w)
        for p in self.rows:
            if p.error: self.addlog(f'{p.key} {p.name}: {p.error}')
    def reload(self):
        if not self.backend: return
        self.status.set('Чтение состава сборки…'); self.root.update_idletasks()
        try:
            rows=self.backend.scan(self.nested.get()); self.rows=rows; self.loaded_nested=self.nested.get(); self.selected.intersection_update(p.key for p in rows); self.scan_warnings(); self.preview(); self.status.set(self.backend.title)
        except Exception as e: self.fail(e)
    def change_nested(self):
        if self.nested.get(): self.addlog('Вложенные вставки могут изменить документы подсборок.')
        if self.backend: self.reload()
        else: self.preview()
    def choose_single(self):
        try:
            color=hexcolor(ole(self.single_rgb.get().strip())); self.single_rgb.set(color)
            if self.color_target:
                key,sig=self.color_target; self.overrides[key]=(sig,ole(color)); self.target_text.set(f'{key}: {color} (к применению)')
            else: self.single=color; self.mode.set(MODES[4])
            self.preview()
        except Exception as e: self.fail(e)
    def palette_colors(self):
        if self.palette.get()=='Фирменная СТК': return list(dict.fromkeys([*BRAND_COLORS,*self.user_colors]))
        base=(self.custom or self.user_colors or PALETTES['Спектр RGB (106)']) if self.palette.get()=='Своя палитра' else PALETTES[self.palette.get()]
        return list(dict.fromkeys([*base,*self.user_colors]))
    def edit_palette(self): self.palette_text.set(' '.join(self.palette_colors())); self.editor.grid()
    def save_palette(self):
        try:
            colors=self.palette_text.get().replace(',',' ').replace(';',' ').split()
            if not 1<=len(colors)<=256: raise ValueError('Введите от 1 до 256 RGB-цветов.')
            self.custom=[hexcolor(ole(c)) for c in colors]; self.user_colors=list(dict.fromkeys(self.custom)); self.save_config(); self.palbox.configure(values=list(PALETTES)+['Фирменная СТК','Своя палитра']); self.palette.set('Своя палитра'); self.seed=0; self.editor.grid_remove(); self.preview()
        except Exception as e: self.fail(e)
    def add_custom_color(self):
        try: initial=hexcolor(ole(self.single_rgb.get()))
        except Exception: initial='#3976BD'
        _,value=colorchooser.askcolor(color=initial,parent=self.root,title='Добавить пользовательский RGB')
        if not value: return
        color=hexcolor(ole(value)); self.single_rgb.set(color)
        if color not in self.user_colors: self.user_colors.append(color)
        self.save_config(); self.swatch_choose(color)
    def rgb_click(self,e):
        row=self.tree.identify_row(e.y); col=self.tree.identify_column(e.x)
        if row and col=='#2' and self.tree.identify_region(e.x,e.y)=='cell':
            self.open_color_popup(row,e.x_root,e.y_root)

    def close_palette(self):
        popup=self.palette_popup; self.palette_popup=None
        if popup is not None and popup.winfo_exists(): popup.destroy()

    def open_color_popup(self,row,x=None,y=None):
        p=self.row_lookup.get(row)
        if p is None or p.error or (self.skip.get() and p.standard): return 'break'
        self.close_palette()
        popup=self.palette_popup=tk.Toplevel(self.root); popup.withdraw(); popup.title('Выбор цвета'); popup.transient(self.root); popup.resizable(False,False); popup.configure(bg=self.ui['panel']); popup.protocol('WM_DELETE_WINDOW',self.close_palette); popup.bind('<Escape>',lambda e:self.close_palette())
        frame=ttk.Frame(popup,style='Card.TFrame',padding=15); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='Выбор цвета',style='DockTitle.TLabel').pack(anchor='w'); ttk.Label(frame,text=f'{p.key} · {p.name}',style='Muted.TLabel',wraplength=400).pack(anchor='w',pady=(3,7))
        value=tk.StringVar(value=self.cell_color(row,'new') or self.cell_color(row,'old') or '#FFFFFF'); error=tk.StringVar()
        def choose(c,remember=False):
            try: c=hexcolor(ole(c.strip()))
            except Exception: error.set('Введите HEX, например #43CA2B.'); return
            live=self.row_lookup.get(row)
            if live is None or live.signature!=p.signature: self.close_palette(); return
            if remember and c not in self.user_colors: self.user_colors.append(c); self.save_config()
            self.overrides[row]=(p.signature,ole(c)); self.color_target=None; self.single_rgb.set(c); self.target_text.set(f'{p.key} · {p.name}: {c} (к применению)'); self.close_palette(); self.preview()
        colors=list(dict.fromkeys([*self.palette_colors(),*PALETTES['Спектр RGB (106)'],*self.user_colors]))
        gridbox=ttk.Frame(frame,style='Panel.TFrame'); gridbox.pack(fill='x')
        canvas=tk.Canvas(gridbox,width=408,height=min(244,((len(colors)+15)//16)*25+4),bg=self.ui['panel'],highlightthickness=0); canvas.pack(side='left',fill='x',expand=True)
        scroll=ttk.Scrollbar(gridbox,orient='vertical',command=canvas.yview); scroll.pack(side='left',fill='y'); canvas.configure(yscrollcommand=scroll.set)
        preview_box=ttk.Frame(gridbox,style='Panel.TFrame',padding=(10,4)); preview_box.pack(side='right',fill='y'); preview_color=tk.Label(preview_box,bg=self.ui['panel'],width=9,height=4,relief='solid',borderwidth=1); preview_color.pack(pady=(12,5)); ttk.Label(preview_box,text='Оттенок',style='Muted.TLabel').pack(); ttk.Label(preview_box,textvariable=value,style='Muted.TLabel').pack()
        def update_sample(*args):
            try: preview_color.configure(bg=hexcolor(ole(value.get())))
            except Exception: pass
        value.trace_add('write',update_sample); update_sample()
        content=ttk.Frame(canvas,style='Panel.TFrame'); canvas.create_window((0,0),window=content,anchor='nw'); content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        for i,c in enumerate(colors):
            sw=tk.Label(content,bg=c,width=3,height=1,borderwidth=1,relief='solid',cursor='hand2',takefocus=True,font=(self.font_family,8)); sw.swatch_hex=c; sw.grid(row=i//16,column=i%16,padx=1,pady=1); sw.bind('<Button-1>',lambda e,c=c:choose(c)); sw.bind('<Return>',lambda e,c=c:choose(c)); sw.bind('<Button-3>',lambda e,c=c:self.clipboard(c))
            for event in ('<MouseWheel>','<Button-4>','<Button-5>'): sw.bind(event,lambda e:canvas.yview_scroll(-1 if getattr(e,'delta',0)>0 or getattr(e,'num',0)==4 else 1,'units'))
        line=ttk.Frame(frame,style='Panel.TFrame'); line.pack(fill='x',pady=(10,4)); ttk.Label(line,text='HEX',style='Muted.TLabel').pack(side='left'); entry=ttk.Entry(line,textvariable=value,width=12); entry.pack(side='left',padx=6); ttk.Button(line,text='Выбрать',style='Primary.TButton',command=lambda:choose(value.get())).pack(side='left',padx=3); ttk.Button(line,text='+ Свой цвет',command=lambda:choose(value.get(),True)).pack(side='left',padx=3); entry.bind('<Return>',lambda e:choose(value.get()))
        ttk.Label(frame,textvariable=error,style='Muted.TLabel').pack(anchor='w'); ttk.Button(frame,text='Отмена',command=self.close_palette).pack(anchor='e')
        popup.update_idletasks(); w=popup.winfo_reqwidth(); h=popup.winfo_reqheight(); x=self.root.winfo_pointerx() if x is None else x; y=self.root.winfo_pointery() if y is None else y
        popup.geometry(f'+{max(0,min(x,popup.winfo_screenwidth()-w-12))}+{max(0,min(y,popup.winfo_screenheight()-h-55))}'); popup.deiconify(); popup.grab_set(); entry.focus_set()
        return 'break'

    def cancel_cells(self,e=None):
        if e is not None and e.widget is not self.tree: return
        self.cells_closed=True
        for attr in ('cell_job','search_job'):
            job=getattr(self,attr,None)
            if job is not None:
                self.root.after_cancel(job); setattr(self,attr,None)

    def schedule_search(self):
        if self.search_job is not None: self.root.after_cancel(self.search_job)
        self.search_job=self.root.after(120,self.run_search)

    def run_search(self):
        self.search_job=None; self.render()

    def schedule_cells(self):
        if not self.cells_closed and self.cell_job is None: self.cell_job=self.root.after_idle(self.draw_cells)

    def make_cell(self):
        tree=self.tree
        sw=tk.Label(tree,highlightthickness=1,highlightbackground=self.ui['border'],bd=0,font=self.fonts['small'],fg=self.ui['muted'])
        def click(e):
            row,col=sw.cell_key
            if col=='new': return self.open_color_popup(row,e.x_root,e.y_root)
            tree.selection_set(row); tree.focus(row); tree.focus_set(); return 'break'
        def enter(e):
            row,col=sw.cell_key
            if col=='new': return self.open_color_popup(row)
        sw.bind('<Button-1>',click); sw.bind('<Return>',enter)
        sw.bind('<Button-3>',lambda e:self.clipboard(sw.swatch_hex or '—'))
        for event in ('<MouseWheel>','<Button-4>','<Button-5>'):
            sw.bind(event,lambda e:tree.yview_scroll(-1 if getattr(e,'delta',0)>0 or getattr(e,'num',0)==4 else 1,'units'))
        sw.cell_key=None; sw.render_state=None; return sw

    def draw_cells(self):
        self.cell_job=None
        if self.cells_closed: return
        tree=self.tree; width=tree.winfo_width(); height=tree.winfo_height()
        if width<2 or height<2: return
        # Pool is bounded by maximum visible cells, not by total component count.
        desired={}
        selected=set(tree.selection())
        for row in dict.fromkeys(tree.identify_row(y) for y in range(0,height,10)):
            if not row: continue
            for col in ('old','new'):
                bbox=tree.bbox(row,col)
                if not bbox: continue
                x,y,w,h=bbox; color=self.cell_color(row,col); p=self.row_lookup.get(row)
                empty=color is None and col=='new' and p is not None and not p.error and not (self.skip.get() and p.standard)
                if color is None and not empty: continue
                left=x+(w-30)//2; top=y+(h-22)//2
                if left<1 or left+30>=width or top<0 or top+22>=height: continue
                desired[(row,col)]=(color,empty,left,top,row in selected)
        for key in list(self.cell_widgets):
            if key not in desired:
                sw=self.cell_widgets.pop(key); sw.place_forget(); sw.cell_key=None; sw.render_state=None; self.cell_pool.append(sw)
        for key,state in desired.items():
            sw=self.cell_widgets.get(key)
            if sw is None:
                sw=self.cell_pool.pop() if self.cell_pool else self.make_cell()
                sw.cell_key=key; self.cell_widgets[key]=sw
            if sw.render_state==state: continue
            color,empty,left,top,selected=state; col=key[1]
            sw.configure(bg=color or self.ui['entry'],text='+' if empty else '',cursor='hand2' if col=='new' else 'arrow',takefocus=col=='new',highlightbackground=self.ui['focus'] if selected else self.ui['border'])
            sw.swatch_hex=color; sw.place(x=left,y=top,width=30,height=22); sw.render_state=state

    def swatch_choose(self,color):
        self.single_rgb.set(color)
        if self.color_target:
            key,sig=self.color_target
            p=self.row_lookup.get(key)
            if p is not None and p.signature!=sig: p=None
            if p:
                self.overrides[key]=(sig,ole(color)); self.target_text.set(f'{p.key} · {p.name}: {color} (к применению)'); self.preview(); return
        self.choose_single()
    def clear_overrides(self):
        self.overrides={}; self.color_target=None; self.target_text.set(TARGET_HINT); self.preview()
    def shuffle(self): self.seed+=1; self.preview()
    def selection_changed(self,e=None):
        if self.rendering: return
        # Visible selections only; preserve hidden selection until explicitly cleared.
        visible=set(self.tree.get_children()); sel=set(self.tree.selection()); new=(self.selected-visible)|sel
        if new!=self.selected: self.selected=new; self.update_selection_info()
    def update_selection_info(self):
        self.update_summary(); self.update_inspector(); self.schedule_cells()
    def select_all(self):
        keys=self.tree.get_children(); self.selected.update(keys)
        if keys: self.tree.selection_set(keys)
        self.update_selection_info()
    def clear_selection(self):
        self.selected.clear(); keys=self.tree.selection()
        if keys: self.tree.selection_remove(keys)
        self.update_selection_info()
    def toggle_palette(self):
        self.palette_expanded=not self.palette_expanded; self.preview()
    def preview(self):
        colors=self.palette_colors()
        self.expand_palette_btn.configure(text='Свернуть' if self.palette_expanded else 'Все цвета')
        shown=colors if self.palette_expanded or len(colors)<=16 else [colors[round(i*(len(colors)-1)/15)] for i in range(16)]
        signature=tuple(shown)
        if signature!=self.palette_signature:
            self.palette_signature=signature
            for w in self.swatches.winfo_children(): w.destroy()
            for i,c in enumerate(shown):
                sw=tk.Label(self.swatches,bg=c,width=2,height=1,font=(self.font_family,7),borderwidth=1,relief='solid',cursor='hand2',takefocus=True)
                sw.grid(row=i//16,column=i%16,padx=(0,1),pady=1,sticky='nsew')
                sw.bind('<Button-1>',lambda e,c=c:self.swatch_choose(c)); sw.bind('<Return>',lambda e,c=c:self.swatch_choose(c)); sw.bind('<Button-3>',lambda e,c=c:self.clipboard(c))
        candidates=self.rows
        self.proposed=plan(candidates,self.mode.get(),colors,self.single,self.skip.get(),self.loaded_nested,self.seed)
        for p in candidates:
            item=self.overrides.get(p.key)
            if item and item[0]==p.signature and not p.error and not (self.skip.get() and p.standard): self.proposed[p.key]=item[1]
        self.update_nav(); self.render(); self.apply_btn.configure(state='normal' if self.backend and self.proposed else 'disabled'); self.undo_btn.configure(state='normal' if self.undo else 'disabled'); self.source_btn.configure(state='normal' if self.backend and self.rows else 'disabled')
    def update_summary(self):
        self.summary.set(f'Всего: {len(self.rows)}   |   К окраске: {len(self.proposed)}   |   Выбрано: {len(self.selected)}   |   Ошибок чтения: {sum(bool(p.error) for p in self.rows)}   |   Предупреждений обхода: {len(self.backend.warnings) if self.backend else 0}')

    def render(self):
        self.rendering=True
        try:
            self.row_lookup={p.key:p for p in self.rows}; query=self.search.get().strip().casefold(); visible=[]
            for p in self.rows:
                if self.nav_prefix and not (p.key==self.nav_prefix or p.key.startswith(self.nav_prefix+'.')): continue
                if query and query not in ' '.join((p.key,p.name,p.marking,p.material,p.file)).casefold(): continue
                visible.append(p)
            keys=tuple(p.key for p in visible)
            rebuild=keys!=self.visible_keys
            if rebuild:
                children=self.tree.get_children()
                if children: self.tree.delete(*children)
                self.visible_keys=keys
            for i,p in enumerate(visible):
                new=self.proposed.get(p.key); state='Ошибка чтения' if p.error else 'К окраске' if new is not None else 'Пропуск'; tags=(('error',) if p.error else ('skip',) if new is None else ()) + (('odd',) if i % 2 else ())
                kind='Стандартное' if p.standard else 'Деталь' if p.detail else 'Подсборка'; values=('—' if p.error else '', '—' if new is None and (p.error or (self.skip.get() and p.standard)) else '',p.key,p.name,p.marking,p.material,kind,state)
                if rebuild: self.tree.insert('','end',iid=p.key,values=values,tags=tags)
                else:
                    item=self.tree.item(p.key)
                    if tuple(map(str,item['values']))!=values or tuple(item['tags'])!=tags: self.tree.item(p.key,values=values,tags=tags)
            chosen=tuple(i for i in keys if i in self.selected)
            if set(chosen)!=set(self.tree.selection()): self.tree.selection_set(chosen)
            self.update_summary()
        finally: self.rendering=False
        self.update_inspector(); self.schedule_cells()
    def fresh(self,nested,expected):
        rows=self.backend.scan(nested); fresh={p.key:p for p in rows}
        for p in expected:
            q=fresh.get(p.key)
            if not q or q.error or q.signature!=p.signature: raise RuntimeError(f'Состав изменился или компонент недоступен: {p.key} {p.name}. Обновите состав.')
        return fresh
    def apply(self):
        if not self.backend or not self.proposed: return
        expected=[p for p in self.rows if p.key in self.proposed]; proposed=dict(self.proposed)
        self.status.set('Проверка состава перед окрашиванием…'); self.root.update_idletasks()
        try:
            fresh=self.fresh(self.loaded_nested,expected)
            for p in expected:
                if self.backend.read(fresh[p.key])!=(p.color,p.use_color): raise RuntimeError(f'Цвет {p.key} изменился после просмотра. Обновите состав.')
        except Exception as e: self.fail(e); return
        self.root.configure(cursor='watch'); self.root.update_idletasks()
        try:
            if self.undo: self.addlog('Предыдущая история восстановления заменена.')
            self.undo=[]; self.undo_nested=self.loaded_nested; ok=0; bad=0; successful=[]
            for p in expected:
                q=fresh[p.key]; old=(q.color,q.use_color)
                if old==(proposed[p.key],0): successful.append(p.key); continue
                self.undo.append((replace(q,obj=None),old,proposed[p.key]))
                try:
                    self.backend.write(q,proposed[p.key],0); successful.append(p.key); ok+=1; self.addlog(f'OK {p.key} {p.name}: {hexcolor(old[0])} → {hexcolor(proposed[p.key])}')
                except Exception as e:
                    bad+=1; self.addlog(f'ОШИБКА {p.key}: {e}')
                    try: self.backend.write(q,*old); self.undo.pop(); self.addlog(f'{p.key}: исходные параметры восстановлены')
                    except Exception as r: self.addlog(f'{p.key}: восстановление не удалось: {r}')
            # Release the temporary full scan before reload / transfer.
            del fresh, expected
            q=None; p=None
            self.finish('Окрашивание сборки',ok,bad)
            if self.auto_transfer.get() and successful:
                self.transfer_sources({key:proposed[key] for key in successful})
        finally: self.root.configure(cursor='')
    def backup_base(self):
        raw=self.backup_dir.get().strip()
        if not raw: raise ValueError('Укажите папку резервных копий или снимите галочку.')
        folder=Path(os.path.expandvars(raw)).expanduser()
        if not folder.is_absolute(): raise ValueError('Укажите абсолютный путь папки резервных копий.')
        folder.mkdir(parents=True,exist_ok=True); return folder
    def transfer_sources(self, keys=None):
        if not self.backend: return
        chosen=[p for p in self.rows if (p.key in keys if keys is not None else True) and (not self.skip.get() or not p.standard)]
        if not chosen: return
        self.status.set('Проверка исходных файлов .m3d…'); self.root.update_idletasks()
        try:
            current=self.fresh(self.loaded_nested,[p for p in chosen if not p.error]); rows=[current[p.key] if not p.error else p for p in chosen]
            if keys is not None:
                for row in rows:
                    if row.error or (row.color,row.use_color)!=(keys[row.key],0): raise RuntimeError(f'{row.key}: цвет изменился перед записью файла; перенос отменён.')
            targets,skipped=source_plan(rows)
            for row in rows:
                self.addlog(f'Источник {row.key}: {row.file or "нет файла"} | RGB {hexcolor(row.color)} | UseColor={row.use_color}')
            # Never persist a file if other scanned occurrences explicitly disagree.
            all_rows=self.backend.scan(True) if not self.loaded_nested else list(current.values())
            if self.backend.warnings: 
                for warning in self.backend.warnings: self.addlog('ПРЕДУПРЕЖДЕНИЕ обхода: '+warning)
            all_targets,all_skipped=source_plan(all_rows)
            valid={os.path.normcase(path):color for path,color in all_targets}
            kept=[]
            for path,color in targets:
                if valid.get(os.path.normcase(path))==color: kept.append((path,color))
                else: skipped.append(f'{path}: конфликт цветов среди просмотренных вхождений')
            targets=kept
            del current, rows, all_rows, all_targets, all_skipped, valid, chosen
            row=None
            for msg in skipped: self.addlog('ПРОПУСК источника: '+msg)
            if not targets: self.addlog('Нет подходящих исходных файлов.'); return f'.m3d: 0, пропусков {len(skipped)}'
            folder=None
            if self.backup.get():
                folder=tempfile.mkdtemp(prefix='KOMPAS_colors_',dir=self.backup_base()); self.addlog('Каталог резервных копий: '+folder)
            else: self.addlog('Резервное копирование отключено.')
        except Exception as e: self.fail(e); return '.m3d: перенос не выполнен'
        ok=bad=partial=0
        self.root.configure(cursor='watch'); self.root.update_idletasks()
        try:
            for index,(path,color) in enumerate(targets,1):
                if index==1 or index%10==0 or index==len(targets):
                    self.status.set(f'Запись .m3d: {index} / {len(targets)}'); self.root.update_idletasks()
                try:
                    result,backup=self.backend.transfer_source(path,color,folder,self.paint_bodies.get())
                    if result.startswith('ЧАСТИЧНО'): partial+=1
                    else: ok+=1
                    self.addlog(f'{result}: {path} → {hexcolor(color)}'+(f' | копия: {backup}' if backup else ''))
                except Exception as e: bad+=1; self.addlog(f'ОШИБКА источника {path}: {e}')
        finally: self.root.configure(cursor='')
        for warning in self.backend.warnings: self.addlog('ПРЕДУПРЕЖДЕНИЕ: '+warning)
        self.addlog(f'Файлы деталей: успешно {ok}, частично {partial}, ошибок {bad}, пропусков {len(skipped)}.')
        summary=f'.m3d: {ok} успешно, {partial} частично, {bad} ошибок, {len(skipped)} пропусков'
        self.status.set(f'{self.backend.title} | '+summary)
        return summary

    def restore(self):
        if not self.undo or not self.backend: return
        try: fresh=self.fresh(self.undo_nested,[p for p,old,new in self.undo])
        except Exception as e: self.fail(e); return
        remain=[]; ok=0; bad=0
        for p,old,new in reversed(self.undo):
            q=fresh[p.key]
            try:
                current=self.backend.read(q)
                if current==old: ok+=1; continue
                if current!=(new,0): remain.append((p,old,new)); bad+=1; self.addlog(f'ПРОПУСК {p.key}: цвет изменён вне приложения'); continue
                self.backend.write(q,*old); ok+=1; self.addlog(f'Восстановлено: {p.key} {p.name}')
            except Exception as e: remain.append((p,old,new)); bad+=1; self.addlog(f'Ошибка восстановления {p.key}: {e}')
        self.undo=list(reversed(remain)); del fresh
        q=None
        self.finish('Восстановление',ok,bad)
    def finish(self,action,ok,bad):
        warning=''
        try: self.backend.rebuild()
        except Exception as e: warning=f'\nПерестроение: {e}'; self.addlog(warning)
        self.reload(); msg=f'{action}: успешно {ok}, ошибок / пропусков {bad}.{warning}\nСборка автоматически не сохраняется.'; self.addlog(msg)
        self.status.set(f'{self.backend.title} | {action}: {ok} успешно, {bad} ошибок')
    def close(self):
        self.cancel_pattern()
        self.close_palette(); self.cancel_cells(); self.save_config(); self.root.destroy(); self.pattern_source.close()

def main():
    root=tk.Tk(); app=Manager(root)
    def callback_error(*exc): app.fail(''.join(traceback.format_exception(*exc)))
    root.report_callback_exception=callback_error
    root.mainloop()

if __name__=='__main__': main()
