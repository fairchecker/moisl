#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сборка отчёта по ЛР2 (вариант 70) в Markdown и DOCX."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LAB = REPO_ROOT / "lab2"
TEMPLATES_FILE = (
    REPO_ROOT
    / "knowledge-base"
    / "examples"
    / "subject_domain_of_issue_tracking"
    / "templates"
    / "search_templates.scs"
)
SPARQL_DIR = LAB / "results" / "sparql"
SC_RESULTS = LAB / "results" / "sc_template_results.json"
REPORT_MD = LAB / "ОТЧЕТ_ЛР2.md"
REPORT_DOCX = LAB / "Лабораторная_работа_2_вариант_70.docx"

QUERY_META = [
    ("q1", "q1_issues_with_assignees.rq", "SELECT", "N1"),
    ("q2", "q2_open_bugs_filter.rq", "SELECT", "N2"),
    ("q3", "q3_open_issues_optional.rq", "SELECT", "N3"),
    ("q4", "q4_issue_stats_by_project.rq", "SELECT", "N4"),
    ("q5", "q5_ask_critical_open_bug.rq", "ASK", "N5"),
    ("q6", "q6_construct_blocking.rq", "CONSTRUCT", "N6"),
    ("q7", "q7_issue_types_hierarchy.rq", "SELECT", "N7"),
    ("q8", "q8_inferred_critical_bugs.rq", "SELECT", "N8"),
]


def read_tsv(path: Path) -> tuple[list[str], list[list[str]]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    headers = lines[0].split("\t")
    rows = [line.split("\t") for line in lines[1:] if line]
    return headers, rows


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    def cell(value: str) -> str:
        return value.replace("|", "\\|")

    out = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join(["---"] * len(headers)) + "|",
    ]
    for row in rows:
        out.append("| " + " | ".join(cell(x) for x in row) + " |")
    return "\n".join(out)


def split_templates() -> dict[int, str]:
    text = TEMPLATES_FILE.read_text(encoding="utf-8")
    parts = re.split(r"\n(?=// -{20,}\n// Шаблон \d)", text)
    blocks: dict[int, str] = {}
    for part in parts:
        match = re.search(r"// Шаблон (\d)\.", part)
        if not match:
            continue
        number = int(match.group(1))
        blocks[number] = part.strip()
    return blocks


def build_sparql_section() -> str:
    lines: list[str] = []
    for qid, filename, kind, need in QUERY_META:
        query_text = (LAB / "queries" / filename).read_text(encoding="utf-8").strip()
        lines += [f"### {qid.upper()} ({need})", ""]
        lines += ["```sparql", query_text, "```", ""]
        if kind == "SELECT":
            headers, rows = read_tsv(SPARQL_DIR / f"{qid}_result.tsv")
            lines += [md_table(headers, rows), ""]
            lines += [f"Количество строк: **{len(rows)}**.", ""]
        elif kind == "ASK":
            result = (SPARQL_DIR / f"{qid}_result.txt").read_text(encoding="utf-8").strip()
            lines += [f"Результат: `{result}`.", ""]
        else:
            constructed = (SPARQL_DIR / f"{qid}_construct.ttl").read_text(encoding="utf-8").strip()
            lines += ["```turtle", constructed, "```", ""]
            triples = sum(1 for line in constructed.splitlines() if line and not line.startswith("@"))
            lines += [f"Построено троек: **{triples}** (с учётом сокращённой записи).", ""]
    return "\n".join(lines)


