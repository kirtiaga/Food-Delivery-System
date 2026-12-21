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
    WHERE MigrationVersion = 3
)
BEGIN
    THROW 51040, N'Apply migrations 001, 002, and 003 before migration 004.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 4
    )
    BEGIN
        PRINT N'Migration 4 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    EXEC sys.sp_executesql
        N'ALTER TABLE dbo.Restaurants DROP CONSTRAINT CK_Restaurants_Latitude;';
    EXEC sys.sp_executesql
        N'ALTER TABLE dbo.Restaurants DROP CONSTRAINT CK_Restaurants_Longitude;';
    EXEC sys.sp_executesql
        N'ALTER TABLE dbo.Restaurants DROP COLUMN Latitude, Longitude;';

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (4, N'004_remove_restaurant_coordinates');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
