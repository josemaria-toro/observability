# Python development guide

| | |
|---|---|
| **Status** | Final |
| **Version** | 1.0.0 |
| **Finalization date** | 2026-11-26 |
| **Owners** | Architecture team |
| **Changes after finalization** | The guide cannot be modified; changes require a new version of the guide (section 16) |

Guide to steer Python developments.

**Scope:** Python **may be used for backend projects**: APIs, console applications (CLI), workers/queue consumers, scheduled tasks, reusable modules (libraries) and similar processes (including those that integrate LLMs). It does not apply to frontend, notebooks or exploratory data analysis.

**Non-negotiable principles:** PEP 8 compliant code, hexagonal architecture, SOLID principles and use cases modeled as commands and queries (sections 2 and 3).

Rules marked **MUST** are mandatory; **SHOULD** are recommendations with justified exceptions.

## 1. Environment and tooling

| Function | Tool |
|---|---|
| Python versions and dependencies | `uv` |
| Lint and format (PEP 8) | `ruff` (`ruff check` + `ruff format`) |
| Tests | `pytest` (+ `pytest-cov`) |
| Static typing | `mypy` (`strict` mode in new code) |
| Architecture rules | `import-linter` (hexagonal dependency contracts) |
| API | `FastAPI` |
| ORM / migrations | `SQLAlchemy` 2.x (asynchronous) / `Alembic` |
| Database | PostgreSQL (preferred engine) |
| PostgreSQL driver | `asyncpg` (the only one allowed) |
| Messaging broker (if needed) | RabbitMQ, with `aio-pika` (the only library allowed) |

- Python ≥ 3.14 **MUST** be used, pinned in `.python-version` and in `requires-python` of `pyproject.toml`.
- There **MUST** be a single `pyproject.toml` with all the configuration (ruff, mypy, pytest). No `setup.py`, `setup.cfg`, `.flake8`, etc.
- `uv.lock` **MUST** be committed. Install with `uv sync --frozen` in CI.
- Development dependencies in `[dependency-groups] dev`, not in the runtime ones.
- `pre-commit` **MUST** be used (hook on every commit) with ruff, mypy, `lint-imports`, the class-layout checker and the unit tests with a coverage threshold (see section 6), plus the local `commit-msg` hook of the branching guide that validates Conventional Commits.

Base configuration:

```toml
[project]
name = "my-project"
requires-python = ">=3.14"

[tool.ruff]
line-length = 100
target-version = "py314"

[tool.ruff.lint]
select = [
  "E", "W",      # pycodestyle (PEP 8)
  "N",           # pep8-naming
  "D",           # pydocstyle (PEP 257)
  "F", "I", "B", "UP", "SIM", "S", "C4", "PT", "RUF", "ASYNC",
]

[tool.ruff.lint.pydocstyle]
convention = "google"

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["D", "S101"]

[tool.mypy]
strict = true
python_version = "3.14"

[tool.importlinter]
root_package = "myproject"

[[tool.importlinter.contracts]]
name = "Hexagonal architecture"
type = "layers"
layers = [
  "myproject.adapters",
  "myproject.application",
  "myproject.domain",
]

[[tool.importlinter.contracts]]
name = "Inbound and outbound adapters are independent"
type = "independence"
modules = [
  "myproject.adapters.inbound",
  "myproject.adapters.outbound",
]

[tool.pytest.ini_options]
addopts = "-ra --strict-markers"
testpaths = ["tests"]
markers = [
  "integration: requires real services (PostgreSQL, etc.)",
  "e2e: full flow against the running application",
]

[tool.coverage.run]
source = ["myproject"]
branch = true

[tool.coverage.report]
fail_under = 80
show_missing = true
```

Standard commands (document them in the README or in a `Makefile`/`justfile`):

```bash
uv sync                 # install
uv run ruff check . && uv run ruff format --check .
uv run mypy myproject
uv run lint-imports                       # architecture contracts
uv run <class-layout checker> myproject   # one type per file and member order
uv run pytest tests/unit --cov            # unit tests + coverage (>= 80 %)
uv run pytest tests/integration -m integration
uv run pytest tests/e2e -m e2e
```

## 2. Architecture and project structure

### 2.1 Hexagonal architecture (ports and adapters)

Hexagonal architecture **MUST** be used. The core (domain + application) does not know the outside world; the outside (HTTP, CLI, queues, DB, LLM) is connected through adapters via ports.

```
        ┌──────────── adapters/inbound ────────────┐
        │   FastAPI · Typer (CLI) · workers/queues  │   ← drive the application
        └───────────────────┬──────────────────────┘
                            │ call handlers (commands / queries)
                ┌───────────▼───────────┐
                │      application      │   use cases + ports (Protocol)
                │  ┌─────────────────┐  │
                │  │     domain      │  │   entities, value objects, rules
                │  └─────────────────┘  │
                └───────────┬───────────┘
                            │ depend on ports (Protocol)
        ┌───────────────────▼──────────────────────┐
        │  adapters/outbound                        │   ← are driven by the application
        │  SQLAlchemy · external HTTP · queues · LLM│
        └───────────────────────────────────────────┘
```

**Dependency rule** (verified automatically with `import-linter`, see section 1):

| Layer | May import | MUST NOT import |
|---|---|---|
| `domain` | stdlib only | `application`, `adapters`, FastAPI, SQLAlchemy, transport Pydantic, SDKs |
| `application` | `domain` | `adapters`, frameworks, SDKs |
| `adapters` | `application`, `domain` | other adapters (inbound ↔ outbound) |
| `bootstrap` | everything (composition root) | — |

Structure (flat layout: the package lives at the project root, **without a `src/` folder**; with the `uv` build backend, `module-root = ""` is set in `[tool.uv.build-backend]`):

```
my-project/
├── pyproject.toml
├── uv.lock
├── README.md
├── alembic.ini
├── migrations/                       # Alembic (if the project uses a DB)
├── myproject/
│   ├── __init__.py
│   ├── settings.py                   # Settings (pydantic-settings)
│   ├── bootstrap.py                  # composition root: wires ports ↔ adapters
│   ├── domain/                       # one type per file (see section 3)
│   │   ├── entities/                 # entities and aggregates
│   │   │   └── order_entity.py       #   OrderEntity
│   │   ├── value_objects/            # value objects
│   │   │   └── order_line_value_object.py   #   OrderLineValueObject
│   │   ├── events/                   # domain events
│   │   │   └── order_placed_event.py #   OrderPlacedEvent
│   │   └── errors/                   # domain exceptions
│   │       └── empty_order_error.py  #   EmptyOrderError
│   ├── application/
│   │   ├── commands/                 # one package per use case that changes state
│   │   │   └── place_order/
│   │   │       ├── place_order_command.py    #   PlaceOrderCommand
│   │   │       └── place_order_use_case.py   #   PlaceOrderUseCase
│   │   ├── queries/                  # one package per read use case
│   │   │   └── get_order/
│   │   │       ├── get_order_query.py        #   GetOrderQuery
│   │   │       ├── get_order_use_case.py     #   GetOrderUseCase
│   │   │       └── order_view.py             #   OrderView
│   │   ├── ports/                    # interfaces (Protocol) that the application needs
│   │   │   ├── orders_repository.py  #   OrdersRepository
│   │   │   ├── order_reader.py       #   OrderReader
│   │   │   ├── payment_gateway.py    #   PaymentGateway (external services: payments, email, LLM...)
│   │   │   └── unit_of_work.py       #   UnitOfWork
│   │   └── errors/                   # application exceptions (one type per file)
│   └── adapters/
│       ├── common/                   # code shared by inbound and outbound adapters
│       │   └── json_model.py         #   JsonModel: base of every JSON object (camelCase)
│       ├── inbound/                  # drive the application
│       │   ├── api/                  # FastAPI: one package per version (v1/, v2/…): routers, schemas, dependencies
│       │   ├── cli/                  # Typer
│       │   └── workers/              # queue consumers, scheduled tasks
│       └── outbound/                 # implement the ports
│           ├── persistence/          # SQLAlchemy: models/ (OrderModel), repositories, UnitOfWork
│           ├── messaging/
│           └── llm/ | http/
└── tests/
    ├── unit/                         # domain and handlers, with fakes of the ports
    ├── integration/                  # outbound adapters against real services
    └── e2e/                          # complete flows through the inbound adapters
```

