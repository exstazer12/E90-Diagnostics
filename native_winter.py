"""Mac WebKit presentation. Only named local UI actions enter the Tk event queue."""

import json, base64, io
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, filedialog
import sys
import handbook, lighting, telemetry as tm, paint
from ediabas_client import fault_code


if sys.platform == "darwin":
    import AppKit, WebKit

    class WinterHandler(AppKit.NSObject):
        def userContentController_didReceiveScriptMessage_(self, controller, msg):
            if (
                not msg.frameInfo().isMainFrame()
                or not msg.frameInfo().request().URL().isFileURL()
            ):
                return
            payload = json.loads(str(msg.body()))
            self.bridge.pending.append(payload)


class NativeWinter:
    def __init__(self, a, assets):
        self.app = a
        self.pending = []
        self.profiles90 = catalog90()
        self.media90=[(k,v,(Path(r'C:\EDIABAS\ECU')/(k+'.prg')).is_file()) for k,v in MEDIA90.items()]
        self.mediaFiles='WinKFP · '+media_files90(r'C:\EC-APPS\NFS\DATA')
        self.mediaKey=''
        self.usbPacks=usb_library()
        self.usbChecking=False
        self.usbCheck=''
        self.result90 = ""
        self.busy90 = False
        self.gear19=Gear19()
        self.saved_gear=None
        self.compact="--compact" in sys.argv or a.settings.get("compact",False)
        self.route=None
        self.history20={}
        self.photos = {}
        self.last = None
        self.visible = False
        self.assets = Path(assets).resolve()
        a.root.update_idletasks()
        if sys.platform == "win32":
            from windows_web import Surface

            self.web = Surface(self)
            self.refresh()
            self.poll()
            return
        self.window = next(
            w
            for w in AppKit.NSApplication.sharedApplication().windows()
            if w.title() == a.root.title()
        )
        view = self.window.contentView()
        config = WebKit.WKWebViewConfiguration.alloc().init()
        self.handler = WinterHandler.alloc().init()
        self.handler.bridge = self
        config.userContentController().addScriptMessageHandler_name_(
            self.handler, "winter"
        )
        web = self.web = WebKit.WKWebView.alloc().initWithFrame_configuration_(
            view.bounds(), config
        )
        web.setAutoresizingMask_(18)
        view.addSubview_(web)
        url = AppKit.NSURL.fileURLWithPath_(str(self.assets / "winter.html"))
        web.loadFileURL_allowingReadAccessToURL_(
            url, url.URLByDeletingLastPathComponent()
        )
        self.refresh()
        self.poll()

    def refresh(self):
        self.visible = self.route is not None or not self.app.settings.get("legacy")
        self.web.setHidden_(not self.visible)
        self.last = None
        if sys.platform == "win32":
            if self.visible:
                self.app.current_page = "web"
            return
        if self.visible:
            self.window.makeFirstResponder_(self.web)
            self.app.current_page = "web"
        else:
            self.window.makeFirstResponder_(self.window.contentView())

    def state(self):
        a = self.app
        s = a.settings
        demo = a.state == "Демо"
        private = s["private"]
        vals = a.winter.readings() if hasattr(a, "winter") else []
        if a.playback or (a.points and not a.live and getattr(self, "view", 0) == 2):
            vals = [list(p[1:]) for p in list(a.points)[-61:]]
        lamps = []
        if a.opened("lights"):
            if a.manual is not None:
                lamps = list(a.manual)
            elif a.effect_step is not None:
                lamps = list(lighting.preview(a.effect.get(), a.effect_step))
            elif a.light_snapshot:
                lamps = [k for k, v in a.light_snapshot.outputs.items() if v]
        color = (
            s.get("demo_paint", "Серебристый")
            if demo
            else paint.resolve(
                s,
                a.vehicle[0] if a.vehicle else "",
                getattr(a.light_snapshot, "paint_code", ""),
            )
            if a.state == "Подключено"
            else s.get("preview_paint")
        )
        spec = paint.vehicle_spec(s, a.car_key(), demo)
        model, engine = paint.spec_labels(spec)
        return dict(
            settingsStart="--settings" in sys.argv,compact=self.compact,route=self.route,gear19=self.gear19.data,usbPacks=self.usbPacks,usbCheck=self.usbCheck,usbChecking=self.usbChecking,media90=self.media90, mediaFiles=self.mediaFiles,mediaResult=self.result90 if self.mediaKey else "",mediaKey=self.mediaKey,channels90=[(n,u) for n,_,_,u,_,_ in tm.EXTRA], profiles90=self.profiles90, result90=self.result90, busy90=self.busy90,
            windows=sys.platform == "win32",
            online=a.state == "Подключено",
            linked=a.controls is not None,
            linkDisabled=a.link_button.cget("state") == "disabled",
            readDisabled=a.connect_button.cget("state") == "disabled",
            fullVin=bool(a.car_key()),
            frm=a.light_snapshot.generation if a.light_snapshot else "",
            lampState=a.light_snapshot.outputs if a.light_snapshot else {},
            spec=spec,
            model=model,
            engine=engine,
            paint=color,
            demo=demo,
            state=a.state,
            usb=a.usb.cget("text"),
            cable=a.cable_present,
            identity=a.identity.cget("text"),
            message=a.diag_message,
            report=a.diag_report is not None,
            faults=[
                [fault_code(row), str(handbook.description(row)), handbook.detail(row)]
                for row in a.fault_items
            ],
            scenario=a.scenario,
            scenarios=tm.SCENARIOS,
            nodes=[
                (
                    label,
                    "Нет ответа"
                    if a.nodes[k] is None
                    else "Ответил"
                    if a.nodes[k][1] is None
                    else ", ".join(a.nodes[k][1]) or "Ошибок нет",
                )
                if k in a.nodes
                else (label, "Нет проверки")
                for k, label in tm.MODULES.items()
            ],
            count=len(a.nodes),
            scanning=bool(a.scan_event),
            live=a.live,
            replay=bool(a.playback),
            points=vals,
            source=a.trip_source,
            recorded=len(a.points),
            lamps=lamps,
            effects=lighting.EFFECTS,
            groups=[
                [v, *[p.format(side) for side in lighting.SIDES]]
                for p, v in lighting.OUTPUTS.items()
            ],
            private=private,
            large=s["large"],
            snow=s.get("snow", True),
            dark=s["theme"] not in ("Зимняя", "Светлая"),
            colors=paint.NAMES,
            color=s.get("demo_paint", "Серебристый"),
            cars={}
            if private
            else {
                k: dict(km=v.get("km", ""), history=v.get("history", []))
                for k, v in s["cars"].items()
            },
            active="" if private else s["active"],
            update=a.update_label.cget("text"),
            button=a.update_button.cget("text"),
        )

    def poll(self):
        a = self.app
        a.root.after(100, self.poll)
        while self.pending:
            self.dispatch(*self.pending.pop(0))
        if not self.visible or self.web.isLoading():
            return
        data = json.dumps(self.state(), allow_nan=False)
        if data != self.last:
            self.web.evaluateJavaScript_completionHandler_(
                "window.receive && receive(" + data + ")", None
            )
            self.last = data

    def switch_gear_mode(self, enabled):
        if enabled:
            self.saved_gear=self.gear19
            self.gear19=Gear19()
            self.gear19.start('cycle')
        else:
            self.gear19=self.saved_gear or Gear19()
            self.saved_gear=None

    def open_simple(self, page):
        self.route=page
        self.compact=True
        self.refresh()

    def dispatch(self, cmd, value=None):
        a = self.app
        s = a.settings
        if not self.visible and cmd not in ("ready", "photos"):
            return
        if cmd=="compact":
            if self.route is not None:
                self.route=None
                self.refresh()
                self.app.show_page("body")
            else:
                self.compact=not self.compact
                s["compact"]=self.compact
                a.garage.save()
            self.last=None
            return
        if cmd in ('usbDir','usbDoc','usbVerify'):
            root=Path(sys.executable).parent/'BMW-USB'
            if cmd=='usbVerify' and not self.usbChecking:
                import threading,hashlib
                self.usbChecking=True
                self.usbCheck='Проверяю файлы…'
                def check_files():
                    bad=[]
                    try:
                        for name,size,sha,_ in self.usbPacks:
                            with (root/(name+'.bin')).open('rb') as stream:
                                h=hashlib.sha256()
                                for block in iter(lambda:stream.read(1048576),b''):h.update(block)
                                if stream.tell()!=size or h.hexdigest()!=sha:bad.append(name)
                        self.usbCheck='Не совпали: '+', '.join(bad) if bad else 'Совпало с локальным каталогом: '+str(len(self.usbPacks))
                    except OSError:self.usbCheck='Не удалось прочитать файл пакета.'
                    finally:self.usbChecking=False
                threading.Thread(target=check_files,daemon=True).start()
            elif cmd!='usbVerify':
                try:
                    if cmd=='usbDir':os.startfile(root)
                    elif any(x[0]==value and x[3] for x in self.usbPacks):os.startfile(root/(value+'.pdf'))
                except OSError:self.usbCheck='Не удалось открыть папку или инструкцию.'
            return
        if cmd=="mediaFolder" and not self.busy90:
            folder=filedialog.askdirectory(parent=a.root,title="Распакованные данные WinKFP")
            if folder:
                import threading
                self.mediaFiles="Проверка…"
                def check():
                    try:self.mediaFiles=Path(folder).name+" · "+media_files90(folder)
                    except OSError:self.mediaFiles="Не удалось прочитать папку"
                threading.Thread(target=check,daemon=True).start()
            return
        if cmd=="reset20" and not self.busy90:
            self.history20.clear()
            self.mediaKey=""
            self.result90="Сравнения очищены только в приложении. Память блоков не изменена."
            return
        gear=self.gear19
        if cmd=="gear19":
            d=gear.data
            if value in ('demo','cycle') and a.state!='Демо':return
            if value in ('import','report'):gear_file_action(gear,a.root,value,a.state=='Демо')
            elif value=="stop":gear.stop.set()
            elif value=="mark" and d['busy'] and not d.get('connecting') and d['rows']:gear.set(marks=sorted(set(d['marks']+[len(d['rows'])-1])))
            elif isinstance(value,str) and value.startswith("mark:") and not d['busy']:
                idx=value[5:]
                if idx.isdecimal() and len(idx)<=4 and int(idx)<len(d['rows']):
                    gear.set(marks=sorted(set(d['marks']) ^ {int(idx)}))
            elif value=="save":gear.export(a.root)
            elif value in ("demo","cycle") and not self.busy90:gear.start(value)
            elif value in ("log","adapt") and not (self.busy90 or a.scan_event or a.live or a.controls is not None or a.playback or a.state=="Демо" or a.connect_button.cget("state")=="disabled"):
                gear.start(value)
            return
        if gear.data['busy'] and cmd not in ('photos','ready','page','dark','snow'):
            if cmd=='read90':self.result90='Сначала останови чтение АКПП.'
            return
        if cmd == "read90":
            import threading
            if self.busy90:return
            self.mediaKey=value[0] if isinstance(value,list) and value and value[0] in MEDIA90 else ""
            if a.scan_event or a.live or a.controls is not None or a.state=="Демо" or a.connect_button.cget("state")=="disabled":
                self.result90="Завершите текущий сеанс перед отдельным чтением."
                return
            self.busy90=True
            self.result90="Чтение…"
            def read_one():
                try:self.result90=module90(*value,history=self.history20)
                except Exception as exc:self.result90="Чтение не выполнено. "+str(exc)
                finally:self.busy90=False
            threading.Thread(target=read_one,daemon=True).start()
            return
        if self.busy90 and cmd in ("connect","check","read","frm","demo","classic","live","record","play","update"):return
        if cmd == "photos":
            if not self.photos:
                for name in paint.NAMES:
                    im = paint.render_scene(a.silver, a.crimson, name)
                    out = io.BytesIO()
                    im.save(out, format="JPEG", quality=92)
                    self.photos[name] = (
                        "data:image/jpeg;base64,"
                        + base64.b64encode(out.getvalue()).decode()
                    )
            self.web.evaluateJavaScript_completionHandler_(
                "loadPhotos(" + json.dumps(self.photos) + ")", None
            )
            return
        if cmd == "ready":
            self.last = None
            return
        if cmd == "page":
            self.view = value
            if value == 2:
                a.dashboard()
            if value == 3:
                a.map_window()
            if value == 4:
                a.open_lights()
        elif cmd == "classic":
            a.set_style(True)
            return
        elif cmd == "demo":
            if a.controls is not None or a.scan_event or a.live or a.playback or a.diag_busy or a.state=='Подключено':return
            a.demo()
            self.last=None
        elif cmd == "scenario" and value in tm.SCENARIOS and a.state == "Демо":
            a.set_scenario(value)
        elif cmd == "check":
            if a.scan_event:
                a.stop_map()
            elif a.state in ("Демо", "Подключено") and not a.live:
                a.map_window()
                a.start_map()
        elif (
            cmd == "connect"
            and sys.platform == "win32"
            and a.link_button.cget("state") == "normal"
        ):
            a.connection()
        elif cmd == "read" and a.connect_button.cget("state") == "normal":
            a.start_diagnostics()
        elif cmd == "frm" and a.state == "Подключено":
            a.request_lights()
        elif (
            cmd == "details"
            and a.state == "Подключено"
            and 0 <= value < len(a.fault_items)
        ):
            a.fault_list.selection_clear(0, "end")
            a.fault_list.selection_set(value)
            a.details()
        elif (
            cmd == "archive"
            and not s["private"]
            and a.state == "Подключено"
            and a.diag_report
            and s.get("active")
        ):
            a.garage.remember(
                a.report_time, [fault_code(r) or "?" for r in a.fault_items]
            )
        elif cmd == "usb":
            a.scan()
        elif cmd == "journal":
            a.show_journal()
        elif cmd == "update":
            a.update_action()
        elif cmd == "pdf":
            a.report_dialog()
        elif cmd == "remove" and a.state == "Демо" and a.diag_report:
            if value == -1:
                a.remove_demo(True)
            elif 0 <= value < len(a.fault_items):
                a.fault_list.selection_clear(0, "end")
                a.fault_list.selection_set(value)
                a.remove_demo(False)
        elif cmd == "search" and 0 <= value < len(a.fault_items):
            a.search_fault(fault_code(a.fault_items[value]))
        elif cmd == "guide":
            self.web.evaluateJavaScript_completionHandler_(
                "dictionary(" + json.dumps(handbook.CODES) + ")", None
            )
        elif cmd in ("record", "stop", "csv", "play"):
            a.dashboard()
            {
                "record": a.begin_live,
                "stop": a.stop_live,
                "csv": a.export_trip,
                "play": a.replay,
            }[cmd]()
        elif cmd in ("scene", "lamp", "clear") and a.state=="Демо":
            a.open_lights()
            if cmd == "clear":
                a.stop_preview()
            elif cmd == "scene" and value in lighting.EFFECTS:
                a.play_scene(value)
            elif cmd == "lamp" and value in [
                p.format(side) for p in lighting.OUTPUTS for side in lighting.SIDES
            ]:
                a.toggle_lamp(value)
        elif cmd == "spec" and (a.state == "Демо" or a.car_key()):
            try:
                paint.save_spec(s, a.car_key(), a.state == "Демо", *value)
                a.garage.save()
            except ValueError as exc:
                messagebox.showerror("Профиль", str(exc), parent=a.root)
        elif cmd in ("snow", "private", "large", "dark", "color"):
            if cmd == "dark":
                s["theme"] = s["winter_theme"] = "Синяя" if value else "Зимняя"
            elif cmd == "color" and value in (*paint.NAMES, "Авто"):
                if a.car_key():
                    saved = s.setdefault("paint_by_vin", {})
                    if value == "Авто":
                        saved.pop(a.car_key(), None)
                    else:
                        saved[a.car_key()] = value
                elif a.state == "Демо" and value in paint.NAMES:
                    s["demo_paint"] = value
                else:
                    s["preview_paint"] = value
            elif cmd != "color":
                s[cmd] = bool(value)
            if cmd == "private" and value:
                for key in ("garage", "pdf", "details"):
                    if a.opened(key):
                        a.windows[key].destroy()
                if "/dev/" in a.usb.cget("text"):
                    a.usb.config(text="USB • последовательный порт найден")
            a.garage.save()
            a.display_identity()
            a.update_car()
            a.layout()
        elif cmd == "save" and not s["private"]:
            name, km, photo = value
            path = s["cars"].get(name, {}).get("photo", "")
            if photo:
                path = filedialog.askopenfilename(
                    parent=a.root, filetypes=[("Фото", "*.png *.jpg *.jpeg")]
                )
                if not path:
                    return
            try:
                a.garage.store(name, km, path)
            except (ValueError, OSError) as exc:
                messagebox.showerror("Гараж", str(exc), parent=a.root)
        a.current_page = "web"
        self.last = None

