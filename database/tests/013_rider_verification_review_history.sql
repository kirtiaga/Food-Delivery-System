SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 13)
    THROW 51300, N'Migration 013 is not recorded.', 1;

IF OBJECT_ID(N'dbo.RiderVerifications', N'U') IS NULL
   OR OBJECT_ID(N'dbo.RiderDocuments', N'U') IS NULL
   OR OBJECT_ID(N'dbo.ApplicationReviews', N'U') IS NULL
    THROW 51301, N'Migration 013 schema objects are missing.', 1;

IF (SELECT COUNT(*) FROM sys.foreign_keys
    WHERE name IN (
        N'FK_RiderVerifications_Users', N'FK_RiderDocuments_Users',
        N'FK_ApplicationReviews_Users', N'FK_ApplicationReviews_Admins')) <> 4
    THROW 51302, N'Migration 013 foreign keys are missing.', 1;

IF (SELECT COUNT(*) FROM sys.check_constraints
    WHERE name IN (
        N'CK_RiderDocuments_Type', N'CK_RiderDocuments_ContentType',
        N'CK_RiderDocuments_Size', N'CK_ApplicationReviews_Decision')) <> 4
    THROW 51303, N'Migration 013 check constraints are missing.', 1;

PRINT N'Migration 013 checks passed.';
GO