- **Ports:** defined as `typing.Protocol` in `application/ports/`, in the language of the business (`OrdersRepository`, `PaymentGateway`), not of the technology (`PostgresClient`).
- **Inbound adapters** are thin: they translate the input (HTTP, arguments, message) into a command/query, invoke the handler and translate the result or error into the output format. **No business logic.**
- **Outbound adapters** implement the ports and encapsulate the technology. ORM models live here and are **not** the domain entities (they are mapped).
- **Composition root** (`bootstrap.py`): the only place where concrete adapters are instantiated and injected into the handlers. No global containers or *service locators*.
- A project with several entry points (API + worker + CLI) shares the same core; each entry point is a different inbound adapter.
- A **reusable module** (library) has no inbound adapters of its own: its public API is the entry point. The dependency rule still applies (`domain` and `application` with no infrastructure imports) and it only creates the `adapters/` directories it needs.

### 2.2 Use cases: commands and queries

Every use case **MUST** be modeled as a **command** (changes state) or a **query** (reads state), never both (CQS). Each has its message class (`...Command` / `...Query`) and its handler, which is the **use case** and is named `...UseCase`.

| | Command | Query |
|---|---|---|
| Intent | Change the state of the system | Obtain information |
| Name | Imperative verb: `PlaceOrderCommand`, `CancelOrderCommand` | Question: `GetOrderQuery`, `ListOrdersByCustomerQuery` |
| Side effects | Yes | **None** (idempotent, no writes) |
| Return | `None` or the created identifier; no read data | DTO/read model (`OrderView`) |
| Transaction | One per command, managed with Unit of Work | Read-only |
| Data access | Repositories over domain aggregates | May query directly (SQL/projections) without going through the domain |
| Handler | One per command | One per query |

Rules:

- Commands and queries are **immutable**: `@dataclass(frozen=True, slots=True)`, with primitive types or value objects; no logic.
- One handler = one use case (`PlaceOrderUseCase`) = **a single responsibility**. It exposes a single `handle(...)` method.
- Handlers depend **only on ports** (injected via the constructor), never on concrete adapters.
- A command handler does **not** invoke another handler; if it needs to reuse logic, that logic goes to the domain or a domain service. Coordination between use cases is done with domain events.
- Queries do **not** return domain entities; they return read DTOs.
- Validation of shape/types in the inbound adapter (Pydantic); business invariants in the domain.
- Inbound adapters call the handler directly or through a minimal bus (`dispatch(command)`); a bus is not added if an injected handler is enough.

```python
# application/ports/unit_of_work.py
class UnitOfWork(Protocol):
    orders: OrdersRepository

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, *exc: object) -> None: ...
    async def commit(self) -> None: ...


# application/commands/place_order/place_order_command.py
@dataclass(frozen=True, slots=True)
class PlaceOrderCommand:
    customer_id: UUID
    lines: tuple[OrderLineValueObject, ...]


# application/commands/place_order/place_order_use_case.py
class PlaceOrderUseCase:
    def __init__(self, uow: UnitOfWork, payments: PaymentGateway) -> None:
        self._uow = uow
        self._payments = payments

    async def handle(self, command: PlaceOrderCommand) -> UUID:
        async with self._uow:
            order = OrderEntity.place(command.customer_id, command.lines)  # business rules live in the domain
            self._uow.orders.add(order)
            await self._uow.commit()
        return order.id


# application/queries/get_order/get_order_query.py
@dataclass(frozen=True, slots=True)
class GetOrderQuery:
    order_id: UUID


# application/queries/get_order/get_order_use_case.py
class GetOrderUseCase:
    def __init__(self, reader: OrderReader) -> None:   # read port
        self._reader = reader

    async def handle(self, query: GetOrderQuery) -> OrderView:
        return await self._reader.get(query.order_id)


# adapters/inbound/api/v1/orders_router.py  (thin adapter; router with prefix="/api/v1")
@router.post("/orders", status_code=201)       # POST /api/v1/orders
async def place_order(body: PlaceOrderRequest, use_case: PlaceOrderUseCaseDep) -> PlaceOrderResponse:
    order_id = await use_case.handle(body.to_command())
    return PlaceOrderResponse(id=order_id)
```

### 2.3 SOLID principles

SOLID **MUST** be followed; it is verified in the PR review. How it is applied here:

- **S — Single responsibility:** one handler per use case, one adapter per technology, one module per concept. If a class needs "and" to be described, it is split.
- **O — Open/closed:** behavior is added with new adapters, handlers or strategies, without modifying the core. Switching from PostgreSQL to another store or from one LLM provider to another means writing a new adapter.
- **L — Liskov substitution:** every implementation of a port is interchangeable with another (including the in-memory *fake* of the tests) without breaking the contract: same preconditions, postconditions and exceptions. Contract tests run against all the implementations.
- **I — Interface segregation:** small, specific ports (`OrderReader` ≠ `OrdersRepository`), designed from the consumer's point of view. No "god" interfaces.
- **D — Dependency inversion:** the core depends on abstractions (`Protocol`) that it defines itself; adapters depend on the core, never the other way round. Dependencies injected via the constructor.

Forbidden anti-patterns: handlers with `if type == ...` that grow with each variant (use polymorphism/strategy), imports of adapters from `application`/`domain`, singletons or global state, inheritance to reuse code instead of composition.

## 3. Code style

- **PEP 8** (style) and **PEP 257** (docstrings) **MUST** be followed. This is verified with ruff (`E`, `W`, `N`, `D`) in pre-commit and CI; a rule **MUST NOT** be disabled with `# noqa` without a comment justifying the exception. Formatting is decided by `ruff format`, it is not discussed in the review.
- Names (PEP 8): `snake_case` functions/variables, `PascalCase` classes, `UPPER_CASE` constants. Descriptive names, **in English** (see "Language: everything in English" below).
- The type of all public parameters and return values **MUST** be annotated. Use modern syntax: `list[str]`, `X | None`, `type` aliases. Avoid `Any`; if unavoidable, comment why.
- Prefer `dataclass(frozen=True, slots=True)` or Pydantic models over loose dictionaries or tuples.
- Prefer `pathlib` to `os.path`, f-strings to `format`, `enum` to magic strings.
- Small functions, one responsibility; avoid deep inheritance, prefer composition.
- Docstrings (Google style, **in English**) on the public API: what it does, args, errors it raises. Do not comment the obvious; comment the *why*.
- There **MUST NOT** be bare `except:` or `except Exception: pass`. Catch specific exceptions and log or propagate.
- Mutable default arguments (`def f(x=[])`) **MUST NOT** be used.
- Absolute imports, sorted by ruff (`I`). No `import *`.

