SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 17)
    THROW 51710, N'Migration 017 is not recorded.', 1;

IF COL_LENGTH(N'dbo.EmailOutbox', N'HtmlBody') IS NULL
    THROW 51711, N'EmailOutbox.HtmlBody is missing.', 1;

BEGIN TRANSACTION;

INSERT INTO dbo.EmailOutbox
    (Recipient, Subject, Body, HtmlBody, Status, Attempts, CreatedAt, NextAttemptAt)
VALUES
    (N'migration-test@example.test', N'Test', N'Plain body', N'<p>HTML</p>', 'PENDING', 0,
     SYSUTCDATETIME(), SYSUTCDATETIME());

IF XACT_STATE() <> 0
    ROLLBACK TRANSACTION;

PRINT N'Migration 017 checks passed.';
GO
