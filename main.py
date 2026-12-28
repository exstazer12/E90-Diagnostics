import tkinter as tk
import math, time, os, sys
from collections import deque

BG='#101216'; PANEL='#1b1e24'; LINE='#30343d'; RED='#ef4355'; WHITE='#f4f5f7'; MUTED='#a4adbb'
def asset_path(name):
    base=getattr(sys,'_MEIPASS',os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base,name)

class App:
    def __init__(self, root):
        self.root=root; self.start=time.monotonic(); self.running=True; self.elapsed=0; self.last=self.start
        self.history=deque(maxlen=120); self.page='Обзор'; self.buttons={}
        root.title('E90 Diagnostics  /  v0.2.1'); root.geometry('1100x720'); root.minsize(900,620); root.configure(bg=BG)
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
        for name in ('Обзор','Графики','Ошибки','Подключение'):
            view_menu.add_command(label=name,command=lambda n=name:self.show(n))
        menubar.add_cascade(label='Разделы',menu=view_menu)
        root.config(menu=menubar)
        root.bind_all('<Command-q>',lambda _e:root.destroy())
        root.bind_all('<Control-q>',lambda _e:root.destroy())
        side=tk.Frame(root,bg=PANEL,width=220); side.pack(side='left',fill='y'); side.pack_propagate(False)
        self.label(side,'E90',32,RED,bold=True).pack(anchor='w',padx=22,pady=(28,0))
        self.label(side,'DIAGNOSTICS  /  0.2.1',11,MUTED).pack(anchor='w',padx=22,pady=(0,30))
        for name in ('Обзор','Графики','Ошибки','Подключение'):
            b=self.themed_button(side,name,lambda n=name:self.show(n),anchor='w',padx=22,pady=13,base=PANEL,hover=LINE,pressed='#404650',font=('Arial',14))
            b.pack(fill='x'); self.buttons[name]=b
        self.label(side,'BMW 325i  •  N52B25',11,MUTED).pack(side='bottom',anchor='w',padx=18,pady=24)
        main=tk.Frame(root,bg=BG); main.pack(side='left',fill='both',expand=True,padx=24,pady=20)
        self.label(main,'ДЕМОНСТРАЦИЯ  /  АВТОМОБИЛЬ НЕ ПОДКЛЮЧЁН',11,RED,bold=True,bg=BG).pack(anchor='w')
        self.heading=self.label(main,'',26,WHITE,True,BG); self.heading.pack(anchor='w',pady=(12,16))
        self.body=tk.Frame(main,bg=BG); self.body.pack(fill='both',expand=True)
        self.values=(720,92,101,14.1); self.show('Обзор'); self.tick()
    def label(self,parent,text,size=12,color=WHITE,bold=False,bg=PANEL):
        return tk.Label(parent,text=text,font=('Arial',size,'bold' if bold else 'normal'),fg=color,bg=bg,anchor='w')
    def about(self):
        from tkinter import messagebox
        messagebox.showinfo('О программе','E90 Diagnostics v0.2.1\nДемонстрационные данные. Автомобиль не подключён.',parent=self.root)
    def panel(self,parent): return tk.Frame(parent,bg=PANEL,highlightbackground=LINE,highlightthickness=1)
    def themed_button(self,parent,text,command,anchor='center',padx=14,pady=9,base=LINE,fg=WHITE,hover='#414650',pressed='#252932',font=('Arial',12)):
        b=tk.Label(parent,text=text,anchor=anchor,cursor='hand2',bg=base,fg=fg,font=font,padx=padx,pady=pady,highlightthickness=1,highlightbackground=LINE)
        b.bind('<Enter>',lambda _e:b.config(bg=hover))
        b.bind('<Leave>',lambda _e:b.config(bg=base))
        b.bind('<ButtonPress-1>',lambda _e:b.config(bg=pressed))
        b.bind('<ButtonRelease-1>',lambda _e:command())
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
        elif name=='Ошибки':
            p=self.panel(self.body); p.pack(fill='x'); self.label(p,'Примеры кодов • не результат диагностики',15,RED,True).pack(anchor='w',padx=18,pady=18)
            self.label(p,'29CC   Пропуски зажигания в нескольких цилиндрах',13).pack(anchor='w',padx=18,pady=(0,18))
        else:
            p=self.panel(self.body); p.pack(fill='x'); self.label(p,'Реальное подключение не реализовано',16,RED,True).pack(anchor='w',padx=18,pady=18)
            self.label(p,'K+DCAN / EDIABAS — планируемый интерфейс Windows',12,MUTED).pack(anchor='w',padx=18)
            self.result=self.label(p,'',12); self.result.pack(anchor='w',padx=18,pady=12)
            self.themed_button(p,'Проверить файлы EDIABAS',self.check,base=LINE,hover='#414650',pressed='#252932').pack(anchor='w',padx=18,pady=(0,18))
        if name in ('Обзор','Графики'):
            bar=tk.Frame(self.body,bg=BG); bar.pack(fill='x',pady=(8,0)); self.pause=self.themed_button(bar,'Пауза' if self.running else 'Продолжить',self.toggle,base=RED,fg=BG,hover='#ff6575',pressed='#c92d3d'); self.pause.pack(side='right'); self.label(bar,'Источник: генератор демонстрационных данных',10,MUTED,bg=BG).pack(side='left')
        self.render()
    def check(self):
        if os.name!='nt': self.result.config(text='Проверка EDIABAS доступна только на Windows.'); return
        paths=[r'C:\EDIABAS\BIN\API32.DLL',r'C:\EDIABAS\BIN\EDIABAS.INI']; self.result.config(text='\n'.join(p+' — '+('найден' if os.path.isfile(p) else 'не найден') for p in paths))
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
        def test():
            for name in app.buttons: app.show(name); root.update_idletasks(); app.render()
            app.check(); app.show('Графики'); app.toggle(); app.toggle(); app.show('Обзор'); assert len(app.history)>0; print('GUI smoke test OK'); root.destroy()
        root.after(1200,test)
    root.mainloop()
