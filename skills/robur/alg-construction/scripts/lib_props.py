"""Извлечение свойств, входов и выходов Python-элементов конструкции из Lib Robur.

Запуск: python -I -X utf8 lib_props.py <модуль> [<модуль> ...]   (имена файлов Lib без .py)

Для свойства выводится тип, подпись из doc ("Подпись? Подсказка&Группа"), и источник значения:
"<- LEFT_M1" — свойство читает/пишет параметр трассы (в окне «Свойства» подпись со «*»),
"= 1.5" — значение по умолчанию, хранящееся в самом элементе.
"""

import re
import sys
from pathlib import Path

LIB = Path(r"C:\Program Files\Topomatic Robur Road 16.0\Lib")

CLASS_RE = re.compile(r"^class\s+(\w+)\s*\(([^)]*)\)", re.M)
PROP_RE = re.compile(r"^\s*(\w+)\s*=\s*property\(\s*(\w+)[^)]*doc\s*=\s*\"([^\"]*)\"", re.M)
RESULT_RE = re.compile(r"@dlr\.result\(([^)]*)\)\s*\n\s*def\s+(\w+)", re.M)
NAME_RE = re.compile(r"^\s*(\w+Name)\s*=\s*\"([^\"]+)\"", re.M)
CODE_RE = re.compile(r"^\s*(\w+Code)\s*=\s*(\d+)", re.M)
GET_RE = re.compile(r"get_(node|contour|container)\(host,\s*\"([^\"]*)\"")
IMPORT_RE = re.compile(r"^(?:from\s+(\w+)\s+import|import\s+(\w+))", re.M)
DEFAULT_LINK_RE = re.compile(r"self\.(\w+)\s*=\s*self\.DesignContext\.(LinkByCode\(\d+\)|Get\w+\(\))")
VOLUME_RE = re.compile(r"VolumeData\(\s*([\w.]+)\s*,\s*\"([^\"]+)\"")

lib_modules = {p.stem for p in LIB.glob("*.py")} - {"init", "robur"}

for name in sys.argv[1:]:
    src = (LIB / f"{name}.py").read_text(encoding="cp1251")
    print(f"## {name}.py")
    for m in CLASS_RE.finditer(src):
        print(f"class {m.group(1)}({m.group(2)})")
    local = {a or b for a, b in IMPORT_RE.findall(src)} & lib_modules
    if local:
        print("base modules:", ", ".join(sorted(local)))
    types = {m.group(2): m.group(1) for m in RESULT_RE.finditer(src)}
    for m in PROP_RE.finditer(src):
        prop, getter, doc = m.groups()
        body = re.search(rf"def\s+{getter}\(self\):\s*return\s+(.+)", src)
        source = ""
        if body:
            expr = body.group(1).strip()
            param = re.match(r"self\.GetParameter\('(\w+)'", expr)
            field = re.match(r"self\.(__\w+)$", expr)
            if param:
                source = f" <- {param.group(1)}"
            elif field:
                init = re.search(rf"self\.{field.group(1)}\s*=\s*(.+)", src)
                if init:
                    source = f" = {init.group(1).strip()}"
        print(f"  prop {prop} [{types.get(getter, '?')}]: {doc}{source}")
    for m in GET_RE.finditer(src):
        print(f"  input {m.group(1)}: {m.group(2)}")
    for m in DEFAULT_LINK_RE.finditer(src):
        print(f"  default {m.group(1)} = DesignContext.{m.group(2)}")
    for m in VOLUME_RE.finditer(src):
        print(f"  volume {m.group(1)}: {m.group(2)}")
    for m in NAME_RE.finditer(src):
        print(f"  out {m.group(1)} = {m.group(2)}")
    for m in CODE_RE.finditer(src):
        print(f"  code {m.group(1)} = {m.group(2)}")
    print()