def catalog90():
    import re
    from pathlib import Path
    base=Path(r'C:\EC-APPS\INPA')
    ecu=Path(r'C:\EDIABAS\ECU')
    source=base/'CFGDAT'/'E90.ENG'
    groups=dict(zip(['E90 Options','Engine','Transmission','Chassis','Body','Seat Modules','Communication Systems'],['Общие функции','Двигатель','Коробка передач','Шасси','Кузов','Сиденья','Связь и мультимедиа']))
    rows=[]
    group='E90'
    if source.is_file():
        for line in source.read_text(encoding='cp1252',errors='replace').splitlines():
            k,_,v=line.partition('=')
            if k.strip()=='DESCRIPTION': group=groups.get(v.strip(),v.strip())
            if k.strip()!='ENTRY':continue
            key,_,name=v.partition(',')
            key=key.strip().upper()
            if not re.fullmatch('[A-Z0-9_]{2,30}',key):continue
            rows.append([group,key,name.strip(' ,'),(base/'SGDAT'/(key+'.ipo')).is_file(),(ecu/(key+'.prg')).is_file()])
    return rows

def module90(key,job,history=None):
    import ediabas_client as ec
    media=key in MEDIA90 and (Path(r'C:\EDIABAS\ECU')/(key+'.prg')).is_file()
    if job not in ('IDENT','FS_LESEN','AIF_LESEN') or (job=='AIF_LESEN' and not media) or not (media or any(r[1]==key and r[4] for r in catalog90())):raise ValueError('Недоступный профиль')
    ec._prepare_api_path()
    from pydiabas import PyDIABAS
    from pydiabas.ecu import ECU
    with PyDIABAS() as ses:
        ecu=ECU(key)
        jobs={str(n).upper():n for n in ecu.get_jobs(ses,details=False)}
        if job not in jobs:raise ValueError('Этот профиль не поддерживает выбранное чтение.')
        rows=ec._job_result_rows(ecu.job(ses,jobs[job]))
        if not rows:raise ValueError('Нет данных. Отсутствие ошибок не подтверждено.')
        lines=[key+' · '+job]
        if job=='FS_LESEN' and history is not None:lines.append(compare20(key,rows,history))
        for r in rows:
            lines.append(ec.fault_code(r) if job=='FS_LESEN' else '')
            for k,v in r.items():
                if any(x in str(k).upper() for x in ('VIN','FGNR','FAHRGESTELL','FIN_NR')):continue
                if str(k).startswith('_') or any(x in str(k).upper() for x in ('FG_NR','SERIEN','HAENDLER','BEHOERDEN')):continue
                label={'ID_BMW_NR':'Номер BMW','ID_HW_NR':'Аппаратная версия','ID_COD_INDEX':'Индекс кодирования','AIF_DATUM':'Дата программирования','AIF_ZB_NR':'Номер сборки ZB','AIF_SW_NR':'Номер ПО','AIF_ANZAHL_PROG':'Число программирований','ID_LIEF_TEXT':'Производитель','F_ORT_TEXT':'Описание ошибки'}.get(k,str(k).replace('ID_SW_NR_','Версия ПО '))
                lines.append(label+'    '+str(v)[:512])
        return '\n'.join(lines)[:48000]

