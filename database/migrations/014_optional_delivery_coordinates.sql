-- Allow customers to save and order to a written address when no map location is available.
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 13)
BEGIN
    THROW 51400, N'Apply migration 013 before migration 014.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1 FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 14
    )
    BEGIN
        PRINT N'Migration 14 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    ALTER TABLE dbo.CustomerAddresses ALTER COLUMN Latitude decimal(9,6) NULL;
    ALTER TABLE dbo.CustomerAddresses ALTER COLUMN Longitude decimal(9,6) NULL;
    ALTER TABLE dbo.Orders ALTER COLUMN DeliveryLatitude decimal(9,6) NULL;
    ALTER TABLE dbo.Orders ALTER COLUMN DeliveryLongitude decimal(9,6) NULL;

    ALTER TABLE dbo.CustomerAddresses WITH CHECK
        ADD CONSTRAINT CK_CustomerAddresses_CoordinatePair CHECK (
            (Latitude IS NULL AND Longitude IS NULL)
            OR (Latitude IS NOT NULL AND Longitude IS NOT NULL)
        );

    ALTER TABLE dbo.Orders WITH CHECK
        ADD CONSTRAINT CK_Orders_DeliveryCoordinatePair CHECK (
            (DeliveryLatitude IS NULL AND DeliveryLongitude IS NULL)
            OR (DeliveryLatitude IS NOT NULL AND DeliveryLongitude IS NOT NULL)
        );

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (14, N'014_optional_delivery_coordinates');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
