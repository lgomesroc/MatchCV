USE MatchCVTest;
GO

/*
    MatchCV - Migration 010 (test database)
    Índices para rotinas de retenção de dados.
*/
IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_analyses_retention'
      AND object_id = OBJECT_ID(N'dbo.analyses')
)
BEGIN
    CREATE INDEX IX_analyses_retention
        ON dbo.analyses(status, completed_at, created_at)
        INCLUDE (job_description_id, user_id);
END;
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_analysis_queue_retention'
      AND object_id = OBJECT_ID(N'dbo.analysis_queue')
)
BEGIN
    CREATE INDEX IX_analysis_queue_retention
        ON dbo.analysis_queue(status, finished_at);
END;
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_password_reset_tokens_retention'
      AND object_id = OBJECT_ID(N'dbo.password_reset_tokens')
)
BEGIN
    CREATE INDEX IX_password_reset_tokens_retention
        ON dbo.password_reset_tokens(expires_at, used_at);
END;
GO
