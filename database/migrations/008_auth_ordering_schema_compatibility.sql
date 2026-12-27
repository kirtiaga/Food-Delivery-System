SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF OBJECT_ID(N'dbo.SchemaMigrations', N'U') IS NULL
   OR OBJECT_ID(N'dbo.Users', N'U') IS NULL
   OR OBJECT_ID(N'dbo.CustomerCarts', N'U') IS NULL
   OR OBJECT_ID(N'dbo.CustomerCartItems', N'U') IS NULL
BEGIN
    THROW 51080, N'Apply the core, authentication, and customer-cart schemas before migration 008.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 8
    )
    BEGIN
        PRINT N'Migration 8 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    IF OBJECT_ID(N'dbo.AuthRateLimits', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.AuthRateLimits
        (
            RateLimitKey char(64) NOT NULL
                CONSTRAINT PK_AuthRateLimits PRIMARY KEY,
            WindowStartedAt datetime2(3) NOT NULL,
            RequestCount int NOT NULL,
            CONSTRAINT CK_AuthRateLimits_RequestCount CHECK (RequestCount >= 0)
        );
    END;

    IF OBJECT_ID(N'dbo.RevokedJWTs', N'U') IS NULL
    BEGIN
        CREATE TABLE dbo.RevokedJWTs
        (
            Jti varchar(36) NOT NULL
                CONSTRAINT PK_RevokedJWTs PRIMARY KEY,
            ExpiresAt datetime2(3) NOT NULL
        );
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM sys.indexes
        WHERE object_id = OBJECT_ID(N'dbo.RevokedJWTs')
          AND name = N'IX_RevokedJWTs_ExpiresAt'
    )
    BEGIN
        CREATE INDEX IX_RevokedJWTs_ExpiresAt
            ON dbo.RevokedJWTs (ExpiresAt);
    END;

    -- Migration 005 previously created the cart tables in some databases.
    -- Record migration 006 when those tables exist but its ledger row does not.
    IF NOT EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 6
    )
    BEGIN
        INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
        VALUES (6, N'006_customer_carts');
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 7
    )
    BEGIN
        INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
        VALUES (7, N'007_jwt_token_revocation');
    END;

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (8, N'008_auth_ordering_schema_compatibility');

    COMMIT TRANSACTION;
    PRINT N'Migration 8 ensured authentication tables and reconciled customer-cart migration history.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