### Language: everything in English

Everything that is part of the code and the technical artifacts of the project **MUST** be written in **English**:

- **Source code:** identifiers (variables, functions, classes, modules, constants, tables, columns, JSON fields, environment variables), with ASCII characters only, no accents or `ñ`.
- **Comments and *docstrings***: in English; they explain the *why*, they do not repeat the code.
- **Exception** and **logging** messages: in English, clear and aimed at whoever operates or debugs the system (`raise EmptyOrderError("An order must contain at least one line")`).
- **Tests:** names, assertion messages and example data.
- **API responses** (including `title` and `detail` of the RFC 9457 errors), messaging messages and exchange files between systems.
- **Project configuration and documentation:** comments in `pyproject.toml` and `.env.example`, `README`, `docs/` and ADRs.
- **Commits and PRs:** according to the branching guide.
- A single variant of English throughout the project (American by default).
- A domain concept with no reasonable translation (e.g. a local legal or tax term) keeps its original name transcribed to ASCII and is explained in `docs/glossary.md` (documentation guide).
- **Exception:** the texts that a console application presents to people (interactive questions, help, human-readable results, errors shown to the user) are **Spanish by default with English support**: the code obtains them from text catalogs (`es` and `en`) with a standard internationalization library, with the same selection and fallback rules as the frontend (React guide, section 7), and never shows the message of an exception as is. A console application that does not interact with people is entirely in English.
- **Verification:** ASCII identifiers are checked with ruff (e.g. `PLC2401`) and a spell checker for English (e.g. `codespell`) **SHOULD** run in CI over code and documentation.

### JSON: always camelCase

**General rule: every object in JSON format that the application produces or consumes uses camelCase** in its field names (it is the convention of the JSON/JavaScript standard), while Python code remains in `snake_case` (PEP 8). It applies to:

- API request and response bodies, **including RFC 9457 errors** (section 9).
- Messaging messages in JSON format: payload **and** own headers (section 10).
- Structured logs in JSON, e.g. `correlationId`, `requestId` (section 4).
- Structured outputs requested from an LLM and any other own JSON file or document (section 11), including the `jsonb` columns that persist application objects (e.g. the *outbox*).

**Exceptions:** JSON whose schema is imposed by a third party keeps its names (OpenAPI, JSON Schema, `package.json`, the API of an external provider). When an external system is integrated, the outbound adapter translates between its names and the project's own; camelCase does not propagate to `domain` or `application`.

**Single implementation:** every JSON object is modeled with a Pydantic model that inherits from `JsonModel`, in `adapters/common/json_model.py` (shared by inbound and outbound adapters, which cannot import each other):

```python
# adapters/common/json_model.py
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class JsonModel(BaseModel):
    """Base of every JSON object: camelCase and unknown fields ignored."""

    model_config = ConfigDict(
        alias_generator=to_camel,   # customer_id <-> customerId
        populate_by_name=False,     # input only accepts camelCase
        extra="ignore",             # only matching fields are mapped
        from_attributes=True,
    )
```

- Serialization is always **by alias** (`model_dump(mode="json", by_alias=True)` / `model_dump_json(by_alias=True)`); JSON **MUST NOT** be built by hand with dictionaries of `snake_case` keys.
- When deserializing, only matching fields are mapped; unknown ones are ignored, and a `snake_case` field is not accepted as an alias.
- **Forbidden** to define aliases by hand field by field (`Field(alias="customerId")`) except for a name that the generator cannot produce; in that case the reason is documented.
- JSON models are DTOs of the adapters; `domain` and `application` do not inherit from `JsonModel`.

### Naming of classes and files: suffix by role

**The name of every type ends with the suffix of its role**, and the file is named the same in `snake_case` (`OrdersRepository` → `orders_repository.py`). The name starts with what the type represents or does, and ends with what it is.

| Role | Suffix | Example (class → file) |
|---|---|---|
| Use case (handler of a command or query) | `UseCase` | `PlaceOrderUseCase` → `place_order_use_case.py` |
| Command | `Command` | `PlaceOrderCommand` → `place_order_command.py` |
| Query | `Query` | `GetOrderQuery` → `get_order_query.py` |
| Read DTO (result of a query) | `View` | `OrderView` → `order_view.py` |
| Entity / aggregate | `Entity` | `OrderEntity` → `order_entity.py` |
| Value object | `ValueObject` | `MoneyValueObject` → `money_value_object.py` |
| Domain event | `Event` | `OrderPlacedEvent` |
| Exception | `Error` | `EmptyOrderError` |
| Repository (port and adapters) | `Repository` | `OrdersRepository`, `SqlAlchemyOrdersRepository` |
| Service | `Service` | `CustomersService` |
| Model (persistence/ORM; or base model) | `Model` | `OrderModel`, `JsonModel` |
| Gateway to an external system | `Gateway` | `PaymentGateway`, `TextGeneratorGateway` |
| Read port | `Reader` | `OrderReader` |
| Unit of work | `UnitOfWork` | `UnitOfWork`, `SqlAlchemyUnitOfWork` |
| Message publisher | `Publisher` | `MessagePublisher` |
| Messaging message | `Message` | `OrderPlacedMessage` |
| API request / response schema | `Request` / `Response` | `PlaceOrderRequest`, `PlaceOrderResponse` |
| Configuration | `Settings` | `Settings` |

- **Adapters** that implement a port carry the same suffix, preceded by the technology: `SqlAlchemyOrdersRepository`, `InMemoryOrdersRepository`.
- **Directories by role:** `domain/entities/`, `domain/value_objects/`, `domain/events/`, `domain/errors/`, `application/commands/`, `application/queries/`, `application/ports/` and `adapters/outbound/persistence/models/`. A type lives in the directory of its role.
- **Exceptions:** the names imposed by a standard (`ProblemDetails` and `ProblemFieldError`, from RFC 9457). A type that fits no role is justified in the PR; if the role recurs, a new version of the guide is proposed to add it to this table.
- It is partly verified with the checker (`CLS005`, section "Organization of files and classes"): the suffix must correspond to the directory of the role.

### Naming of services and repositories

**Services and repositories are named in the plural**: the class, the port's `Protocol` and the file carry the name of the resource they manage **in the plural**, followed by the role suffix.

| Role | Port / class | File |
|---|---|---|
| Repository (port) | `OrdersRepository` | `orders_repository.py` |
| Repository (adapter) | `SqlAlchemyOrdersRepository`, `InMemoryOrdersRepository` | `sqlalchemy_orders_repository.py`, `in_memory_orders_repository.py` |
| Service (application or domain) | `CustomersService`, `PricingPoliciesService` | `customers_service.py`, `pricing_policies_service.py` |

