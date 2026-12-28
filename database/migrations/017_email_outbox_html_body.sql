-- Store HTML separately so older senders can still email the plain Body.
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 16)
BEGIN
    THROW 51700, N'Apply migration 016 before migration 017.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1 FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 17
    )
    BEGIN
        PRINT N'Migration 17 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    ALTER TABLE dbo.EmailOutbox ADD HtmlBody nvarchar(max) NULL;

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (17, N'017_email_outbox_html_body');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
