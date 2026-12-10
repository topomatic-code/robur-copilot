"""Проверка шаблона конструкции .act перед загрузкой в Robur.

Запуск: python -I -X utf8 check_act.py <файл.act> [...] [--vars-from <сохранённый.act>]

--vars-from — взять имена переменных трассы из блока Variables другого шаблона, сохранённого
в проекте (у шаблонов, вшитых в Robur, этот блок пустой).

Проверяет то, из-за чего шаблон не загружается или элементы не строятся:
- XML разбирается;
- синтаксис каждого выражения (Value у Arg/Arg2/Property, текст Expression, узлы контуров) —
  ошибка здесь ломает загрузку шаблона целиком;
- целочисленные свойства (Mode, Code, NodeCode, semanticCode*) записаны целым числом;
- повторы имён (предупреждение: Robur их не запрещает, но ссылка на повторённое имя неоднозначна);
- имена в выражениях: определены выше по дереву, есть в Variables/Properties или во встроенных
  именах. Остальное — «Имя не найдено» при построении;
- «Разрывы верха земполотна» и «Объем насыпи и выемки» (ПОРЯДОК): ровно по одному, вне условий
  и переключателей; разрывы ниже всех Списков слоёв; ниже объёма насыпи — только «Объем по ПСП».
  Загрузку не ломает, но шаблон неправильный (constructor_rules.md, «Обязательный порядок в дереве»).
"""

import ast
import re
import sys
import xml.etree.ElementTree as ET

ELEMENT_TAGS = {"Node", "Ray", "Contour", "Volume", "Sequence", "Condition", "Switch", "Report", "Component"}
# Встроенные функции и переменные Robur (ActBuiltinFunctions, formulas.md, «Функции»): не весь math —
# tau, inf, comb, isqrt… и функции Python вроде str, round, int дают «Имя не найдено».
FUNCTIONS = {
    "abs", "acos", "acosh", "asin", "asinh", "atan", "atan2", "atanh", "ceil", "copysign", "cos", "cosh",
    "degrees", "erf", "erfc", "exp", "expm1", "fabs", "factorial", "floor", "fmod", "frexp", "fsum", "gamma",
    "gcd", "hypot", "iff", "isclose", "isfinite", "isinf", "isnan", "ldexp", "lgamma", "log", "log10", "log1p",
    "log2", "max", "min", "modf", "pow", "radians", "sin", "sinh", "sqrt", "tan", "tanh", "trunc",
    "DrainX", "DrainY", "GetVar",
}
BUILTINS = FUNCTIONS | {"True", "False", "None", "pi", "e", "design_context", "ActSide", "Topomatic"}
BRANCH_TAGS = {"True", "False", "Case"}
INT_PROPS = {"Mode", "Code", "NodeCode", "semanticCode0", "semanticCode1", "semanticCode2", "semanticCode3"}


def names_in(expr):
    tree = ast.parse(expr, mode="eval")
    return {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}


CUT = "cut_construction,"
FILL_CUT = "road_fill_cut_volume,"
PSP = "road_psp,"
LAYER_LIST = "CrsLayerList"


def order_problems(seq):
    """seq — элементы в порядке построения: (тип, typeName, имя, в_ветке). Дочерние элементы
    контейнеров .NET не входят, группы (Sequence) — тоже."""
    out = []
    for prefix, title in ((CUT, "«Прочие → Разрывы верха земполотна»"), (FILL_CUT, "«Объемы → Объем насыпи и выемки»")):
        found = [(i, e) for i, e in enumerate(seq) if e[1].startswith(prefix)]
        if not found:
            out.append(f"ПОРЯДОК   нет {title} — в шаблоне должен быть ровно один: добавить")
        elif len(found) > 1:
            out.append(f"ПОРЯДОК   {title}: {len(found)} шт. ({', '.join(e[2] for _, e in found)}) — "
                       "должен быть ровно один: лишние удалить")
        for _, e in found:
            if e[3]:
                out.append(f"ПОРЯДОК   {title} '{e[2]}' внутри Условия или Переключателя — перенести вне веток")
    layers = [i for i, e in enumerate(seq) if LAYER_LIST in e[1]]
    for i, e in enumerate(seq):
        if e[1].startswith(CUT) and layers and i < layers[-1]:
            out.append(f"ПОРЯДОК   «Разрывы верха земполотна» '{e[2]}' выше Списка слоёв '{seq[layers[-1]][2]}' — "
                       "перенести ниже всех Списков слоёв")
    fills = [i for i, e in enumerate(seq) if e[1].startswith(FILL_CUT)]
    if fills:
        after = [e for e in seq[fills[-1] + 1:] if not e[1].startswith(PSP)]
        if after:
            out.append(f"ПОРЯДОК   ниже «Объема насыпи и выемки» '{seq[fills[-1]][2]}' стоят "
                       f"{', '.join(f'{e[0]} {e[2]!r}' for e in after)} — ниже него допустим только «Объем по ПСП»: "
                       "перенести объём насыпи в конец")
    return out