- Incorrect: `OrderRepository`, `CustomerService`. Correct: `OrdersRepository`, `CustomersService`.
- The plural rule applies **only** to services and repositories. Entities and value objects are singular (`OrderEntity`, `MoneyValueObject`); commands, queries and use cases name the action (`PlaceOrderCommand`, `GetOrderUseCase`); gateways, readers and other ports keep the name of the collaborator (`PaymentGateway`, `OrderReader`).
- If the resource name is uncountable or already plural (`Inventory`, `Metrics`), it is left as is (`InventoryRepository`, `MetricsService`).
- Variables and attributes that reference a repository are also named in the plural (`orders`, `customers`).

### Organization of files and classes

**One type per file.** A single type (class, `Protocol`, `Enum`, dataclass, Pydantic model, exception) **MUST** be defined per file, and the file is named like the type in `snake_case` (`OrdersRepository` → `orders_repository.py`). Rules:

- A file may also contain constants, type aliases and private module helper functions, but **not** a second type, not even a private one or one nested in another module (nested classes are not used for this either).
- Related types are grouped in a **package** (directory), not in a module. Example: a use case is a package with `place_order_command.py`, `place_order_use_case.py` and, for a query, `order_view.py`.
- Functions with no associated type (utilities, routers) may be grouped in modules cohesive by topic.
- `__init__.py` files only re-export; they do not define types.

**Order of the content of a class.** This order **MUST** be followed, from top to bottom:

1. **Special methods**: `__init__` **always first**; the rest (`__aenter__`, `__eq__`, `__repr__`…) in alphabetical order after it.
2. **Properties** (`@property`, with its `@x.setter`/`@x.deleter` right after the getter).
3. **Methods** (instance, `@classmethod`, `@staticmethod`, abstract).

Within **each group**:

- **Public** first and then the rest (non-public), each block in **alphabetical order** by name.
- Visibility by prefix: public (`name`), protected (`_name`) and private (`__name`). After public comes protected and, last, private, each one in alphabetical order.
- Alphabetical order applies to the name as is, ignoring leading underscores and the kind of method (a `@classmethod` or `@staticmethod` is ordered among the other methods by its name).
- Special methods are always public (name `__x__`). `__init__` goes **always first**, and the others are ordered alphabetically after it: `__init__`, `__aenter__`, `__aexit__`, `__eq__`, `__repr__`…

Reasoned exceptions:

- **Class fields and attributes** (fields of a `dataclass`/`BaseModel`, class constants, members of an `Enum`, attributes of a `Protocol`) are declared **before** the group of special methods and keep their logical order, not alphabetical: in a `dataclass` the order of the fields defines the signature and default values must go last.
- An `@overload` goes immediately before the implementation it overloads.

```python
class OrdersService:
    """Ordering example: fields, special methods, properties and methods."""

    default_currency = "EUR"                           # fields / class attributes

    def __init__(self, repo: OrdersRepository) -> None: ...   # 1. special methods: __init__ first
    def __eq__(self, other: object) -> bool: ...             #    then the rest alphabetically
    def __repr__(self) -> str: ...

    @property
    def currency(self) -> str: ...                     # 2. properties: public first
    @property
    def name(self) -> str: ...
    @property
    def _cache_key(self) -> str: ...                   #    then the non-public ones

    def cancel(self, order_id: UUID) -> None: ...      # 3. methods: public first, alphabetical
    def place(self, order: OrderEntity) -> UUID: ...
    def _audit(self, order: OrderEntity) -> None: ...        #    then protected
    def __validate(self, order: OrderEntity) -> None: ...    #    and private last
```

**Automatic verification:** neither ruff nor mypy check the order of members or the number of types per file, so a dedicated *class-layout checker* (standard library only) is used, and it **MUST** run in pre-commit and CI:

```bash
uv run <class-layout checker> myproject
```

| Code | Rule |
|---|---|
| `CLS001` | More than one type in the file (or a type in `__init__.py`) |
| `CLS002` | Groups out of order (fields → special → properties → methods) |
| `CLS003` | Order within the group: public first, then protected and private; alphabetical |
| `CLS004` | `__init__` is not the first special method |
| `CLS005` | The class suffix does not correspond to the directory of its role (`entities/` → `Entity`, `commands/` → `Command`/`UseCase`, `queries/` → `Query`/`UseCase`/`View`, `ports/` → `Repository`/`Gateway`/`Reader`/`UnitOfWork`/`Publisher`, etc.) |

- It applies to the application package (`myproject/`); tests are left out (grouping test cases in classes is common).
- One-off, justified exception: `# nolayout: CLS003 - reason` on the line of the class or function. Exceptions are reviewed in the PR.
- `@overload`s are not ordered separately: they go with their implementation; `@x.setter`/`@x.deleter` go with their getter.
- The checker has its own tests and complies with the rules it enforces.

## 4. Errors and logging

- Define an own exception hierarchy per project (`class AppError(Exception)`) and translate it at the boundary (HTTP status, exit code).
- Use `raise ... from err` to preserve the cause.
- Logging with the `logging` module (or `structlog`), never `print` outside the CLI.
  - `logger = logging.getLogger(__name__)` per module.
  - Structured logs (key=value/JSON) in services; include correlation/request id. If the log is JSON, its keys are in **camelCase** (`correlationId`, `requestId`; see "JSON: always camelCase" in section 3), e.g. with a `structlog` processor that converts the keys.
  - Secrets, tokens or personal data **MUST NOT** be logged.

## 5. Configuration and secrets

### Loading configuration

- All configuration **MUST** be loaded **at application startup**, from **environment variables**, with `pydantic-settings`, and validated at that moment (fail fast if a variable is missing or invalid).
- Environment variables may come from the real environment (container, orchestrator, CI, secrets manager) or, in local development, from a **`.env`** file, loaded by `pydantic-settings` (`SettingsConfigDict(env_file=".env")`). The real environment takes priority over the file.
- A single `Settings` object, created in the composition root (`bootstrap.py`) and **injected** into whoever needs it. `os.environ[...]` **MUST NOT** be read nor `Settings()` instantiated in a scattered way; `domain` and `application` do not know `Settings`, they receive only the values they need.
- Configuration is immutable after startup (`frozen=True`); it is not hot-reloaded.
- Secrets are declared as `SecretStr` so that they do not appear in `repr`, logs or traces.
- Variables with a per-application prefix (`APP_`) and names in `UPPER_SNAKE_CASE`; each variable with a type, a default value only if safe, and a description.
- In production it **MUST NOT** depend on a `.env` file: variables are injected from the platform.

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="APP_", env_file=".env", frozen=True, extra="ignore",
    )

    database_url: SecretStr
    rabbitmq_url: SecretStr | None = None
    log_level: str = "INFO"
