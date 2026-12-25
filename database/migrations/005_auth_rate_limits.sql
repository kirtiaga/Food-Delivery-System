SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 4
    )
    BEGIN
        THROW 51050, N'Apply migrations 001 through 004 before migration 005.', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 5
    )
    BEGIN
        PRINT N'Migration 5 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    CREATE TABLE dbo.AuthRateLimits
    (
        RateLimitKey char(64) NOT NULL,
        WindowStartedAt datetime2(3) NOT NULL,
        RequestCount int NOT NULL,
        CONSTRAINT PK_AuthRateLimits PRIMARY KEY (RateLimitKey),
        CONSTRAINT CK_AuthRateLimits_RequestCount CHECK (RequestCount >= 0)
    );

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (5, N'005_auth_rate_limits');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
