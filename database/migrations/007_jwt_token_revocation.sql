SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 6
)
BEGIN
    THROW 51050, N'Apply migrations 001 through 006 before migration 007.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 7
    )
    BEGIN
        PRINT N'Migration 7 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    CREATE TABLE dbo.RevokedJWTs
    (
        Jti varchar(36) NOT NULL
            CONSTRAINT PK_RevokedJWTs PRIMARY KEY,
        ExpiresAt datetime2(3) NOT NULL
    );

    CREATE INDEX IX_RevokedJWTs_ExpiresAt
        ON dbo.RevokedJWTs (ExpiresAt);

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (7, N'007_jwt_token_revocation');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