```

### `.env` files and secrets

- No secret and no `.env` file **MUST** be committed. All `.env*` go in `.gitignore`, **except** `.env.example`.
- A committed **`.env.example`** is kept with **all** the variables, with fictitious or empty values (never real ones) and one comment per variable (in English). It is the documentation of the configuration and must be updated in the same PR that adds a variable.
- A unit test checks that every field of `Settings` appears in `.env.example`.

### Agents (AI): reading `.env` is forbidden

`.env` files may contain secrets. **AI agents (Claude Code or others) MUST NOT read, display, copy, edit or index `.env` files** (`.env`, `.env.local`, `.env.production`, etc.), nor their variants in any subdirectory. This rule applies even if the user does not explicitly remember it.

- Agents **may** read and edit **`.env.example`**, which contains no secrets.
- To find out which variables exist, the agent consults `.env.example` or the `Settings` class, not the `.env`.
- If an agent needs a value to diagnose a failure, it must ask the developer for it (without the secret) or work with test values; never read the file.
- If a secret has been exposed (pasted in a chat, log or commit), it is considered **compromised**: it must be rotated immediately.
- Tests do not read the real `.env`: they use variables defined in the test itself (`monkeypatch.setenv`) or a `.env.test` with fictitious values only.

**Technical enforcement of the prohibition** (the guide is not enough; it must be enforced in the tool). In Claude Code two layers are used, both committed to the repository:

1. **`deny` rules** in `.claude/settings.json` for the usual names (`.env`, `.env.local`, `.env.development`, `.env.test`, `.env.staging`, `.env.production`, `.envrc`), with `Read(**/.env)` and `Edit(**/.env)`.
2. **`PreToolUse` hook** (standard library only) that covers the rest: it blocks any call to `Read`, `Edit`, `Write`, `NotebookEdit`, `Glob`, `Grep`, `Bash` or `PowerShell` whose path or command argument references an environment file (`.env`, `.env.<any-suffix>`, `prod.env`, `.envrc`, wildcards such as `*.env*`, `--env-file=.env`, `source .env`…).

```json
{
  "permissions": {
    "deny": ["Read(**/.env)", "Read(**/.env.local)", "Edit(**/.env)", "…"]
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Read|Edit|Write|NotebookEdit|Glob|Grep|Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "python \"$CLAUDE_PROJECT_DIR/<environment-files hook>\""
          }
        ]
      }
    ]
  }
}
```

  - **Example files remain allowed.** A `deny` rule always wins over an `allow`, so broad patterns such as `.env.*` are **not** used in `deny` (they would block `.env.example`). That is why the `deny` rules list specific names and the hook decides by name: it allows the suffixes `.example`, `.sample`, `.template` and `.dist`, and blocks the rest.
  - The hook returns *exit code* 2 with a message telling the agent to consult `.env.example` or `Settings`.
  - **Limitations:** the hook analyzes the arguments of the call, not the content. It does not detect indirect access (`cat $(ls -a | grep env)`, a script that reads the file, recursive `Grep` over a directory that contains it). That is why the rule of the guide remains binding, `.env` files must be in `.gitignore` and agents are not run with permissions that skip the checks.
  - It requires `python` in the `PATH` (on Windows, `python3` may be the Microsoft Store stub).
  - Other agents or IDEs: use their equivalent exclusion mechanism (for example, an ignore file) and verify that `.env*` is excluded from the context.
  - For greater safety, in development the `.env` file can be avoided by using a secrets manager or variables in the process environment.

## 6. Testing

Tests are **mandatory**: no code is accepted without tests that cover it. `pytest` is used at all levels.

| Level | Directory | What it validates | Coverage | When it runs |
|---|---|---|---|---|
| Unit | `tests/unit` | Isolated logic, no network/DB | **≥ 80 %** (blocking) | On **every commit** (pre-commit) and in CI |
| Integration | `tests/integration` | Adapters with real services (PostgreSQL, queues) | — | On **every PR to `main` or `release/*`** |
| E2E | `tests/e2e` | Complete flows via API/CLI | — | On **every PR to `main` or `release/*`** |

- The commit/CI **MUST** fail if the unit tests fail or coverage drops below 80 % (`fail_under = 80`, with `branch = true`).
- Pre-commit hook (local, unit tests only so that it is fast):

```yaml
repos:
  - repo: local
    hooks:
      - id: class-layout
        name: one type per file and member order
        entry: uv run <class-layout checker>
        language: system
        types: [python]
        files: ^myproject/
      - id: unit-tests
        name: pytest unit + coverage
        entry: uv run pytest tests/unit --cov
        language: system
        pass_filenames: false
        always_run: true
```

- One test per behavior; fixed bugs carry a regression test.
- AAA structure (arrange / act / assert). One concept per test, names that describe the behavior: `test_rejects_order_without_lines`.
- Unit tests exercise the **domain** and the **handlers** of commands/queries using in-memory *fakes* of the ports (repository, `UnitOfWork`, gateways); a command test verifies the resulting state, a query test verifies that there are no side effects.
- The *fakes* and the real adapters of the same port pass the same battery of **contract tests** (guarantees Liskov).
- Unit tests are fast (ms) and with no network/DB. Integration with real PostgreSQL in a container (`testcontainers`), **not** SQLite as a substitute; marked with `@pytest.mark.integration`. E2E with `@pytest.mark.e2e`.
- Use fixtures and `pytest.mark.parametrize`; avoid excessive mocks: prefer simple fakes of the adapters' `Protocol`s.
- Mock only at the boundaries (external HTTP, clock, LLM), not the own logic.
- 80 % is a minimum, not a target: do not write empty tests to reach it; code excluded from coverage (`# pragma: no cover`) must be justified in the PR.
- Async: `pytest-asyncio` or `anyio`; no real `sleep` in tests.

## 7. Concurrency and performance

- Concurrent I/O → `asyncio`; CPU-intensive → `ProcessPoolExecutor`/separate process. Do not mix blocking into the event loop (`requests`, `time.sleep`): use `httpx.AsyncClient`, `asyncio.sleep`.
- Use `asyncio.TaskGroup` and `asyncio.timeout` to structure tasks; all external calls with an explicit timeout.
- Measure before optimizing (`cProfile`, `py-spy`).
- Generators/iterators for large data; avoid loading everything into memory.

## 8. Security

- Validate all external input with Pydantic.
- Parameterized queries / ORM; never build SQL with f-strings.
- `eval`, `exec`, `pickle` on untrusted data, or `subprocess` with `shell=True` and user input **MUST NOT** be used.
- Dependencies: periodic `uv lock --upgrade`, audit with `pip-audit` in CI. Ruff with `S` rules (bandit).
- Principle of least privilege in credentials and permissions.

## 9. APIs / backend

### FastAPI (mandatory for APIs)
- FastAPI is an **inbound adapter** (`adapters/inbound/api/`): endpoints build a command/query and call its handler; no business logic or direct DB access. Handlers are injected with `Depends` from the composition root.
- `POST/PUT/PATCH/DELETE` → commands; `GET` → queries.
- Input/output schemas with Pydantic v2 separate from the persistence models; `response_model` always declared.
- Dependencies with `Depends` (DB session, user, settings); no global state.
- `async` endpoints only if everything they call is async; otherwise `def` (they run in a threadpool).
- Errors in RFC 9457 format in camelCase (see "Error responses") and `lifespan` for startup/shutdown resources.
- OpenAPI as the contract.

#### Endpoint paths

This rule **MUST** be followed in **all** endpoints:

```
/api/v<version>/<path>
```

- `<version>` is a major-version integer, with no zeros or dot: `v1`, `v2`. Example: `GET /api/v1/orders/{order_id}`.
- `<path>` identifies the resource. Recommended: plural nouns, lowercase and *kebab-case* (`/api/v1/purchase-orders`), consistent with the plural naming of services and repositories; the action is expressed by the HTTP method, not by the path.
- **A new version is only created for incompatible changes** (removing or renaming fields, changing semantics). Compatible changes (adding optional fields or endpoints) are made in the current version. The previous version is maintained during an announced deprecation period (`Deprecation`/`Sunset` header).
- **Implementation:** one `APIRouter` per version with `prefix="/api/v1"`, in its own package (`adapters/inbound/api/v1/`), registered in the application in the composition root. The Pydantic schemas of each version live in its package, so that versions evolve independently over the same commands and queries.
- Operational endpoints and documentation also follow the rule: healthchecks at `/api/v1/healthz` and `/api/v1/readyz`, and OpenAPI at `/api/v1/openapi.json` (setting `openapi_url`, `docs_url` and `redoc_url`, or one sub-application per version).
- **Mandatory test** (unit, over `app.routes`): all the routes of the application match the regular expression `^/api/v[1-9][0-9]*/[a-z0-9{}_/-]+$`. This way a route that breaks the rule breaks the build.

```python
def test_all_routes_follow_the_api_path_convention(app: FastAPI) -> None:
    pattern = re.compile(r"^/api/v[1-9][0-9]*/[a-z0-9{}_/-]+$")
    paths = [route.path for route in app.routes if isinstance(route, APIRoute)]
    assert [p for p in paths if not pattern.fullmatch(p)] == []
