-- Capacity counts only orders that have not been cancelled.
-- To reverse, restore the trigger from 002_trip_membership_guard.sql and delete
-- version 10 from dbo.SchemaMigrations.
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
    WHERE MigrationVersion = 9
)
BEGIN
    THROW 51050, N'Apply migration 009 before migration 010.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 10
    )
    BEGIN
        PRINT N'Migration 10 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    EXEC sys.sp_executesql N'
CREATE OR ALTER TRIGGER dbo.TR_TripOrders_ValidateMembership
ON dbo.TripOrders
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @NewTripIds table
    (
        TripId bigint NOT NULL PRIMARY KEY
    );

    INSERT INTO @NewTripIds (TripId)
    SELECT DISTINCT i.TripId
    FROM inserted AS i
    LEFT JOIN deleted AS d
        ON d.TripId = i.TripId
        AND d.OrderId = i.OrderId
    WHERE d.OrderId IS NULL;

    IF NOT EXISTS (SELECT 1 FROM @NewTripIds)
        RETURN;

    DECLARE @Now datetime2(3) = SYSUTCDATETIME();

    IF EXISTS (
        SELECT 1
        FROM @NewTripIds AS n
        INNER JOIN dbo.DeliveryTrips AS t WITH (UPDLOCK, HOLDLOCK)
            ON t.TripId = n.TripId
        LEFT JOIN dbo.TripOrders AS tripOrder
            ON tripOrder.TripId = t.TripId
           AND EXISTS (
                SELECT 1
                FROM dbo.Orders AS o
                WHERE o.OrderId = tripOrder.OrderId
                  AND o.OrderStatus <> ''CANCELLED''
           )
        GROUP BY
            t.TripId,
            t.DeliveryType,
            t.TripStatus,
            t.ClosesAt
        HAVING COUNT(tripOrder.OrderId) >
                   CASE WHEN t.DeliveryType = ''EXPRESS'' THEN 1 ELSE 4 END
            OR (
                t.DeliveryType = ''SAVER''
                AND (t.TripStatus <> ''OPEN'' OR t.ClosesAt <= @Now)
            )
            OR (
                t.DeliveryType = ''EXPRESS''
                AND t.TripStatus <> ''CLOSED''
            )
    )
    BEGIN
        THROW 51022, N''Trip membership violates delivery type, status, expiry, or capacity rules.'', 1;
    END;
END;';

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (10, N'010_saver_active_capacity');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
