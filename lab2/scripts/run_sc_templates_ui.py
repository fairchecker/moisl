#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Запуск sc-шаблонов через пользовательскую команду sc-web (для скриншотов).

В отличие от run_sc_templates.py, здесь действие создаётся штатной
пользовательской командой «Какие структуры соответствуют заданному шаблону
с фиксированной стратегией поиска?» через REST API sc-web. Такое действие
имеет перевод, поэтому в интерфейсе отображается название команды и шаблона.

Требования: запущены sc-machine и sc-web.
Запуск из корня ostis-example-app:
  interface/sc-web/.venv/bin/python lab2/scripts/run_sc_templates_ui.py
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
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
API_URL = "http://localhost:8000/api/cmd/do/"
REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "lab2" / "results"

CASES = [
    ("T1", "Шаблон поиска всех ошибок", None),
    ("T2", "Шаблон поиска пар блокирующих ошибок", None),
    ("T3", "Шаблон поиска ошибок с исполнителем, статусом и приоритетом", None),
    ("T4+", "Шаблон поиска семантической окрестности заданного проекта", "ProjectAlpha"),
    ("T4-", "Шаблон поиска семантической окрестности заданного проекта", "ProjectGamma"),
    ("T5+", "Шаблон поиска задач и ошибок заданного проекта", "ProjectAlpha"),
    ("T5-", "Шаблон поиска задач и ошибок заданного проекта", "ProjectGamma"),
    ("T6+", "Шаблон поиска открытых критических ошибок проекта, блокирующих другие ошибки", "ProjectAlpha"),
    ("T6-", "Шаблон поиска открытых критических ошибок проекта, блокирующих другие ошибки", "ProjectGamma"),
]


def post_command(command_addr: ScAddr, template_addr: ScAddr, arguments_addr: ScAddr) -> int:
    payload = {
        "cmd": command_addr.value,
        "0_": template_addr.value,
        "1_": arguments_addr.value,
    }
    request = urllib.request.Request(
        API_URL,
        data=urllib.parse.urlencode(payload).encode("utf-8"),
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return int(json.loads(response.read().decode("utf-8"))["action"])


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


def wait_result(action: ScAddr, nrel_result: ScAddr, timeout: float = 10.0) -> ScAddr | None:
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


def main() -> int:
    connect(WS_URL)
    try:
        ids = [
            "ui_menu_fixed_search_strategy_template_search",
            "nrel_main_idtf",
            "nrel_result",
            "concept_project",
            "ProjectAlpha",
            "ProjectGamma",
        ]
        keynodes = dict(
            zip(ids, resolve_keynodes(*[ScIdtfResolveParams(idtf=name, type=None) for name in ids]))
        )
        project_arcs = {
            name: find_arc(keynodes["concept_project"], keynodes[name])
            for name in ("ProjectAlpha", "ProjectGamma")
        }

        rows = []
        for case_id, label, project in CASES:
            template_addr = find_node_by_label(label, keynodes["nrel_main_idtf"])
            argument = project_arcs[project] if project else None
            arguments_addr = make_argument_set(argument)
            action_value = post_command(
                keynodes["ui_menu_fixed_search_strategy_template_search"],
                template_addr,
                arguments_addr,
            )
            action = ScAddr(action_value)
            result = wait_result(action, keynodes["nrel_result"])
            row = {
                "id": case_id,
                "label": label,
                "project": project,
                "template_addr": template_addr.value,
                "argument_arc": argument.value if argument else None,
                "action_addr": action_value,
                "result_addr": result.value if result else None,
            }
            rows.append(row)
            print(f"[{case_id}] action={action_value} result={result.value if result else '-'}")

        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        output = RESULTS_DIR / "sc_template_ui_actions.json"
        output.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Сохранено: {output}")
        return 0
    finally:
        disconnect()


if __name__ == "__main__":
    raise SystemExit(main())
