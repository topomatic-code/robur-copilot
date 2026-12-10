"""Статическая проверка конструкции поперечника Robur.

Вход: файл с ответом alg_get_construction (expressionFormat=compact) и, опционально,
файл с ответом alg_get_parameters. Выход: элементы, которые не построятся из-за
битых ссылок, ссылок вперёд по дереву, дублей имён, и каскад зависимых элементов;
отдельно — нарушения правила «ровно один „Разрывы верха земполотна“ и „Объем насыпи и выемки“
на своих местах» (constructor_rules.md, «Обязательный порядок в дереве»).

Запуск: python -I check_construction.py <construction.json> [--params <params.json>] [--out <report.txt>]
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_act import order_problems  # noqa: E402

CHILD_KEYS = ("components",)
BRANCH_KEYS = ("true", "false")
PY_WORDS = {
    "if", "else", "and", "or", "not", "in", "is", "None", "True", "False",
    "design_context",
}
IDENT = re.compile(r"(?<![\w.])([A-Za-zА-Яа-яЁё_][\wА-Яа-яЁё]*)")
STRING = re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'')
INDEXED = re.compile(r'([A-Za-zА-Яа-яЁё_][\wА-Яа-яЁё]*)\s*\[\s*"([^"]+)"\s*\]')


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("result", data)


def child_lists(el):
    """Вложенные списки элементов: (ключ, список). Ветки condition/switch — тоже здесь."""
    for k, v in el.items():
        if isinstance(v, list) and v and isinstance(v[0], dict) and "type" in v[0]:
            yield k, v
        elif isinstance(v, dict) and k not in ("value",):
            for k2, v2 in v.items():
                if isinstance(v2, list) and v2 and isinstance(v2[0], dict) and "type" in v2[0]:
                    yield f"{k}.{k2}", v2


def collect_exprs(x, acc, unparsed, top=True):
    if isinstance(x, dict):
        if set(x) == {"expr"}:
            acc.append(x["expr"])
            return
        # Полное AST внутри compact-ответа: словарь с type, но без name.
        if not top and "type" in x:
            if "name" not in x:
                unparsed.append(x.get("type"))
            return  # дочерний элемент проверяется отдельно

        for k, v in x.items():
            if top and (k in CHILD_KEYS or k in BRANCH_KEYS):
                continue
            collect_exprs(v, acc, unparsed, False)
    elif isinstance(x, list):
        for v in x:
            collect_exprs(v, acc, unparsed, False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("construction")
    ap.add_argument("--params")
    ap.add_argument("--out")
    a = ap.parse_args()

    res = load(a.construction)
    params = set()
    if a.params:
        p = load(a.params)
        params = {x["name"] for x in p.get("computedParameters", []) + p.get("tableParameters", [])}

    elements = []          # порядок обхода = порядок построения
    by_name = defaultdict(list)
    scoped_children = {}   # имя компонента -> имена его дочерних элементов (доступны только через Имя["..."])

    def walk(items, path, cond, in_component):
        for el in items:
            name = el.get("name")
            idx = len(elements)
            rec = {"idx": idx, "name": name, "type": el.get("type"), "path": path,
                   "cond": cond, "el": el, "global": not in_component,
                   "typeName": el.get("typeName", "")}
            elements.append(rec)
            if not in_component:
                by_name[name].append(rec)
            for key, lst in child_lists(el):
                if el.get("type") == "component":
                    scoped_children[name] = {c.get("name") for c in lst}
                    walk(lst, f"{path}/{name}", cond, True)
                elif el.get("type") in ("condition", "switch"):
                    walk(lst, f"{path}/{name}<{key}>", cond + [f"{name}:{key}"], in_component)
                else:
                    walk(lst, f"{path}/{name}", cond, in_component)

    walk(res.get("components", []), "", [], False)

    problems = defaultdict(list)   # idx -> [описание]
    deps = defaultdict(set)        # idx -> индексы элементов, от которых зависит
    conditional = defaultdict(list)
    unparsed_total = []

    for rec in elements:
        exprs, unparsed = [], []
        collect_exprs(rec["el"], exprs, unparsed)
        unparsed_total += [(rec["name"], t) for t in unparsed]
        for e in exprs:
            if not isinstance(e, str):
                continue
            for base, key in INDEXED.findall(e):
                kids = scoped_children.get(base)
                if kids is not None and re.search(r"[А-Яа-яЁё]", key) and key not in kids:
                    problems[rec["idx"]].append(f'нет дочернего элемента "{key}" в компоненте {base}')
            body = STRING.sub("", e)
            for m in IDENT.finditer(body):
                ident = m.group(1)
                after = body[m.end():].lstrip()
                if ident in PY_WORDS or after.startswith("("):
                    continue
                if ident in params:
                    continue
                targets = by_name.get(ident)
                if not targets:
                    # ActSide.Left и подобные — перечисления платформы, не элементы.
                    if after.startswith(".") and re.fullmatch(r"[A-Za-z_]\w*", ident):
                        continue
                    if ident not in scoped_children:
                        problems[rec["idx"]].append(f"ссылка на несуществующий элемент/переменную «{ident}»")
                    continue
                t = targets[0]
                if t["idx"] == rec["idx"]:
                    continue
                if t["idx"] > rec["idx"]:
                    problems[rec["idx"]].append(
                        f"ссылка вперёд: «{ident}» (#{t['idx']}) определён ниже по дереву, чем этот элемент (#{rec['idx']})")
                    continue
                deps[rec["idx"]].add(t["idx"])
                if t["cond"] and t["cond"] != rec["cond"][:len(t["cond"])]:
                    conditional[rec["idx"]].append(f"«{ident}» существует только в ветке {' / '.join(t['cond'])}")

    # Узел на пересечении: первым (ray1) указывается только луч; контур или земля — только вторым (ray2).
    for rec in elements:
        if rec["type"] != "two_ray_node":
            continue
        ray1 = rec["el"].get("ray1")
        e = ray1.get("expr", "") if isinstance(ray1, dict) else ""
        targets = by_name.get(e.strip())
        if "design_context" in e or (targets and "ray" not in (targets[0]["type"] or "")):
            kind = "линия земли" if "design_context" in e else targets[0]["type"]
            problems[rec["idx"]].append(
                f"первым объектом (ray1) указан не луч, а {kind} «{e}»: контур/земля допустимы только вторым объектом (ray2)")

    for name, recs in by_name.items():
        if len(recs) > 1:
            for r in recs[1:]:
                problems[r["idx"]].append(f"дубль имени «{name}» (первое определение #{recs[0]['idx']})")

    # Каскад: элемент не строится, если зависит от не построенного.
    failed = {i: "root" for i in problems}
    changed = True
    while changed:
        changed = False
        for rec in elements:
            i = rec["idx"]
            if i in failed:
                continue
            bad = [d for d in deps[i] if d in failed]
            if bad:
                failed[i] = bad[0]
                changed = True

    out = open(a.out, "w", encoding="utf-8") if a.out else sys.stdout
    if out is sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    w = out.write
    w(f"Конструкция: {res.get('name')}; элементов: {len(elements)}; параметров трассы загружено: {len(params)}\n")
    w(f"Участки: {json.dumps(res.get('sectionRanges', []), ensure_ascii=False)}\n\n")

    roots = [r for r in elements if failed.get(r["idx"]) == "root"]
    w(f"== Причины (не строятся сами): {len(roots)}\n")
    for r in roots:
        w(f"#{r['idx']} {r['path']}/{r['name']} [{r['type']}{(' ' + r['typeName']) if r['typeName'] else ''}]\n")
        for p in problems[r["idx"]]:
            w(f"    - {p}\n")

    cascade = [r for r in elements if r["idx"] in failed and failed[r["idx"]] != "root"]
    w(f"\n== Каскад (не строятся из-за зависимостей): {len(cascade)}\n")
    for r in cascade:
        via = elements[failed[r["idx"]]]
        w(f"#{r['idx']} {r['path']}/{r['name']} [{r['type']}] <- {via['name']}\n")

    if conditional:
        w("\n== Условные зависимости (строятся только при активной ветке):\n")
        for i, msgs in conditional.items():
            for m in msgs:
                w(f"#{i} {elements[i]['name']}: {m}\n")

    seq = [(r["type"], r["typeName"], r["name"], bool(r["cond"])) for r in elements
           if r["global"] and r["type"] != "sequence"]
    order = order_problems(seq)
    w(f"\n== Разрывы верха земполотна / Объем насыпи и выемки: {len(order) or 'в порядке'}\n")
    for m in order:
        w(f"    - {m.split(None, 1)[1]}\n")

    if unparsed_total:
        w(f"\n== Узлы AST без разбора (проверить вручную): {unparsed_total[:20]}\n")

    if not params:
        w("\n(!) Параметры трассы не переданы: ссылки на переменные трассы будут показаны как несуществующие.\n")


if __name__ == "__main__":
    main()
