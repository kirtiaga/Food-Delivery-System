SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT OFF;

IF (SELECT COUNT(*) FROM dbo.SchemaMigrations WHERE MigrationVersion IN (1, 2, 3, 4, 5, 6)) <> 6
    THROW 51200, N'Expected all six schema migrations to be applied.', 1;

IF COL_LENGTH(N'dbo.Restaurants', N'Latitude') IS NOT NULL
   OR COL_LENGTH(N'dbo.Restaurants', N'Longitude') IS NOT NULL
    THROW 51217, N'Restaurant coordinate columns should be removed.', 1;

IF (SELECT COUNT(*) FROM dbo.SeedHistory WHERE SeedName = N'001_demo_data') <> 1
    THROW 51201, N'Expected the demo seed marker.', 1;

IF (SELECT COUNT(*) FROM dbo.Cities) < 4
   OR (SELECT COUNT(*) FROM dbo.Users WHERE Email LIKE N'demo.%@example.test') <> 9
   OR (SELECT COUNT(*) FROM dbo.CustomerAddresses) < 5
   OR (SELECT COUNT(*) FROM dbo.Restaurants) < 4
   OR (SELECT COUNT(*) FROM dbo.RestaurantUsers) < 4
   OR (SELECT COUNT(*) FROM dbo.RiderProfiles) < 2
   OR (SELECT COUNT(*) FROM dbo.MenuItems) < 5
   OR (SELECT COUNT(*) FROM dbo.Orders) < 9
   OR (SELECT COUNT(*) FROM dbo.DeliveryTrips) < 6
   OR (SELECT COUNT(*) FROM dbo.TripOrders) < 9
   OR (SELECT COUNT(*) FROM dbo.OrderItems) < 9
   OR (SELECT COUNT(*) FROM dbo.Payments) < 9
   OR (SELECT COUNT(*) FROM dbo.OrderStatusHistory) < 33
   OR (SELECT COUNT(*) FROM dbo.CustomerReviews) < 4
BEGIN
    THROW 51202, N'The expected demo seed records are incomplete.', 1;
END;

IF NOT EXISTS (
    SELECT t.TripId
    FROM dbo.DeliveryTrips AS t
    INNER JOIN dbo.TripOrders AS tripOrder
        ON tripOrder.TripId = t.TripId
    WHERE t.DeliveryType = 'SAVER'
        AND t.TripStatus = 'CLOSED'
    GROUP BY t.TripId
    HAVING COUNT(*) = 4
)
BEGIN
    THROW 51203, N'Expected one closed Saver trip containing four orders.', 1;
END;

IF NOT EXISTS (
    SELECT t.TripId
    FROM dbo.DeliveryTrips AS t
    INNER JOIN dbo.TripOrders AS tripOrder
        ON tripOrder.TripId = t.TripId
    WHERE t.DeliveryType = 'SAVER'
        AND t.TripStatus = 'OPEN'
    GROUP BY t.TripId
    HAVING COUNT(*) = 1
)
BEGIN
    THROW 51204, N'Expected a separate OPEN Saver trip with one order.', 1;
END;

DECLARE @FullSaverAnchorLatitude decimal(9,6);
DECLARE @FullSaverAnchorLongitude decimal(9,6);

SELECT
    @FullSaverAnchorLatitude = AnchorLatitude,
    @FullSaverAnchorLongitude = AnchorLongitude
FROM dbo.DeliveryTrips
WHERE DeliveryType = 'SAVER'
    AND TripStatus = 'CLOSED';

IF EXISTS (
    SELECT 1
    FROM dbo.Orders AS o
    INNER JOIN dbo.TripOrders AS tripOrder
        ON tripOrder.OrderId = o.OrderId
    INNER JOIN dbo.DeliveryTrips AS t
        ON t.TripId = tripOrder.TripId
    CROSS APPLY (VALUES (
        2.0 * 6371000.0 * ASIN(SQRT(
            POWER(SIN(RADIANS(CONVERT(float, o.DeliveryLatitude - t.AnchorLatitude)) / 2.0), 2)
            + COS(RADIANS(CONVERT(float, t.AnchorLatitude)))
                * COS(RADIANS(CONVERT(float, o.DeliveryLatitude)))
                * POWER(SIN(RADIANS(CONVERT(float, o.DeliveryLongitude - t.AnchorLongitude)) / 2.0), 2)
        ))
    )) AS distance (Meters)
    WHERE t.DeliveryType = 'SAVER'
        AND t.TripStatus = 'CLOSED'
        AND distance.Meters > 300
)
BEGIN
    THROW 51212, N'A drop in the full Saver trip is outside the 300-meter anchor radius.', 1;
END;

DECLARE @FarDropDistanceMeters float;

SELECT
    @FarDropDistanceMeters = 2.0 * 6371000.0 * ASIN(SQRT(
        POWER(SIN(RADIANS(CONVERT(float, o.DeliveryLatitude - @FullSaverAnchorLatitude)) / 2.0), 2)
        + COS(RADIANS(CONVERT(float, @FullSaverAnchorLatitude)))
            * COS(RADIANS(CONVERT(float, o.DeliveryLatitude)))
            * POWER(SIN(RADIANS(CONVERT(float, o.DeliveryLongitude - @FullSaverAnchorLongitude)) / 2.0), 2)
    ))
