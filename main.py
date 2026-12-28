import tkinter as tk
from collections import deque
import re
from tkinter import messagebox
import time, os, sys, queue, threading, webbrowser
from urllib.parse import quote_plus
import ediabas_client as client
import updater
from ediabas_client import fault_code

BG='#101216'; PANEL='#1b1e24'; LINE='#30343d'; RED='#ef4355'; WHITE='#f4f5f7'; MUTED='#a4adbb'
def asset_path(name):
    base=getattr(sys,'_MEIPASS',os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base,name)

class App:
    def __init__(self, root):
        self.root = root
        self.state = 'Не подключено'
        self.diag_busy = False
        self.diag_report = None
        self.diag_message = 'Нажми «Подключить» для связи с ЭБУ.' if os.name == 'nt' else 'Связь с ЭБУ доступна в Windows. Для примеров нажми «Демо».'
        self.journal = deque(maxlen=100)
        self.last_state = None
        self.last_usb = None
        self.journal_window = None
        self.events = queue.Queue()
        self.controls = None
        self.last_reply = None
        self.fault_items = []
        root.title('E90 Diagnostics  /  v0.4.4'); root.geometry('1100x720'); root.minsize(900,620); root.configure(bg=BG)
        try:
            self.icon=tk.PhotoImage(file=asset_path('assets/e90-diagnostics.png'))
            root.iconphoto(True,self.icon)
        except tk.TclError:
            self.icon=None
        menubar=tk.Menu(root)
        app_menu=tk.Menu(menubar,tearoff=0)
        app_menu.add_command(label='О программе',command=self.about)
        app_menu.add_separator()
        app_menu.add_command(label='Выход',command=self.close,accelerator='⌘Q' if sys.platform=='darwin' else 'Ctrl+Q')
        menubar.add_cascade(label='E90 Diagnostics',menu=app_menu)
        root.config(menu=menubar)
        root.protocol('WM_DELETE_WINDOW', self.close)
        root.bind_all('<Control-q>', lambda _: self.close())
        side=tk.Frame(root,bg=PANEL,width=220)
        side.pack(side='left',fill='y')
        side.pack_propagate(False)
        self.label(side,'E90',32,RED,True).pack(anchor='w',padx=18,pady=(20,0))
        self.label(side,'DIAGNOSTICS  /  0.4.4',11,MUTED).pack(anchor='w',padx=18,pady=(0,16))
        self.link_button=self.themed_button(side,'Подключить',self.connection,base=RED,fg=WHITE)
        self.demo_button=self.themed_button(side,'Демо',self.demo)
        self.usb_button=self.themed_button(side,'Проверить кабель',self.scan)
        for button in (self.link_button,self.demo_button,self.usb_button):
            button.pack(fill='x',padx=14,pady=4)
        self.update_info=None
        self.updating=False
        self.checking=False
        self.update_button=self.themed_button(side,'Обновления',self.update_action)
        self.update_button.pack(fill='x',padx=14,pady=4)
        self.update_label=self.label(side,'',10,MUTED)
        self.update_label.config(wraplength=185,justify='left')
        self.update_label.pack(padx=14,pady=2)
        if '--self-test' not in sys.argv:
            root.after(500,self.check_updates)
        self.themed_button(side,'Журнал связи',self.show_journal).pack(fill='x',padx=14,pady=4)
        self.next_scan=0
        self.photo=tk.PhotoImage(file=asset_path('assets/car.png'))
        tk.Label(side,image=self.photo,bg=PANEL,borderwidth=0).pack(side='bottom',fill='x')
        main=tk.Frame(root,bg=BG)
        main.pack(fill='both',expand=True,padx=22,pady=18)
        self.label(main,'Диагностика',24,WHITE,True,BG).pack(anchor='w')
        self.status=self.label(main,'',16,WHITE,True,BG)
        self.status.pack(anchor='w',pady=(10,4))
        self.usb=self.label(main,'USB • поиск порта…',11,MUTED,bg=BG)
        self.usb.pack(anchor='w',pady=(0,6))
        self.identity=self.label(main,'',11,WHITE,bg=BG)
        self.identity.config(wraplength=590,justify='left')
        self.identity.pack(anchor='w',pady=(0,10))
        self.body=tk.Frame(main,bg=BG)
        self.body.pack(fill='both',expand=True)
        self.build_diagnostics_page()
        self.refresh()
        self.root.after(150,self.poll)

    def record(self, text):
        self.journal.append(time.strftime('%H:%M:%S')+'   '+text)
        if self.journal_window and self.journal_window.winfo_exists():
            self.fill_journal()

    def journal_text(self):
        return f'E90 Diagnostics {updater.VERSION} • {sys.platform}\n'+'\n'.join(self.journal)

    def fill_journal(self):
        box=self.journal_box
        box.config(state='normal')
        box.delete('1.0','end')
        box.insert('end',self.journal_text())
        box.see('end')
        box.config(state='disabled')
        self.copy_button.config(text='Копировать отчёт')

    def copy_journal(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.journal_text())
        self.copy_button.config(text='Скопировано ✓')

    def show_journal(self):
        if self.journal_window and self.journal_window.winfo_exists():
            self.journal_window.deiconify()
            self.journal_window.lift()
            return
        win=self.journal_window=tk.Toplevel(self.root)
        win.title('Журнал связи')
        win.configure(bg=BG)
        win.geometry('630x430')
        self.label(win,'Журнал связи',18,WHITE,True,BG).pack(anchor='w',padx=16,pady=12)
        self.label(win,'Последние 100 событий • без VIN и серийных номеров',11,MUTED,bg=BG).pack(anchor='w',padx=16)
        self.copy_button=self.themed_button(win,'Копировать отчёт',self.copy_journal)
        self.copy_button.pack(side='bottom',pady=12)
        self.journal_box=tk.Text(win,bg=PANEL,fg=WHITE,relief='flat',wrap='word',padx=10,pady=10)
        self.journal_box.pack(fill='both',expand=True,padx=16,pady=(12,0))
        self.fill_journal()

    def background_update(self,kind,operation):
        def worker():
            try:
                result=operation()
            except Exception:
                self.events.put((kind+'_error',None))
            else:
                self.events.put((kind,result))
        threading.Thread(target=worker,daemon=True).start()

    def check_updates(self):
        if self.checking or self.updating or self.update_info: return
        self.checking=True
        self.update_label.config(text='Проверяю GitHub…')
        self.background_update('checked',updater.check)

    def update_action(self):
        if self.controls or self.updating or self.checking: return
        if not self.update_info:
            self.check_updates()
            return
        self.updating=True
        self.refresh()
        self.update_label.config(text='Загрузка и проверка…')
        info=self.update_info
        self.background_update('downloaded',lambda:updater.download(info))

    def update_result(self,kind,data):
        self.checking=self.updating=False
        if kind=='checked':
            self.update_info=data
            self.update_button.config(text='Обновить до '+data[0] if data else 'Обновления')
            self.update_label.config(text='Доступна новая версия' if data else 'Версия актуальна')
        elif kind=='checked_error':
            self.update_label.config(text='Проверка недоступна')
        elif kind=='downloaded_error':
            self.update_label.config(text='Ошибка загрузки или проверки файла')
        elif not self.controls:
            try:
                updater.launch(data)
            except OSError:
                messagebox.showinfo('Файл сохранён',str(data),parent=self.root)
            else:
                self.update_label.config(text='Файл проверен и сохранён в Downloads')
                if os.name=='nt':
                    self.close()
                    return False
        self.sync_update()
        return True

    def sync_update(self):
        self.update_button.config(state='disabled' if self.controls or self.updating else 'normal')

    def close(self):
        if self.controls:
            self.controls.put('stop')
        self.root.destroy()

    def label(self,parent,text,size=12,color=WHITE,bold=False,bg=PANEL):
        return tk.Label(parent,text=text,font=('Arial',size,'bold' if bold else 'normal'),fg=color,bg=bg,anchor='w')
    def about(self):
        from tkinter import messagebox
        messagebox.showinfo('О программе','E90 Diagnostics v0.4.4\nДиагностика двигателя через K+DCAN / EDIABAS в Windows.\nДемо содержит только учебные примеры ошибок.',parent=self.root)
    def panel(self,parent): return tk.Frame(parent,bg=PANEL,highlightbackground=LINE,highlightthickness=1)
    def themed_button(self,parent,text,command,anchor='center',padx=14,pady=9,base=LINE,fg=WHITE,hover='#414650',pressed='#252932',font=('Arial',12)):
        b=tk.Label(parent,text=text,anchor=anchor,cursor='hand2',bg=base,fg=fg,font=font,padx=padx,pady=pady,highlightthickness=1,highlightbackground=LINE)
        b.bind('<Enter>',lambda _e:b.config(bg=hover) if b.cget('state')!='disabled' else None)
        b.bind('<Leave>',lambda _e:b.config(bg=base) if b.cget('state')!='disabled' else None)
        b.bind('<ButtonPress-1>',lambda _e:b.config(bg=pressed) if b.cget('state')!='disabled' else None)
        b.bind('<ButtonRelease-1>',lambda _e:command() if b.cget('state')!='disabled' else None)
        return b
    def scan(self):
        if self.usb_button.cget('state')=='disabled': return
        self.usb_button.config(state='disabled')
        def check():
            try:
                result=client.cable_status()
            except Exception:
                result=('USB • не удалось проверить порты и OBD.ini',False)
            self.events.put(('usb',result))
        threading.Thread(target=check,daemon=True).start()

    def demo(self):
        if self.controls: return
        if self.state=='Демо':
            self.reset('Не подключено','Демо выключено.')
            return
        self.state='Демо'
        self.diag_message='Учебные примеры OBD-II. Данные автомобиля не считываются.'
        self.diag_report={'faults':[
            {'F_CODE':code,'F_ORT_TEXT':label} for code,label in (
                ('P0300','Пропуски воспламенения в нескольких цилиндрах'),
                ('P0301','Пропуски воспламенения в первом цилиндре'),
                ('P0171','Слишком бедная смесь, ряд 1'),
                ('P0420','Низкая эффективность катализатора, ряд 1'),
                ('P0118','Высокий уровень сигнала датчика температуры ОЖ'),
                ('P0562','Низкое напряжение бортовой сети'))]}
        self.refresh()

    def reset(self,state,message):
        self.state=state
        self.diag_message=message
        self.last_reply=None
        self.diag_busy=False
        self.diag_report=None
        self.refresh()

    def refresh(self):
        if self.state!='Подключено':
            self.identity.config(text='VIN  —     •     Серийный номер ЭБУ  —')
        if self.last_state!=self.state:
            self.last_state=self.state
            self.record(self.state)
        self.sync_update()
        active=self.controls is not None
        demo=self.state=='Демо'
        online=self.state=='Подключено'
        caption='ДЕМО  •  Автомобиль не подключён' if demo else self.state
        if online:
            caption+='  •  ответ ЭБУ в '+time.strftime('%H:%M:%S')
        self.status.config(text='●  '+caption,fg='#70d69a' if online else '#ffc45c' if demo else RED)
        self.link_button.config(text='Завершение…' if active and self.state in ('Нет ответа','Связь потеряна') else 'Отключить' if active else 'Подключить',
            state='disabled' if self.updating or os.name!='nt' or demo or self.state in ('Отключение…','Нет ответа','Связь потеряна') and active else 'normal')
        self.demo_button.config(text='Выйти из демо' if demo else 'Демо',state='disabled' if active else 'normal')
        self.render_diagnostics_page()

    def connection(self):
        if self.updating: return
        if self.controls:
            self.controls.put('stop')
            self.reset('Отключение…','Закрываю сеанс EDIABAS.')
            return
        if os.name!='nt' or self.state=='Демо': return
        self.controls=queue.Queue()
        self.reset('Подключение…','Жду ответа блока двигателя.')
        self.started=time.monotonic()
        self.scan()
        threading.Thread(target=monitor,args=(self.controls,self.events),daemon=True).start()

    def start_diagnostics(self):
        if self.state!='Подключено' or self.diag_busy: return
        self.diag_busy=True
        self.diag_report=None
        self.diag_message='Чтение памяти ошибок…'
        self.render_diagnostics_page()
        self.controls.put('read')

    def poll(self):
        if time.monotonic()>=self.next_scan:
            self.next_scan=time.monotonic()+3
            self.scan()
        while not self.events.empty():
            kind,data=self.events.get_nowait()
            if kind in ('end','read_error') and data:
                code=re.search(r'\b(?:IFH|SYS|EDI|BIP)-[0-9]{4}\b',data.upper())
                self.record('Ошибка связи • '+code.group() if code else 'Ошибка диагностики')
            if kind in ('checked','checked_error','downloaded','downloaded_error'):
                if not self.update_result(kind,data): return
                if kind.startswith('downloaded'): self.refresh()
            elif kind=='usb':
                label,ok=data
                if label!=self.last_usb:
                    self.last_usb=label
                    ports=', '.join(re.findall(r'\bCOM[0-9]{1,4}\b',label))
                    summary='USB • адаптер не обнаружен'
                    if 'не удалось' in label:
                        summary='USB • ошибка проверки'
                    elif 'не найден' not in label:
                        summary='USB • порт обнаружен'
                        if ok is True: summary+=' • совпадает с OBD.ini'
                        if ok is False: summary+=' • проверь OBD.ini'
                    self.record(summary+(' • '+ports if ports else ''))
                self.usb.config(text=label,fg={True:'#70d69a',False:RED,None:MUTED}[ok])
                self.usb_button.config(state='normal')
            elif kind=='end':
                self.controls=None
                if self.state=='Отключение…':
                    self.reset('Не подключено','Соединение закрыто.')
                elif self.state not in ('Связь потеряна','Нет ответа'):
                    self.reset('Связь потеряна' if self.last_reply else 'Не удалось подключиться',data)
                else:
                    self.refresh()
            elif self.state in ('Отключение…','Связь потеряна','Нет ответа'):
                continue
            elif kind=='reply':
                self.last_reply=time.monotonic()
                if self.state!='Подключено':
                    self.state='Подключено'
                    self.diag_message='ЭБУ ответил. Нажми «Прочитать ошибки».'
                    self.refresh()
                self.status.config(text='●  Подключено  •  ответ ЭБУ в '+time.strftime('%H:%M:%S'))
                if data:
                    vin,serial,part=data
                    self.identity.config(text=f'VIN  {vin}     •     Серийный номер ЭБУ  {serial}')
                    self.fault_detail.config(text=f'Номер детали BMW  {part}')
            elif kind in ('report','read_error'):
                self.diag_busy=False
                if kind=='report':
                    codes=', '.join(filter(None,map(fault_code,data['faults'])))
                    self.record(f"Прочитано ошибок: {len(data['faults'])}"+(' • '+codes if codes else ''))
                self.diag_report=data if kind=='report' else None
                self.diag_message=f"Записей ошибок: {len(data['faults'])}" if kind=='report' else data
                self.render_diagnostics_page()
        if self.state in ('Подключение…','Подключено') and time.monotonic()-(self.last_reply or self.started)>12:
            self.controls.put('stop')
            self.reset('Связь потеряна' if self.last_reply else 'Нет ответа','Истекло время ожидания. Завершаю сеанс.')
        self.root.after(150,self.poll)

    def build_diagnostics_page(self):
        top=self.panel(self.body); top.pack(fill='x')
        self.label(top,'K+DCAN / EDIABAS  •  БЛОК ДВИГАТЕЛЯ',15,RED,True).pack(anchor='w',padx=16,pady=(14,4))
        self.diag_status_label=self.label(top,self.diag_message,12,WHITE,bg=PANEL)
        self.diag_status_label.pack(anchor='w',padx=16,pady=(2,10))
        row=tk.Frame(top,bg=PANEL); row.pack(fill='x',padx=16,pady=(0,12))
        self.connect_button=self.themed_button(row,'Прочитать ошибки',self.start_diagnostics,base=RED,fg=BG,hover='#ff6575',pressed='#c92d3d')
        self.connect_button.pack(side='left')
        clear_row=tk.Frame(top,bg=PANEL); clear_row.pack(fill='x',padx=16,pady=(0,12))
        self.clear_selected_button=self.themed_button(clear_row,'Стереть выбранную',lambda:self.remove_demo(False),base=LINE,hover='#414650',pressed='#252932')
        self.clear_selected_button.pack(side='left')
        self.clear_all_button=self.themed_button(clear_row,'Стереть все',lambda:self.remove_demo(True),base=LINE,hover='#414650',pressed='#252932')
        self.clear_all_button.pack(side='left',padx=(8,0))
        self.clear_note=self.label(clear_row,'',10,MUTED)
        self.clear_note.pack(side='left',padx=10)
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
            self.fault_list.insert(tk.END,'Для восстановления примеров выйди из демо и включи его снова.' if self.state=='Демо' else 'В блоке двигателя ошибок не найдено.')
        if self.state!='Подключено':
            self.fault_detail.config(text='Примеры кодов • выбери строку для поиска' if self.state=='Демо' else 'Нет данных ЭБУ')
        self.update_diagnostics_buttons()

    def update_diagnostics_buttons(self,_event=None):
        if not hasattr(self,'clear_selected_button') or not self.clear_selected_button.winfo_exists(): return
        demo=self.state=='Демо'
        self.clear_note.config(text='Только учебный список' if demo else 'Стирание в ЭБУ недоступно')
        self.clear_selected_button.config(text='Убрать пример' if demo else 'Стереть выбранную',state='normal' if demo and self.selected_code() else 'disabled')
        self.clear_all_button.config(text='Убрать все примеры' if demo else 'Стереть все',state='normal' if demo and self.fault_items else 'disabled')
        self.search_button.config(state='normal' if self.selected_code() and not self.diag_busy else 'disabled')
        self.connect_button.config(state='normal' if self.state=='Подключено' and not self.diag_busy else 'disabled')

    def remove_demo(self,all_rows):
        if self.state!='Демо' or self.controls: return
        if all_rows:
            self.diag_report['faults'].clear()
        elif self.selected_code():
            self.diag_report['faults'].pop(self.fault_list.curselection()[0])
        self.render_diagnostics_page()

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


