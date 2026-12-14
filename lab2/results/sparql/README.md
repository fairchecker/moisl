# Результаты SPARQL-запросов (ЛР2, вариант 70)

Онтология и данные: `lab2/ontology/issue_tracking.ttl`

## q1. Какие задачи и ошибки закреплены за исполнителями и в каких проектах они выполняются?

Файл запроса: `lab2/queries/q1_issues_with_assignees.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Информационная потребность: какие задачи и ошибки закреплены за исполнителями
# и в каких проектах они выполняются.
# Конструкции: SELECT, базовый графовый шаблон из связанных RDF-троек.
SELECT ?issueKey ?title ?projectLabel ?assigneeLabel
WHERE {
    ?issue a it:Issue ;
           it:issueKey ?issueKey ;
           it:title ?title ;
           it:inProject ?project ;
           it:assignedTo ?assignee .
    ?project rdfs:label ?projectLabel .
    ?assignee rdfs:label ?assigneeLabel .
    FILTER(LANG(?projectLabel) = "ru")
    FILTER(LANG(?assigneeLabel) = "ru")
}
ORDER BY ?issueKey
```

| issueKey | title | projectLabel | assigneeLabel |
|---|---|---|---|
| OSTIS-101 | "Падение при входе в систему"@ru | "Проект Альфа"@ru | "Иванов И.И."@ru |
| OSTIS-102 | "Ошибка отображения профиля пользователя"@ru | "Проект Альфа"@ru | "Сидоров С.С."@ru |
| OSTIS-104 | "Утечка памяти в фоновом процессе"@ru | "Проект Бета"@ru | "Петрова П.П."@ru |
| OSTIS-201 | "Добавить экспорт отчётов"@ru | "Проект Альфа"@ru | "Козлов К.К."@ru |
| OSTIS-203 | "Настроить CI-конвейер"@ru | "Проект Бета"@ru | "Иванов И.И."@ru |
| OSTIS-301 | "Тёмная тема интерфейса"@ru | "Проект Альфа"@ru | "Петрова П.П."@ru |

Строк/троек в результате: **6**

## q2. Какие открытые или находящиеся в работе ошибки имеют высокий или критический приоритет?

Файл запроса: `lab2/queries/q2_open_bugs_filter.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX xsd:  <http://www.w3.org/2001/XMLSchema#>

# Информационная потребность: открытые и находящиеся в работе ошибки
# с высоким или критическим приоритетом.
# Конструкции: FILTER, сравнение, строковые функции, проверка типа значения.
SELECT ?issueKey ?title ?priorityLabel ?statusLabel
WHERE {
    ?issue a it:Bug ;
           it:issueKey ?issueKey ;
           it:title ?title ;
           it:hasPriority ?priority ;
           it:hasStatus ?status .
    ?priority it:priorityLevel ?level ;
              rdfs:label ?priorityLabel .
    ?status rdfs:label ?statusLabel .
    FILTER(?level >= 3)
    FILTER(?status IN (it:Open, it:InProgress))
    FILTER(isLiteral(?issueKey) && datatype(?level) = xsd:integer)
    FILTER(STRSTARTS(?issueKey, "OSTIS-"))
    FILTER(LANG(?priorityLabel) = "ru" && LANG(?statusLabel) = "ru")
}
ORDER BY DESC(?level) ?issueKey
```

| issueKey | title | priorityLabel | statusLabel |
|---|---|---|---|
| OSTIS-101 | "Падение при входе в систему"@ru | "Критический"@ru | "Открыта"@ru |
| OSTIS-102 | "Ошибка отображения профиля пользователя"@ru | "Высокий"@ru | "В работе"@ru |

Строк/троек в результате: **2**

## q3. Какие открытые задачи и ошибки не имеют исполнителя или спринта?

Файл запроса: `lab2/queries/q3_open_issues_optional.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Информационная потребность: все открытые задачи/ошибки с необязательными
# сведениями об исполнителе и спринте (в том числе без исполнителя и спринта).
# Конструкции: OPTIONAL, необязательные части графового шаблона.
SELECT ?issueKey ?title ?assigneeLabel ?sprintLabel
WHERE {
    ?issue a it:Issue ;
           it:issueKey ?issueKey ;
           it:title ?title ;
           it:hasStatus ?status .
    FILTER(?status = it:Open)
    OPTIONAL {
        ?issue it:assignedTo ?assignee .
        ?assignee rdfs:label ?assigneeLabel .
        FILTER(LANG(?assigneeLabel) = "ru")
    }
    OPTIONAL {
        ?issue it:partOfSprint ?sprint .
        ?sprint rdfs:label ?sprintLabel .
        FILTER(LANG(?sprintLabel) = "ru")
    }
}
ORDER BY ?issueKey
```

| issueKey | title | assigneeLabel | sprintLabel |
|---|---|---|---|
| OSTIS-101 | "Падение при входе в систему"@ru | "Иванов И.И."@ru | "Спринт 1"@ru |
| OSTIS-103 | "Дублирование результатов поиска"@ru | — | — |
| OSTIS-202 | "Обновить документацию API"@ru | — | "Спринт 2"@ru |
| OSTIS-301 | "Тёмная тема интерфейса"@ru | "Петрова П.П."@ru | "Спринт 2"@ru |

Строк/троек в результате: **4**

## q4. Какова сводка по проектам: количество задач, суммарная и средняя оценка трудозатрат?