MEDIA90={'MASK60':'M-ASK · Business','MCGW60':'Шлюз M-ASK','MASK2':'M-ASK II','MASK2GW':'Шлюз M-ASK II','CID_60':'Центральный дисплей','CCC_60':'CCC · Professional','CCCA60':'Приложение CCC','CCCG60':'Шлюз CCC','ASK_60':'Звук CCC','CIC':'CIC','CICR':'Навигация CIC','CIC_GW':'Шлюз CIC','CHAMP':'CHAMP','CHAMP2':'CHAMP 2','RAD1':'Радио 1','RAD2':'Радио 2','RAD2_GW':'Шлюз радио','AMP_60':'Усилитель','NAV_60':'Навигация','JNAV60':'Навигация Япония','CDC_E65':'CD-чейнджер','TEL_E65':'Телефон','ULF_60':'Громкая связь','ULF2_60':'Громкая связь 2','DAB_60':'Цифровое радио','IBOC60':'HD Radio','ANT_60':'Антенна','SAT_60':'Спутниковое радио','VID_E65':'Видеомодуль'}
def media_files90(folder):
    counts=dict.fromkeys(('.0pa','.0da','.his','.hwh'),0)
    root=Path(folder)
    if not root.is_dir():return 'Папка данных недоступна'
    for f in root.rglob('*'):
        ext=f.suffix.lower()
        if ext in counts and f.is_file() and f.stat().st_size>0:counts[ext]+=1
    return ' · '.join(k.upper()+' × '+str(v) for k,v in counts.items()) if any(counts.values()) else 'Файлы программирования и индексы не найдены'

