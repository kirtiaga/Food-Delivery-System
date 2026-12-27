-- Enforces at most one active trip per rider.
-- If existing duplicates are found, the migration stops without changing data.
-- Resolve those duplicates and rerun this migration.
-- To reverse, drop UX_DeliveryTrips_Rider_Active and delete version 11
-- from dbo.SchemaMigrations.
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
    WHERE MigrationVersion = 10
)
BEGIN
    THROW 51050, N'Apply migration 010 before migration 011.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 11
    )
    BEGIN
        PRINT N'Migration 11 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    IF EXISTS (
        SELECT 1
        FROM dbo.DeliveryTrips WITH (TABLOCKX, HOLDLOCK)
        WHERE RiderUserId IS NOT NULL
          AND TripStatus IN ('ASSIGNED', 'IN_PROGRESS')
        GROUP BY RiderUserId
        HAVING COUNT(*) > 1
    )
    BEGIN
        THROW 51110, N'A rider has multiple active trips. Resolve duplicate active trips and rerun migration 011.', 1;
    END;

    CREATE UNIQUE NONCLUSTERED INDEX UX_DeliveryTrips_Rider_Active
        ON dbo.DeliveryTrips (RiderUserId)
        WHERE RiderUserId IS NOT NULL
          AND TripStatus IN ('ASSIGNED', 'IN_PROGRESS');

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (11, N'011_rider_single_active_trip');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
