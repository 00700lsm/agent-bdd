# BDD 기반 컨텍스트 엔지니어링 하네스 설계서 (`.harness/` Spec-Kit)

## 1. 설계 배경 및 근본 원리

노트북 소스의 LLM 서빙 아키텍처(KV 캐시 프리픽스 고정, Stateless API 한계)와 AI 모델의 구조적 한계(취약한 인과 추론, 레거시 예외 상황, 확률적 환각, 복잡도 절벽)를 근본적으로 해결하기 위한 **프로젝트 마운트형 하네스(Harness) 명세**입니다.

### 핵심 대비와 해결 전략
* **확률적 추론(LLM) vs. 결정론적 안전성(Deterministic Safety):** 모델이 0.1% 확률로 유발하는 치명적 오류(시스템 파일 삭제, 하드웨어 손상 등)를 프롬프트 설득이 아닌 실행 경계의 상태 전이 검증으로 차단합니다.
* **전역 컨텍스트 낭비 vs. KV 캐시 계층화(Prefix Caching):** 모든 규칙을 단일 문서에 주입해 토큰 비용과 TTFT(첫 토큰 지연 시간)를 악화시키는 대신, 변동 빈도에 따라 컨텍스트를 계층화하여 앞단 KV 캐시 히트율을 극대화합니다.
* **단순 차단(Rejection) vs. BDD 행위 보완(Behavior Augmentation):** AI의 불완전한 행위를 무조건 에러로 튕겨내 추론 루프를 낭비하지 않고, 로컬 예외 맥락(`ContextTrie`)을 조회해 누락된 안전 플래그나 레거시 옵션을 결정론적으로 덧씌워(Patch) 실행합니다.

---

## 2. 프로젝트 마운트 구조 (`.harness/` Spec-Kit 레이아웃)

GitHub Spec-Kit처럼 프로젝트 루트에 디렉토리 형태로 마운트되어 에이전트의 인지 아키텍처(KV 캐시 계층)와 1:1로 동기화됩니다.

```text
project-root/
├── .harness/
│   ├── 00_INVARIANTS.md          # [Layer 0: 불변 헌법] 절대 금지 영역, 하드웨어/레거시 제약 (KV Cache 최상단 영구 고정)
│   ├── 01_CONTEXT_TRIE/          # [Layer 1: 계층적 맥락 트리] 경로·도메인별 예외 규칙 및 로컬 상식 (Edge Cases)
│   │   ├── infra/
│   │   │   └── legacy-gpu.yaml   # 특정 경로/장비 진입 시에만 동적 마운트되는 예외 컨텍스트
│   │   └── security/
│   │       └── pii-masking.yaml
│   ├── 02_BEHAVIORS/             # [Layer 2: BDD 행위 계약 & 보완기] Given-When-Then 명세 + 자동 보완 패치
│   │   ├── deploy_service.bdd.yaml
│   │   └── db_migration.bdd.yaml
│   └── 03_LEDGER/                # [Layer 3: 단기 상태 스냅샷 & 감사 로그] 현재 실행 턴의 상태 Diff (KV Cache 최하단 변동 영역)
│       └── active_state.json
└── AGENTS.md                     # 에이전트 진입점: .harness/ 파이프라인 호출 강제 지침
```

---

## 3. 핵심 자료구조 설계

하네스 내부는 **불변의 결정론적 상태 공간(State Space)**을 유지하며, AI의 단위 행위(Tool Call, CLI 실행)를 **Prefix Trie**와 **BDD 상태 전이 계약**으로 감쌉니다.

### 3.1. 타입 및 인터페이스 정의 (TypeScript / Rust 스타일)

```typescript
// 1. 결정론적 상태 및 예외 맥락 노드 (Prefix Trie 기반 O(L) 조회용)
interface ConstraintNode {
  scopeId: string;                 // 예: "infra://legacy-gpu-cluster/etc"
  riskLevel: "SAFE" | "GUARDED" | "CRITICAL_LOCK";
  legacyExceptions: LegacyRule[];  // 일반론으로 커버 안 되는 현장 예외 규칙
  requiredApprovalRole?: string;   // Human-on-the-loop 승인 권한자
}

// 2. BDD 기반 행위 검증 및 보완 단위 (핵심 하네스 유닛)
interface BddHarnessContract<TState, TAction> {
  id: string;
  feature: string;                 // 도메인 행위 이름 (예: "Firmware_Parameter_Update")

  // [GIVEN] 실행 전 결정론적 전제 조건 (확률적 판단 배제)
  given: {
    requiredStatePredicates: Array<(state: TState) => boolean>;
    matchedConstraints: ConstraintNode[];
  };

  // [WHEN] AI의 확률적 행위 및 행위 보완(Augmentation) 파이프라인
  when: {
    rawAgentAction: TAction;       // LLM이 제안한 원본 행위
    // 행위 보완기: 누락된 레거시 플래그 주입, 위험 범위 축소 등 결정론적 보정
    augmentors: Array<(action: TAction, ctx: ConstraintNode[]) => TAction>;
    sanitizedAction?: TAction;     // 보완이 완료된 최종 실행 행위
  };

  // [THEN] 실행 후 검증 및 실패/위반 시 복구 전략
  then: {
    postAssertions: Array<(prevState: TState, nextState: TState) => boolean>;
    onViolation: "BLOCK_AND_ALERT" | "REQUEST_HUMAN_GATE" | "AUTO_ROLLBACK";
    compensatingAction?: TAction;  // 사고 방지를 위한 즉각 원복 액션
  };
}

// 3. 전체 하네스 런타임 그래프 (상태 전이 추적 및 감사 원장)
interface HarnessRuntimeGraph<TState, TAction> {
  currentStateSnapshot: TState;
  constraintTrie: PrefixTrie<ConstraintNode>;
  activeContracts: Map<string, BddHarnessContract<TState, TAction>>;
  executionLedger: Array<{
    step: number;
    contractId: string;
    status: "VERIFIED" | "AUGMENTED" | "INTERCEPTED_BY_HUMAN" | "REJECTED";
    diff: Partial<TState>;
  }>;
}
```

