-- Run against an isolated test database. All test data is rolled back.
-- A trigger error makes its transaction uncommittable, so each scenario uses
-- a separate transaction.
SET QUOTED_IDENTIFIER ON;
SET NOCOUNT ON;
SET XACT_ABORT OFF;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 10
      AND MigrationName = N'010_saver_active_capacity'
)
BEGIN
    THROW 51120, N'Migration 010 is not recorded in dbo.SchemaMigrations.', 1;
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.triggers
    WHERE object_id = OBJECT_ID(N'dbo.TR_TripOrders_ValidateMembership')
      AND parent_id = OBJECT_ID(N'dbo.TripOrders')
      AND is_disabled = 0
)
BEGIN
    THROW 51121, N'The trip membership trigger is missing or disabled.', 1;
END;
GO

CREATE PROCEDURE #CheckSaverCapacity
    @Scenario varchar(20)
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @Rejected bit = 0;
    DECLARE @TestingRejection bit = 0;

    BEGIN TRY
        BEGIN TRANSACTION;

        DECLARE @Suffix nvarchar(36) = CONVERT(nvarchar(36), NEWID());
        DECLARE @Now datetime2(3) = SYSUTCDATETIME();
        DECLARE @CityId bigint;
        DECLARE @CustomerId bigint;
        DECLARE @RestaurantId bigint;
        DECLARE @TripId bigint;
        DECLARE @OrderId bigint;
        DECLARE @Sequence int = 1;

        INSERT INTO dbo.Cities (Name, StateProvince, CountryCode)
        VALUES (CONCAT(N'Capacity Test ', @Suffix), N'Test State', 'IN');
        SET @CityId = CONVERT(bigint, SCOPE_IDENTITY());

        INSERT INTO dbo.Users (FullName, Email, PasswordHash, UserRole)
        VALUES (
            N'Capacity Test Customer',
            CONCAT(N'capacity-', @Suffix, N'@example.test'),
            N'NOT_AUTHENTICATABLE',
            'CUSTOMER'
        );
        SET @CustomerId = CONVERT(bigint, SCOPE_IDENTITY());

        INSERT INTO dbo.Restaurants (CityId, Name, AddressText)
        VALUES (@CityId, N'Capacity Test Restaurant', N'1 Test Road');
        SET @RestaurantId = CONVERT(bigint, SCOPE_IDENTITY());

        INSERT INTO dbo.DeliveryTrips
            (RestaurantId, DeliveryType, TripStatus, OpenedAt, ClosesAt)
        VALUES
            (@RestaurantId, 'SAVER', 'OPEN', @Now, DATEADD(MINUTE, 10, @Now));
        SET @TripId = CONVERT(bigint, SCOPE_IDENTITY());

        DECLARE @Orders table
        (
            Sequence int NOT NULL PRIMARY KEY,
            OrderId bigint NOT NULL
        );

        WHILE @Sequence <= 6
        BEGIN
            INSERT INTO dbo.Orders
            (
                OrderNumber, CustomerUserId, RestaurantId, DeliveryType, OrderStatus,
                SubtotalAmount, DeliveryFee, DeliveryAddressSnapshot, DeliveryCitySnapshot,
                DeliveryLatitude, DeliveryLongitude
            )
            VALUES
            (
                CONCAT(N'CAP010-', @Sequence, N'-', LEFT(@Suffix, 20)),
                @CustomerId, @RestaurantId, 'SAVER', 'PLACED',
                100.00, 20.00, N'1 Test Road', N'Capacity Test',
                26.912400, 75.787300
            );
            SET @OrderId = CONVERT(bigint, SCOPE_IDENTITY());
            INSERT INTO @Orders (Sequence, OrderId) VALUES (@Sequence, @OrderId);
            SET @Sequence += 1;
        END;

        -- Fill the trip with three active orders.
        INSERT INTO dbo.TripOrders (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
        SELECT @TripId, OrderId, @RestaurantId, 'SAVER', Sequence
        FROM @Orders
        WHERE Sequence <= 3;

        UPDATE dbo.Orders
        SET OrderStatus = 'CANCELLED',
            CancelledAt = @Now,
            CancellationReason = N'Capacity test cancellation.'
        WHERE OrderId = (SELECT OrderId FROM @Orders WHERE Sequence = 1);

        -- Cancelled membership must free capacity for two more orders.
        INSERT INTO dbo.TripOrders (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
        SELECT @TripId, OrderId, @RestaurantId, 'SAVER', Sequence
        FROM @Orders
        WHERE Sequence IN (4, 5);

        IF (
            SELECT COUNT(*)
            FROM dbo.TripOrders AS membership
            INNER JOIN dbo.Orders AS o ON o.OrderId = membership.OrderId
            WHERE membership.TripId = @TripId
              AND o.OrderStatus <> 'CANCELLED'
        ) <> 4
        BEGIN
            THROW 51122, N'Expected four non-cancelled orders after replacing a cancelled order.', 1;
        END;

        IF @Scenario = 'CLOSED'
        BEGIN
            UPDATE dbo.DeliveryTrips
            SET TripStatus = 'CLOSED', ClosedAt = @Now
            WHERE TripId = @TripId;

            -- Free capacity so only the closed status can reject the new member.
            UPDATE dbo.Orders
            SET OrderStatus = 'CANCELLED',
                CancelledAt = @Now,
                CancellationReason = N'Capacity test cancellation.'
            WHERE OrderId = (SELECT OrderId FROM @Orders WHERE Sequence = 2);
        END;

        IF @Scenario IN ('CAPACITY', 'CLOSED')
        BEGIN
            SET @TestingRejection = 1;
            INSERT INTO dbo.TripOrders (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
            SELECT @TripId, OrderId, @RestaurantId, 'SAVER', Sequence
            FROM @Orders
            WHERE Sequence = 6;
        END;

        ROLLBACK TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        IF @TestingRejection = 1 AND ERROR_NUMBER() = 51022
            SET @Rejected = 1;
        ELSE
            THROW;
    END CATCH;

    IF @Scenario IN ('CAPACITY', 'CLOSED') AND @Rejected = 0
    BEGIN
        IF @Scenario = 'CAPACITY'
            THROW 51123, N'The fifth non-cancelled Saver order was not rejected.', 1;
        THROW 51124, N'The closed Saver trip accepted a new order.', 1;
    END;
END;
GO

EXEC #CheckSaverCapacity @Scenario = 'ACTIVE';
EXEC #CheckSaverCapacity @Scenario = 'CAPACITY';
EXEC #CheckSaverCapacity @Scenario = 'CLOSED';

DROP PROCEDURE #CheckSaverCapacity;
PRINT N'Saver active capacity checks passed.';
GO
