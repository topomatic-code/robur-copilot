"""Опись шаблона конструкции .act: структура дерева, условия, переключатели, составные элементы,
переменные и параметры. Нужна для разбора чужих и стандартных шаблонов.

Запуск: python -I -X utf8 act_inventory.py <файл.act> [--depth N] [--full]
  --depth N — глубина вывода дерева групп (по умолчанию 3)
  --full    — выводить все узлы/лучи/контуры, а не только группы, условия и составные элементы
"""

import ast
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter

STRUCT = {"Sequence", "Condition", "Switch", "True", "False", "Case", "Component", "Report"}


def expr_of(e):
    x = e.find("Expression")
    return (x.text or "").strip() if x is not None else ""


def main(path, depth, full):
    root = ET.parse(path).getroot()
    comps = root.find("Components")
    kinds, types = Counter(), Counter()
    variables_used = Counter()

    def collect(e):
        for c in e.iter():
            if c.tag in ("Node", "Ray", "Contour", "Volume", "Sequence", "Condition", "Switch", "Report", "Component") and c.get("Name"):
                kinds[c.tag] += 1
            if c.tag == "Component":
                types[f"{c.get('Type')}: {c.get('TypeName')}"] += 1
            values = [c.get("Value")] if c.tag in ("Arg", "Arg2", "Property", "Property2") else []
            if c.tag in ("Expression",) or (c.tag == "Node" and not c.get("Name")):
                values.append(c.text)
            for v in values:
                if not v:
                    continue
                try:
                    for n in ast.walk(ast.parse(v, mode="eval")):
                        if isinstance(n, ast.Name) and re.fullmatch(r"[A-Z][A-Z0-9_]+", n.id):
                            variables_used[n.id] += 1
                except SyntaxError:
                    pass

    collect(comps)
    props = root.find("Properties")
    print(f"# {path}")
    print(f"Элементы: {dict(kinds)}")
    print("Составные элементы:")
    for t, n in types.most_common():
        print(f"  {n:3} × {t}")
    if props is not None and len(props):
        print(f"Параметры конструкции (Properties): {len(props)}")
        for p in props:
            print(f"  {p.get('Name')} [{p.get('Type')}] = {p.get('DefaultValue')} — {p.get('Description') or p.get('DisplayName')} ({p.get('Category')})")
    print("Переменные в выражениях:", ", ".join(f"{k}×{v}" for k, v in sorted(variables_used.items())))
    print("Дерево:")

    def tree(e, level):
        for c in e:
            if c.tag not in STRUCT and not full:
                continue
            if c.tag not in STRUCT | {"Node", "Ray", "Contour", "Volume"}:
                continue
            name = c.get("Name")
            extra = ""
            if c.tag in ("Condition", "Switch"):
                extra = f"  ⟨{expr_of(c)}⟩"
            elif c.tag == "Component":
                extra = f"  [{c.get('TypeName')}]"
            elif c.tag == "Report":
                m = c.find("Message")
                extra = f"  «{m.text if m is not None else ''}»"
            print("  " * level + f"- {c.tag} {name}{extra}")
            if level < depth and c.tag in ("Sequence", "Condition", "Switch", "True", "False", "Case"):
                tree(c, level + 1)

    tree(comps, 1)


if __name__ == "__main__":
    args = sys.argv[1:]
    depth, full = 3, "--full" in args
    if "--depth" in args:
        i = args.index("--depth")
        depth = int(args[i + 1])
        del args[i:i + 2]
    for p in [a for a in args if a != "--full"]:
        main(p, depth, full)
        print()