import os
def usb_library():
    root=Path(sys.executable).parent/'BMW-USB'
    try:
        entries=json.loads((root/'catalog.json').read_text('utf8'))
        return [(x['id'],x['size'],x['sha'],(root/(x['id']+'.pdf')).is_file()) for x in entries if len(x['id'])==8 and x['id'].startswith('UPD') and x['id'][3:].isdigit() and (root/(x['id']+'.bin')).is_file()]
    except (OSError,ValueError,TypeError,KeyError):return []

import threading as th19, time as t19
G19=('ISTGANG','GETRIEBETEMPERATUR','MOTORDREHZAHL','TURBINENDREHZAHL','ABTRIEBSDREHZAHL')
def get19(rows,n):
    for r in rows:
        try:
            v=float(r['STAT_'+n+'_WERT'])
            u=str(r.get('STAT_'+n+'_EINH') or '').strip().lower()
            if n==G19[0]:return int(v) if v in range(1,8) else None
            if n==G19[1]:return round(v,1) if -60<=v<=200 and u in ('','grad c','°c','c','degreec') else None
            return round(v) if 0<=v<=16000 and u in ('','u/min','rpm','1/min','/min','min-1') else None
        except (ValueError,TypeError,KeyError):continue

def shifts19(rows):
    return [i for i in range(1,len(rows))
            if rows[i-1][1] in range(1,7) and rows[i][1] in range(1,7)
            and rows[i-1][1]!=rows[i][1] and 0<rows[i][0]-rows[i-1][0]<=2]