```

#### Serialization and deserialization (camelCase)

**camelCase** **MUST** be used in the JSON of the API, both in what is exposed and in what is received, while Python code remains in `snake_case` (PEP 8).

- **Output:** returned objects are serialized in camelCase (`customer_id` → `customerId`).
- **Input:** received objects are deserialized **from camelCase**. Only the fields that match the schema are mapped: **unknown fields are ignored** (they neither raise an error nor are stored). A `snake_case` field (`customer_id`) is **not** accepted as an alias: it is treated as unknown, and if the field is required the request fails with `422`.
- All request and response schemas of the API inherit from `JsonModel` (see the general rule in section 3):

```python
# adapters/inbound/api/v1/place_order_request.py
class PlaceOrderRequest(JsonModel):
    customer_id: UUID               # JSON: "customerId"
    shipping_address: str           # JSON: "shippingAddress"
```

- FastAPI serializes by alias by default: `response_model_by_alias=False` **MUST NOT** be set, nor `model_dump()` returned (without `by_alias=True`) nor hand-built dictionaries; the schema is returned and FastAPI serializes it.
- The API schemas are **adapter DTOs**: they live in `adapters/inbound/api/` and are converted to commands/queries (`to_command()`) and from read DTOs. `domain` and `application` know nothing of camelCase nor inherit from `JsonModel`.
- Scope: JSON request and response bodies (including errors, see below) and the Pydantic models of query parameters (`Query()`), which also inherit from `JsonModel`.
- The conversion of acronyms is decided by `to_camel` (`user_id` → `userId`, `http_status` → `httpStatus`); Python field names are written in normal `snake_case`, without thinking about the JSON.
- OpenAPI reflects the camelCase names, so it serves as a contract for clients.

**Mandatory tests** (unit, over the schemas and with `TestClient`):

```python
def test_request_is_deserialized_from_camel_case_and_ignores_unknown_fields() -> None:
    request = PlaceOrderRequest.model_validate(
        {"customerId": str(CUSTOMER_ID), "shippingAddress": "1 Main Street", "unexpected": 1}
    )
    assert request.customer_id == CUSTOMER_ID
    assert not hasattr(request, "unexpected")


def test_snake_case_input_is_not_mapped() -> None:
    with pytest.raises(ValidationError):
        PlaceOrderRequest.model_validate(
            {"customer_id": str(CUSTOMER_ID), "shipping_address": "1 Main Street"}
        )


def test_response_is_serialized_in_camel_case(client: TestClient) -> None:
    body = client.get(f"/api/v1/orders/{ORDER_ID}").json()
    assert "customerId" in body
    assert "customer_id" not in body
```

#### Error responses (RFC 9457 in camelCase)

**Every error response** (4xx and 5xx) **MUST** be returned in the **Problem Details format of [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)** (which replaces RFC 7807), with `Content-Type: application/problem+json` and field names in camelCase. The standard members (`type`, `title`, `status`, `detail`, `instance`) are already valid camelCase; so are the own extensions.

```json
{
  "type": "https://errors.example.com/orders/empty-order",
  "title": "The order has no lines",
  "status": 422,
  "detail": "An order must contain at least one line.",
  "instance": "/api/v1/orders",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "errors": [
    { "field": "lines", "message": "Must contain at least one item." }
  ]
}
```

- **Models** (one type per file, in `adapters/inbound/api/`, inheriting from `JsonModel`): `ProblemDetails` and `ProblemFieldError`. Own extension fields: `trace_id` (→ `traceId`) and `errors` (validation errors per field).
- **Standard members:**
  - `type`: stable, documented URI that identifies the **class** of error (one per domain/application exception type). If none is defined, `about:blank`, and then `title` is the standard text of the HTTP status.
  - `title`: brief summary, the same for all occurrences of that `type`.
  - `status`: must match the actual HTTP status of the response.
  - `detail`: explanation of **this** occurrence, client-oriented.
  - `instance`: identifies the occurrence (the request path or a `urn:uuid:`).
- **Translation at the boundary:** exception handlers registered in the composition root convert each exception into `ProblemDetails`:
  - Own exceptions (`AppError` and subclasses) → status and `type` through an explicit table (not scattered `if`s); e.g. not found → 404, business rule violated → 422, conflict → 409.
  - FastAPI's `RequestValidationError` → 422 with `errors`, with the field names **in camelCase** as the client sends them.
  - `HTTPException` and 404/405 of routes → `ProblemDetails`.
  - Any unhandled exception → generic 500, `detail` with no internal information, and the real error **only** in logs.
- **Security:** the following **MUST NOT** be exposed in `detail`, `errors` or extensions: stack traces, SQL queries, file paths, table names, secrets or personal data. `traceId` correlates with the logs.
- Endpoints declare their error responses in OpenAPI (`responses={404: {"model": ProblemDetails, "content": {"application/problem+json": {}}}}`), so that the contract includes the errors.
- Successful responses (2xx) do **not** use this format; they return their resource schema in camelCase.

**Mandatory tests** (unit with `TestClient`):

```python
def test_domain_error_is_returned_as_problem_details(client: TestClient) -> None:
    response = client.post("/api/v1/orders", json={"customerId": str(CUSTOMER_ID), "lines": []})

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["status"] == 422
    assert {"type", "title", "status", "detail", "instance"} <= body.keys()
    assert all(re.fullmatch(r"[a-z][A-Za-z0-9]*", key) for key in body)  # camelCase


def test_unhandled_exception_does_not_leak_internals(client_raising: TestClient) -> None:
    response = client_raising.get("/api/v1/orders/boom")

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/problem+json")
    assert "Traceback" not in response.text
