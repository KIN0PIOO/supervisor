# Unified Multi-Agent Migration Pipeline

Oracle 데이터 마이그레이션과 SQL 변환/튜닝을 LangGraph Supervisor 패턴으로 통합 관리하는 프레임워크입니다. 3개의 전문 에이전트가 병렬로 작동하며, 데이터 이관부터 최종 SQL 성능 최적화까지의 전 과정을 자동화합니다.

## 핵심 아키텍처

본 시스템은 **Supervisor(상위 관리자)**가 3개의 **Worker(실행 에이전트)**를 독립적으로 폴링하고 제어하는 구조입니다.

```text
Supervisor (Parallel Orchestrator)
  │
  ├─ [Agent 1] Mig Agent    : 데이터 이관 (Source -> Target) & 튜닝 작업 예약
  ├─ [Agent 2] SQL Agent    : MyBatis SQL -> To-be SQL 변환 및 기본 데이터 검증
  └─ [Agent 3] Tuning Agent : RAG 기반 SQL 성능 튜닝 및 최종 검증
```

## 주요 기능 및 원칙

- **3-Agent Parallel Mode**: 세 에이전트는 서로의 순서와 상관없이 DB 상태(`STATUS`)를 기준으로 독립적이고 병렬적으로 작업을 수행합니다.
- **Self-Healing Loop**: 작업 실패 시 60초 주기로 자동 재시도하며, 실패 원인을 다음 프롬프트의 Feedback 채널로 활용합니다.
- **RAG-based Tuning**: `SqlTuningAgent`는 벡터 검색(FAISS) 또는 토큰 기반 검색을 통해 최적의 튜닝 룰을 검색하여 적용합니다.
- **Startup Integrity Check**: `main.py` 실행 시 Oracle DB 및 LLM API 연결 상태를 자동으로 점검하여 안정성을 확보합니다.

## 프로젝트 구조

```text
unified_agent/
  main.py                   # 시스템 진입점. 연결 점검 후 Supervisor 가동.
  agents/
    supervisor/             # 관리자 그래프 및 상태 관리 로직
    data_migration/         # Mig Agent: 데이터 이관 및 튜닝 대상(READY) 생성
    sql_pipeline/           # SQL & Tuning Agents: 변환 및 RAG 기반 튜닝
  data/
    rag/
      tobe_rule_catalog.json # 튜닝 에이전트가 참조하는 튜닝 룰 가탈로그
  tools/
    init_db.py              # 시스템 연결 상태 점검 도구
    list_mapping_rules.py   # 현재 DB 매핑 룰 조회 도구
  .env                      # 환경 변수 설정 (DB, LLM, RAG 등)
  requirements.txt          # 의존성 패키지 목록
```

## Agent 상세 설명

### 1. Mig Agent (Data Migration)
- **역할**: 매핑 룰 기반 데이터 이관 및 하위 작업 생성
- **트리거**: `NEXT_MIG_INFO` 테이블의 대기 작업
- **출력**: 데이터 이관 완료 후 `NEXT_SQL_INFO`에 `READY` 상태의 튜닝 작업을 자동 인서트

### 2. SQL Agent (SQL Conversion)
- **역할**: MyBatis XML/SQL을 표준 To-be SQL로 변환 및 건수 검증
- **트리거**: `NEXT_SQL_INFO`의 `READY`, `FAIL`, `NULL` 상태 데이터
- **출력**: `TO_SQL_TEXT` 생성 및 건수 비교 통과 시 `STATUS='PASS'` 업데이트

### 3. Tuning Agent (SQL Tuning)
- **역할**: 변환된 SQL에 대해 RAG 기반 성능 최적화 및 최종 검증
- **트리거**: `NEXT_SQL_INFO`의 `STATUS='PASS'` 및 `TUNED_SQL IS NULL` 데이터
- **출력**: `TUNED_SQL` 생성 및 최종 검증 통과 시 `TUNED_TEST='PASS'` 업데이트

## 실행 방법

### 1. 의존성 설치
```bash
pip install -r requirements.txt
```

### 2. 환경 변수 설정
`.env` 파일을 생성하고 아래 항목들을 입력합니다.
- `ORACLE_USER`, `ORACLE_PASSWORD`, `ORACLE_DSN`
- `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`
- `RAG_EMBED_BASE_URL` (선택 사항, 튜닝 RAG 강화용)

### 3. 시스템 실행
```bash
python main.py
```
*실행 시 자동으로 DB와 LLM 연결을 점검합니다.*

## 모니터링 및 디버깅

- **진행 상태 확인**: DB의 `STATUS`, `TUNED_TEST`, `LOG` 컬럼을 통해 단계별 진행 상황을 실시간으로 확인할 수 있습니다.
- **로그 파일**: 모든 에이전트의 활동 내역은 표준 출력 및 내부 로거를 통해 기록됩니다.
- **재시도 관리**: 특정 단계에서 실패하더라도 다음 폴링 사이클에서 자동으로 다시 시도됩니다.