def events19(rows):
    return [i for i in shifts19(rows) if rows[i-1][1]==2 and rows[i][1]==3]

class Gear19:
    def __init__(self):
        self.stop=th19.Event()
        self.data=dict(status='Подключи кабель для чтения GS19 или открой сохранённый CSV.',source='',rows=[],marks=[],events=[],raw=[],busy=False)
    def set(self,**kw):
        if 'rows' in kw:
            kw['shifts']=shifts19(kw['rows'])
            if kw.get('imported') or len(kw['rows'])==1 or kw.get('source')=='Учебный пример' or len(kw.get('raw',[]))==1:
                kw['session']=self.data.get('session',0)+1
        self.data={**self.data,**kw}
    def start(self,kind):
        if self.data['busy']:return
        self.stop.clear()
        if kind=='cycle':
            # Illustrative samples, not calibration or measured vehicle data.
            sequence=[1,2,3,4,5,6,5,4,3,2,1]
            speeds=[100,650,1100,1580,1980,2350,2250,1850,1480,1000,580,80]
            rows=[]
            for j,g in enumerate(sequence):
                for step in range(12):
                    t=len(rows)*0.5
                    output=round(speeds[j]+(speeds[j+1]-speeds[j])*step/12)
                    shaft=round(output*(4.17,2.34,1.52,1.14,.87,.69)[g-1])
                    rpm=max(750,shaft+(110 if j<5 else 35))
                    rows.append([t,g,round(46+t*.16,1),rpm,shaft,output])
            self.set(imported=False,rows=rows,events=events19(rows),source='Учебный пример',
                     marks=[],raw=[],status='Демо · разгон 1 → 6 и замедление 6 → 1 · синтетические данные')
            return
        if kind=='demo':
            rows=[]
            for i in range(90):
                n=i%45;g=2 if n<20 else 3;rpm=1350+45*n-(680 if g==3 else 0)
                rows.append([i/2,g,round(46+i*.18,1),rpm,rpm-120-(90 if n==20 else 0),560+i*9])
            self.set(imported=False,rows=rows,events=events19(rows),source='Учебный пример',marks=[],raw=[],status='Синтетические данные · два перехода 2 → 3')
            return
        if kind not in ('log','adapt'):return
        self.set(status='Соединение с GS19…',busy=True,connecting=True)
        th19.Thread(target=self.worker,args=(kind,),daemon=True).start()
    def worker(self,kind):
        import ediabas_client as ec
        try:
            ec._prepare_api_path()
            from pydiabas import PyDIABAS
            from pydiabas.ecu import ECU
            with PyDIABAS() as ses:
                ecu=ECU('GS19')
                jobs={str(n).upper():n for n in ecu.get_jobs(ses,details=False)}
                def run(j):
                    if j not in jobs:return []
                    return ec._job_result_rows(ecu.job(ses,jobs[j]))
                ec.identify((ses,ecu,jobs))
                if kind=='adapt':
                    if not any('STATUS_ADAPTIONSWERTE_'+str(i) in jobs for i in range(1,19)):
                        raise ValueError('В профиле нет групп адаптаций GS19.')
                    raw=[]
                    for i in range(1,19):
                        if self.stop.is_set():break
                        r=run('STATUS_ADAPTIONSWERTE_'+str(i))
                        v=next((x.get('STAT_ADAPTION_WERT') for x in r if x.get('STAT_ADAPTION_WERT') is not None),None)
                        raw.append([i,bytes(v).hex(' ').upper() if isinstance(v,(bytes,bytearray)) and v else 'Нет данных'])
                        self.set(raw=raw[:],connecting=False,imported=False,source='GS19 · автомобиль',rows=[],events=[],marks=[],status='Чтение адаптаций · '+str(i)+' / 18')
                    self.set(status='Остановлено' if self.stop.is_set() else 'Чтение завершено · значения в HEX, без расшифровки')
                else:
                    if 'STATUS_ISTGANG' not in jobs:raise ValueError('Профиль не отдаёт текущую передачу.')
                    start=t19.monotonic();rows=[]
                    while t19.monotonic()-start<90 and not self.stop.is_set():
                        now=t19.monotonic();r=[round(now-start,3)]
                        for n in G19:
                            if self.stop.is_set():break
                            r.append(get19(run('STATUS_'+n),n))
                        if len(r)!=6:break
                        if all(v is None for v in r[1:]):raise ValueError('Нет доступных показаний GS19.')
                        rows.append(r);self.set(rows=rows[:],connecting=False,imported=False,source='GS19 · автомобиль',raw=[],marks=[] if len(rows)==1 else self.data['marks'],events=events19(rows),status='Запись · до 90 с')
                        self.stop.wait(max(0,.5-(t19.monotonic()-now)))
                    self.set(status='Запись остановлена' if self.stop.is_set() else 'Запись завершена')
        except Exception as e:self.set(status='Чтение прервано. Проверь профиль, кабель и зажигание. '+str(e)[:160])
        finally:self.set(busy=False,connecting=False)
    def export(self,root):
        import csv
        d=self.data
        if d['busy'] or not (d['rows'] or d['raw']):return
        file=filedialog.asksaveasfilename(parent=root,defaultextension='.csv',initialfile='GS19-'+('demo' if d['source'].startswith('Учеб') else 'ecu')+'-'+t19.strftime('%Y%m%d-%H%M%S')+'.csv',filetypes=[('CSV','*.csv')])
        if not file:return
        try:
            with open(file,'w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f,delimiter=';')
                if d['rows']:
                    w.writerow(GS_HEADER)
                    for i,r in enumerate(d['rows']):w.writerow([d['source'],*r,int(i in d['events']),int(i in d['marks'])])
                else:
                    w.writerow(['Источник','Группа','HEX'])
                    for n,v in d['raw']:w.writerow([d['source'],n,v])
            self.set(status='CSV сохранён')
        except OSError:self.set(status='Не удалось сохранить CSV. Проверь права на папку.')

def compare20(key,rows,history):
    codes=set()
    counts=[]
    for r in rows:
        c=fault_code(r)
        if c:codes.add(c)
        elif any(k in r for k in ('F_CODE','F_ORT_NR','F_ORT_TEXT','F_ART1_TEXT')):
            return 'Неполные данные. Сравнение пропущено.'
        if 'F_ANZ' in r:counts.append(str(r['F_ANZ']).strip())
    if not codes and not counts or any(n!=str(len(codes)) for n in counts):
        return 'Количество ошибок не подтверждено. Сравнение пропущено.'
    now=t19.strftime('%H:%M:%S')
    before=history.get(key)
    history[key]=(now,codes)
    summary='Кодов: '+str(len(codes))+' · '+now
    if not before:return summary+'\nПервое чтение в этом сеансе. Повтори для сравнения на этой же машине.'
    stamp,old=before
    def show(items):return ', '.join(sorted(items)) or '—'
    return summary+'\nСравнение с '+stamp+' · '+key+'\nНовые: '+show(codes-old)+'\nПовторились: '+show(codes&old)+'\nНе встретились: '+show(old-codes)

GS_HEADER = ['Источник','Время с','Передача (7=R)','ATF °C','Мотор об/мин','Входной вал АКПП об/мин','Выход об/мин','2→3','Метка']

def load_gear_csv(path):
    import csv,math
    if Path(path).stat().st_size>1000000:raise ValueError('Файл больше 1 МБ')
    rows=[];marks=[];source=None
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f,delimiter=';',strict=True)
        header=next(reader,[])
        if header==['Источник','Группа','HEX']:
            import re
            raw=[]
            for row in reader:
                if (len(row)!=3 or row[0]!='GS19 · автомобиль' or len(raw)>=18
                        or row[1]!=str(len(raw)+1) or len(row[2])>12288 or
                        (row[2]!='Нет данных' and not re.fullmatch(r'[a-fA-F0-9]{2}(?: [a-fA-F0-9]{2})*',row[2]))):
                    raise ValueError(f'Некорректная группа адаптаций в строке {reader.line_num}')
                raw.append([int(row[1]),row[2] if row[2]=='Нет данных' else row[2].upper()])
            if not raw:raise ValueError('Нет групп адаптаций')
            return dict(rows=[],events=[],marks=[],source='GS19 · автомобиль',raw=raw,
                        imported=True,status=f'Адаптации из CSV · групп {len(raw)} из 18')
        if header not in (GS_HEADER,GS_HEADER[:5]+['Турбина об/мин']+GS_HEADER[6:]):
            raise ValueError('Выбери CSV замера АКПП в совместимом формате')
        for line in reader:
            try:
                if len(line)!=9 or len(rows)>=2000 or line[0] not in ('Учебный пример','GS19 · автомобиль') or (source and source!=line[0]):raise ValueError
                source=line[0]
                r=[float(v.replace(',','.')) if v else None for v in line[1:7]]
                if r[0] is None or rows and r[0]<=rows[-1][0] or all(v is None for v in r[1:]):raise ValueError
                for v,(lo,hi) in zip(r,[(0,86400),(1,7),(-60,200)]+[(0,16000)]*3):
                    if v is not None and not (math.isfinite(v) and lo<=v<=hi):raise ValueError
                if r[1] is not None:
                    if not r[1].is_integer():raise ValueError
                    r[1]=int(r[1])
                if line[7] not in ('0','1') or line[8] not in ('0','1'):raise ValueError
                if line[8]=='1':marks.append(len(rows))
                rows.append(r)
            except ValueError:raise ValueError(f'Некорректные данные в строке {reader.line_num}') from None
    if not rows:raise ValueError('В журнале нет измерений')
    return dict(rows=rows,events=events19(rows),source=source,marks=marks,raw=[],status='Загружено из CSV · '+str(len(rows))+' точек',imported=True)