def build_order(elem, in_branch, out):
    for child in elem:
        if child.tag not in ELEMENT_TAGS:
            continue
        if child.tag != "Sequence":
            out.append((child.tag, child.get("TypeName") or "", child.get("Name"), in_branch))
        if child.tag == "Sequence":
            build_order(child, in_branch, out)
        elif child.tag in ("Condition", "Switch"):
            for branch in child:
                if branch.tag in BRANCH_TAGS:
                    build_order(branch, True, out)
    return out


def variable_names(path):
    return {v.get("Name") for v in ET.parse(path).getroot().iterfind("Variables/Variable")}


def main(path, extra_vars):
    root = ET.parse(path).getroot()
    known = set(BUILTINS) | extra_vars
    known |= {v.get("Name") for v in root.iterfind("Variables/Variable")}
    known |= {p.get("Name") for p in root.iterfind("Properties/Property")}
    problems = []
    count = 0

    def check_expr(owner, where, expr, visible):
        if expr is None or expr == "":
            return
        try:
            used = names_in(expr)
        except SyntaxError as e:
            problems.append(f"СИНТАКСИС  {owner} / {where}: {expr!r} — {e.msg} (шаблон не загрузится)")
            return
        for name in sorted(used - known - visible):
            problems.append(f"ИМЯ       {owner} / {where}: '{name}' не определено выше по дереву")

    def check_int_props(elem, owner):
        for prop in elem.findall("Property"):
            value = prop.get("Value") or ""
            # У объёмов Mode — имя перечисления (Topomatic.Crs.Templates.CrsVolumeMode.Length), это правильно.
            if prop.get("Name") in INT_PROPS and not re.fullmatch(r"-?\d+", value) and not value.startswith("Topomatic."):
                problems.append(f"ТИП       {owner} / {prop.get('Name')} = {prop.get('Value')!r} — нужно целое число, "
                                "иначе элемент молча не строится")

    def check_own(child, owner, visible):
        check_int_props(child, owner)
        init = child.find("Initializator")
        if init is not None:
            for arg in init:
                check_expr(owner, f"{arg.tag} {arg.get('Name')}", arg.get("Value"), visible)
        for prop in child.findall("Property") + child.findall("Property2"):
            value = prop.get("Value")
            if prop.get("Name") == "Mode" and value and value.startswith("Topomatic."):
                continue
            check_expr(owner, f"{prop.tag} {prop.get('Name')}", value, visible)
        expr = child.find("Expression")
        if expr is not None:
            check_expr(owner, "Expression", expr.text, visible)
        nodes = child.find("Nodes")
        if nodes is not None:
            for n in nodes:
                check_expr(owner, "Nodes", n.text, visible)

    # Возвращает имена, определённые в elem. Ветки условия/переключателя взаимоисключающие:
    # одно имя в разных ветках допустимо (так сделано в шаблонах Robur), внутри ветки — нет.
    def walk(elem, visible):
        nonlocal count
        defined = set()
        for child in elem:
            tag, name = child.tag, child.get("Name")
            if tag not in ELEMENT_TAGS:
                continue
            count += 1
            here = visible | defined
            if name in here:
                problems.append(f"ДУБЛЬ     имя '{name}' ({tag}) уже использовано")
            check_own(child, f"{tag} '{name}'", here)
            inner = set()
            if tag == "Sequence":
                inner = walk(child, here)
            elif tag in ("Condition", "Switch"):
                for branch in child:
                    if branch.tag in BRANCH_TAGS:
                        if tag == "Switch":
                            if branch.get("Name") in here:
                                problems.append(f"ДУБЛЬ     имя ветки '{branch.get('Name')}' уже использовано")
                            inner.add(branch.get("Name"))
                        inner |= walk(branch, here | {name})
            elif tag == "Component" and child.find("Components") is not None:
                walk_container(child.find("Components"), name, here)
            defined.add(name)
            defined |= inner
        return defined

    # Дочерние элементы контейнера .NET (CrsSegmentList, CrsLayerList) живут в области имён родителя:
    # «Краевая_полоса» есть и в Верх_слева, и в Верх_справа, обращение — Верх_слева['Краевая_полоса'].
    def walk_container(elem, scope, visible):
        nonlocal count
        local = set()
        for child in elem:
            count += 1
            name = child.get("Name")
            if name in local:
                problems.append(f"ДУБЛЬ     имя '{name}' повторяется внутри '{scope}'")
            local.add(name)
            check_own(child, f"{scope}['{name}']", visible)

    walk(root.find("Components"), set())
    problems += order_problems(build_order(root.find("Components"), False, []))
    print(f"{path}: элементов {count}, замечаний {len(problems)}")
    for p in problems:
        print("  " + p)
    return 1 if any(p.startswith(("СИНТАКСИС", "ТИП")) for p in problems) else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    extra = set()
    while "--vars-from" in args:
        i = args.index("--vars-from")
        extra |= variable_names(args[i + 1])
        del args[i:i + 2]
    sys.exit(max(main(p, extra) for p in args))
