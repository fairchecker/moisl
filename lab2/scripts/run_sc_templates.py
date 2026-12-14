#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Запуск sc-шаблонов с фиксированной стратегией поиска (ЛР2, вариант 70).

Скрипт создаёт в sc-памяти действие
``action_process_fixed_search_strategy_template`` с аргументами rrel_1
(шаблон) и rrel_2 (множество аргументов шаблона), дожидается результата
и сохраняет отчёт в lab2/results/.

Требования:
  * запущена sc-machine с собранной базой знаний;
  * используется Python из interface/sc-web/.venv (там установлен sc_client).

Запуск из корня ostis-example-app:
  interface/sc-web/.venv/bin/python lab2/scripts/run_sc_templates.py
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

from sc_client.client import (
    connect,
    disconnect,
    generate_elements,
    resolve_keynodes,
    search_by_template,
    search_links_by_contents,
)
from sc_client.constants import sc_type
from sc_client.models import (
    ScAddr,
    ScConstruction,
    ScIdtfResolveParams,
    ScTemplate,
)

WS_URL = "ws://localhost:8090/ws_json"
REPO_ROOT = Path(__file__).resolve().parents[2]
LOG_PATH = REPO_ROOT / "logs" / "fixed_search_strategy_template_processing_agent.log"
RESULTS_DIR = REPO_ROOT / "lab2" / "results"

# Информационные потребности и соответствующие им sc-шаблоны.
#   label  — основной идентификатор шаблона в базе знаний;
#   project — проект, дуга принадлежности которого передаётся как аргумент
#             (для параметризованных шаблонов); None — аргументов нет.
CASES = [
    {
        "id": "T1",
        "label": "Шаблон поиска всех ошибок",
        "project": None,
        "need": "Найти все ошибки с ключами и названиями.",
    },
    {
        "id": "T2",
        "label": "Шаблон поиска пар блокирующих ошибок",
        "project": None,
        "need": "Найти пары ошибок, связанных отношением «блокирует».",
    },
    {
        "id": "T3",
        "label": "Шаблон поиска ошибок с исполнителем, статусом и приоритетом",
        "project": None,
        "need": "Найти ошибки с исполнителем, статусом и приоритетом.",
    },
    {
        "id": "T4+",
        "label": "Шаблон поиска семантической окрестности заданного проекта",
        "project": "ProjectAlpha",
        "need": "Найти семантическую окрестность проекта Альфа (не менее трёх sc-конструкций).",
    },
    {
        "id": "T4-",
        "label": "Шаблон поиска семантической окрестности заданного проекта",
        "project": "ProjectGamma",
        "need": "Отрицательная проверка: у проекта Гамма нет задач и ошибок.",
    },
    {
        "id": "T5+",
        "label": "Шаблон поиска задач и ошибок заданного проекта",
        "project": "ProjectAlpha",
        "need": "Найти все задачи и ошибки проекта Альфа.",
    },
    {
        "id": "T5-",
        "label": "Шаблон поиска задач и ошибок заданного проекта",
        "project": "ProjectGamma",
        "need": "Отрицательная проверка: у проекта Гамма нет задач и ошибок.",
    },
    {
        "id": "T6+",
        "label": "Шаблон поиска открытых критических ошибок проекта, блокирующих другие ошибки",
        "project": "ProjectAlpha",
        "need": "Найти открытую критическую ошибку проекта Альфа, блокирующую другую ошибку.",
    },
    {
        "id": "T6-",
        "label": "Шаблон поиска открытых критических ошибок проекта, блокирующих другие ошибки",
        "project": "ProjectGamma",
        "need": "Отрицательная проверка: в проекте Гамма нет критических ошибок.",
    },
]


def resolve(ids: list[str]) -> dict[str, ScAddr]:
    params = [ScIdtfResolveParams(idtf=name, type=None) for name in ids]
    return dict(zip(ids, resolve_keynodes(*params)))


def find_node_by_label(label: str, nrel_main_idtf: ScAddr) -> ScAddr | None:
    for group in search_links_by_contents(label):
        for link in group:
            template = ScTemplate()
            template.quintuple(
                sc_type.VAR_NODE,
                sc_type.VAR_COMMON_ARC,
                link,
                sc_type.VAR_PERM_POS_ARC,
                nrel_main_idtf,
            )
            found = search_by_template(template)
            if found:
                return found[0].get(0)
    return None


def find_arc(source: ScAddr, target: ScAddr) -> ScAddr | None:
    template = ScTemplate()
    template.triple(source, sc_type.VAR_PERM_POS_ARC, target)
    found = search_by_template(template)
    return found[0].get(1) if found else None


def make_argument_set(argument: ScAddr | None) -> ScAddr:
    construction = ScConstruction()
    construction.generate_node(sc_type.CONST_NODE, "argset")
    if argument is not None:
        construction.generate_connector(
            sc_type.CONST_PERM_POS_ARC, "argset", argument, "membership"
        )
    return generate_elements(construction)[0]