def gear_report(d):
    rows=d['rows']
    def show(v):return '—' if v is None else str(v)
    lines=['E90 Diagnostics 0.9.2 · АКПП GS19',('Из CSV · ' if d.get('imported') else '')+d['source'],
           f"Замеров {len(rows)} · Переходов 2 → 3 {len(d['events'])} · Меток {len(d['marks'])}",
           'Измерения получены последовательно. Переход передачи сам по себе не подтверждает неисправность.','']
    if d.get('raw'):
        return '\n'.join(lines[:2]+['Адаптации GS19 · HEX · без оценки износа']+
                         [f'Группа {k:02}  {v}' for k,v in d['raw']])+'\n'
    shifts=shifts19(rows)
    lines.append(f'Смены передних передач · {len(shifts)}')
    for i in shifts:
        a,b=rows[i-1],rows[i]
        delta=show(b[3]-a[3]) if None not in (a[3],b[3]) else '—'
        lines.append(f'{b[0]} с   {a[1]} → {b[1]}   ATF {show(b[2])} °C   Δ мотора {delta} об/мин')
    lines.append('')
    for k,label in enumerate(['Температура масла АКПП, °C','Мотор, об/мин','Входной вал, об/мин','Выходной вал, об/мин'],2):
        vs=[r[k] for r in rows if r[k] is not None]
        lines.append(label+(' · мин. '+show(min(vs))+' · макс. '+show(max(vs)) if vs else ' · нет данных')+f' · пропуски {len(rows)-len(vs)}')
    for i in sorted(set(d['events']+d['marks'])):
        lines.extend(['',('2 → 3 ' if i in d['events'] else '')+('★ ' if i in d['marks'] else '')+str(rows[i][0])+' с','Секунды | Передача | °C | Мотор | Вход | Выход'])
        for j in range(max(0,i-3),min(len(rows),i+4)):
            r=rows[j][:]
            if r[1]==7:r[1]='R'
            lines.append(('> ' if i==j else '  ')+' | '.join(map(show,r)))
    return '\n'.join(lines)+'\n'

def gear_file_action(gear,root,action,demo=None):
    import csv
    if gear.data['busy']:return
    try:
        if action=='import':
            path=filedialog.askopenfilename(parent=root,title='Открыть запись GS19',filetypes=[('CSV','*.csv')])
            if path:
                data=load_gear_csv(path)
                if demo is not None and (data['source']=='Учебный пример')!=demo:
                    raise ValueError('Этот файл относится к другому режиму. Переключи режим в настройках.')
                gear.set(**data)
        elif action=='report' and (gear.data['rows'] or gear.data['raw']):
            path=filedialog.asksaveasfilename(parent=root,initialfile='GS19-'+t19.strftime('%Y%m%d-%H%M%S')+'.txt',defaultextension='.txt',filetypes=[('Текст','*.txt')])
            if path:
                Path(path).write_text(gear_report(gear.data),encoding='utf-8-sig')
                gear.set(status='Отчёт для сервиса сохранён')
    except (OSError,ValueError,csv.Error) as exc:
        gear.set(status='Операция отменена. Данные сохранены в окне. '+str(exc)[:130])
