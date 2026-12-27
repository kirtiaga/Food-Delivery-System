-- Record location precision, persist notification emails, and share geocoding state.
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 14)
   OR NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 15)
BEGIN
    THROW 51600, N'Apply migrations 014 and 015 before migration 016.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1 FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 16
    )
    BEGIN
        PRINT N'Migration 16 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    ALTER TABLE dbo.CustomerAddresses ADD LocationPrecision varchar(12) NULL;
    ALTER TABLE dbo.Orders ADD DeliveryLocationPrecision varchar(12) NULL;

    EXEC(N'
        ALTER TABLE dbo.CustomerAddresses WITH CHECK
            ADD CONSTRAINT CK_CustomerAddresses_LocationPrecision
            CHECK (LocationPrecision IS NULL OR LocationPrecision IN (''EXACT'', ''APPROXIMATE'', ''NONE''));
        ALTER TABLE dbo.Orders WITH CHECK
            ADD CONSTRAINT CK_Orders_DeliveryLocationPrecision
            CHECK (DeliveryLocationPrecision IS NULL OR DeliveryLocationPrecision IN (''EXACT'', ''APPROXIMATE'', ''NONE''));
    ');

    CREATE TABLE dbo.EmailOutbox
    (
        EmailOutboxId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_EmailOutbox PRIMARY KEY,
        Recipient nvarchar(320) NOT NULL,
        Subject nvarchar(500) NOT NULL,
        Body nvarchar(max) NOT NULL,
        Status varchar(12) NOT NULL,
        Attempts int NOT NULL,
        CreatedAt datetime2(3) NOT NULL,
        NextAttemptAt datetime2(3) NOT NULL,
        SentAt datetime2(3) NULL,
        LockToken varchar(32) NULL,
        LastError varchar(100) NULL,
        CONSTRAINT CK_EmailOutbox_Status CHECK (Status IN ('PENDING', 'SENDING', 'SENT', 'FAILED')),
        CONSTRAINT CK_EmailOutbox_Attempts CHECK (Attempts >= 0)
    );

    CREATE INDEX IX_EmailOutbox_Status_NextAttemptAt
        ON dbo.EmailOutbox (Status, NextAttemptAt);

    CREATE TABLE dbo.GeocodingCache
    (
        CacheKey varchar(64) NOT NULL
            CONSTRAINT PK_GeocodingCache PRIMARY KEY,
        Latitude decimal(9,6) NULL,
        Longitude decimal(9,6) NULL,
        Precision varchar(12) NOT NULL,
        ExpiresAt datetime2(3) NOT NULL,
        CONSTRAINT CK_GeocodingCache_Precision CHECK (Precision IN ('EXACT', 'APPROXIMATE', 'NONE')),
        CONSTRAINT CK_GeocodingCache_Coordinates CHECK (
            (Latitude IS NULL AND Longitude IS NULL AND Precision = 'NONE')
            OR (Latitude IS NOT NULL AND Longitude IS NOT NULL AND Precision <> 'NONE')
        )
    );

    CREATE INDEX IX_GeocodingCache_ExpiresAt ON dbo.GeocodingCache (ExpiresAt);

    CREATE TABLE dbo.GeocodingRateLimits
    (
        ProviderKey varchar(64) NOT NULL
            CONSTRAINT PK_GeocodingRateLimits PRIMARY KEY,
        NextRequestAt datetime2(3) NOT NULL
    );

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (16, N'016_location_precision_email_outbox_geocoding');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
