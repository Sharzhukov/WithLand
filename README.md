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

## Код

- `src/core/` и `include/core/`: модели колонии и поселенцев.
- `src/gui/` и `resources/`: графический прототип и ресурсы.
- `src/tui/`: точка входа для консольного режима.
- `src/common/`: утилиты, файловый ввод-вывод и логирование.

Лицензия: GNU GPL v3 или более поздняя версия. См. [COPYING](COPYING).
