# Changelog

## [0.1.0] - 2026-12-07

### Added
- BDD YAML 계약 검증 및 선언형 Predicate 평가
- 경로 기반 Context Trie와 JSONL 실행 Ledger
- `harness init`, `capture`, `verify`, `context` CLI
- `uvx` Git 설치 실행 및 `uv tool` 설치 안내
- GitHub Actions 기반 단위 테스트 및 커밋 제목 검사
- 구현 결과와 설계·구현 평가 문서

### Fixed
- 필수 Given / When / Then 섹션 검증
- 잘못된 상태 JSON 루트(`null`, 배열 등)의 검증 통과 방지
- BDD 계약이 없는 빈 디렉터리의 검증 통과 방지
- 경로 기반 Context Trie의 절대 경로 및 상위 경로 탐색 차단
- Predicate 비교에서 Boolean / Integer 혼동 방지 및 타입 불일치 처리
- 장애 캡처 시 안전하지 않은 계약 ID 거부
