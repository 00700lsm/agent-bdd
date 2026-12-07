# agent-bdd

**BDD 기반 프로젝트 마운트형 하네스.** 사용자 의도와 행위 시나리오를 명시적인 계약으로 남기고, 프로젝트별 컨텍스트와 결정론적 검증을 연결합니다.

[설계 원문](bdd.md) · [설계 검토](docs/design-review.md) · [버전 정책](docs/versioning.md) · [변경 내역](CHANGELOG.md)

## 시작하기

Pythonl�� 별도로 설치하거나 가상환경을 만들 필요 없이 [uv](https://docs.astral.sh/uv/)의 `uvx`로 실행할 수 있습니다. Python 3.10 이상이 필요합니다.

### 새 프로젝트

```bash
uvx --from git+https://github.com/00700lsm/agent-bdd.git harness init my-project
cd my-project
```

### 기존 프로젝트에 적용

프로젝트 루트에서 실행합니다.

```bash
uvx --from git+https://github.com/00700lsm/agent-bdd.git harness init .
```

기존 파일은 덮어쓰지 않습니다. 이미 존재하는 `AGENTS.md`나 하네스 파일도 보존합니다.

### 개발 버전 실행

최신 커밋을 다시 가져오려면 `--refresh`를 사용합니다.

```bash
uvx --refresh --from git+https://github.com/00700lsm/agent-bdd.git harness --version
```

특정 버전 태그를 고정할 수도 있습니다.

```bash
uvx --from git+https://github.com/00700lsm/agent-bdd.git@v0.1.0 harness init .
```

## CLI

| 명령 | 설명 |
|---|---|
| `harness init [PATH]` | 프로젝트에 `.harness/` 기본 구조와 `AGENTS.md` 생성 |
| `harness capture --from-incident TEXT` | 장애·예외 사례를 BDD 초안으로 기록 |
| `harness verify [PATH]` | BDD YAML 구조와 규칙을 정적 검증 |
| `harness verify [PATH] --state state.json` | JSON 상태를 기준으로 Given/Then 조건까지 평가 |
| `harness context TARGET --path PATH` | 대상 경로에 적용되는 컨텍스트 규칙 조회 |
| `harness --version` | CLI 버전 확인 |

예시:

```bash
cd my-project
harness init .
harness capture --from-incident "legacy module requires a compatibility flag"
harness verify .
```

## 생성되는 구조

```text
project-root/
├── AGENTS.md
└── .harness/
    ├── 00_INVARIANTS.md
    ├── 01_CONTEXT_TRIE/
    │   └── README.md
    ├── 02_BEHAVIORS/
    │   └── example.bdd.yaml
    └── 03_LEDGER/
        └── executions.jsonl  # verify 실행 시 생성
```

- **Invariants:** 프로젝트 전역에서 지켜야 할 불변 제약
- **Context Trie:** 경로 접두사에 따라 선택되는 예외 맥락
- **Behaviors:** Given / When / Then 형태의 행위 계약
- **Ledger:** 검증 실행 결과를 JSON Lines로 누적

## BDD 계약 예시

```yaml
spec_version: 1
id: DB-MIGRATION-001
feature: Add a nullable column safely
given:
  state:
    - field: database.active_connections
      op: lt
      value: 50
when:
  action: "add a nullable column"
then:
  assertions:
    - field: migration.completed
      op: eq
      value: true
  on_violation: request_human_gate
```

조건은 문자열 코드가 아니라 `field`, `op`, `value`로 표현합니다. 지원 연산자는 `eq`, `ne`, `lt`, `lte`, `gt`, `gte`, `contains`, `not_contains`, `exists`, `not_exists`입니다. 임의의 Python 표현식이나 YAML 내부 코드는 실행하지 않습니다.

상태 파일 예시:

```json
{
  "database": { "active_connections": 12 },
  "migration": { "completed": true }
}
```

`verify --state state.json`은 현재 상태에 Given과 Then 조건을 적용합니다. 실제 명령 실행, 데이터베이스 트랜잭션, 외부 시스템 롤백을 수행하는 기능은 아닙니다.

## 설계 원칙과 현재 범위

1. BDD는 기대 행위와 검증 기준을 정의합니다. 실행 권한을 부여하는 수단이 아닙니다.
2. 컨텍스트는 대상 경로와 일치하는 규칙만 조회합니다.
3. YAML 조건은 선언형 연산자로만 평가하며 `eval`을 사용하지 않습니다.
4. 검증 결과는 append-only JSONL Ledger에 기록합니다.
5. 파일 생성은 기본적으로 비파괴적이며 기존 파일을 덮어쓰지 않습니다.

현재 구현은 **초기 CLI MVP**입니다. LLM Tool/MCP 가로채기, 자동 행위 보완(Augmentor), 실시간 시스템 상태 수집, 실제 롤백/보상 트랜잭션, KV 캐시 제어는 구현 범위에 포함되지 않습니다. KV 캐시 적중률을 보장한다고 주장하지 않습니다.

## 개발

```bash
git clone https://github.com/00700lsm/agent-bdd.git
cd agent-bdd
uv sync --dev
uv run python -m unittest discover -s tests -v
uv run harness --help
```

## 버전 정책

DD-AGENT와 동일하게 SemVer 2.0.0 및 Conventional Commits를 사용합니다. 자세한 규칙은 [docs/versioning.md](docs/versioning.md)를 참고하세요.