def monitor(commands,events):
    error=''
    try:
        with client.engine_session() as link:
            first=True
            while True:
                ident=client.identify(link)
                identity=client.vehicle_identity(link,ident) if first else None
                first=False
                events.put(('reply',identity))
                try:
                    action=commands.get(timeout=3)
                except queue.Empty:
                    continue
                if action=='stop': break
                if action=='read':
                    try:
                        report=client.read_engine_diagnostics(link,ident)
                    except Exception as exc:
                        events.put(('read_error',client.explain_error(exc)))
                    else:
                        events.put(('report',report))
    except Exception as exc:
        error=client.explain_error(exc)
    finally:
        events.put(('end',error))


if __name__=='__main__':
    root=tk.Tk(); app=App(root)
    if '--self-test' in sys.argv:
        import importlib.util
        try:
            root.update_idletasks()
            assert app.icon is not None
            if sys.platform == 'win32':
                assert sys.maxsize < 2**32 and importlib.util.find_spec('pydiabas')
            assert app.controls is None
            app.show_journal()
            assert 'Не подключено' in app.journal_text()
            app.journal_window.destroy()
            app.demo()
            assert app.state=='Демо' and len(app.fault_items)==6
            app.fault_list.selection_set(0)
            app.remove_demo(False)
            assert len(app.fault_items)==5
            app.remove_demo(True)
            assert not app.fault_items
            app.demo()
            assert app.clear_all_button.cget('state')=='disabled'
            assert not app.fault_items and app.controls is None
        finally:
            root.destroy()
    else:
        root.mainloop()