### 3.2. 선언형 BDD 행위 계약 스키마 예시 (`.yaml`)

도메인 전문가나 운영자가 작성한 자연어 BDD 시나리오가 그대로 하네스 런타임의 실행 계약으로 직렬화됩니다.

```yaml
# .harness/02_BEHAVIORS/db_migration.bdd.yaml
spec_id: "BDD-DB-001"
domain_scope: "infra/database/**"
risk_tier: "CRITICAL_GATE" # SAFE | AUGMENT_ONLY | CRITICAL_GATE

# [GIVEN] AI의 추론이 아닌 시스템 상태 스냅샷 기반 결정론적 전제 조건
given:
  state_predicates:
    - check: "active_connections < 50"
    - check: "backup_snapshot_age_minutes <= 15"
  # 01_CONTEXT_TRIE에서 자동 병합되는 레거시 예외 맥락
  injected_edge_cases:
    - "레거시 DB 엔진(v5.7)이므로 온라인 DDL(ALGORITHM=INPLACE) 옵션 누락 시 테이블 락 발생"

# [WHEN] AI의 행위 의도 및 하네스의 결정론적 행위 보완(Augmentation) 규칙
when:
  intent_pattern: "ALTER TABLE * ADD COLUMN *"
  # AI가 실수하거나 누락한 부분을 하네스가 결정론적으로 패치(보완)
  behavior_augmentors:
    - type: "INJECT_FLAG"
      condition: "missing('ALGORITHM=INPLACE')"
      patch: "APPEND ', ALGORITHM=INPLACE, LOCK=NONE'"
    - type: "SCOPE_CLAMP"
      condition: "target_env == 'production'"
      patch: "FORCE_DRY_RUN_FIRST"

# [THEN] 실행 후 불변식 검증 및 인간 통제(Human-on-the-loop) 게이트
then:
  post_assertions:
    - "replication_lag_seconds < 2"
  on_violation: "AUTO_ROLLBACK_AND_LOCK"
  human_gate:
    required: true
    prompt_template: "보완된 쿼리({sanitized_action})를 프로덕션에 반영할까요?"
```

---

## 4. 컨텍스트 엔지니어링 실행 파이프라인

에이전트 호출 시 하네스 런타임이 컨텍스트를 조립하고 행위를 제어하는 4단계 루프입니다.

1. **Prefix 캐싱 고정 (Token Cost & Latency 방어)**
   * `00_INVARIANTS.md`와 활성화된 BDD 스키마 헤더를 프롬프트 최상단에 바이트 단위로 동일하게 배치합니다.
   * 에이전트가 다단계 추론 루프를 돌더라도 앞단 KV 캐시가 100% 히트하므로 재계산(Prefill) 오버헤드를 차단합니다.
2. **의도 파싱 및 `ContextTrie` 동적 마운트 ($O(L)$ 맥락 주입)**
   * AI가 도구(Tool/MCP) 호출을 시도할 때 타겟 경로·리소스 키를 파싱하여 `01_CONTEXT_TRIE/`에서 매칭되는 로컬 예외 규칙만 현재 턴의 컨텍스트에 주입합니다.
3. **BDD 기반 행위 보완 (Augmentation over Rejection)**
   * `Given` 전제 조건을 검증한 뒤, AI의 원본 행위(`rawAgentAction`)에 `behavior_augmentors`를 적용하여 안전 플래그나 레거시 옵션을 결정론적으로 보완(`sanitizedAction`)합니다.
   * 실행 후 AI에게는 *"하네스 규칙에 따라 명령어가 보완되어 실행됨"*이라는 구조화된 피드백을 반환합니다.
4. **상태 전이 검증 및 보상 트랜잭션 (Complexity Cliff 방어)**
   * 장기 작업으로 인해 AI가 초기 문맥을 망각하더라도, 매 스텝마다 `03_LEDGER/active_state.json`의 실제 시스템 상태와 `Then`의 `post_assertions`를 대조하여 위반 시 즉각 원복(`compensatingAction`)하거나 인간 승인 게이트(`human_gate`)를 작동시킵니다.

---

## 5. 운영 워크플로 (Spec-Kit CLI 모델)

* `harness init`: 프로젝트 루트에 `.harness/` 계층 디렉토리와 `AGENTS.md` 스캐폴딩 생성
* `harness capture --from-incident`: 실제 운영 장애 사례나 로컬 레거시 예외 사항을 입력받아 `01_CONTEXT_TRIE/` 및 `02_BEHAVIORS/`의 BDD YAML 명세 초안으로 컴파일
* `harness verify`: 작성된 BDD 계약 간의 규칙 충돌 여부를 정적 검증하고, KV 캐시 효율을 저해하는 불필요한 컨텍스트 비대화를 점검