def create_action(
    keynodes: dict[str, ScAddr],
    template_addr: ScAddr,
    arguments_addr: ScAddr,
) -> ScAddr:
    construction = ScConstruction()
    construction.generate_node(sc_type.CONST_NODE, "action")
    construction.generate_connector(
        sc_type.CONST_PERM_POS_ARC,
        keynodes["action_process_fixed_search_strategy_template"],
        "action",
        "class_arc",
    )
    construction.generate_connector(
        sc_type.CONST_PERM_POS_ARC, "action", template_addr, "template_arc"
    )
    construction.generate_connector(
        sc_type.CONST_PERM_POS_ARC,
        keynodes["rrel_1"],
        "template_arc",
        "template_role_arc",
    )
    construction.generate_connector(
        sc_type.CONST_PERM_POS_ARC, "action", arguments_addr, "args_arc"
    )
    construction.generate_connector(
        sc_type.CONST_PERM_POS_ARC,
        keynodes["rrel_2"],
        "args_arc",
        "args_role_arc",
    )
    generated = generate_elements(construction)
    action = generated[construction.get_index("action")]

    initiation = ScConstruction()
    initiation.generate_connector(
        sc_type.CONST_PERM_POS_ARC, keynodes["action_initiated"], action
    )
    generate_elements(initiation)
    return action


def find_action_result(
    action: ScAddr, nrel_result: ScAddr, timeout: float = 10.0
) -> ScAddr | None:
    template = ScTemplate()
    template.quintuple(
        action,
        sc_type.VAR_COMMON_ARC,
        sc_type.VAR_NODE,
        sc_type.VAR_PERM_POS_ARC,
        nrel_result,
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = search_by_template(template)
        if found:
            return found[0].get(2)
        time.sleep(0.2)
    return None


def wait_action_finished(action: ScAddr, action_finished: ScAddr, timeout: float = 10.0) -> bool:
    template = ScTemplate()
    template.triple(action_finished, sc_type.VAR_PERM_POS_ARC, action)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if search_by_template(template):
            return True
        time.sleep(0.2)
    return False


def extract_result_count(log_offset: int) -> int:
    """Читает добавленные строки журнала агента и возвращает Count is N."""
    if not LOG_PATH.exists():
        return -1
    data = LOG_PATH.read_text(encoding="utf-8", errors="replace")[log_offset:]
    matches = re.findall(r"Results for condition template \d+ collected\. Count is (\d+)", data)
    return int(matches[-1]) if matches else 0


def result_structure_size(result: ScAddr) -> int:
    template = ScTemplate()
    template.triple(result, sc_type.VAR_PERM_POS_ARC, sc_type.VAR_NODE)
    return len(search_by_template(template))


def main() -> int:
    connect(WS_URL)
    try:
        keynodes = resolve(
            [
                "action_process_fixed_search_strategy_template",
                "rrel_1",
                "rrel_2",
                "action_initiated",
                "action_finished",
                "nrel_result",
                "nrel_main_idtf",
                "concept_project",
            ]
        )
        if keynodes["action_process_fixed_search_strategy_template"].value == 0:
            print("Не найден ключевой узел action_process_fixed_search_strategy_template", file=sys.stderr)
            return 1

        project_addrs = {
            name: resolve([name])[name] for name in ("ProjectAlpha", "ProjectGamma")
        }
        project_arcs = {
            name: find_arc(keynodes["concept_project"], addr)
            for name, addr in project_addrs.items()
        }

        rows = []
        for case in CASES:
            template_addr = find_node_by_label(case["label"], keynodes["nrel_main_idtf"])
            if template_addr is None:
                rows.append({**case, "error": "template not found"})
                print(f"[!] {case['id']}: шаблон не найден: {case['label']}", file=sys.stderr)
                continue

            argument_arc = None
            if case["project"] is not None:
                argument_arc = project_arcs[case["project"]]
                if argument_arc is None:
                    rows.append({**case, "error": f"arc for {case['project']} not found"})
                    continue

            log_offset = LOG_PATH.stat().st_size if LOG_PATH.exists() else 0
            arguments_addr = make_argument_set(argument_arc)
            action = create_action(keynodes, template_addr, arguments_addr)
            result = find_action_result(action, keynodes["nrel_result"])
            finished = wait_action_finished(action, keynodes["action_finished"])
            # Дать агенту дописать журнал и забрать последнюю строку Count is N.
            time.sleep(0.2)
            count = extract_result_count(log_offset)
            size = result_structure_size(result) if result else 0

            row = {
                **case,
                "template_addr": template_addr.value,
                "argument_arc": argument_arc.value if argument_arc else None,
                "action_addr": action.value,
                "result_addr": result.value if result else None,
                "action_finished": finished,
                "search_result_count": count,
                "result_structure_size": size,
            }
            rows.append(row)
            print(
                f"[{case['id']}] {case['label']}: count={count}, "
                f"result={result.value if result else '-'}, action={action.value}"
            )

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        out_json = RESULTS_DIR / "sc_template_results.json"
        out_json.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )

        lines = [
            "| Кейс | Информационная потребность | Шаблон | Проект | Результатов | Действие |",
            "|---|---|---|---|---|---|",
        ]
        for row in rows:
            if "error" in row:
                lines.append(
                    f"| {row['id']} | {row['need']} | {row['label']} | {row.get('project') or '—'} | ошибка: {row['error']} | — |"
                )
            else:
                lines.append(
                    f"| {row['id']} | {row['need']} | {row['label']} | "
                    f"{row.get('project') or '—'} | {row['search_result_count']} | {row['action_addr']} |"
                )
        out_md = RESULTS_DIR / "sc_template_results.md"
        out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nСохранено: {out_json}")
        print(f"Сохранено: {out_md}")
        return 0
    finally:
        disconnect()


if __name__ == "__main__":
    raise SystemExit(main())