```

### Persistence (SQLAlchemy + Alembic + PostgreSQL)
- **PostgreSQL** is the preferred engine; any other requires justification (project ADR).
- **SQLAlchemy 2.x** with modern style: `DeclarativeBase`, `Mapped[...]`/`mapped_column`, `select()`; no legacy `Query` API.
- **Single driver: `asyncpg`** (URL `postgresql+asyncpg://...`). No other driver (`psycopg`, `psycopg2`, `aiopg`) **MUST** be used in the project, not even for migrations or scripts.
- Always asynchronous access: `AsyncEngine` / `async_sessionmaker` / `AsyncSession`, with `create_async_engine` created only once in the composition root and closed (`await engine.dispose()`) on shutdown.
- Connection pool explicitly sized (`pool_size`, `max_overflow`, `pool_pre_ping=True`).
- With PgBouncer in *transaction* mode the asyncpg *prepared statements* cache must be disabled (`connect_args={"statement_cache_size": 0}`).
- `AsyncSession` does no implicit *lazy loading*: load relationships with `selectinload`/`joinedload` (see below).
- One session per unit of work (normally, per request), created by the `UnitOfWork` from the composition root (or injected with `Depends`) and closed when finished; sessions **MUST NOT** be shared between tasks nor global sessions used.
- Explicit transactions, managed by the `UnitOfWork` (`async with session.begin()` inside the adapter), not scattered across endpoints or repositories.
- Avoid N+1: explicit `selectinload`/`joinedload`; configure `lazy="raise"` on relationships to detect them in tests.
- SQLAlchemy is an **outbound adapter** (`adapters/outbound/persistence/`): it implements the repository, read (`Reader`) and `UnitOfWork` ports. No SQLAlchemy import in `domain` or `application`.
- One repository per aggregate for commands; the `Reader`s of queries may use SQL/direct projections and return DTOs.
- ORM models are not the domain entities nor are they exposed in the API: they are mapped to entities (commands) or to DTOs/Pydantic schemas (queries).
- Constraint/index naming convention defined in `MetaData(naming_convention=...)` so that migrations are deterministic.

**Alembic (migrations)**
- Initialize with the asynchronous template (`alembic init -t async migrations`): `env.py` uses `async_engine_from_config` with `asyncpg`, so a second synchronous driver is not needed.
- Every schema change **MUST** be versioned as a migration; `Base.metadata.create_all()` is forbidden outside tests.
- Migrations generated with `alembic revision --autogenerate`, **reviewed by hand** before committing.
- One migration per logical change, with working `upgrade` and `downgrade`; do not edit migrations already applied in any environment.
- Backward-compatible changes (expand/contract): add before removing, to allow deployments without downtime.
- Separate schema and data migrations; data migrations must be idempotent.
- CI verifies a single *head* (`alembic heads`), that `upgrade head` applies on an empty DB and that there are no pending differences (`alembic check`).
- Integration tests create the DB with `alembic upgrade head`, not with `create_all`.

## 10. Console (CLI) and workers

Both are **inbound adapters** (`adapters/inbound/cli/` and `adapters/inbound/workers/`) that reuse the same handlers as the API.

- Each CLI subcommand / each message type of a worker is translated into a command or query and calls its handler; no business logic in the adapter.
- Workers/consumers: **idempotent** handlers (messages may arrive duplicated), retries with backoff, *dead-letter queue* for permanent failures, and acknowledgment (`ack`) of the message only after completing the command.
- Graceful shutdown on `SIGTERM`: finish the message in progress before exiting.
- Every reusable script is a package with an entry point in `[project.scripts]`, not a loose `.py`.
- CLI with `typer` (or `argparse` if there are no dependencies): useful `--help`, subcommands, argument validation.
- Code in `main()` with `if __name__ == "__main__":`; argument parsing is kept separate from the logic, which lives in the handlers.
- Exit codes: `0` success, non-`0` error; error messages to `stderr`.
- **Idempotent** scripts with `--dry-run` when they modify data or systems.
- Exception: one-off single-file utilities (maintenance, data migrations) may use inline metadata (PEP 723) and `uv run script.py`; if they grow or are reused, they become an inbound adapter.

### Messaging (RabbitMQ)

A broker is only introduced **if necessary** (asynchronous processing, decoupling services, load peaks); it is not added by default. When needed, **the broker is RabbitMQ**: no other (Kafka, SQS, Redis Streams…) is used without a project ADR that justifies it.

- **Library:** `aio-pika` (asynchronous AMQP 0-9-1 client), using `connect_robust` for automatic reconnection. It is the **only library allowed** for RabbitMQ, like `asyncpg` for PostgreSQL: `pika`, `aiormq` directly, `kombu`/Celery or `FastStream` **MUST NOT** be used.
- **Hexagonal:**
  - Publish: `MessagePublisher` port (`Protocol`) in `application/ports/`, implemented by an outbound adapter in `adapters/outbound/messaging/`.
  - Consume: inbound adapter in `adapters/inbound/workers/` that deserializes the message, translates it into a command and calls its handler.
  - `domain` and `application` do not import `aio-pika`.
- **Topology:** declared in code and versioned (exchanges, queues, bindings) in a single module of the adapter; `durable` exchanges and queues. Naming convention: `<context>.<event>` for routing keys and `<service>.<use_case>` for queues.
- **Messages:**
  - Versioned contract with Pydantic models that inherit from `JsonModel` (`schemaVersion`), JSON as the format, `persistent` messages.
  - **All JSON of a message is in camelCase** (general rule of section 3): the payload fields and the own headers. It is serialized with `model_dump_json(by_alias=True)` and deserialized with the same model, so that only matching fields are mapped and unknown ones are ignored (it allows producers to add fields without breaking consumers). The names of exchanges, queues and routing keys are not JSON and follow their own convention.
  - Mandatory headers: `messageId` (UUID), `correlationId`, `timestamp`, `type` and `schemaVersion`.
  - Events in the past tense (`OrderPlacedMessage`), commands in the imperative (`SendInvoiceMessage`). A message does not carry domain entities or ORM models.
- **Reliability:**
  - **Publishing:** *publisher confirms* enabled; a publication that must be atomic with a DB change uses the **Outbox** pattern (the message is written to a table in the same transaction and a process publishes it), never "commit and then publish".
  - **Consuming:** manual `ack` after completing the command; *at-least-once* delivery, therefore **idempotent** handlers (deduplicate by `messageId`).
  - **Errors:** `nack` without *requeue* for permanent failures, sending them to a **dead-letter exchange/queue**; retries of transient failures with backoff (retry queues with TTL), with an attempt limit. No infinite redelivery loops.
  - `prefetch_count` explicitly configured to control concurrency per consumer.
  - Graceful shutdown: stop consuming, finish the message in progress, `ack` and close the connection.
- **Security and operation:** credentials via environment variables (`Settings`), TLS (`amqps://`) outside local, *vhost* and user per service with minimum permissions. Metrics and alerts on queue depth, messages in the DLQ and active consumers.
- **Tests:**
  - Unit: in-memory *fake* of `MessagePublisher`; `aio-pika` is not used in unit tests.
  - Integration: real RabbitMQ in a container (`testcontainers`) for the publishing and consuming adapters, including retries and DLQ.
  - E2E: complete flow publish → consume → observable effect.

## 11. Agents and AI (LLM)

