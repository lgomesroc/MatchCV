from __future__ import annotations

from dataclasses import dataclass

from MatchCV.Infrastructure.Database.DatabaseConnection import DatabaseConnection


@dataclass(frozen=True)
class RetentionPurgeResult:
    analyses_deleted: int
    queue_rows_deleted: int
    tokens_deleted: int


class SqlServerDataRetentionRepository:
    """Rotinas idempotentes de retenção e exclusão de dados pessoais."""

    def __init__(self, database_connection: DatabaseConnection) -> None:
        self._database_connection = database_connection

    def purge_expired_data(self) -> RetentionPurgeResult:
        """Expurga dados terminais usando UTC e transação única."""
        with self._database_connection.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    """
                    SET NOCOUNT ON;
                    SET XACT_ABORT ON;
                    BEGIN TRANSACTION;

                    DELETE FROM dbo.password_reset_tokens
                    WHERE
                        (used_at IS NOT NULL AND used_at < DATEADD(HOUR, -24, SYSUTCDATETIME()))
                        OR expires_at < DATEADD(HOUR, -24, SYSUTCDATETIME());
                    DECLARE @tokens INT = @@ROWCOUNT;

                    DELETE q
                    FROM dbo.analysis_queue AS q
                    LEFT JOIN dbo.analyses AS a ON a.id = q.analysis_id
                    WHERE (
                        q.status IN (N'COMPLETED', N'FAILED')
                        AND q.finished_at IS NOT NULL
                        AND q.finished_at < DATEADD(DAY, -30, SYSUTCDATETIME())
                    )
                    OR (
                        a.status IN (N'COMPLETED', N'FAILED')
                        AND COALESCE(a.completed_at, a.created_at) < DATEADD(MONTH, -12, SYSUTCDATETIME())
                    );
                    DECLARE @queue INT = @@ROWCOUNT;

                    DELETE r
                    FROM dbo.analysis_quota_reservations AS r
                    INNER JOIN dbo.analyses AS a ON a.id = r.analysis_id
                    WHERE a.status IN (N'COMPLETED', N'FAILED')
                      AND COALESCE(a.completed_at, a.created_at) < DATEADD(MONTH, -12, SYSUTCDATETIME());

                    DELETE FROM dbo.analyses
                    WHERE status IN (N'COMPLETED', N'FAILED')
                      AND COALESCE(completed_at, created_at) < DATEADD(MONTH, -12, SYSUTCDATETIME());
                    DECLARE @analyses INT = @@ROWCOUNT;

                    DELETE jd
                    FROM dbo.job_descriptions AS jd
                    WHERE NOT EXISTS (
                        SELECT 1 FROM dbo.analyses AS a
                        WHERE a.job_description_id = jd.id
                    );

                    COMMIT TRANSACTION;
                    SELECT @analyses, @queue, @tokens;
                    """
                )
                row = cursor.fetchone()
                return RetentionPurgeResult(
                    analyses_deleted=int(row[0]) if row else 0,
                    queue_rows_deleted=int(row[1]) if row else 0,
                    tokens_deleted=int(row[2]) if row else 0,
                )
            except Exception:
                connection.rollback()
                raise
            finally:
                cursor.close()

    def delete_user_account(self, user_id: str) -> bool:
        """Exclui somente contas USER; administradores nunca são autoexcluídos."""
        with self._database_connection.connection() as connection:
            cursor = connection.cursor()
            try:
                cursor.execute(
                    """
                    SET NOCOUNT ON;
                    SET XACT_ABORT ON;
                    BEGIN TRANSACTION;

                    DECLARE @role NVARCHAR(20);
                    SELECT @role = role
                    FROM dbo.users WITH (UPDLOCK, HOLDLOCK)
                    WHERE id = ?;

                    IF @role IS NULL OR @role <> N'USER'
                    BEGIN
                        ROLLBACK TRANSACTION;
                        SELECT CAST(0 AS INT);
                        RETURN;
                    END;

                    DELETE FROM dbo.password_reset_tokens WHERE user_id = ?;
                    DELETE FROM dbo.analysis_queue
                    WHERE analysis_id IN (
                        SELECT id FROM dbo.analyses WHERE user_id = ?
                    );
                    DELETE FROM dbo.analysis_quota_reservations WHERE user_id = ?;
                    DELETE FROM dbo.analyses WHERE user_id = ?;
                    DELETE FROM dbo.user_analysis_usage WHERE user_id = ?;

                    DELETE jd
                    FROM dbo.job_descriptions AS jd
                    WHERE NOT EXISTS (
                        SELECT 1 FROM dbo.analyses AS a
                        WHERE a.job_description_id = jd.id
                    );

                    DELETE FROM dbo.users WHERE id = ? AND role = N'USER';
                    DECLARE @deleted INT = @@ROWCOUNT;

                    COMMIT TRANSACTION;
                    SELECT @deleted;
                    """,
                    user_id,
                    user_id,
                    user_id,
                    user_id,
                    user_id,
                    user_id,
                    user_id,
                )
                row = cursor.fetchone()
                connection.commit()
                return bool(row and int(row[0]) == 1)
            except Exception:
                connection.rollback()
                raise
            finally:
                cursor.close()
