# 구현 결과

- **프로젝트:** `00700lsm/agent-bdd`
- **기준일:** 2026-12-07
- **기준 버전:** `0.1.0`
- **구현 범위:** 원본 `bdd.md`를 바탕으로 한 초기 CLI MVP
- **상태:** `main` 반영 및 GitHub Actions 검증 완료.
- **검증:** 단위 테스트 17개 통과, `uvx` 엔트리포인트 확인 통과, 커밋 제목 검사 통과.
- **초기 구현 커밋:** `7a4bee5888e7949e25eb628238902b3284f3a69c`
- **검증 보완 커밋:** `7f0b23a3d1ff86f248665174a20ae59f048e693a`
- **CI:** [Tests — 17 passed](https://github.com/00700lsm/agent-bdd/actions/runs/47756330201) · [Commit version](https://github.com/00700lsm/agent-bdd/actions/runs/47756330166)
- **릴리스:** 패키지 버전은 `0.1.0`; Git 태그 `v0.1.0`은 아직 발행하지 않음.

## 1. 결과 요약

원본 설계의 핵심 중 초기 단계에서 현실적으로 검증 가능한 부분을 Python CLI로 구현했다.

- 프로젝트에 `.harness/` 디렉터리 구조와 `AGENTS.md`를 생성
- BDD YAML의 구조 및 선언형 Predicate 검증
- JSON 상태 스냅샷을 사용한 Given / Then Predicate 평가
- 경로 접두사 기반 Context Trie 조회
- 검증 실행 결과의 JSONL Ledger 기록
- `uvx` 및 `uv tool`을 통한 Git 저장소 기반 설치·실행
- GitHub Actions 테스트 및 커밋 제목 규칙 검사

## 2. 구현된 구성

| 구성 | 구현 내용 | 상태 |
|---|---|---|
| Invariants | `.harness/00_INVARIANTS.md` 스캐폴딩 | 구현 |
| Context Trie | YAML 규칙을 읽고 경로 접두사로 조회 | 구현 |
| Behaviors | `*.bdd.yaml` 계약 로드 및 스키마 검증 | 구현 |
| Predicate | 선언형 연산자 기반 상태 비교 | 구현 |
| Ledger | 검증 결과 JSONL append | 구현 |
| CLI init | 기존 파일을 덮어쓰지 않는 초기화 | 구현 |
| CLI capture | 장애 사례 기반 검토용 BDD 초안 생성 | 구현 |
| CLI verify | 구조 검증 및 선택적 JSON 상태 평가 | 구현 |
| CLI context | 대상 경로에 매칭되는 규칙 출력 | 구현 |
| uvx | Git URL을 통한 일회성 실행 | 패키징 설정 |
| CI | 단위 테스트, CLI 실행, 커밋 제목 검사 | 워크플로 설정 |

## 3. 실행 방법

### 일회성 실행

```bash
uvx --from git+https://github.com/00700lsm/agent-bdd.git harness init .
uvx --from git+https://github.com/00700lsm/agent-bdd.git harness verify .
```

### 지속 설치

```bash
uv tool install --from git+https://github.com/00700lsm/agent-bdd.git agent-bdd
harness init .
harness verify .
uv tool upgrade agent-bdd
```

### 개발 및 테스트

```bash
uv sync --dev
uv run python -m unittest discover -s tests -v
uv run harness --help
```

## 4. 중요한 동작 경계

`verify --state`는 파일로 전달된 JSON 스냅샷에 조건을 평가한다. 해당 스냅샷이 최신인지, 실제 시스템 상태를 대표하는지는 보장하지 않는다.

`when.action`은 계약의 설명 데이터이며 CLI가 실행하지 않는다. `on_violation`은 정책 값으로 기록될 뿐 실제 작업 차단, 승인 요청, 롤백을 수행하지 않는다.

`capture`가 생성하는 파일은 미완성 초안이다. 사용자가 Given / When / Then을 검토하고 완성해야 한다.

Context Trie는 경로 접두사 조회 자료구조다. 아직 규칙 간 충돌 해결, 우선순위 병합, 의미론적 컨텍스트 선택은 구현하지 않았다.

## 5. 구현하지 않은 항목

- LLM Tool Calling / MCP 요청 인터셉션
- 행위 자동 보완기(Augmentor)
- 실시간 시스템 상태 수집 및 상태 변경 감시
- 실행 권한·승인 워크플로
- 실제 트랜잭션 Rollback 또는 외부 시스템 Compensation
- Prefix/KV Cache 제어 및 적중률 측정
- 다중 에이전트 오케스트레이션

이 항목들은 MVP에서 의도적으로 제외했다. 실행 통제 기능을 실제로 제공하는 것처럼 오해하게 만들지 않기 위해서다.

## 6. 산출물

- 원본 설계: [`bdd.md`](../bdd.md)
- 설계 검토: [`design-review.md`](design-review.md)
- 평가: [`evaluation.md`](evaluation.md)
- 버전 정책: [`versioning.md`](versioning.md)
- 변경 내역: [`CHANGELOG.md`](../CHANGELOG.md)