Файл запроса: `lab2/queries/q4_issue_stats_by_project.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Информационная потребность: сводка по проектам — количество задач,
# суммарная и средняя оценка трудозатрат.
# Конструкции: COUNT, SUM, AVG, GROUP BY, HAVING.
SELECT ?projectLabel (COUNT(?issue) AS ?issueCount)
       (SUM(?estimate) AS ?totalHours)
       (AVG(?estimate) AS ?averageHours)
WHERE {
    ?issue a it:Issue ;
           it:inProject ?project .
    ?project rdfs:label ?projectLabel .
    FILTER(LANG(?projectLabel) = "ru")
    OPTIONAL { ?issue it:estimateHours ?estimate }
}
GROUP BY ?project ?projectLabel
HAVING (COUNT(?issue) >= 2)
ORDER BY DESC(?issueCount) ?projectLabel
```

| projectLabel | issueCount | totalHours | averageHours |
|---|---|---|---|
| "Проект Альфа"@ru | "5"^^integer | "43.0"^^decimal | "8.6"^^decimal |
| "Проект Бета"@ru | "4"^^integer | "15.0"^^decimal | "3.75"^^decimal |

Строк/троек в результате: **2**

## q5. Существует ли открытая критическая ошибка в проекте Alpha?

Файл запроса: `lab2/queries/q5_ask_critical_open_bug.rq`

```sparql
PREFIX it: <http://www.ostis.net/ontology/issue-tracking#>

# Информационная потребность: существует ли открытая критическая ошибка
# в проекте Alpha.
# Конструкции: ASK.
ASK {
    ?bug a it:Bug ;
         it:inProject it:ProjectAlpha ;
         it:hasPriority it:Critical ;
         it:hasStatus it:Open .
}
```

**ASK:** `True`

Строк/троек в результате: **1**

## q6. Построить RDF-фрагмент графа блокировок между ошибками.

Файл запроса: `lab2/queries/q6_construct_blocking.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Информационная потребность: построить RDF-фрагмент графа блокировок —
# какие ошибки блокируют другие ошибки.
# Конструкции: CONSTRUCT, FILTER, строковые функции.
CONSTRUCT {
    ?issue it:blocks ?blocked .
    ?issue it:title ?issueTitle .
    ?blocked it:title ?blockedTitle .
}
WHERE {
    ?issue it:blocks ?blocked ;
           it:issueKey ?issueKey ;
           it:title ?issueTitle .
    ?blocked it:issueKey ?blockedKey ;
             it:title ?blockedTitle .
    FILTER(LANG(?issueTitle) = "ru")
    FILTER(LANG(?blockedTitle) = "ru")
    FILTER(STRSTARTS(?issueKey, "OSTIS-"))
    FILTER(STRSTARTS(?blockedKey, "OSTIS-"))
}
```

```turtle
@prefix ns1: <http://www.ostis.net/ontology/issue-tracking#> .

ns1:Issue101 ns1:blocks ns1:Issue102 ;
    ns1:title "Падение при входе в систему"@ru .

ns1:Issue102 ns1:title "Ошибка отображения профиля пользователя"@ru .

```

Строк/троек в результате: **3**

## q7. Как распределяются задачи и ошибки по конкретным подклассам Issue?

Файл запроса: `lab2/queries/q7_issue_types_hierarchy.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Информационная потребность: распределение экземпляров по конкретным
# подклассам класса Issue с использованием иерархии классов.
# Конструкции: свойство с транзитивным замыканием rdfs:subClassOf*, GROUP BY.
SELECT ?typeLabel (COUNT(?issue) AS ?issueCount)
WHERE {
    ?issue a ?type .
    ?type rdfs:subClassOf* it:Issue .
    FILTER(?type != it:Issue)
    FILTER NOT EXISTS {
        ?issue a ?subType .
        ?subType rdfs:subClassOf ?type .
        FILTER(?subType != ?type)
    }
    ?type rdfs:label ?typeLabel .
    FILTER(LANG(?typeLabel) = "ru")
}
GROUP BY ?type ?typeLabel
ORDER BY DESC(?issueCount) ?typeLabel
```

| typeLabel | issueCount |
|---|---|
| "Ошибка"@ru | "5"^^integer |
| "Задача"@ru | "3"^^integer |
| "Функциональность"@ru | "1"^^integer |

Строк/троек в результате: **3**

## q8. Какие ошибки являются критическими по результатам логического вывода?

Файл запроса: `lab2/queries/q8_inferred_critical_bugs.rq`

```sparql
PREFIX it:   <http://www.ostis.net/ontology/issue-tracking#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

# Информационная потребность: найти критически важные ошибки.
# Класс it:CriticalBug не указан явно в данных: он выводится reasoner'ом
# из определения эквивалентности (Bug & hasPriority value Critical).
# Запрос выполняется по графу после логического вывода.
SELECT ?issueKey ?title ?priorityLabel
WHERE {
    ?issue a it:CriticalBug ;
           it:issueKey ?issueKey ;
           it:title ?title ;
           it:hasPriority ?priority .
    ?priority rdfs:label ?priorityLabel .
    FILTER(LANG(?priorityLabel) = "ru")
}
ORDER BY ?issueKey
```

| issueKey | title | priorityLabel |
|---|---|---|
| OSTIS-101 | "Падение при входе в систему"@ru | "Критический"@ru |
| OSTIS-104 | "Утечка памяти в фоновом процессе"@ru | "Критический"@ru |

Строк/троек в результате: **2**
