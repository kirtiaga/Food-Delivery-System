SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 1
)
BEGIN
    THROW 51020, N'Apply migration 001_initial_schema.sql before migration 002.', 1;
END;

GO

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
        GROUP BY
            t.TripId,
            t.DeliveryType,
            t.TripStatus,
            t.ClosesAt
        HAVING COUNT(tripOrder.OrderId) >
                   CASE WHEN t.DeliveryType = 'EXPRESS' THEN 1 ELSE 4 END
            OR (
                t.DeliveryType = 'SAVER'
                AND (t.TripStatus <> 'OPEN' OR t.ClosesAt <= @Now)
            )
            OR (
                t.DeliveryType = 'EXPRESS'
                AND t.TripStatus <> 'CLOSED'
            )
    )
    BEGIN
        THROW 51022, N'Trip membership violates delivery type, status, expiry, or capacity rules.', 1;
    END;
END;
GO

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 2
)
BEGIN
    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (2, N'002_trip_membership_guard');
END;
GO
