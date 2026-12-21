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
    WHERE MigrationVersion = 2
)
BEGIN
    THROW 51030, N'Apply migrations 001 and 002 before migration 003.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 3
    )
    BEGIN
        PRINT N'Migration 3 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    ALTER TABLE dbo.Users
        DROP CONSTRAINT CK_Users_UserRole;

    ALTER TABLE dbo.Users
        ADD CONSTRAINT CK_Users_UserRole
        CHECK (UserRole IN ('CUSTOMER', 'RESTAURANT', 'RIDER', 'ADMIN'));

    ALTER TABLE dbo.Users
        ADD ApprovalStatus varchar(10) NOT NULL
            CONSTRAINT DF_Users_ApprovalStatus DEFAULT ('APPROVED') WITH VALUES,
        CONSTRAINT CK_Users_ApprovalStatus
            CHECK (ApprovalStatus IN ('PENDING', 'APPROVED', 'REJECTED'));

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (3, N'003_auth_role_approvals');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