### Design
- Isolate the LLM provider behind a port (`Protocol`, e.g. `TextGeneratorGateway`) in `application/ports/`, implemented by an outbound adapter in `adapters/outbound/llm/`; neither `domain` nor `application` import the SDK. Switching provider or model means writing another adapter (O/D of SOLID).
- Agent capabilities (summarize, classify, extract) are exposed as commands/queries like any other use case.
- Fix model, temperature and limits in configuration, not hardcoded. Consult the provider's current documentation for model IDs and parameters.
- Prompts as versioned artifacts (files/templates), not strings buried in the logic. Separate fixed instructions from variable data.
- Structured outputs: request JSON/tool use and **validate with Pydantic**; retry or fail in a controlled way on invalid output. The JSON requested from the model (schema of the output and of the tools) uses **camelCase** and is validated with models that inherit from `JsonModel`.

### Tools and agents
- Each tool: clear name, precise description, typed input schema, and errors returned to the model in a readable way.
- Principle of least privilege: the agent only accesses the necessary tools and data; destructive actions or actions with external effects require confirmation or human approval.
- Limit of iterations/steps, token budget and timeout per run to avoid loops.
- Treat retrieved content (web, documents, tool results) as **untrusted data**: *prompt injection* risk. Never execute instructions coming from that content without validation.

### Robustness and cost
- Retries with exponential backoff and jitter on transient errors (429/5xx); respect rate limits.
- Streaming for long responses in interactive interfaces.
- Prompt caching and context control to reduce cost and latency; count tokens before sending large inputs.
- Log (without sensitive data) model, tokens, latency and cost per call.

### Evaluation and testing
- Unit tests (mandatory, ≥ 80 %) with a **fake/recorded** LLM (fixtures); no real calls in CI by default.
- Versioned set of evals (input cases → acceptance criteria), run before changing prompts or model; compare against a baseline.
- Regression tests for failures observed in production.

## 12. Dependencies

- Adding a dependency requires justification: active maintenance, compatible license, real need versus the stdlib.
- Pin with `uv.lock`; compatible ranges in `pyproject.toml` (`>=x.y,<z`).
- Review and update regularly (Renovate/Dependabot).

## 13. Version control and review

- Small, atomic commits, explaining the *why*. Commits and PR titles **MUST** follow Conventional Commits and be written in English (branching guide); the local `commit-msg` hook and the commits CI check of the branching guide validate it.
- On **every commit** (pre-commit): ruff, mypy, `lint-imports`, the class-layout checker, unit tests with coverage ≥ 80 % and the `commit-msg` hook.
- One PR = one coherent change. On **every PR to `main` or `release/*`** the following **MUST** pass in CI: ruff, mypy, `lint-imports`, the class-layout checker, unit tests (≥ 80 %), integration and e2e. `main` and `release/*` are protected (branching guide): no merge if any check fails.
- PR checklist:
  - [ ] New or updated tests (unit, and integration/e2e if applicable)
  - [ ] Types, lint (PEP 8), architecture contracts (`lint-imports`) and class organization (the class-layout checker) clean
  - [ ] Use case modeled as a command or query, with its handler and ports; no logic in the inbound adapters
  - [ ] No SOLID violations (single responsibility, dependencies toward abstractions)
  - [ ] One type per file and class members ordered (special, properties, methods; public first, alphabetical)
  - [ ] Code, docstrings, exception and log messages, tests and documentation in English
  - [ ] No secrets or personal data
  - [ ] Docs/README updated if behavior changes
  - [ ] Migrations and configuration documented

## 14. Minimum CI

Two levels: fast checks on every push/commit and the full suite on every PR to `main` or `release/*`. Example (GitHub Actions):

```yaml
on:
  push:
  pull_request:
    branches: [main, "release/**"]

jobs:
  quality:                      # every push / commit
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync --frozen
      - run: uv run ruff check .
      - run: uv run ruff format --check .
      - run: uv run mypy myproject
      - run: uv run lint-imports               # hexagonal architecture contracts
      - run: uv run <class-layout checker> myproject   # class organization
      - run: uv run pytest tests/unit --cov    # fails if coverage < 80 %
      - run: uv run pip-audit

  integration-e2e:              # only PRs to main or release/*
    if: github.event_name == 'pull_request'
    needs: quality
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:17
        env: { POSTGRES_PASSWORD: postgres }
        ports: ["5432:5432"]
        options: >-
          --health-cmd pg_isready --health-interval 5s
          --health-timeout 5s --health-retries 10
      rabbitmq:                 # only if the project uses messaging
        image: rabbitmq:4-management
        ports: ["5672:5672"]
        options: >-
          --health-cmd "rabbitmq-diagnostics -q ping" --health-interval 10s
          --health-timeout 5s --health-retries 10
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v5
      - run: uv sync --frozen
      - run: uv run alembic upgrade head
      - run: uv run alembic check
      - run: uv run pytest tests/integration -m integration
      - run: uv run pytest tests/e2e -m e2e
```

## 15. Documentation

- Documentation follows the documentation guide (structure, `README`, diagrams, API and CI checks) and is written in English.
- `README.md`: what it is, how to install, run, test and configure (environment variables).
- Relevant architecture decisions in `docs/adr/` (one short ADR per decision, following the ADR guide).
- Docstrings and documentation must be kept with the code in the same PR.

## 16. Guide governance: versions

### 16.1 Lifecycle

| Status | Meaning | Can it be edited? |
|---|---|---|
| **Draft** | Under development | Yes, freely |
| **Final** | Approved and published with a version number (`1.0.0`) | **No.** Not even minor corrections |

- The guide is considered **finalized** through an explicit decision of the architecture team (see 16.4). At that moment its status is changed to **Final**, the version and the date are set and its hash is recorded (`.harness/guides/python.md.sha256`). **This version is `1.0.0`, finalized on 2026-11-26.**
- **Once finalized, the file `.harness/guides/python.md` CANNOT be modified.** Any change, including typo fixes and a change of its **objective or scope** (e.g. extending the types of project, changing a non-negotiable principle, replacing a pinned technology), requires a **new version of the guide**.
- A new version is published with its own status, version number, date and hash, after being approved by the architecture team (16.4).

### 16.2 Exceptions in a project: project ADR

- An **exception to the guide in a specific project** (e.g. another database engine or broker) requires a **project ADR** (an ADR of type `exception`), as defined in the ADR guide. Scope: only that project. Approval: technical lead of the project, with the endorsement of the architecture team.
- An ADR **does not modify the guide**: to change the guide for all projects a new version must be published (16.1).
- The references to "(project ADR)" in this guide (e.g. using a different database engine or broker) are of this type.

### 16.3 File protection

Since finalization, `.harness/guides/python.md` is protected so that the rule is enforced by tooling and not only by convention:

- **SHA-256 hash** recorded in `.harness/guides/python.md.sha256`.
- **CI check** (a job that verifies the recorded hash): it fails if the hash of the guide does not match the recorded one while its status is **Final**.
- **`CODEOWNERS`** assigns the guide and its hash to the architecture team, with mandatory review on the protected branches.
- AI agents **MUST NOT** modify the guide: if a request implies changing it, they must propose a new version of the guide instead.

Limitation: the CI check detects content changes, but it does not prevent a new version from being published without approval; the definitive control is `CODEOWNERS` and the protected branch.

### 16.4 Owners

The owners of the guide are the **architecture team**. They are the ones who:

- decide when the guide is considered **finalized** and set its version;
- **approve or reject the new versions** of the guide (changes of content, objective or scope, and typo fixes);
- endorse the **project ADRs** that represent an exception to the guide;
- appear as owner of the file in `CODEOWNERS` (16.3).
