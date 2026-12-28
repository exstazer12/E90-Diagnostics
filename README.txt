# E90 Diagnostics · 0.4.3

<img align="right" width="145" src="assets/car.png" alt="BMW E90 в мастерской">

**Хочешь просто посмотреть?** Установи приложение и нажми **Демо**. Откроются шесть учебных примеров OBD-II. Можно убрать один или все примеры. Повторный вход в демо восстановит список. Для поиска выбери строку и нажми **Искать код онлайн**. В Google передаются модель и код, без VIN и описания.

**Хочешь подключить машину?** Нужна Windows с драйвером кабеля и настроенным EDIABAS. На автомобиле версия пока не проверялась. Стирание отключено. Поддержано чтение памяти двигателя, без вымышленных показаний приборов.

[Все загрузки](https://github.com/exstazer12/E90-Diagnostics/releases/tag/v0.4.3) · [Windows](#windows) · [Mac](#mac) · [Linux](#linux) · [Подключение](#подключение)

Python и библиотеки интерфейса уже внутри. Выбери **один** способ установки. Сборки Windows и macOS без сертификата издателя. При предупреждении SmartScreen или Gatekeeper проверь источник файла. Не отключай системную защиту.

## Журнал связи

Нажми «Журнал связи», чтобы увидеть время обнаружения и отключения USB-порта, изменения статуса ЭБУ, коды ошибок и результаты чтения. Последние 100 событий хранятся в памяти до закрытия программы. Кнопка «Копировать отчёт» помещает текст в буфер обмена без VIN, серийных номеров и полного ответа ЭБУ. Ничего не отправляется автоматически.

## Обновления из GitHub

Начиная с 0.4.1 приложение при запуске проверяет последний стабильный выпуск. Для ручной проверки нажми «Обновления». Данные машины не отправляются. Без интернета диагностика остаётся доступной.

Когда появится новая версия, отключись от автомобиля и нажми «Обновить». Программа скачает файл в Downloads, сверит размер и SHA-256 из GitHub и откроет его. Это проверка целостности, отдельной подписи издателя нет. В Windows заверши мастер установки. На Mac закрой старую версию и перетащи новую из DMG в папку приложений. В Linux установи DEB или распакуй новый архив. Старые версии до 0.4.1 нужно обновить вручную один раз.

## Windows

[Скачать установщик EXE](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-Setup-0.4.3.exe) и открыть двойным щелчком. Или нажми **Win + X → Терминал → PowerShell**, скопируй три строки и нажми Enter.

```powershell
$file = Join-Path $env:TEMP 'E90Diagnostics-Setup-0.4.3.exe'
Invoke-WebRequest 'https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-Setup-0.4.3.exe' -OutFile $file -ErrorAction Stop
Start-Process -FilePath $file -Wait
```

В мастере нажми **Далее → Установить → Завершить**. Программа появится в меню «Пуск». Для демо больше ничего не нужно.

## Mac

[Скачать DMG для Apple Silicon](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-0.4.3-macOS-arm64.dmg). Открой образ и перетащи E90 Diagnostics в Applications. Или нажми **⌘ + пробел**, введи «Терминал» и вставь блок целиком. Команды сохранят программу в личной папке приложений и не заменят существующую копию.

```bash
(
  set -e
  work=$(mktemp -d)
  curl -fL 'https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-0.4.3-macOS-arm64.dmg' -o "$work/E90.dmg"
  hdiutil attach "$work/E90.dmg" -readonly -nobrowse -mountpoint "$work/disk"
  trap 'hdiutil detach "$work/disk"' EXIT
  mkdir -p "$HOME/Applications"
  app="$HOME/Applications/E90 Diagnostics.app"
  if [ -e "$app" ]; then echo "Приложение уже установлено в $app"; exit 1; fi
  ditto "$work/disk/E90 Diagnostics.app" "$app"
  open "$app"
)
```

### Диагностика автомобиля на Mac

В приложении macOS доступно демо. Для диагностики проще использовать отдельный компьютер Windows. Другой вариант для Apple Silicon — [Parallels Desktop](https://www.parallels.com/products/desktop/) и [Windows 11 Arm](https://www.microsoft.com/software-download/windows11arm64).

1. Установи Windows в Parallels и запусти её.
2. Подключи кабель и [передай USB-устройство гостевой Windows](https://kb.parallels.com/en/118689). Проверь появление COM-порта в Windows.
3. Нужен **драйвер Windows ARM64** для чипа кабеля. Если такого драйвера нет, используй ПК Windows x64. Совместимость EDIABAS с эмуляцией x86 не гарантирована.
4. Внутри Windows установи EXE и следуй разделу «Подключение». Виртуальная машина с автомобилем не проверялась.

## Linux

В графической сессии X11 или XWayland открой терминал сочетанием **Ctrl + Alt + T**. Выбери один вариант для x86-64 с glibc 2.35 или новее.

**Ubuntu 22.04+ или Debian 12+** • [Скачать DEB](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-0.4.3-amd64.deb). APT установит системные зависимости. При вводе пароля символы могут не отображаться.

```bash
curl -fLO https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-0.4.3-amd64.deb &&
sudo apt install ./E90Diagnostics-0.4.3-amd64.deb &&
e90-diagnostics
```

**Другие дистрибутивы** • [Скачать архив](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-0.4.3-Linux-x64.tar.gz). Нужны zlib, X11, Xext, Xrender, Xft, Xss и Fontconfig.

```bash
mkdir -p "$HOME/E90-0.4.3" && cd "$HOME/E90-0.4.3" &&
curl -fLO https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.4.3/E90Diagnostics-0.4.3-Linux-x64.tar.gz &&
tar -xzf E90Diagnostics-0.4.3-Linux-x64.tar.gz &&
./E90Diagnostics/E90Diagnostics
```

### Диагностика автомобиля на Linux

Приложение Linux работает в режиме демо. Для возможной диагностики на x64 установи [VirtualBox](https://www.virtualbox.org/wiki/Linux_Downloads) и [Windows 11 x64](https://www.microsoft.com/software-download/windows11) с действующей лицензией. Включи USB-контроллер виртуальной машины. В запущенной Windows выбери **Устройства → USB → адаптер кабеля** в меню VirtualBox. Если устройство недоступно, проверь членство пользователя Linux в группе vboxusers и права доступа к USB. Внутри Windows установи EXE и проверь COM-порт. Такой вариант на автомобиле не проверялся.

## Подключение

1. Нужен USB-кабель K+DCAN. В Windows открой **Диспетчер устройств → Порты (COM и LPT)**. Посмотри, какой порт появляется при подключении кабеля. Например, COM3. Если он не появился, проверь драйвер именно своего чипа — [FTDI VCP](https://ftdichip.com/drivers/vcp-drivers/) или [WCH CH340/CH341](https://www.wch-ic.com/downloads/CH341SER_EXE.html). Не устанавливай оба наугад.
2. Нужна собственная настроенная установка BMW EDIABAS с 32-битной API32.DLL, EDIABAS.INI, OBD.INI, группой D_MOTOR и соответствующими данными двигателя. [Портал BMW](https://bmwtechinfo.bmwgroup.com/tisUI/) содержит сведения о диагностическом ПО. Публичных официальных прямых ссылок на эти отдельные файлы подтвердить не удалось. Не скачивай разрозненные DLL. INPA для запуска программы не требуется.
3. Проверь в настройках EDIABAS интерфейс STD:OBD и в OBD.INI раздел [OBD], параметр Port. Он должен совпадать с портом кабеля. Закрой INPA и Tool32.
4. Припаркуй автомобиль, включи стояночный тормоз, заглуши двигатель. Обеспечь стабильное питание. Подключи кабель и включи зажигание для диагностики.
5. Нажми **Проверить кабель**. Показывается список USB-COM и совпадение с портом в стандартных папках OBD.INI. Во всех версиях список портов обновляется каждые три секунды без открытия порта. На Mac и Linux отображаются имена USB-устройств без проверки OBD.INI. Другие USB-адаптеры тоже могут попасть в список. По одному порту нельзя подтвердить связь с машиной.
6. Выйди из демо и нажми **Подключить**. Зелёный статус появится после ответа на IDENT. Пока сеанс открыт, программа запрашивает идентификацию примерно каждые три секунды. Нажми **Прочитать ошибки** для запроса FS_LESEN. Перед отсоединением кабеля нажми **Отключить**. Автоматического переподключения нет.

| Сообщение | Что проверить |
|---|---|
| Не подключено | Начальное состояние. Нажми «Подключить» в Windows. |
| IFH-0009 | ЭБУ не ответил. Проверь наличие кабеля, COM-порт, зажигание и настройки EDIABAS. Код не подтверждает наличие адаптера. |
| IFH-0002 или IFH-0003 | Проверь USB, драйвер и занятость порта. |
| Нет ответа или связь потеряна | Дождись закрытия сеанса, проверь подключение и повтори вручную. |

## Для разработчиков

Python 3.12 с Tkinter, в Windows x86. Для сборки выполни `python -m pip install -r requirements-build.txt`, для запуска — `python main.py`. [Команды сборки](.github/workflows/release.yml) · [PyDIABAS](https://pypi.org/project/PyDIABAS/1.2.0/) · [pySerial](https://pypi.org/project/pyserial/3.5/).
