import tkinter as tk
from tkinter import messagebox
import math, time, os, sys, queue, threading, webbrowser
from urllib.parse import quote_plus
from collections import deque
from ediabas_client import fault_code

BG='#101216'; PANEL='#1b1e24'; LINE='#30343d'; RED='#ef4355'; WHITE='#f4f5f7'; MUTED='#a4adbb'
def asset_path(name):
    base=getattr(sys,'_MEIPASS',os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base,name)

class App:
    def __init__(self, root):
        self.root=root; self.start=time.monotonic(); self.running=True; self.elapsed=0; self.last=self.start
        self.history=deque(maxlen=120); self.page='Обзор'; self.buttons={}
        self.diag_report=None; self.diag_message='Автомобиль не подключён' if os.name=='nt' else 'Режим демонстрации. Подключение доступно только в Windows.'; self.diag_busy=False; self.diag_queue=queue.Queue(); self.fault_items=[]
        root.title('E90 Diagnostics  /  v0.3.1'); root.geometry('1100x720'); root.minsize(900,620); root.configure(bg=BG)
        try:
            self.icon=tk.PhotoImage(file=asset_path('assets/e90-diagnostics.png'))
            root.iconphoto(True,self.icon)
        except tk.TclError:
            self.icon=None
        menubar=tk.Menu(root)
        app_menu=tk.Menu(menubar,tearoff=0)
        app_menu.add_command(label='О программе',command=self.about)
        app_menu.add_separator()
        app_menu.add_command(label='Выход',command=root.destroy,accelerator='⌘Q' if sys.platform=='darwin' else 'Ctrl+Q')
        menubar.add_cascade(label='E90 Diagnostics',menu=app_menu)
        view_menu=tk.Menu(menubar,tearoff=0)
        for name in ('Обзор','Графики','Диагностика'):
            view_menu.add_command(label=name,command=lambda n=name:self.show(n))
        menubar.add_cascade(label='Разделы',menu=view_menu)
        root.config(menu=menubar)
        root.bind_all('<Command-q>',lambda _e:root.destroy())
        root.bind_all('<Control-q>',lambda _e:root.destroy())
        side=tk.Frame(root,bg=PANEL,width=220); side.pack(side='left',fill='y'); side.pack_propagate(False)
        self.label(side,'E90',32,RED,bold=True).pack(anchor='w',padx=22,pady=(28,0))
        self.label(side,'DIAGNOSTICS  /  0.3.1',11,MUTED).pack(anchor='w',padx=22,pady=(0,30))
        for name in ('Обзор','Графики','Диагностика'):
            b=self.themed_button(side,name,lambda n=name:self.show(n),anchor='w',padx=22,pady=13,base=PANEL,hover=LINE,pressed='#404650',font=('Arial',14))
            b.pack(fill='x'); self.buttons[name]=b
        self.label(side,'BMW E90  •  K+DCAN',11,MUTED).pack(side='bottom',anchor='w',padx=18,pady=24)
        main=tk.Frame(root,bg=BG); main.pack(side='left',fill='both',expand=True,padx=24,pady=20)
        self.label(main,'ПРИБОРЫ И ГРАФИКИ: ДЕМОНСТРАЦИОННЫЕ ДАННЫЕ',11,RED,bold=True,bg=BG).pack(anchor='w')
        self.heading=self.label(main,'',26,WHITE,True,BG); self.heading.pack(anchor='w',pady=(12,16))
        self.body=tk.Frame(main,bg=BG); self.body.pack(fill='both',expand=True)
        self.values=(720,92,101,14.1); self.show('Обзор'); self.tick()
    def label(self,parent,text,size=12,color=WHITE,bold=False,bg=PANEL):
        return tk.Label(parent,text=text,font=('Arial',size,'bold' if bold else 'normal'),fg=color,bg=bg,anchor='w')
    def about(self):
        from tkinter import messagebox
        messagebox.showinfo('О программе','E90 Diagnostics v0.3.1\nДиагностика двигателя через K+DCAN / EDIABAS в Windows.\nПриборы и графики пока демонстрационные.',parent=self.root)
    def panel(self,parent): return tk.Frame(parent,bg=PANEL,highlightbackground=LINE,highlightthickness=1)
    def themed_button(self,parent,text,command,anchor='center',padx=14,pady=9,base=LINE,fg=WHITE,hover='#414650',pressed='#252932',font=('Arial',12)):
        b=tk.Label(parent,text=text,anchor=anchor,cursor='hand2',bg=base,fg=fg,font=font,padx=padx,pady=pady,highlightthickness=1,highlightbackground=LINE)
        b.bind('<Enter>',lambda _e:b.config(bg=hover) if b.cget('state')!='disabled' else None)
        b.bind('<Leave>',lambda _e:b.config(bg=base) if b.cget('state')!='disabled' else None)
        b.bind('<ButtonPress-1>',lambda _e:b.config(bg=pressed) if b.cget('state')!='disabled' else None)
        b.bind('<ButtonRelease-1>',lambda _e:command() if b.cget('state')!='disabled' else None)
        return b
    def show(self,name):
        self.page=name; self.heading.config(text=name)
        for n,b in self.buttons.items(): b.config(bg='#292d35' if n==name else PANEL,fg=RED if n==name else WHITE)
        for w in self.body.winfo_children(): w.destroy()
        self.cards=[]; self.charts=[]; self.gauge=None
        if name=='Обзор':
            top=tk.Frame(self.body,bg=BG); top.pack(fill='both',expand=True)
            gauge=self.panel(top); gauge.pack(side='left',fill='both',expand=True,padx=(0,12)); self.label(gauge,'ОБОРОТЫ ДВИГАТЕЛЯ',12,MUTED,True).pack(anchor='w',padx=18,pady=12)
            self.gauge=tk.Canvas(gauge,bg=PANEL,highlightthickness=0,width=330,height=230); self.gauge.pack(fill='both',expand=True)
            metrics=tk.Frame(top,bg=BG); metrics.pack(side='left',fill='both',expand=True)
            for i,title,unit in [(1,'Охлаждающая жидкость','°C'),(2,'Температура масла','°C'),(3,'Напряжение АКБ','В')]:
                p=self.panel(metrics); p.pack(fill='both',expand=True,pady=(0,8)); self.label(p,title,12,MUTED).pack(anchor='w',padx=16,pady=(8,0)); l=self.label(p,'—',25,WHITE,True); l.pack(anchor='w',padx=16,pady=(0,8)); self.cards.append((l,i,unit))
            self.chart(self.body,'Обороты / последние 60 секунд',0,600,3000,RED,140)
        elif name=='Графики':
            for title,i,lo,hi,color in [('Обороты, об/мин',0,600,3000,RED),('Охлаждающая жидкость, °C',1,85,105,'#65b9ff'),('Масло, °C',2,90,115,'#f2b45e'),('АКБ, В',3,12,15,'#7bd4a2')]: self.chart(self.body,title,i,lo,hi,color,75)
        elif name=='Диагностика':
            self.build_diagnostics_page()
        if name in ('Обзор','Графики'):
            bar=tk.Frame(self.body,bg=BG); bar.pack(fill='x',pady=(8,0)); self.pause=self.themed_button(bar,'Пауза' if self.running else 'Продолжить',self.toggle,base=RED,fg=BG,hover='#ff6575',pressed='#c92d3d'); self.pause.pack(side='right'); self.label(bar,'Источник: генератор демонстрационных данных',10,MUTED,bg=BG).pack(side='left')
        self.render()
    def build_diagnostics_page(self):
        top=self.panel(self.body); top.pack(fill='x')
        self.label(top,'K+DCAN / EDIABAS  •  БЛОК ДВИГАТЕЛЯ',15,RED,True).pack(anchor='w',padx=16,pady=(14,4))
        self.diag_status_label=self.label(top,self.diag_message,12,WHITE,bg=PANEL)
        self.diag_status_label.pack(anchor='w',padx=16,pady=(2,10))
        row=tk.Frame(top,bg=PANEL); row.pack(fill='x',padx=16,pady=(0,12))
        self.connect_button=self.themed_button(row,'Прочитать ошибки',self.start_diagnostics,base=RED,fg=BG,hover='#ff6575',pressed='#c92d3d')
        self.connect_button.pack(side='left')
        clear_row=tk.Frame(top,bg=PANEL); clear_row.pack(fill='x',padx=16,pady=(0,12))
        self.clear_selected_button=self.themed_button(clear_row,'Стереть выбранную',self.confirm_clear_selected,base=LINE,hover='#414650',pressed='#252932')
        self.clear_selected_button.pack(side='left')
        self.clear_all_button=self.themed_button(clear_row,'Стереть все',self.confirm_clear_all,base=LINE,hover='#414650',pressed='#252932')
        self.clear_all_button.pack(side='left',padx=(8,0))
        self.label(clear_row,'Нет проверенной команды стирания',10,MUTED).pack(side='left',padx=10)
        self.search_button=self.themed_button(row,'Искать код онлайн',self.search_selected_fault,base=LINE,hover='#414650',pressed='#252932')
        self.search_button.pack(side='left',padx=(8,0))

        note=self.panel(self.body); note.pack(fill='x',pady=(8,0))
        self.label(note,'Для связи нужны драйвер K+DCAN и EDIABAS. Закрой INPA и Tool32.',10,MUTED).pack(anchor='w',padx=14,pady=9)
        listing=self.panel(self.body); listing.pack(fill='both',expand=True,pady=(8,0))
        self.label(listing,'ОШИБКИ БЛОКА ДВИГАТЕЛЯ',11,MUTED,True).pack(anchor='w',padx=12,pady=(10,4))
        self.fault_list=tk.Listbox(listing,bg='#111419',fg=WHITE,selectbackground='#71313a',selectforeground=WHITE,highlightthickness=0,relief='flat',font=('Arial',12),height=8)
        self.fault_list.pack(fill='both',expand=True,padx=12,pady=(0,8))
        self.fault_list.bind('<<ListboxSelect>>',self.update_diagnostics_buttons)
        self.fault_detail=self.label(listing,'Подключись к автомобилю, чтобы прочитать текущие ошибки.',11,MUTED,bg=PANEL)
        self.fault_detail.pack(anchor='w',padx=12,pady=(0,10))
        self.render_diagnostics_page()

    def render_diagnostics_page(self):
        if not hasattr(self,'diag_status_label') or not self.diag_status_label.winfo_exists(): return
        self.diag_status_label.config(text=self.diag_message,wraplength=570,justify='left')
        self.fault_list.delete(0,tk.END)
        report=self.diag_report or {}; self.fault_items=[]
        for row in report.get('faults',[]):
            if not isinstance(row,dict): continue
            code=fault_code(row)
            description=row.get('F_ORT_TEXT') or row.get('F_ART1_TEXT') or row.get('INFO') or 'Описание недоступно'
            frequency=row.get('F_HFK')
            line=f"{code if code != '' else 'Код не указан'}  •  {description}"
            if frequency is not None: line+=f"  •  повтор: {frequency}"
            self.fault_items.append(row); self.fault_list.insert(tk.END,line)
        if not report:
            self.fault_list.insert(tk.END,'Пока нет данных от автомобиля.')
        elif not self.fault_items:
            self.fault_list.insert(tk.END,'В блоке двигателя ошибок не найдено.')
        ident=report.get('identification') or []
        if ident:
            compact=[]
            for row in ident:
                for key,value in row.items():
                    if key not in ('JOBNAME','JOB_STATUS') and value not in (None,''):
                        compact.append(f'{key}: {value}')
            if compact: self.fault_detail.config(text='Идентификация: '+ '  •  '.join(compact[:4]))
        elif not report:
            self.fault_detail.config(text='Подключись к автомобилю, чтобы прочитать текущие ошибки.')
        else:
            self.fault_detail.config(text='Сначала сохрани коды и устрани причину неисправности.')
        self.update_diagnostics_buttons()

    def update_diagnostics_buttons(self,_event=None):
        if not hasattr(self,'clear_selected_button') or not self.clear_selected_button.winfo_exists(): return
        report=self.diag_report or {}; selection=self.fault_list.curselection()
        can_select=bool(report.get('clear_selected_supported')) and bool(selection)
        can_all=bool(report.get('clear_all_supported')) and bool(report.get('clear_job'))
        busy='disabled' if self.diag_busy else 'normal'
        self.clear_selected_button.config(state=busy if can_select else 'disabled')
        self.clear_all_button.config(state=busy if can_all else 'disabled')
        self.search_button.config(state=busy if self.selected_code() else 'disabled')
        self.connect_button.config(state='disabled' if self.diag_busy or os.name!='nt' else 'normal')

    def start_diagnostics(self):
        self.start_diag_worker('read')

    def start_diag_worker(self,action,code=None):
        if self.diag_busy: return
        if os.name!='nt':
            self.diag_message='Подключение K+DCAN через EDIABAS доступно только в Windows.'
            self.render_diagnostics_page(); return
        self.diag_report=None; self.diag_busy=True; self.diag_message='Подключаюсь к D_MOTOR через настройки EDIABAS…'
        self.render_diagnostics_page()
        def worker():
            try:
                from ediabas_client import read_engine_diagnostics, clear_engine_faults
                cleared=clear_engine_faults(code) if action=='clear' else None
                report=read_engine_diagnostics()
                self.diag_queue.put(('ok',report,cleared))
            except Exception as exc:
                self.diag_queue.put(('error',str(exc),None))
        threading.Thread(target=worker,daemon=True).start()
        self.root.after(200,self.poll_diag_result)

    def poll_diag_result(self):
        try: state,payload,cleared=self.diag_queue.get_nowait()
        except queue.Empty:
            if self.diag_busy: self.root.after(200,self.poll_diag_result)
            return
        self.diag_busy=False
        if state=='ok':
            self.diag_report=payload
            if cleared is None:
                self.diag_message=f"Связь с D_MOTOR установлена. Записей ошибок: {len(payload.get('faults',[]))}."
            elif cleared.get('jobstatus','').upper() in ('OK','OKAY'):
                self.diag_message='Команда очистки выполнена; память ошибок перечитана.'
            else:
                self.diag_message=f"Ответ EDIABAS: {cleared.get('jobstatus') or 'статус не указан'}. Проверь результат повторным чтением."
            if payload.get('messages'):
                self.diag_message+=' '+' '.join(payload['messages'])
        else:
            self.diag_message=f"Ошибка диагностики: {payload}"
        self.render_diagnostics_page()

    def _clear_warning(self,scope):
        return (f"Будет отправлена команда стирания {scope}.\n\n"
                "Перед продолжением поставь машину на ровную площадку, включи стояночный тормоз и выключи двигатель. "
                "Зажигание оставь в положении, необходимом для диагностики; обеспечь стабильное питание автомобиля.\n\n"
                "Сначала сохрани коды и устрани причину неисправности. Очистка не ремонтирует машину и может удалить диагностические данные. Продолжить?")

    def confirm_clear_selected(self):
        selection=self.fault_list.curselection()
        if not selection or not self.diag_report: return
        if not self.diag_report.get("clear_selected_supported") or not self.selected_code(): return
        argument=(self.diag_report.get('clear_arguments') or [''])[0]
        row=self.fault_items[selection[0]]; value=row.get(argument)
        try: code=int(value,0) if isinstance(value,str) else int(value)
        except (TypeError,ValueError):
            messagebox.showerror('Нельзя стереть выбранную ошибку','В ответе блока нет кода в формате, который поддерживает этот профиль EDIABAS.',parent=self.root); return
        label=row.get('F_ORT_TEXT') or row.get('F_ART1_TEXT') or str(value)
        if messagebox.askyesno('Подтверждение очистки',self._clear_warning(f'выбранного кода {value} ({label})'),default='no',parent=self.root):
            self.start_diag_worker('clear',code)

    def confirm_clear_all(self):
        if not (self.diag_report or {}).get("clear_all_supported"): return
        if messagebox.askyesno('Подтверждение очистки',self._clear_warning('всех ошибок только в блоке двигателя D_MOTOR'),default='no',parent=self.root):
            self.start_diag_worker('clear',None)

    def selected_code(self):
        selection=self.fault_list.curselection()
        if selection and selection[0] < len(self.fault_items):
            return fault_code(self.fault_items[selection[0]])
        return ''

    def search_selected_fault(self):
        code=self.selected_code()
        if not code or self.diag_busy: return
        query=quote_plus(f'BMW E90 {code}')
        webbrowser.open_new_tab(f'https://www.google.com/search?q={query}')

    def toggle(self):
        self.running=not self.running; self.pause.config(text='Пауза' if self.running else 'Продолжить')
    def chart(self,parent,title,i,lo,hi,color,height):
        p=self.panel(parent); p.pack(fill='both',expand=True,pady=(8,0)); self.label(p,title,11,MUTED,True).pack(anchor='w',padx=12,pady=(6,0)); c=tk.Canvas(p,bg=PANEL,height=height,highlightthickness=0); c.pack(fill='both',expand=True,padx=8,pady=4); self.charts.append((c,i,lo,hi,color))
    def tick(self):
        now=time.monotonic()
        if self.running:
            self.elapsed+=now-self.last; t=self.elapsed; self.values=(round(720+1100*max(0,math.sin(t/6))**4+25*math.sin(t*3)),round(92+2*math.sin(t/15),1),round(101+3*math.sin(t/22),1),round(14.1+.15*math.sin(t/4),2)); self.history.append(self.values)
        self.last=now; self.render(); self.root.after(500,self.tick)
    def render(self):
        for l,i,unit in self.cards: l.config(text=f'{self.values[i]} {unit}')
        if self.gauge:
            c=self.gauge; c.delete('all'); w=max(c.winfo_width(),330); h=max(c.winfo_height(),180); r=min(w*.40,h*.65); x=w/2; y=h*.72; box=(x-r,y-r,x+r,y+r)
            c.create_arc(*box,start=0,extent=180,style='arc',outline=LINE,width=15); c.create_arc(*box,start=180,extent=-180*min(self.values[0]/7000,1),style='arc',outline=RED,width=15)
            for n in range(8):
                a=math.pi*(1-n/7); c.create_text(x+(r-25)*math.cos(a),y-(r-25)*math.sin(a),text=str(n),fill=MUTED,font=('Arial',10))
            c.create_text(x,y-22,text=str(self.values[0]),fill=WHITE,font=('Arial',38,'bold')); c.create_text(x,y+15,text='об/мин  •  DEMO',fill=MUTED,font=('Arial',11))
        for c,i,lo,hi,color in self.charts:
            c.delete('all'); w=max(c.winfo_width(),100); h=max(c.winfo_height(),45); left=42; right=w-10; top=8; bottom=h-17
            for k in range(3):
                y=top+(bottom-top)*k/2; c.create_line(left,y,right,y,fill=LINE); c.create_text(left-5,y,text=f'{hi-(hi-lo)*k/2:g}',anchor='e',fill=MUTED,font=('Arial',9))
            pts=[]
            for j,row in enumerate(self.history): pts.extend((left+(right-left)*(120-len(self.history)+j)/119,bottom-(bottom-top)*max(0,min(1,(row[i]-lo)/(hi-lo)))))
            if len(pts)>=4: c.create_line(*pts,fill=color,width=2)
            c.create_text(right,h-4,text='сейчас',anchor='se',fill=MUTED,font=('Arial',9))
if __name__=='__main__':
    root=tk.Tk(); app=App(root)
    if '--self-test' in sys.argv:
        import importlib.util
        try:
            root.update_idletasks()
            assert app.icon is not None
            if sys.platform == 'win32':
                assert sys.maxsize < 2**32 and importlib.util.find_spec('pydiabas')
            for name in app.buttons:
                app.show(name)
                root.update_idletasks()
                app.render()
            assert app.clear_all_button.cget('state') == 'disabled'
            app.show('Графики')
            app.toggle()
            app.toggle()
            app.show('Обзор')
            assert app.history
        finally:
            root.destroy()
    else:
        root.mainloop()