FROM dbo.Orders AS o
WHERE o.OrderNumber = N'DEMO-SAVER-005';

IF @FarDropDistanceMeters IS NULL OR @FarDropDistanceMeters <= 300
    THROW 51213, N'The distant Saver sample should be outside the full batch 300-meter radius.', 1;

IF EXISTS (
    SELECT t.TripId
    FROM dbo.DeliveryTrips AS t
    INNER JOIN dbo.TripOrders AS tripOrder
        ON tripOrder.TripId = t.TripId
    WHERE t.DeliveryType = 'EXPRESS'
    GROUP BY t.TripId
    HAVING COUNT(*) <> 1
)
BEGIN
    THROW 51205, N'An Express trip must contain exactly one order.', 1;
END;

IF EXISTS (
    SELECT 1
    FROM dbo.Orders AS o
    WHERE o.OrderNumber LIKE N'DEMO-%'
        AND o.DeliveryFee <> CASE WHEN o.DeliveryType = 'EXPRESS' THEN 40.00 ELSE 20.00 END
)
BEGIN
    THROW 51206, N'Demo order delivery fees do not match the delivery type.', 1;
END;

IF EXISTS (
    SELECT 1
    FROM dbo.Orders AS o
    INNER JOIN dbo.Payments AS p
        ON p.OrderId = o.OrderId
    WHERE o.OrderNumber LIKE N'DEMO-%'
        AND (
            (o.OrderStatus = 'DELIVERED' AND p.PaymentStatus <> 'PAID')
            OR (o.OrderStatus <> 'DELIVERED' AND p.PaymentStatus <> 'PENDING')
        )
)
BEGIN
    THROW 51207, N'Demo payment status does not match order delivery status.', 1;
END;

DECLARE @AdminRoleAccepted bit = 0;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO dbo.Users (FullName, Email, PasswordHash, UserRole)
    VALUES (N'Admin Role Test', N'constraint.admin@example.test', N'NOT_AUTHENTICATABLE', 'ADMIN');

    ROLLBACK TRANSACTION;
    SET @AdminRoleAccepted = 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;

IF @AdminRoleAccepted = 0
    THROW 51214, N'The ADMIN role constraint test did not pass.', 1;

IF EXISTS (
    SELECT 1
    FROM dbo.Users
    WHERE Email LIKE N'demo.%@example.test'
        AND ApprovalStatus <> 'APPROVED'
)
    THROW 51215, N'Existing demo accounts should default to APPROVED.', 1;

DECLARE @InvalidApprovalStatusRejected bit = 0;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO dbo.Users (FullName, Email, PasswordHash, UserRole, ApprovalStatus)
    VALUES (
        N'Invalid Approval Test',
        N'constraint.approval@example.test',
        N'NOT_AUTHENTICATABLE',
        'CUSTOMER',
        'WAITING'
    );

    ROLLBACK TRANSACTION;
    THROW 51994, N'The invalid approval status was not rejected.', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    IF ERROR_NUMBER() = 547
        SET @InvalidApprovalStatusRejected = 1;
    ELSE
        THROW;
END CATCH;

IF @InvalidApprovalStatusRejected = 0
    THROW 51216, N'The approval status constraint test did not pass.', 1;

DECLARE @InvalidRoleRejected bit = 0;

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO dbo.Users (FullName, Email, PasswordHash, UserRole)
    VALUES (N'Invalid Role Test', N'constraint.role@example.test', N'NOT_AUTHENTICATABLE', 'UNKNOWN');

    ROLLBACK TRANSACTION;
    THROW 51990, N'The invalid role was not rejected.', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    IF ERROR_NUMBER() = 547
        SET @InvalidRoleRejected = 1;
    ELSE
        THROW;
END CATCH;

IF @InvalidRoleRejected = 0
    THROW 51208, N'The user role constraint test did not pass.', 1;

DECLARE @NegativePriceRejected bit = 0;
DECLARE @GreenBowlId bigint;

SELECT @GreenBowlId = RestaurantId
FROM dbo.Restaurants
WHERE Name = N'Green Bowl';

BEGIN TRY
    BEGIN TRANSACTION;

    INSERT INTO dbo.MenuItems (RestaurantId, Name, CurrentPrice)
    VALUES (@GreenBowlId, N'Constraint Test Negative Price', -1.00);

    ROLLBACK TRANSACTION;
    THROW 51991, N'The negative menu price was not rejected.', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    IF ERROR_NUMBER() = 547
        SET @NegativePriceRejected = 1;
    ELSE
        THROW;
END CATCH;

IF @NegativePriceRejected = 0
    THROW 51209, N'The menu price constraint test did not pass.', 1;

