<div align="center">

# E90 Diagnostics

**Диагностика BMW E90 на русском языке**

Читайте ошибки, сравнивайте показания датчиков и разбирайте переключения АКПП по записи поездки.

[![Windows · 0.9.2](https://img.shields.io/badge/Windows-0.9.2-0969da?style=for-the-badge&logo=windows)](https://github.com/exstazer12/E90-Diagnostics/releases/tag/v0.9.2)
[![Демо](https://img.shields.io/badge/Демо-без_автомобиля-167653?style=for-the-badge)](#demo)
[![Исходники](https://img.shields.io/badge/Код-v0.9.2-30363d?style=for-the-badge&logo=github)](https://github.com/exstazer12/E90-Diagnostics/tree/v0.9.2)

[Wiki](https://github.com/exstazer12/E90-Diagnostics/wiki) · [Скачать](#download) · [Первый запуск](#demo) · [Возможности](#features) · [Подключение](#connect) · [Помощь](#help)

<img src="docs/winter/overview.png" width="940" alt="Главный экран Winter Studio с автомобилем и показаниями двигателя">

</div>

<a id="download"></a>
## Скачать программу

| Система | Загрузка | Как запустить |
| --- | --- | --- |
| **Windows** | [Установщик 0.9.2 · EXE](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.9.2/E90Diagnostics-Setup-0.9.2.exe) | Установите программу и откройте E90 Diagnostics |
| Windows без установки | [Переносная версия 0.9.2 · ZIP](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.9.2/E90Diagnostics-0.9.2-Windows.zip) | Распакуйте всю папку и запустите `E90Diagnostics.exe` |
| macOS · Apple Silicon | [Версия 0.8.4 · DMG](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.8.4/E90Diagnostics-0.8.4-macOS-arm64.dmg) | Демо, записи и отчёты |
| Linux · x64 | [0.8.4 · DEB](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.8.4/E90Diagnostics-0.8.4-amd64.deb) · [0.8.4 · TAR.GZ](https://github.com/exstazer12/E90-Diagnostics/releases/download/v0.8.4/E90Diagnostics-0.8.4-Linux-x64.tar.gz) | Демо и работа с файлами |

Для графического интерфейса Windows нужен Microsoft Edge WebView2. Python входит в сборку. Установщик не подписан сертификатом издателя. Сверить SHA-256 можно на [странице релиза](https://github.com/exstazer12/E90-Diagnostics/releases/tag/v0.9.2).

> **Статус проверки.** Версия 0.9.2 проверялась на учебных данных. Работа с реальным автомобилем пока не подтверждена. Набор доступных блоков и датчиков зависит от комплектации и файлов EDIABAS.

<a id="demo"></a>
## Первый запуск без машины

1. Откройте **Настройки → Демо-режим**. По умолчанию он выключен.
2. Перейдите в **Блоки → Опросить блоки**. Камера покажет проверяемый узел. Чтобы отключить переходы, нажмите **Без движения**.
3. Откройте **АКПП → Демо 1 → 6 → 1**. Выберите передачу, переключите график на температуру масла и поставьте метку на интересующей точке.
4. Вернитесь в настройки и выключите демо перед подключением машины. Учебные кнопки исчезнут.

<a id="features"></a>
## Что умеет программа

| Раздел | Что можно сделать |
| --- | --- |
| Диагностика | Открыть карточку ошибки, посмотреть доступные условия её появления и подготовить PDF |
| Блоки | Проверить двигатель, АКПП, ABS/DSC, приборную панель, подушки и климат. Найти профили INPA |
| Приборы | Найти датчик, добавить в избранное, сравнить два канала, сохранить или воспроизвести CSV |
| АКПП GS19 | Посмотреть передачу, температуру ATF, обороты двигателя и валов. Сопоставить замеры до и после переключения |
| Мультимедиа | Проверить профиль, идентификацию, ошибки и доступные сведения о программировании |
| Свет | Прочитать доступные состояния выходов FRM. Световые сценарии работают только в демо |
| История | Сохранить результат проверки автомобиля и вернуться к нему позже |

[Подробное руководство по АКПП и блокам](https://github.com/exstazer12/E90-Diagnostics/blob/v0.9.2/DIAGNOSTICS.md) · [Изменения версии](https://github.com/exstazer12/E90-Diagnostics/releases/tag/v0.9.2)

### Интерфейс

| Показания двигателя | Карточка ошибки |
| --- | --- |
| [![Графики датчиков](docs/winter/instruments.png)](docs/winter/instruments.png) | [![Карточка кода P0301](docs/winter/fault.png)](docs/winter/fault.png) |

Снимки показывают Winter Studio версии 0.8.4. В 0.9.2 на главном экране появились быстрые переходы. В настройках можно выбрать компактный классический вид. Изображение кузова в новой схеме создано с помощью ИИ. Расположение узлов условное.

<a id="connect"></a>
## Подключение в Windows

1. Установите совместимый драйвер K+DCAN. Проверьте номер COM-порта в диспетчере устройств и настройки EDIABAS.
2. Закройте INPA и другие программы, которые могут занимать кабель. Отключите демо.
3. На стоящем автомобиле откройте **Диагностика → Проверить кабель**, затем **Подключить**. Обнаружение USB-адаптера само по себе не подтверждает связь с блоком.
4. Начните с идентификации блока. Для независимого чтения GS19 завершите опрос двигателя.

Программа не записывает прошивки, не стирает ошибки и не сбрасывает адаптации. Файлы BMW и EDIABAS в поставку не входят.

<a id="help"></a>
## Если что-то пошло не так

<details>
<summary>Кабель найден, но блок не отвечает</summary>

Проверьте выбранный порт и наличие подходящего PRG. Завершите другие сеансы диагностики. Отсутствие ответа ещё не означает неисправность блока.
</details>

<details>
<summary>Не вижу учебные кнопки или световые эффекты</summary>

Отключитесь от автомобиля, остановите запись и откройте «Настройки». Включите «Демо-режим». Для обычной диагностики отключите его.
</details>

<details>
<summary>Почему на графике есть разрывы?</summary>

Замеры с пропусками не соединяются непрерывной линией. Для определения переключений учитываются соседние показания с промежутком до двух секунд. Смена передачи сама по себе не подтверждает неисправность АКПП.
</details>

[Сообщить об ошибке](https://github.com/exstazer12/E90-Diagnostics/issues/new?template=bug.yml) · [Предложить функцию](https://github.com/exstazer12/E90-Diagnostics/issues/new?template=feature.yml) · [Архивное руководство 0.8.4](GUIDE-0.8.4.md) · [Все релизы](https://github.com/exstazer12/E90-Diagnostics/releases)

Перед отправкой снимка или журнала скройте VIN, госномер, личные данные и пути с именем пользователя.

## Развитие проекта

[План проверки на автомобиле](https://github.com/exstazer12/E90-Diagnostics/milestone/1) · [Доска проекта](https://github.com/users/exstazer12/projects/1) · [Результаты сборки](https://github.com/exstazer12/E90-Diagnostics/actions)

В первую очередь проверяем подключение K+DCAN и показания АКПП GS19. В [справочнике](https://github.com/exstazer12/E90-Diagnostics/wiki) есть отдельные инструкции по подключению, записям АКПП и мультимедиа.

## Разработчикам

[Пакет E90.Diagnostics.Windows](https://github.com/users/exstazer12/packages/nuget/package/E90.Diagnostics.Windows) содержит переносную сборку в папке `tools`. Для обычной установки используйте EXE или ZIP из раздела загрузок. Доступ к доске и реестру пакетов может требовать входа в GitHub.


Код Windows-сборки находится в [теге v0.9.2](https://github.com/exstazer12/E90-Diagnostics/tree/v0.9.2). Ветка main пока содержит код 0.8.4. Для проверки нужной версии используйте тег.

```bash
git clone --branch v0.9.2 --depth 1 https://github.com/exstazer12/E90-Diagnostics.git
cd E90-Diagnostics
python -m pip install -r requirements-build.txt
python -m unittest
```

[Сборка и проверки](https://github.com/exstazer12/E90-Diagnostics/blob/v0.9.2/.github/workflows/release.yml) · [Условия использования PyDIABAS](PyDIABAS-LICENSE.txt)

Независимый проект. Не связан с BMW AG.
