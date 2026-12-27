SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 12)
    THROW 51200, N'Migration 012 is not recorded.', 1;

IF COL_LENGTH(N'dbo.Users', N'CredentialVersion') IS NULL
   OR OBJECT_ID(N'dbo.PasswordResetTokens', N'U') IS NULL
   OR OBJECT_ID(N'dbo.Notifications', N'U') IS NULL
   OR OBJECT_ID(N'dbo.StripePayments', N'U') IS NULL
    THROW 51201, N'Migration 012 schema objects are missing.', 1;

IF EXISTS (
    SELECT 1 FROM sys.key_constraints
    WHERE parent_object_id = OBJECT_ID(N'dbo.MenuItems')
      AND name = N'UQ_MenuItems_Restaurant_Name'
)
    THROW 51202, N'The previous menu name constraint still exists.', 1;

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'dbo.MenuItems')
      AND name = N'UX_MenuItems_Restaurant_Active_Name'
      AND is_unique = 1
      AND has_filter = 1
)
    THROW 51203, N'The active menu name index is missing.', 1;

DECLARE @RestaurantId bigint = (SELECT TOP (1) RestaurantId FROM dbo.Restaurants ORDER BY RestaurantId);
IF @RestaurantId IS NULL
    THROW 51204, N'Apply the demo seed before running this test.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO dbo.MenuItems (RestaurantId, Name, CurrentPrice, IsActive)
    VALUES
        (@RestaurantId, N'Migration 012 reused name', 10.00, 0),
        (@RestaurantId, N'Migration 012 reused name', 10.00, 0),
        (@RestaurantId, N'Migration 012 reused name', 10.00, 1);

    DECLARE @DuplicateRejected bit = 0;
    BEGIN TRY
        INSERT INTO dbo.MenuItems (RestaurantId, Name, CurrentPrice, IsActive)
        VALUES (@RestaurantId, N'Migration 012 reused name', 10.00, 1);
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER() IN (2601, 2627)
            SET @DuplicateRejected = 1;
        ELSE
            THROW;
    END CATCH;

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    IF @DuplicateRejected = 0
        THROW 51205, N'Duplicate active menu names were not rejected.', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT N'Migration 012 checks passed.';
GO
