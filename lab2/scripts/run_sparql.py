#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Выполнение SPARQL-запросов ЛР2 (вариант 70).

Запросы q1–q7 выполняются по исходному графу онтологии и данных.
Запрос q8 выполняется по графу после материализации вывода OWL RL
(reasoner owlrl): это позволяет получить экземпляры класса CriticalBug,
который в данных явно не указан.

Запуск из корня ostis-example-app:
  interface/sc-web/.venv/bin/python lab2/scripts/run_sparql.py
"""

from __future__ import annotations

import json
from pathlib import Path

from owlrl import DeductiveClosure, OWLRL_Semantics
from rdflib import Graph, Literal, URIRef
from rdflib.query import Result

REPO_ROOT = Path(__file__).resolve().parents[2]
ONTOLOGY = REPO_ROOT / "lab2" / "ontology" / "issue_tracking.ttl"
QUERIES_DIR = REPO_ROOT / "lab2" / "queries"
RESULTS_DIR = REPO_ROOT / "lab2" / "results" / "sparql"

QUERIES = [
    {
        "id": "q1",
        "file": "q1_issues_with_assignees.rq",
        "kind": "SELECT",
        "graph": "plain",
        "need": "Какие задачи и ошибки закреплены за исполнителями и в каких проектах они выполняются?",
    },
    {
        "id": "q2",
        "file": "q2_open_bugs_filter.rq",
        "kind": "SELECT",
        "graph": "plain",
        "need": "Какие открытые или находящиеся в работе ошибки имеют высокий или критический приоритет?",
    },
    {
        "id": "q3",
        "file": "q3_open_issues_optional.rq",
        "kind": "SELECT",
        "graph": "plain",
        "need": "Какие открытые задачи и ошибки не имеют исполнителя или спринта?",
    },
    {
        "id": "q4",
        "file": "q4_issue_stats_by_project.rq",
        "kind": "SELECT",
        "graph": "plain",
        "need": "Какова сводка по проектам: количество задач, суммарная и средняя оценка трудозатрат?",
    },
    {
        "id": "q5",
        "file": "q5_ask_critical_open_bug.rq",
        "kind": "ASK",
        "graph": "plain",
        "need": "Существует ли открытая критическая ошибка в проекте Alpha?",
    },
    {
        "id": "q6",
        "file": "q6_construct_blocking.rq",
        "kind": "CONSTRUCT",
        "graph": "plain",
        "need": "Построить RDF-фрагмент графа блокировок между ошибками.",
    },
    {
        "id": "q7",
        "file": "q7_issue_types_hierarchy.rq",
        "kind": "SELECT",
        "graph": "plain",
        "need": "Как распределяются задачи и ошибки по конкретным подклассам Issue?",
    },
    {
        "id": "q8",
        "file": "q8_inferred_critical_bugs.rq",
        "kind": "SELECT",
        "graph": "inferred",
        "need": "Какие ошибки являются критическими по результатам логического вывода?",
    },
]


def term_text(term) -> str:
    if term is None:
        return "—"
    if isinstance(term, Literal):
        if term.language:
            return f'"{term}"@{term.language}'
        if term.datatype:
            return f'"{term}"^^{term.datatype.split("#")[-1]}'
        return str(term)
    if isinstance(term, URIRef):
        text = str(term)
        if "#" in text:
            return "it:" + text.split("#")[-1]
        return text
    return str(term)


def result_to_markdown(result: Result, headers: list[str]) -> str:
    if result.type == "ASK":
        return f"**ASK:** `{bool(result)}`\n"
    if result.type == "CONSTRUCT":
        return "```turtle\n" + result.graph.serialize(format="turtle") + "```\n"
    rows = [["" for _ in headers]]
    for row in result:
        rows.append([term_text(row[var]) for var in result.vars])
    headers_text = [str(v) for v in result.vars]
    lines = [
        "| " + " | ".join(headers_text) + " |",
        "|" + "|".join(["---"] * len(headers_text)) + "|",
    ]
    for row in rows[1:]:
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |")
    return "\n".join(lines) + "\n"


def main() -> int:
    graph = Graph()
    graph.parse(ONTOLOGY, format="turtle")

    inferred_graph = Graph()
    for triple in graph:
        inferred_graph.add(triple)
    DeductiveClosure(OWLRL_Semantics).expand(inferred_graph)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = []

    for item in QUERIES:
        query_path = QUERIES_DIR / item["file"]
        query_text = query_path.read_text(encoding="utf-8")
        source_graph = inferred_graph if item["graph"] == "inferred" else graph
        result = source_graph.query(query_text)

        if result.type == "ASK":
            value = bool(result)
            (RESULTS_DIR / f"{item['id']}_result.txt").write_text(
                f"ASK: {str(value).lower()}\n", encoding="utf-8"
            )
            row_count = 1 if value else 0
            markdown = result_to_markdown(result, [])
        elif result.type == "CONSTRUCT":
            out_path = RESULTS_DIR / f"{item['id']}_construct.ttl"
            result.graph.serialize(destination=str(out_path), format="turtle")
            row_count = len(result.graph)
            markdown = result_to_markdown(result, [])
        else:
            headers = [str(v) for v in result.vars]
            rows = [[term_text(row[var]) for var in result.vars] for row in result]
            out_path = RESULTS_DIR / f"{item['id']}_result.tsv"
            with out_path.open("w", encoding="utf-8", newline="") as stream:
                stream.write("\t".join(headers) + "\n")
                for row in rows:
                    stream.write("\t".join(row) + "\n")
            row_count = len(rows)
            markdown = result_to_markdown(result, headers)

        summary.append(
            {
                **{k: v for k, v in item.items() if k != "graph"},
                "rows": row_count,
                "query": query_text,
                "markdown": markdown,
            }
        )
        print(f"{item['id']}: {row_count} row(s)")

    (RESULTS_DIR / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# Результаты SPARQL-запросов (ЛР2, вариант 70)",
        "",
        f"Онтология и данные: `{ONTOLOGY.relative_to(REPO_ROOT)}`",
        "",
    ]
    for item in summary:
        lines += [
            f"## {item['id']}. {item['need']}",
            "",
            f"Файл запроса: `lab2/queries/{item['file']}`",
            "",
            f"```sparql\n{item['query'].strip()}\n```",
            "",
            item["markdown"].strip(),
            "",
            f"Строк/троек в результате: **{item['rows']}**",
            "",
        ]
    (RESULTS_DIR / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Сохранено: {RESULTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
