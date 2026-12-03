# WithLand

Прототип симулятора колонии на C++17. В репозитории есть модели колонии, поселенцев, профессий и событий; не вся логика подключена к интерфейсу. Графический прототип на raylib позволяет добавлять и перемещать поселенцев. Консольная цель пока только сообщает режим запуска: полноценной игры в TUI нет.

## Сборка

Нужны CMake **3.16+** и компилятор с C++17. Графическая сборка включена по умолчанию и загружает raylib 5.5 через CMake FetchContent. Для неё нужны Git, интернет и системные зависимости raylib; на Linux их список есть в [документации raylib](https://github.com/raysan5/raylib/wiki/Working-on-GNU-Linux).

```sh
cmake -S . -B build-gui -DCMAKE_BUILD_TYPE=Debug -DENABLE_GUI=ON
cmake --build build-gui --config Debug --parallel
```

- macOS (одноконфигурационный генератор): `open build-gui/bin/WithLand.app`.
- Linux (одноконфигурационный генератор): `./build-gui/bin/WithLand`.
- Windows (Visual Studio): `.\build-gui\bin\Debug\WithLand.exe`.

Для запуска с выводом логов из терминала используй `WithLandLog` из того же каталога сборки. На macOS это обычный бинарник, не `.app`.

### Консольная цель без raylib

```sh
cmake -S . -B build-tui -DCMAKE_BUILD_TYPE=Debug -DENABLE_GUI=OFF
cmake --build build-tui --config Debug --parallel
./build-tui/bin/WithLand
```

На Windows с генератором Visual Studio запусти `.\build-tui\bin\Debug\WithLand.exe`.

## CI и сборки

GitHub Actions проверяет Linux x86_64, macOS Apple Silicon и Windows x64. На каждой платформе запускаются тест ядра и проверка запуска консольного приложения. Затем CI собирает графический прототип и проверяет, что в архиве есть исполняемый файл и ресурсы.

Готовые архивы и SHA‑256 находятся в разделе **Artifacts** успешного запуска [WithLand CI](https://github.com/Sharzhukov/WithLand/actions/workflows/ci.yml). Сборка macOS не подписана и не нотарифицирована. CI не открывает окно игры.

### Автоматические предварительные релизы

Успешная сборка коммита, отправленного в `main`, публикует один [предварительный релиз](https://github.com/Sharzhukov/WithLand/releases) с автоматически созданным тегом `build-<полный SHA>`. В GitHub он помечен как **Pre-release** и не становится **Latest**. PR и ручной запуск CI создают только артефакты, без релиза.

Публикатор сверяет контрольные суммы трёх платформ, загружает архивы и общий `SHA256SUMS.txt` в черновик, проверяет их на GitHub и только затем открывает релиз. Повторный запуск оставляет уже опубликованный релиз как есть, включая отредактированные заголовок и описание. Для незавершённого черновика догружаются только отсутствующие файлы; если загруженный файл повреждён или отличается, CI останавливается и ничего не перезаписывает.

Для локальной проверки без raylib:

```sh
cmake -S . -B build-tui -DENABLE_GUI=OFF -DBUILD_TESTING=ON
cmake --build build-tui --config Debug --parallel
(cd build-tui && ctest -C Debug --output-on-failure)
```

## Код

- `src/core/` и `include/core/`: модели колонии и поселенцев.
- `src/gui/` и `resources/`: графический прототип и ресурсы.
- `src/tui/`: точка входа для консольного режима.
- `src/common/`: утилиты, файловый ввод-вывод и логирование.

Лицензия: GNU GPL v3 или более поздняя версия. См. [COPYING](COPYING).