def build_sc_section() -> str:
    blocks = split_templates()
    results = json.loads(SC_RESULTS.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in results}
    descriptions = {
        1: (
            "Экземпляры заданного класса",
            "Найти все ошибки с ключами и названиями.",
            "Фиксированные: `concept_bug`, `nrel_issue_key`, `nrel_title`. "
            "Переменные: `.._bug`, `.._key`, `.._title`. "
            "Порядок: сначала находится экземпляр `concept_bug`, затем для него — "
            "ключ и название; каждая переменная связывается с конкретным sc-элементом.",
            "T1",
        ),
        2: (
            "Пары сущностей, связанных бинарным отношением",
            "Найти пары ошибок, связанных отношением `nrel_blocks`, с ключами обеих ошибок.",
            "Фиксированные: `nrel_blocks`, `nrel_issue_key`. "
            "Переменные: `.._issue`, `.._blocked`, `.._issue_key`, `.._blocked_key`. "
            "Порядок: находится общая sc-дуга `nrel_blocks`; её концы связываются с "
            "переменными `.._issue` и `.._blocked`; затем для каждого конца ищется ключ.",
            "T2",
        ),
        3: (
            "Конструкция с ролевыми отношениями и атрибутами",
            "Найти ошибки с исполнителем, статусом и приоритетом.",
            "Фиксированные: `concept_bug`, `rrel_assignee`, `nrel_status`, "
            "`nrel_priority`, `nrel_issue_key`. Переменные: `.._bug`, `.._assignee`, "
            "`.._status`, `.._priority`, `.._key`. Порядок: экземпляр `concept_bug` → "
            "ролевая дуга исполнителя → атрибуты статуса и приоритета → ключ.",
            "T3",
        ),
        4: (
            "Фрагмент семантической окрестности (≥ 3 sc-конструкций)",
            "Найти семантическую окрестность заданного проекта: проект → задача/ошибка → "
            "спринт, статус, ключ.",
            "Входной параметр: `@input_project` — sc-дуга `concept_project → проект`. "
            "Переменные: `.._project`, `.._issue`, `.._sprint`, `.._status`, `.._key`. "
            "Порядок: подставляется проект; находятся входящие в него задачи/ошибки; "
            "для каждой — спринт, статус и ключ (не менее трёх связанных конструкций).",
            "T4+",
        ),
        5: (
            "Составная конструкция с дополнительным условием",
            "Найти все задачи и ошибки заданного проекта.",
            "Входной параметр: `@input_project`. Фиксированные: `concept_issue`, "
            "`nrel_in_project`, `nrel_issue_key`. Переменные: `.._project`, `.._issue`, "
            "`.._key`. Порядок: подставляется проект; находятся экземпляры `concept_issue`, "
            "связанные с проектом, затем их ключи. Дополнительное условие — принадлежность "
            "классу `concept_issue`.",
            "T5+",
        ),
        6: (
            "Составная конструкция с условиями на класс, статус, приоритет и связь",
            "Найти открытую критическую ошибку заданного проекта, которая блокирует другую ошибку.",
            "Входной параметр: `@input_project`. Фиксированные: `concept_bug`, "
            "`StatusOpen`, `PriorityCritical`, `nrel_in_project`, `nrel_blocks`, "
            "`nrel_issue_key`, `rrel_assignee`. Переменные: `.._project`, `.._bug`, "
            "`.._assignee`, `.._blocked`, `.._key`, `.._blocked_key`. Порядок: проект → "
            "ошибка → роль исполнителя → проект → статус → приоритет → блокируемая ошибка → ключи.",
            "T6+",
        ),
    }

    lines: list[str] = []
    for number in range(1, 7):
        title, need, mapping, positive_id = descriptions[number]
        lines += [f"### Шаблон {number}. {title}", ""]
        lines += [f"**Информационная потребность:** {need}", ""]
        lines += ["**SCs-код:**", "", "```scs", blocks[number], "```", ""]
        lines += [f"**Фиксированные и переменные элементы, порядок сопоставления:** {mapping}", ""]
        row = by_id[positive_id]
        lines += [
            f"**Положительный пример:** {row['project'] or 'без входных аргументов'}, "
            f"найдено результатов: **{row['search_result_count']}**, действие `{row['action_addr']}`.",
            "",
        ]
        # Отрицательные примеры для шаблонов 4–6.
        negative = {"T4+": "T4-", "T5+": "T5-", "T6+": "T6-"}.get(positive_id)
        if negative:
            neg_row = by_id[negative]
            lines += [
                f"**Отрицательный пример:** {neg_row['project']}, найдено результатов: "
                f"**{neg_row['search_result_count']}** (пустая структура), действие `{neg_row['action_addr']}`.",
                "",
            ]
    return "\n".join(lines)


