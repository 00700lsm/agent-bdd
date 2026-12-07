# 버전 및 커밋 정책

DD-AGENT와 동일하게 SemVer 2.0.0과 Conventional Commits를 기반으로 한다.

## 버전

- **MAJOR:** 안정 공개 인터페이스의 비호환 변경
- **MINOR:** 하위 호환 기능 추가
- **PATCH:** 하위 호환 버그 수정
- **0.x:** 초기 개발 단계이며 안정 API를 보장하지 않음

루트의 `VERSION` 파일을 현재 버전의 정본으로 사용한다. Python 패키지 버전(`pyproject.toml`)과 `agent_bdd.__version__`도 릴리스 시 동일하게 맞춘다.

릴리스 커밋에서는 `VERSION`, `pyproject.toml`, `agent_bdd/__init__.py`, `CHANGELOG.md`를 함께 갱신하고 `vX.Y.Z` 태그를 생성한다. 모든 커밋이 릴리스일 필요는 없다.

## 커밋 제목

모든 신규 커밋 제목은 다음 형식을 사용한다.

```text
type(scope): [vX.Y.Z] description

chore(repo): [v0.1.0] initialize repository
feat(behavior): [v0.2.0] add scenario model
fix(verify): [v0.2.1] reject invalid predicates
```

버전은 해당 변경이 목표로 하는 릴리스 버전이다. 병렬 브랜치가 있다면 통합 시 조정한다. 기존 최초 커밋은 소급 수정하지 않는다.

## 릴리스 태그

- 태그 형식은 `vX.Y.Z`로 고정한다.
- 공개한 릴리스 태그는 재작성하지 않은다.
- Git 태그와 패키지 버전, `VERSION`은 반드시 일치해야 한다.