DECLARE @ClosedSaverTripId bigint;
DECLARE @CurryCornerId bigint;
DECLARE @CustomerUserId bigint;
DECLARE @CustomerAddressId bigint;
DECLARE @AddressText nvarchar(500);
DECLARE @CityName nvarchar(100);
DECLARE @Latitude decimal(9,6);
DECLARE @Longitude decimal(9,6);
DECLARE @TestOrderId bigint;
DECLARE @CapacityRejected bit = 0;

SELECT TOP (1)
    @ClosedSaverTripId = t.TripId,
    @CurryCornerId = t.RestaurantId
FROM dbo.DeliveryTrips AS t
WHERE t.DeliveryType = 'SAVER'
    AND t.TripStatus = 'CLOSED';

SELECT TOP (1)
    @CustomerUserId = u.UserId,
    @CustomerAddressId = a.AddressId,
    @AddressText = a.AddressText,
    @CityName = c.Name,
    @Latitude = a.Latitude,
    @Longitude = a.Longitude
FROM dbo.Users AS u
INNER JOIN dbo.CustomerAddresses AS a
    ON a.CustomerUserId = u.UserId
INNER JOIN dbo.Cities AS c
    ON c.CityId = a.CityId
WHERE u.Email = N'demo.customer01@example.test';

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.DeliveryTrips
    SET TripStatus = 'OPEN',
        ClosesAt = DATEADD(MINUTE, 10, SYSUTCDATETIME()),
        ClosedAt = NULL
    WHERE TripId = @ClosedSaverTripId;

    INSERT INTO dbo.Orders
    (
        OrderNumber,
        CustomerUserId,
        RestaurantId,
        CustomerAddressId,
        DeliveryType,
        OrderStatus,
        SubtotalAmount,
        DeliveryFee,
        TaxAmount,
        DiscountAmount,
        DeliveryAddressSnapshot,
        DeliveryCitySnapshot,
        DeliveryLatitude,
        DeliveryLongitude
    )
    VALUES
    (
        CONCAT(N'CAP-', CONVERT(nvarchar(36), NEWID())),
        @CustomerUserId,
        @CurryCornerId,
        @CustomerAddressId,
        'SAVER',
        'PLACED',
        100.00,
        20.00,
        0.00,
        0.00,
        @AddressText,
        @CityName,
        @Latitude,
        @Longitude
    );

    SET @TestOrderId = CONVERT(bigint, SCOPE_IDENTITY());

    INSERT INTO dbo.TripOrders
        (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
    VALUES
        (@ClosedSaverTripId, @TestOrderId, @CurryCornerId, 'SAVER', 5);

    ROLLBACK TRANSACTION;
    THROW 51992, N'The fifth Saver order was not rejected.', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    IF ERROR_NUMBER() = 51022
        SET @CapacityRejected = 1;
    ELSE
        THROW;
END CATCH;

IF @CapacityRejected = 0
    THROW 51210, N'The Saver trip capacity trigger test did not pass.', 1;

DECLARE @OpenSaverTripId bigint;
DECLARE @OtherRestaurantId bigint;
DECLARE @CrossRestaurantRejected bit = 0;

SELECT TOP (1) @OpenSaverTripId = TripId
FROM dbo.DeliveryTrips
WHERE DeliveryType = 'SAVER'
    AND TripStatus = 'OPEN';

SELECT @OtherRestaurantId = RestaurantId
FROM dbo.Restaurants
WHERE Name = N'Green Bowl';

BEGIN TRY
    BEGIN TRANSACTION;

    UPDATE dbo.DeliveryTrips
    SET ClosesAt = DATEADD(MINUTE, 10, SYSUTCDATETIME())
    WHERE TripId = @OpenSaverTripId;

    INSERT INTO dbo.Orders
    (
        OrderNumber,
        CustomerUserId,
        RestaurantId,
        CustomerAddressId,
        DeliveryType,
        OrderStatus,
        SubtotalAmount,
        DeliveryFee,
        TaxAmount,
        DiscountAmount,
        DeliveryAddressSnapshot,
        DeliveryCitySnapshot,
        DeliveryLatitude,
        DeliveryLongitude
    )
    VALUES
    (
        CONCAT(N'FK-', CONVERT(nvarchar(36), NEWID())),
        @CustomerUserId,
        @OtherRestaurantId,
        @CustomerAddressId,
        'SAVER',
        'PLACED',
        100.00,
        20.00,
        0.00,
        0.00,
        @AddressText,
        @CityName,
        @Latitude,
        @Longitude
    );

    SET @TestOrderId = CONVERT(bigint, SCOPE_IDENTITY());

    INSERT INTO dbo.TripOrders
        (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
    VALUES
        (@OpenSaverTripId, @TestOrderId, @OtherRestaurantId, 'SAVER', 2);

    ROLLBACK TRANSACTION;
    THROW 51993, N'The cross-restaurant trip assignment was not rejected.', 1;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    IF ERROR_NUMBER() = 547
        SET @CrossRestaurantRejected = 1;
    ELSE
        THROW;
END CATCH;

IF @CrossRestaurantRejected = 0
    THROW 51211, N'The same-restaurant trip membership test did not pass.', 1;

PRINT N'All schema and demo-data checks passed.';
