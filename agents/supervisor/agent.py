"""Supervisor Agent.

각 서브 에이전트를 LangGraph 노드(tool)로 등록하고
Supervisor 그래프를 통해 전체 수명 주기를 관리한다.

역할 분담:
  SupervisorAgent          : DB 폴링 + 라우팅 (LangGraph state machine)
  data_migration_agent 노드: MappingRule 작업 1건 처리 (tool)
  sql_pipeline_agent 노드  : SqlInfoJob 작업 1건 처리 (tool)
"""

import logging
import os
import signal

from agents.supervisor.graph import build_supervisor_graph, request_stop
from agents.supervisor.state import SupervisorState

logger = logging.getLogger("migration_agent")


class SupervisorAgent:
    """멀티 에이전트 시스템의 최상위 오케스트레이터."""

    def __init__(self) -> None:
        # 각 서브 에이전트의 처리 함수를 지연 임포트하여 순환 의존 방지
        from agents.data_migration.domain.mapping.repository import (
            get_pending_jobs as get_mig_jobs,
            increment_batch_count as mig_inc,
        )
        from agents.data_migration.agent.orchestrator import MigrationOrchestrator

        from agents.sql_pipeline.repositories.result_repository import (
            get_pending_jobs as get_sql_jobs,
            increment_batch_count as sql_inc,
        )
        from agents.sql_pipeline.agents import TobeMultiAgentCoordinator

        dm  = MigrationOrchestrator()
        sql = TobeMultiAgentCoordinator()

        self._graph = build_supervisor_graph(
            get_migration_jobs  = get_mig_jobs,
            get_sql_jobs        = get_sql_jobs,
            mig_increment_batch = mig_inc,
            mig_process_job     = dm.process_job,
            sql_increment_batch = sql_inc,
            sql_process_job     = sql.process_job,
            logger              = logger,
        )

    def run(self) -> None:
        """SIGINT/SIGTERM 을 등록하고 Supervisor 그래프를 실행한다."""
        logger.info("============================================================")
        logger.info(" Multi-Agent Supervisor 시작 (LangGraph Supervisor Pattern)")
        logger.info("  ├─ DataMigration Agent  → data_migration_agent 노드 (tool)")
        logger.info("  └─ SqlPipeline Agent    → sql_pipeline_agent 노드 (tool)")
        logger.info("  폴링: DataMigration 10초 / SqlPipeline 60초")
        logger.info("  종료하려면 Ctrl+C 를 누르세요.")
        logger.info("============================================================")

        self._register_signal_handlers()

        initial_state: SupervisorState = {
            "pending_mig_jobs":  [],
            "pending_sql_jobs":  [],
            "last_sql_poll_at":  0.0,
            "cycle":             0,
            "stop_requested":    False,
            "agent_outcomes":    [],
        }

        try:
            self._graph.invoke(initial_state)
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            logger.info("[Supervisor] 모든 에이전트가 종료되었습니다.")

    @staticmethod
    def _register_signal_handlers() -> None:
        signal_count = {"n": 0}

        def _handle(_signum, _frame):
            signal_count["n"] += 1
            request_stop()
            if signal_count["n"] == 1:
                try:
                    msg = "[Supervisor] Stop signal received. Finishing current job...\n"
                    os.write(2, msg.encode("utf-8", errors="ignore"))
                except OSError:
                    pass
            else:
                os._exit(130)

        signal.signal(signal.SIGINT, _handle)
        if hasattr(signal, "SIGTERM"):
            signal.signal(signal.SIGTERM, _handle)