def main() -> int:
    sc_blocks = split_templates()
    results = json.loads(SC_RESULTS.read_text(encoding="utf-8"))
    by_id = {row["id"]: row for row in results}

    report = f"""# Лабораторная работа № 2

## Разработка операций поиска фрагментов знаний в базе знаний интеллектуальной системы

**Вариант 70. Система отслеживания ошибок и задач**

---

## 1. Цель работы

Изучить принципы обработки знаний в заданной предметной области и приобрести практические навыки разработки операций поиска фрагментов знаний в интеллектуальных системах.

## 2. Индивидуальное задание (вариант 70)

Предметная область — **система отслеживания ошибок и задач** (issue tracking). В работе требовалось:

1. Продолжить работу с предметной областью и базой знаний, разработанными в ЛР1; при необходимости дополнить их экземплярами и связями, обеспечивающими непустой результат всех поисковых запросов.
2. Средствами Semantic Web:
   - загрузить OWL-онтологию в Protégé и проверить её согласованность;
   - подготовить набор RDF-данных;
   - сформулировать не менее 5 информационных потребностей и указать ожидаемые результаты;
   - разработать и выполнить не менее 5 SPARQL-запросов, покрывающих SELECT с тремя и более связанными тройками, FILTER, OPTIONAL/UNION, агрегаты с GROUP BY/HAVING, ASK/CONSTRUCT и иерархию/логический вывод;
   - сохранить и проанализировать результаты.
3. Средствами OSTIS:
   - установить и запустить пример ostis-системы, зафиксировать версию и действия;
   - перенести фрагмент базы знаний в пример ostis-системы и проверить трансляцию;
   - разработать не менее 5 sc-шаблонов с фиксированной стратегией поиска, покрывающих поиск экземпляров класса, пар по бинарному отношению, ролевых отношений/атрибутов, семантической окрестности из ≥ 3 конструкций и составной конструкции с дополнительными условиями;
   - для каждого шаблона определить фиксированные и переменные элементы, системные идентификаторы переменных и порядок сопоставления;
   - протестировать шаблоны на положительных примерах и не менее чем для двух — на случае отсутствия результата.
4. Сопоставить операции поиска в Semantic Web и OSTIS, сформулировать вывод о различиях RDF/OWL/SPARQL и SC-кода.

## 3. Часть Semantic Web

### 3.1. OWL-онтология предметной области

Онтология находится в файле `lab2/ontology/issue_tracking.ttl` (IRI `http://www.ostis.net/ontology/issue-tracking#`). В ней объединены TBox и ABox: схема предметной области и экземпляры, необходимые для запросов.

Основные классы: `Issue`, `Bug`, `Task`, `Feature`, `CriticalBug`, `Project`, `User`, `Sprint`, `Comment`, `Priority`, `Status`. Класс `CriticalBug` определён как `Bug ⊓ ∃hasPriority.{{Critical}}` и должен выводиться reasoner'ом, а не задаваться явно.

Основные объектные свойства: `assignedTo`, `reportedBy`, `inProject`, `partOfSprint`, `hasStatus`, `hasPriority`, `blocks` (обратное `blockedBy`), `duplicates`, `relatedTo` (симметричное), `hasComment`, `commentAuthor`, `sprintProject`. Свойство `assignedTo` функционально. Основные свойства данных: `issueKey`, `title`, `description`, `createdOn`, `dueDate`, `estimateHours`, `priorityLevel`, `commentText`, `startDate`, `endDate`.

В ходе проверки онтология была приведена в согласованное состояние:

- для языковых строк `title`, `description`, `commentText` диапазон изменён с `xsd:string` на `rdf:langString`;
- даты переведены с `xsd:date` на `xsd:dateTime` (HermiT не поддерживает `xsd:date` как тип OWL 2);
- ограничение `CriticalBug` исправлено с `owl:someValuesFrom it:Critical` на `owl:hasValue it:Critical`, поскольку `it:Critical` — экземпляр приоритета, а не класс.

Онтология загружена в Protégé 5.6.9 (рисунок 1). Проверка согласованности выполнена reasoner'ом HermiT 1.4.3 (библиотека HermiT из поставки Protégé) отдельным запуском; результат сохранён в `lab2/results/hermit_check.txt`:

```text
Consistent: true
Instances: [Issue104, Issue101]
Superclasses: [Issue, owl:Thing, Bug]
```

Reasoner также вывел экземпляры `CriticalBug`: `Issue101` и `Issue104`.

![Онтология в Protégé](results/screenshots/protege_ontology.png){{width=15cm}}

*Рисунок 1. OWL-онтология в Protégé 5.6.9; метрики онтологии: 11 классов, 13 объектных свойств, 10 свойств данных, 31 экземпляр.*

### 3.2. RDF-данные

В онтологии 31 именованный экземпляр. Проекты: `ProjectAlpha`, `ProjectBeta`, `ProjectGamma` (у Gamma нет задач — отрицательный пример). Пользователи: `UserIvanov`, `UserPetrova`, `UserSidorov`, `UserKozlov`, `UserNovikov`. Спринты: `Sprint1`, `Sprint2`. Задачи и ошибки: `Issue101`–`Issue105` (ошибки), `Task201`–`Task203` (задачи), `Feature301` (функциональная возможность). Комментарии: `Comment1`–`Comment3`.

| Ключ | Тип | Проект | Исполнитель | Статус | Приоритет |
|---|---|---|---|---|---|
| OSTIS-101 | Bug | Alpha | UserIvanov | Open | Critical |
| OSTIS-102 | Bug | Alpha | UserSidorov | InProgress | High |
| OSTIS-103 | Bug | Beta | — | Open | Medium |
| OSTIS-104 | Bug | Beta | UserPetrova | Resolved | Critical |
| OSTIS-105 | Bug | Beta | — | Duplicate | Low |
| OSTIS-201 | Task | Alpha | UserKozlov | InProgress | High |
| OSTIS-202 | Task | Alpha | — | Open | Low |
| OSTIS-203 | Task | Beta | UserIvanov | Closed | Medium |
| OSTIS-301 | Feature | Alpha | UserPetrova | Open | Medium |

Связь `blocks`: `Issue101 blocks Issue102`. Связь `duplicates`: `Issue105 duplicates Issue103`. У `Issue101` два комментария (`Comment1`, `Comment2`), у `Task201` — `Comment3`.

### 3.3. Информационные потребности

| № | Информационная потребность | Ожидаемый результат | Запрос |
|---|---|---|---|
| N1 | Какие задачи и ошибки закреплены за исполнителями и в каких проектах они выполняются? | 6 строк: ключ, название, проект, исполнитель | Q1 |
| N2 | Какие открытые или находящиеся в работе ошибки имеют высокий или критический приоритет? | 2 строки: OSTIS-101, OSTIS-102 | Q2 |
| N3 | Какие открытые задачи и ошибки не имеют исполнителя или спринта? | 4 строки, часть полей пуста | Q3 |
| N4 | Какова сводка по проектам: количество, суммарные и средние трудозатраты? | 2 строки: Alpha и Beta | Q4 |
| N5 | Существует ли открытая критическая ошибка в проекте Alpha? | `true` | Q5 |
| N6 | Построить фрагмент графа блокировок между ошибками. | RDF-фрагмент из 3 троек | Q6 |
| N7 | Как распределяются задачи и ошибки по конкретным подклассам Issue? | 3 строки: Ошибка 5, Задача 3, Функциональность 1 | Q7 |
| N8 | Какие ошибки являются критическими по результатам вывода? | 2 строки: OSTIS-101, OSTIS-104 | Q8 |

### 3.4. SPARQL-запросы и результаты

Все запросы выполнены скриптом `lab2/scripts/run_sparql.py`; результаты сохранены в `lab2/results/sparql/` (TSV, RDF-фрагмент, `README.md`). Запрос Q8 выполнен по графу после материализации вывода OWL RL (`owlrl`), поэтому в нём присутствуют экземпляры `CriticalBug`, не заданные явно.

{build_sparql_section()}

### 3.5. Анализ результатов

- **Q1** полностью соответствует N1: найдены все 6 задач/ошибок с исполнителем; проект и исполнитель получены соединением с их `rdfs:label`, язык меток ограничен `ru`.
- **Q2** после исправления фильтра (удалено искусственное условие `CONTAINS(..., "ошибка") = false`) возвращает обе ожидаемые ошибки — OSTIS-101 и OSTIS-102. Использованы сравнение `?level >= 3`, проверка типа `datatype(?level) = xsd:integer` и строковая функция `STRSTARTS(?issueKey, "OSTIS-")`.
- **Q3** демонстрирует `OPTIONAL`: для OSTIS-103 отсутствуют и исполнитель, и спринт, для OSTIS-202 — только исполнитель. Пустые значения обозначены «—».
- **Q4** использует `COUNT`, `SUM`, `AVG`, `GROUP BY` и `HAVING (COUNT(?issue) >= 2)`. ProjectGamma не попадает в результат, поскольку у него нет задач; это ожидаемо и объясняет отсутствие третьей строки.
- **Q5** возвращает `true`: в Alpha есть открытая критическая ошибка OSTIS-101.
- **Q6** строит RDF-фрагмент из трёх троек; после исправления запрос использует `it:title`, поскольку у экземпляров задач нет `rdfs:label`. Фрагмент корректен: `Issue101 blocks Issue102` и названия обеих ошибок.
- **Q7** использует `rdfs:subClassOf*` и `FILTER NOT EXISTS` для выбора наиболее конкретного типа. Поэтому `Feature301`, явно отнесённый и к `Task`, и к `Feature`, учитывается только как `Feature`, а не дважды.
- **Q8** показывает работу логического вывода: в исходных данных нет утверждения `Issue101 a CriticalBug`, но reasoner выводит его из `Bug ⊓ ∃hasPriority.{{Critical}}`. Результат — OSTIS-101 и OSTIS-104.

## 4. Часть OSTIS

### 4.1. Установка и запуск примера ostis-системы

Использована версия **sc-machine 0.10.5** (файл `lab2/results/sc_machine_version.txt`). Сборка базы знаний и запуск выполнялись из корня `ostis-example-app`:

```bash
./scripts/start.sh build_kb
./scripts/start.sh machine
./scripts/start.sh web
```

Сборка БЗ завершилась успешно: `sc-builder` обработал 1411 исходных файлов, ошибок нет (лог `lab2/results/kb_build.log`). sc-machine запущена с расширениями `scp-machine`, `scl-machine`, `ps-common-lib` и модулем обработки sc-шаблонов с фиксированной стратегией поиска. sc-web доступен по адресу `http://localhost:8000`.

### 4.2. Фрагмент базы знаний в примере ostis-системы

Фрагмент предметной области размещён в `knowledge-base/examples/subject_domain_of_issue_tracking/`:

```text
subject_domain_of_issue_tracking/
├── concepts/
│   ├── classes.scs        — классы понятий
│   └── relations.scs      — неролевые и ролевые отношения
├── entities/
│   ├── reference.scs      — проекты, пользователи, спринты, статусы, приоритеты
│   ├── issues.scs         — ошибки, задачи, функциональные возможности
│   └── comments.scs       — комментарии
└── templates/
    └── search_templates.scs — шесть sc-шаблонов с фиксированной стратегией
```

Классы: `concept_issue`, `concept_bug`, `concept_task`, `concept_feature`, `concept_critical_bug`, `concept_project`, `concept_user`, `concept_sprint`, `concept_comment`, `concept_priority`, `concept_status`. Иерархия задана отношением `nrel_inclusion` (например, `concept_bug <= nrel_inclusion: concept_issue`). Неролевые отношения: `nrel_in_project`, `nrel_blocks`, `nrel_duplicates`, `nrel_related_to`, `nrel_has_comment`, `nrel_comment_author`, `nrel_sprint_project`, `nrel_issue_key`, `nrel_title`, `nrel_status`, `nrel_priority` и другие. Ролевые: `rrel_assignee`, `rrel_reporter`, `rrel_sprint`.

Экземпляры повторяют данные RDF-части: `ProjectAlpha`, `ProjectBeta`, `ProjectGamma`, `Bug101`–`Bug105`, `Task201`–`Task203`, `Feature301`, пользователи, спринты, статусы и приоритеты. Для поиска без reasoner'а экземпляры ошибок и задач дополнительно явно отнесены к `concept_issue`.

### 4.3. sc-шаблоны с фиксированной стратегией поиска

sc-шаблон с фиксированной стратегией поиска — это множество, задающее декомпозицию исходного шаблона на частные шаблоны с указанием порядка применения. Используются роли `rrel_init_template` (начальный шаблон), `rrel_next_template` (следующий), `rrel_template` (собственно поисковый шаблон), `rrel_template_input_params` (входные параметры) и `rrel_template_output_params` (выходные параметры). В каждом шаблоне ниже фиксированные элементы — это конкретные понятия и отношения, а переменные — элементы с идентификаторами `.._...`; входной параметр `@input_project` подставляет конкретную sc-дугу принадлежности проекта классу `concept_project`.

{build_sc_section()}

### 4.4. Сводка тестирования sc-шаблонов

Тестирование выполнялось двумя способами: скрипт `lab2/scripts/run_sc_templates.py` создаёт действие `action_process_fixed_search_strategy_template` напрямую и фиксирует результат агента; скрипт `lab2/scripts/run_sc_templates_ui.py` запускает тот же шаблон через штатную пользовательскую команду sc-web. Оба способа дают одинаковые результаты. В таблице ниже приведены адреса действий прямого теста (`sc_template_results.json`); скриншоты получены при запуске через пользовательскую команду (`sc_template_ui_actions.json`).

| Кейс | Информационная потребность | Шаблон | Проект | Результатов | Действие |
|---|---|---|---|---|---|
| T1 | Найти все ошибки с ключами и названиями | Шаблон поиска всех ошибок | — | 5 | {by_id['T1']['action_addr']} |
| T2 | Найти пары ошибок, связанных `nrel_blocks` | Шаблон поиска пар блокирующих ошибок | — | 1 | {by_id['T2']['action_addr']} |
| T3 | Найти ошибки с исполнителем, статусом и приоритетом | Шаблон поиска ошибок с ролями и атрибутами | — | 3 | {by_id['T3']['action_addr']} |
| T4+ | Семантическая окрестность проекта Alpha | Шаблон поиска семантической окрестности | ProjectAlpha | 5 | {by_id['T4+']['action_addr']} |
| T4− | Отрицательная проверка: ProjectGamma | Шаблон поиска семантической окрестности | ProjectGamma | 0 | {by_id['T4-']['action_addr']} |
| T5+ | Все задачи и ошибки проекта Alpha | Шаблон поиска задач и ошибок проекта | ProjectAlpha | 5 | {by_id['T5+']['action_addr']} |
| T5− | Отрицательная проверка: ProjectGamma | Шаблон поиска задач и ошибок проекта | ProjectGamma | 0 | {by_id['T5-']['action_addr']} |
| T6+ | Открытая критическая ошибка Alpha, блокирующая другую | Шаблон открытых критических блокирующих ошибок | ProjectAlpha | 1 | {by_id['T6+']['action_addr']} |
| T6− | Отрицательная проверка: ProjectGamma | Шаблон открытых критических блокирующих ошибок | ProjectGamma | 0 | {by_id['T6-']['action_addr']} |

Положительные результаты: T1 — пять ошибок; T2 — пара `Bug101 → Bug102`; T3 — `Bug101`, `Bug102`, `Bug104`; T4+ — пять задач/ошибок Alpha со спринтами, статусами и ключами; T5+ — те же пять сущностей; T6+ — `Bug101` (Critical, Open, блокирует `Bug102`). Отрицательные T4−, T5−, T6− дают пустую структуру, что подтверждает корректность ограничений поиска.

**Скриншоты результатов:**

![T1: все ошибки](results/screenshots/T1_all_bugs.png){{width=16cm}}

*Рисунок 2. T1 — все ошибки с ключами и названиями.*

![T2: блокирующие пары](results/screenshots/T2_blocking_pairs.png){{width=16cm}}

*Рисунок 3. T2 — пара блокирующих ошибок.*

![T3: роли и атрибуты](results/screenshots/T3_issue_roles.png){{width=16cm}}

*Рисунок 4. T3 — ошибки с исполнителем, статусом и приоритетом.*

![T4: окрестность Alpha](results/screenshots/T4_project_alpha_neighborhood.png){{width=16cm}}

*Рисунок 5. T4 — семантическая окрестность проекта Alpha.*

![T5: задачи проекта Alpha](results/screenshots/T5_issues_of_alpha.png){{width=16cm}}

*Рисунок 6. T5 — задачи и ошибки проекта Alpha.*

![T6: критическая блокирующая ошибка](results/screenshots/T6_critical_blocking_alpha.png){{width=16cm}}

*Рисунок 7. T6 — открытая критическая ошибка Alpha, блокирующая другую.*

![T5−: пустой результат для ProjectGamma](results/screenshots/T5_project_gamma_negative.png){{width=16cm}}

*Рисунок 8. Отрицательная проверка: у ProjectGamma нет задач и ошибок.*

### 4.5. Сопоставление SPARQL-запросов и sc-шаблонов

**Соответствие переменных:**

| SPARQL | sc-шаблон | Комментарий |
|---|---|---|
| `?issue` | `.._issue`, `.._bug` | узел задачи/ошибки |
| `?project` | `.._project` | узел проекта; в шаблоне 4–6 подставляется через `@input_project` |
| `?issueKey` | `.._key`, `.._issue_key` | ключ задачи |
| `?title` | `.._title` | название |
| `?assignee` | `.._assignee` | исполнитель (ролевое отношение) |
| `?status` | `.._status` | статус |
| `?priority` | `.._priority` | приоритет |
| `?sprint` | `.._sprint` | спринт |
| `?blocked` | `.._blocked` | блокируемая ошибка |

**Соответствие RDF-троек и sc-конструкций:**

| RDF-тройка | sc-конструкция |
|---|---|
| `?x a it:Bug` | `.._bug <-_ concept_bug` (переменная основная дуга) |
| `?x it:inProject ?p` | `nrel_in_project _-> (.._issue _=> .._project)` (переменная общая дуга + связь с неролевым отношением) |
| `?x it:assignedTo ?u` | `rrel_assignee _-> (.._issue _-> .._assignee)` (переменная основная дуга + ролевое отношение) |
| `?x it:hasStatus ?s` | `nrel_status _-> (.._issue _=> .._status)` |
| `?x it:hasPriority ?p` | `nrel_priority _-> (.._issue _=> .._priority)` |
| `?x it:blocks ?b` | `nrel_blocks _-> (.._issue _=> .._blocked)` |
| `?x it:issueKey ?k` | `nrel_issue_key _-> (.._issue _=> .._key)` |
| `?x it:title ?t` | `nrel_title _-> (.._issue _=> .._title)` |
| `?x rdfs:label ?l` (класс) | `concept_...` + `nrel_main_idtf` |

**Сравнение для трёх информационных потребностей:**

1. **N2 (Q2) и T3/T6.** Q2 возвращает две ошибки (OSTIS-101, OSTIS-102) по условиям «статус Open/InProgress, приоритет ≥ 3». T3 возвращает три ошибки, потому что не ограничивает статус (включает Resolved OSTIS-104). T6 возвращает только OSTIS-101, потому что дополнительно требует открытый статус, критический приоритет и наличие блокируемой ошибки. Полнота результатов различается в соответствии с разными условиями; форма результата в SPARQL — таблица, в SC — структура найденных конструкций.
2. **N3 (Q3) и T4.** Q3 использует `OPTIONAL` для исполнителя и спринта и возвращает четыре открытые сущности, в том числе без исполнителя/спринта. T4 не является шаблоном с необязательными частями: он ищет полную окрестность проекта с обязательными спринтом, статусом и ключом, поэтому его результат — пять сущностей Alpha. Прямое воспроизведение OPTIONAL в одном sc-шаблоне невозможно; нужны два шаблона (с исполнителем и без) или программа, объединяющая результаты.
3. **N6 (Q6) и T2.** Оба находят пару `Issue101 blocks Issue102`. SPARQL строит RDF-граф из трёх троек, sc-шаблон возвращает структуру найденной sc-конструкции; полнота одинакова, форма результата разная.
4. **N8 (Q8) и T6.** Q8 получает `CriticalBug` за счёт вывода reasoner'а и возвращает OSTIS-101 и OSTIS-104. В SC-шаблоне T6 класс `CriticalBug` не используется: условие раскрыто явно (`concept_bug` + `nrel_priority PriorityCritical` + `StatusOpen` + `nrel_blocks`), поэтому T6 возвращает только OSTIS-101. Чтобы воспроизвести Q8 в SC-коде, нужно либо явно отнести ошибки к `concept_critical_bug`, либо реализовать вывод правил.

**Что воспроизводится напрямую, а что требует изменений:**

- Напрямую: Q1 ↔ T5 (при передаче проекта), Q2 ↔ T3/T6 (с явными константами статуса и приоритета), Q5 ↔ T6 (проверка непустого результата), Q6 ↔ T2.
- Требуют изменения структуры шаблона или дополнительной обработки: Q3 (`OPTIONAL` — нужны несколько шаблонов/программа), Q4 (агрегаты `COUNT/SUM/AVG` — нужна scp-программа или внешняя обработка), Q7 (иерархия классов — нужны явные дуги принадлежности подклассам или вывод), Q8 (логический вывод — нужен reasoner или явные условия).

**Вывод о различиях.** RDF/OWL/SPARQL представляет знания как множество троек и даёт декларативные операции: `OPTIONAL`, `UNION`, агрегаты, `ASK`, `CONSTRUCT`, поддержку иерархии и логического вывода. SC-код представляет знания как граф с типизированными sc-элементами и связями; sc-шаблон с фиксированной стратегией поиска описывает точный фрагмент графа и порядок его сопоставления. SC-шаблоны выигрывают в наглядности и предсказуемости поиска по фиксированному образцу, но не имеют встроенных агрегатов, необязательных частей и вывода; для них нужны дополнительные sc-конструкции или программы. SPARQL удобнее для аналитических запросов и запросов с необязательными данными, SC-код — для точного структурного поиска и интеграции с решателем задач ostis-системы.

## 5. Выводы

В ходе лабораторной работы разработана OWL-онтология и RDF-данные предметной области «система отслеживания ошибок и задач», проверена согласованность онтологии в Protégé/HermiT, выполнены восемь SPARQL-запросов, покрывающих все требуемые конструкции языка. Онтология согласована; reasoner выводит два экземпляра `CriticalBug`.

В пример ostis-системы перенесён фрагмент базы знаний, разработаны шесть sc-шаблонов с фиксированной стратегией поиска. Все шаблоны успешно собраны и протестированы: положительные примеры находят ожидаемые конструкции, отрицательные примеры для `ProjectGamma` дают пустой результат. Сопоставление SPARQL и SC-шаблонов показало различие форм представления и поиска знаний: SPARQL ориентирован на декларативные запросы с необязательными частями, агрегатами и выводом, а SC-код — на точные графовые шаблоны и явные структуры.

## Приложение. Файлы и команды

| Путь | Назначение |
|---|---|
| `lab2/ontology/issue_tracking.ttl` | OWL-онтология и RDF-данные (Turtle) |
| `lab2/ontology/issue_tracking.owl` | та же онтология в RDF/XML для Protégé |
| `lab2/queries/q1…q8*.rq` | SPARQL-запросы |
| `lab2/results/sparql/README.md` | тексты запросов и результаты |
| `lab2/results/hermit_check.txt` | проверка согласованности HermiT |
| `knowledge-base/examples/subject_domain_of_issue_tracking/` | SC-БЗ и sc-шаблоны |
| `lab2/scripts/run_sparql.py` | выполнение SPARQL-запросов |
| `lab2/scripts/run_sc_templates.py` | тестирование sc-шаблонов через агента |
| `lab2/scripts/run_sc_templates_ui.py` | запуск шаблонов через пользовательскую команду sc-web |
| `lab2/results/screenshots/` | скриншоты Protégé и результатов поиска |

```bash
# Сборка и запуск ostis-системы
./scripts/start.sh build_kb
./scripts/start.sh machine   # в отдельном терминале
./scripts/start.sh web       # в отдельном терминале

# SPARQL
interface/sc-web/.venv/bin/python lab2/scripts/run_sparql.py

# sc-шаблоны
interface/sc-web/.venv/bin/python lab2/scripts/run_sc_templates.py
```

"""

    REPORT_MD.write_text(report, encoding="utf-8")
    print(f"Markdown: {REPORT_MD}")

    subprocess.run(
        [
            "pandoc",
            str(REPORT_MD),
            "-o",
            str(REPORT_DOCX),
            "--resource-path",
            str(LAB),
            "--from",
            "markdown+pipe_tables",
        ],
        check=True,
    )
    print(f"DOCX: {REPORT_DOCX}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
