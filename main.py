"""멀티 에이전트 시스템 진입점.

세 개의 에이전트를 LangGraph Supervisor 패턴으로 통합 구동한다.

아키텍처:

  SupervisorAgent (LangGraph state machine)
    │
    ├─ supervisor_node     : DB 폴링 + 라우팅 결정
    │
    ├─ dispatch_node       : Send 로 작업 fan-out
    │     ├── Send → data_migration_agent 노드 (tool)
    │     │         MappingRule 1건 → MigrationOrchestrator
    │     └── Send → sql_pipeline_agent 노드 (tool)
    │                SqlInfoJob 1건 → TobeMultiAgentCoordinator
    │                                 (TobeSqlGenerationAgent + SqlTuningAgent)
    └─ wait_node           : 10초 대기 후 supervisor_node 로 복귀

폴링 주기:
  DataMigration : 매 사이클 (10초)
  SqlPipeline   : 60초마다

실행:
  python main.py
"""

import sys
from pathlib import Path

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
ENV_PATH = ROOT_DIR / ".env"

if ENV_PATH.exists():
    load_dotenv(ENV_PATH, override=True)
    # 로드된 변수 확인 (디버그용)
    if not os.getenv("DB_USER"):
        print(f"WARN: {ENV_PATH} 파일은 존재하나 DB_USER 값이 비어있습니다.")
else:
    print(f"ERROR: {ENV_PATH} 파일을 찾을 수 없습니다.")

from agents.supervisor.agent import SupervisorAgent

if __name__ == "__main__":
    SupervisorAgent().run()
