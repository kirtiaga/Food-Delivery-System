SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 14)
   OR (SELECT COUNT(*) FROM sys.columns
       WHERE is_nullable = 1 AND (
           (object_id = OBJECT_ID(N'dbo.CustomerAddresses') AND name IN (N'Latitude', N'Longitude'))
           OR (object_id = OBJECT_ID(N'dbo.Orders')
               AND name IN (N'DeliveryLatitude', N'DeliveryLongitude'))
       )) <> 4
    THROW 51610, N'Migration 014 optional coordinates are missing.', 1;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 15)
    THROW 51611, N'Migration 015 is not recorded.', 1;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 16)
    THROW 51612, N'Migration 016 is not recorded.', 1;

IF COL_LENGTH(N'dbo.CustomerAddresses', N'LocationPrecision') IS NULL
   OR COL_LENGTH(N'dbo.Orders', N'DeliveryLocationPrecision') IS NULL
   OR OBJECT_ID(N'dbo.EmailOutbox', N'U') IS NULL
   OR OBJECT_ID(N'dbo.GeocodingCache', N'U') IS NULL
   OR OBJECT_ID(N'dbo.GeocodingRateLimits', N'U') IS NULL
    THROW 51613, N'Migration 016 schema objects are missing.', 1;

IF (SELECT COUNT(*) FROM sys.check_constraints
    WHERE is_disabled = 0 AND is_not_trusted = 0 AND name IN (
        N'CK_CustomerAddresses_LocationPrecision',
        N'CK_Orders_DeliveryLocationPrecision',
        N'CK_EmailOutbox_Status',
        N'CK_EmailOutbox_Attempts',
        N'CK_GeocodingCache_Precision',
        N'CK_GeocodingCache_Coordinates')) <> 6
    THROW 51614, N'Migration 016 check constraints are missing or disabled.', 1;

IF (SELECT COUNT(*) FROM sys.indexes
    WHERE (object_id = OBJECT_ID(N'dbo.EmailOutbox')
           AND name = N'IX_EmailOutbox_Status_NextAttemptAt')
       OR (object_id = OBJECT_ID(N'dbo.GeocodingCache')
           AND name = N'IX_GeocodingCache_ExpiresAt')) <> 2
    THROW 51615, N'Migration 016 indexes are missing.', 1;

BEGIN TRANSACTION;

INSERT INTO dbo.EmailOutbox
    (Recipient, Subject, Body, Status, Attempts, CreatedAt, NextAttemptAt)
VALUES
    (N'migration-test@example.test', N'Test', N'Test body', 'PENDING', 0,
     SYSUTCDATETIME(), SYSUTCDATETIME());

BEGIN TRY
    INSERT INTO dbo.GeocodingCache (CacheKey, Latitude, Longitude, Precision, ExpiresAt)
    VALUES (REPLICATE('f', 64), NULL, NULL, 'EXACT', SYSUTCDATETIME());
    THROW 51616, N'Invalid geocoding cache entry was accepted.', 1;
END TRY
BEGIN CATCH
    IF ERROR_NUMBER() NOT IN (547)
    BEGIN
        IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
        THROW;
    END;
END CATCH;

IF XACT_STATE() <> 0
    ROLLBACK TRANSACTION;

PRINT N'Migrations 014, 015, and 016 checks passed.';
GO
