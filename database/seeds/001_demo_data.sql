SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SeedHistory
        WHERE SeedName = N'001_demo_data'
    )
    BEGIN
        PRINT N'Demo seed 001 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 2
    )
    BEGIN
        THROW 51100, N'Apply schema migrations 001 and 002 before the demo seed.', 1;
    END;

    DECLARE @Now datetime2(3) = SYSUTCDATETIME();
    DECLARE @SaverBatchOpenedAt datetime2(3) = DATEADD(MINUTE, -2, @Now);
    DECLARE @SaverBatchClosesAt datetime2(3) = DATEADD(MINUTE, 10, @SaverBatchOpenedAt);
    DECLARE @SaverBatchClosedAt datetime2(3) = DATEADD(SECOND, 90, @SaverBatchOpenedAt);
    DECLARE @OpenTripOpenedAt datetime2(3) = DATEADD(SECOND, -30, @Now);
    DECLARE @OpenTripClosesAt datetime2(3) = DATEADD(MINUTE, 10, @OpenTripOpenedAt);
    DECLARE @ExpressPlacedAt datetime2(3) = DATEADD(HOUR, -4, @Now);
    DECLARE @ExpressAcceptedAt datetime2(3) = DATEADD(MINUTE, 5, @ExpressPlacedAt);
    DECLARE @ExpressPreparingAt datetime2(3) = DATEADD(MINUTE, 15, @ExpressPlacedAt);
    DECLARE @ExpressOutForDeliveryAt datetime2(3) = DATEADD(MINUTE, 30, @ExpressPlacedAt);
    DECLARE @ExpressCompletedAt datetime2(3) = DATEADD(MINUTE, 45, @ExpressPlacedAt);

    DECLARE @Cities table
    (
        CityId bigint NOT NULL PRIMARY KEY,
        Name nvarchar(100) NOT NULL UNIQUE
    );

    INSERT INTO dbo.Cities (Name, StateProvince, CountryCode)
    OUTPUT INSERTED.CityId, INSERTED.Name
        INTO @Cities (CityId, Name)
    VALUES
        (N'Bengaluru', N'Karnataka', 'IN'),
        (N'Mumbai', N'Maharashtra', 'IN'),
        (N'Pune', N'Maharashtra', 'IN'),
        (N'Hyderabad', N'Telangana', 'IN');

    DECLARE @Users table
    (
        UserId bigint NOT NULL PRIMARY KEY,
        Email nvarchar(254) NOT NULL UNIQUE,
        UserRole varchar(12) NOT NULL
    );

    INSERT INTO dbo.Users (FullName, Email, Phone, PasswordHash, UserRole)
    OUTPUT INSERTED.UserId, INSERTED.Email, INSERTED.UserRole
        INTO @Users (UserId, Email, UserRole)
    VALUES
        (N'Demo Customer 01', N'demo.customer01@example.test', N'+910000000001', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'CUSTOMER'),
        (N'Demo Customer 02', N'demo.customer02@example.test', N'+910000000002', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'CUSTOMER'),
        (N'Demo Customer 03', N'demo.customer03@example.test', N'+910000000003', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'CUSTOMER'),
        (N'Demo Customer 04', N'demo.customer04@example.test', N'+910000000004', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'CUSTOMER'),
        (N'Demo Customer 05', N'demo.customer05@example.test', N'+910000000005', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'CUSTOMER'),
        (N'Demo Restaurant Manager 01', N'demo.restaurant01@example.test', N'+910000000006', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'RESTAURANT'),
        (N'Demo Restaurant Manager 02', N'demo.restaurant02@example.test', N'+910000000007', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'RESTAURANT'),
        (N'Demo Rider 01', N'demo.rider01@example.test', N'+910000000008', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'RIDER'),
        (N'Demo Rider 02', N'demo.rider02@example.test', N'+910000000009', N'DEMO_ONLY_NOT_AUTHENTICATABLE', 'RIDER');

    DECLARE @BengaluruCityId bigint;
    DECLARE @Customer01Id bigint;
    DECLARE @Customer02Id bigint;
    DECLARE @Customer03Id bigint;
    DECLARE @Customer04Id bigint;
    DECLARE @Customer05Id bigint;
    DECLARE @RestaurantManager01Id bigint;
    DECLARE @RestaurantManager02Id bigint;
    DECLARE @Rider01Id bigint;
    DECLARE @Rider02Id bigint;

    SELECT @BengaluruCityId = CityId FROM @Cities WHERE Name = N'Bengaluru';
    SELECT @Customer01Id = UserId FROM @Users WHERE Email = N'demo.customer01@example.test';
    SELECT @Customer02Id = UserId FROM @Users WHERE Email = N'demo.customer02@example.test';
    SELECT @Customer03Id = UserId FROM @Users WHERE Email = N'demo.customer03@example.test';
    SELECT @Customer04Id = UserId FROM @Users WHERE Email = N'demo.customer04@example.test';
    SELECT @Customer05Id = UserId FROM @Users WHERE Email = N'demo.customer05@example.test';
    SELECT @RestaurantManager01Id = UserId FROM @Users WHERE Email = N'demo.restaurant01@example.test';
    SELECT @RestaurantManager02Id = UserId FROM @Users WHERE Email = N'demo.restaurant02@example.test';
    SELECT @Rider01Id = UserId FROM @Users WHERE Email = N'demo.rider01@example.test';
    SELECT @Rider02Id = UserId FROM @Users WHERE Email = N'demo.rider02@example.test';

    INSERT INTO dbo.RiderProfiles (UserId, VehicleType, IsAvailable)
    VALUES
        (@Rider01Id, 'MOTORCYCLE', 1),
        (@Rider02Id, 'BICYCLE', 1);

    DECLARE @Restaurants table
    (
        RestaurantId bigint NOT NULL PRIMARY KEY,
        Name nvarchar(150) NOT NULL UNIQUE
    );

    INSERT INTO dbo.Restaurants
        (CityId, Name, AddressText, Latitude, Longitude)
    OUTPUT INSERTED.RestaurantId, INSERTED.Name
        INTO @Restaurants (RestaurantId, Name)
    VALUES
        (@BengaluruCityId, N'Curry Corner', N'12 Sample Road, Bengaluru', 12.971600, 77.594600),
        (@BengaluruCityId, N'Green Bowl', N'25 Garden Street, Bengaluru', 12.935200, 77.624500),
        (@BengaluruCityId, N'Coastal Kitchen', N'8 Lake View Road, Bengaluru', 12.985000, 77.605000),
        (@BengaluruCityId, N'Dosa House', N'41 Market Lane, Bengaluru', 12.950000, 77.580000);

    DECLARE @CurryCornerId bigint;
    DECLARE @GreenBowlId bigint;
    DECLARE @CoastalKitchenId bigint;
    DECLARE @DosaHouseId bigint;

    SELECT @CurryCornerId = RestaurantId FROM @Restaurants WHERE Name = N'Curry Corner';
    SELECT @GreenBowlId = RestaurantId FROM @Restaurants WHERE Name = N'Green Bowl';
    SELECT @CoastalKitchenId = RestaurantId FROM @Restaurants WHERE Name = N'Coastal Kitchen';
    SELECT @DosaHouseId = RestaurantId FROM @Restaurants WHERE Name = N'Dosa House';

    INSERT INTO dbo.RestaurantUsers (RestaurantId, UserId, StaffRole)
    VALUES
        (@CurryCornerId, @RestaurantManager01Id, 'OWNER'),
        (@GreenBowlId, @RestaurantManager01Id, 'MANAGER'),
        (@CoastalKitchenId, @RestaurantManager02Id, 'OWNER'),
        (@DosaHouseId, @RestaurantManager02Id, 'MANAGER');

    DECLARE @Addresses table
    (
        AddressId bigint NOT NULL PRIMARY KEY,
        CustomerUserId bigint NOT NULL,
        CityId bigint NOT NULL,
        Label nvarchar(50) NOT NULL,
        AddressText nvarchar(500) NOT NULL,
        Latitude decimal(9,6) NOT NULL,
        Longitude decimal(9,6) NOT NULL,
        UNIQUE (CustomerUserId, Label)
    );

    INSERT INTO dbo.CustomerAddresses
        (CustomerUserId, CityId, Label, AddressText, Latitude, Longitude, IsDefault)
    OUTPUT
        INSERTED.AddressId,
        INSERTED.CustomerUserId,
        INSERTED.CityId,
        INSERTED.Label,
        INSERTED.AddressText,
        INSERTED.Latitude,
        INSERTED.Longitude
        INTO @Addresses
            (AddressId, CustomerUserId, CityId, Label, AddressText, Latitude, Longitude)
    VALUES
        (@Customer01Id, @BengaluruCityId, N'Home', N'1 Demo Street, Indiranagar, Bengaluru', 12.971700, 77.594700, 1),
        (@Customer02Id, @BengaluruCityId, N'Home', N'2 Demo Street, Indiranagar, Bengaluru', 12.972000, 77.594900, 1),
        (@Customer03Id, @BengaluruCityId, N'Home', N'3 Demo Street, Indiranagar, Bengaluru', 12.972200, 77.595100, 1),
        (@Customer04Id, @BengaluruCityId, N'Home', N'4 Demo Street, Indiranagar, Bengaluru', 12.972500, 77.595200, 1),
        (@Customer05Id, @BengaluruCityId, N'Home', N'5 Demo Street, Whitefield, Bengaluru', 12.995000, 77.630000, 1);

    DECLARE @MenuItems table
    (
        MenuItemId bigint NOT NULL PRIMARY KEY,
        RestaurantId bigint NOT NULL,
        Name nvarchar(150) NOT NULL,
        UNIQUE (RestaurantId, Name)
    );

    INSERT INTO dbo.MenuItems (RestaurantId, Name, Description, CurrentPrice)
    OUTPUT INSERTED.MenuItemId, INSERTED.RestaurantId, INSERTED.Name
        INTO @MenuItems (MenuItemId, RestaurantId, Name)
    VALUES
        (@CurryCornerId, N'Paneer Biryani', N'Demo menu item', 240.00),
        (@CurryCornerId, N'Masala Dosa', N'Demo menu item', 90.00),
        (@CurryCornerId, N'Veg Thali', N'Demo menu item', 180.00),
        (@CurryCornerId, N'Gulab Jamun', N'Demo menu item', 60.00),
        (@GreenBowlId, N'Millet Bowl', N'Demo menu item', 220.00);

    DECLARE @Trips table
    (
        TripCode varchar(30) NOT NULL PRIMARY KEY,
        TripId bigint NOT NULL UNIQUE,
        RestaurantId bigint NOT NULL,
        DeliveryType varchar(10) NOT NULL
    );

    DECLARE @CapturedTrip table (TripId bigint NOT NULL);

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, AnchorLatitude, AnchorLongitude, OpenedAt, ClosesAt)
    OUTPUT INSERTED.TripId INTO @CapturedTrip (TripId)
    VALUES
        (@CurryCornerId, 'SAVER', 'OPEN', 12.971600, 77.594600, @SaverBatchOpenedAt, @SaverBatchClosesAt);
    INSERT INTO @Trips (TripCode, TripId, RestaurantId, DeliveryType)
    SELECT 'SAVER_FULL', TripId, @CurryCornerId, 'SAVER' FROM @CapturedTrip;
    DELETE FROM @CapturedTrip;

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, AnchorLatitude, AnchorLongitude, OpenedAt, ClosesAt)
    OUTPUT INSERTED.TripId INTO @CapturedTrip (TripId)
    VALUES
        (@CurryCornerId, 'SAVER', 'OPEN', 12.995000, 77.630000, @OpenTripOpenedAt, @OpenTripClosesAt);
    INSERT INTO @Trips (TripCode, TripId, RestaurantId, DeliveryType)
    SELECT 'SAVER_OPEN_FAR', TripId, @CurryCornerId, 'SAVER' FROM @CapturedTrip;
    DELETE FROM @CapturedTrip;

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, OpenedAt, ClosesAt, ClosedAt)
    OUTPUT INSERTED.TripId INTO @CapturedTrip (TripId)
    VALUES
        (@GreenBowlId, 'EXPRESS', 'CLOSED', @ExpressPlacedAt, @ExpressPlacedAt, @ExpressPlacedAt);
    INSERT INTO @Trips (TripCode, TripId, RestaurantId, DeliveryType)
    SELECT 'EXPRESS_01', TripId, @GreenBowlId, 'EXPRESS' FROM @CapturedTrip;
    DELETE FROM @CapturedTrip;

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, OpenedAt, ClosesAt, ClosedAt)
    OUTPUT INSERTED.TripId INTO @CapturedTrip (TripId)
    VALUES
        (@GreenBowlId, 'EXPRESS', 'CLOSED', @ExpressPlacedAt, @ExpressPlacedAt, @ExpressPlacedAt);
    INSERT INTO @Trips (TripCode, TripId, RestaurantId, DeliveryType)
    SELECT 'EXPRESS_02', TripId, @GreenBowlId, 'EXPRESS' FROM @CapturedTrip;
    DELETE FROM @CapturedTrip;

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, OpenedAt, ClosesAt, ClosedAt)
    OUTPUT INSERTED.TripId INTO @CapturedTrip (TripId)
    VALUES
        (@GreenBowlId, 'EXPRESS', 'CLOSED', @ExpressPlacedAt, @ExpressPlacedAt, @ExpressPlacedAt);
    INSERT INTO @Trips (TripCode, TripId, RestaurantId, DeliveryType)
    SELECT 'EXPRESS_03', TripId, @GreenBowlId, 'EXPRESS' FROM @CapturedTrip;
    DELETE FROM @CapturedTrip;

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, OpenedAt, ClosesAt, ClosedAt)
    OUTPUT INSERTED.TripId INTO @CapturedTrip (TripId)
    VALUES
        (@GreenBowlId, 'EXPRESS', 'CLOSED', @ExpressPlacedAt, @ExpressPlacedAt, @ExpressPlacedAt);
    INSERT INTO @Trips (TripCode, TripId, RestaurantId, DeliveryType)
    SELECT 'EXPRESS_04', TripId, @GreenBowlId, 'EXPRESS' FROM @CapturedTrip;
    DELETE FROM @CapturedTrip;

    DECLARE @Orders table
    (
        OrderNumber nvarchar(40) NOT NULL PRIMARY KEY,
        OrderId bigint NOT NULL UNIQUE,
        CustomerUserId bigint NOT NULL,
        RestaurantId bigint NOT NULL,
        DeliveryType varchar(10) NOT NULL,
        OrderStatus varchar(24) NOT NULL
    );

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
        DeliveryLongitude,
        PlacedAt
    )
    OUTPUT
        INSERTED.OrderNumber,
        INSERTED.OrderId,
        INSERTED.CustomerUserId,
        INSERTED.RestaurantId,
        INSERTED.DeliveryType,
        INSERTED.OrderStatus
        INTO @Orders
            (OrderNumber, OrderId, CustomerUserId, RestaurantId, DeliveryType, OrderStatus)
    SELECT
        v.OrderNumber,
        u.UserId,
        r.RestaurantId,
        a.AddressId,
        v.DeliveryType,
        v.OrderStatus,
        v.SubtotalAmount,
        v.DeliveryFee,
        0,
        0,
        a.AddressText,
        N'Bengaluru',
        a.Latitude,
        a.Longitude,
        v.PlacedAt
    FROM (VALUES
        (N'DEMO-SAVER-001', N'demo.customer01@example.test', N'Home', N'Curry Corner', 'SAVER', 'PREPARING', CONVERT(decimal(12,2), 240.00), CONVERT(decimal(12,2), 20.00), DATEADD(SECOND, 10, @SaverBatchOpenedAt)),
        (N'DEMO-SAVER-002', N'demo.customer02@example.test', N'Home', N'Curry Corner', 'SAVER', 'PREPARING', CONVERT(decimal(12,2), 90.00), CONVERT(decimal(12,2), 20.00), DATEADD(SECOND, 25, @SaverBatchOpenedAt)),
        (N'DEMO-SAVER-003', N'demo.customer03@example.test', N'Home', N'Curry Corner', 'SAVER', 'PREPARING', CONVERT(decimal(12,2), 180.00), CONVERT(decimal(12,2), 20.00), DATEADD(SECOND, 40, @SaverBatchOpenedAt)),
        (N'DEMO-SAVER-004', N'demo.customer04@example.test', N'Home', N'Curry Corner', 'SAVER', 'PREPARING', CONVERT(decimal(12,2), 60.00), CONVERT(decimal(12,2), 20.00), DATEADD(SECOND, 60, @SaverBatchOpenedAt)),
        (N'DEMO-SAVER-005', N'demo.customer05@example.test', N'Home', N'Curry Corner', 'SAVER', 'PLACED', CONVERT(decimal(12,2), 240.00), CONVERT(decimal(12,2), 20.00), DATEADD(SECOND, 15, @OpenTripOpenedAt)),
        (N'DEMO-EXPRESS-001', N'demo.customer01@example.test', N'Home', N'Green Bowl', 'EXPRESS', 'DELIVERED', CONVERT(decimal(12,2), 220.00), CONVERT(decimal(12,2), 40.00), @ExpressPlacedAt),
        (N'DEMO-EXPRESS-002', N'demo.customer02@example.test', N'Home', N'Green Bowl', 'EXPRESS', 'DELIVERED', CONVERT(decimal(12,2), 220.00), CONVERT(decimal(12,2), 40.00), @ExpressPlacedAt),
        (N'DEMO-EXPRESS-003', N'demo.customer03@example.test', N'Home', N'Green Bowl', 'EXPRESS', 'DELIVERED', CONVERT(decimal(12,2), 220.00), CONVERT(decimal(12,2), 40.00), @ExpressPlacedAt),
        (N'DEMO-EXPRESS-004', N'demo.customer04@example.test', N'Home', N'Green Bowl', 'EXPRESS', 'DELIVERED', CONVERT(decimal(12,2), 220.00), CONVERT(decimal(12,2), 40.00), @ExpressPlacedAt)
    ) AS v
        (OrderNumber, CustomerEmail, AddressLabel, RestaurantName, DeliveryType, OrderStatus, SubtotalAmount, DeliveryFee, PlacedAt)
    INNER JOIN @Users AS u
        ON u.Email = v.CustomerEmail
    INNER JOIN @Restaurants AS r
        ON r.Name = v.RestaurantName
    INNER JOIN @Addresses AS a
        ON a.CustomerUserId = u.UserId
        AND a.Label = v.AddressLabel;

    INSERT INTO dbo.OrderItems
        (OrderId, MenuItemId, ItemNameSnapshot, UnitPriceSnapshot, Quantity)
    SELECT
        o.OrderId,
        m.MenuItemId,
        m.Name,
        mi.CurrentPrice,
        1
    FROM (VALUES
        (N'DEMO-SAVER-001', N'Curry Corner', N'Paneer Biryani'),
        (N'DEMO-SAVER-002', N'Curry Corner', N'Masala Dosa'),
        (N'DEMO-SAVER-003', N'Curry Corner', N'Veg Thali'),
        (N'DEMO-SAVER-004', N'Curry Corner', N'Gulab Jamun'),
        (N'DEMO-SAVER-005', N'Curry Corner', N'Paneer Biryani'),
        (N'DEMO-EXPRESS-001', N'Green Bowl', N'Millet Bowl'),
        (N'DEMO-EXPRESS-002', N'Green Bowl', N'Millet Bowl'),
        (N'DEMO-EXPRESS-003', N'Green Bowl', N'Millet Bowl'),
        (N'DEMO-EXPRESS-004', N'Green Bowl', N'Millet Bowl')
    ) AS v (OrderNumber, RestaurantName, MenuItemName)
    INNER JOIN @Orders AS o
        ON o.OrderNumber = v.OrderNumber
    INNER JOIN @Restaurants AS r
        ON r.Name = v.RestaurantName
    INNER JOIN @MenuItems AS m
        ON m.RestaurantId = r.RestaurantId
        AND m.Name = v.MenuItemName
    INNER JOIN dbo.MenuItems AS mi
        ON mi.MenuItemId = m.MenuItemId;

    INSERT INTO dbo.TripOrders
        (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
    SELECT
        t.TripId,
        o.OrderId,
        o.RestaurantId,
        o.DeliveryType,
        v.DropSequence
    FROM (VALUES
        ('SAVER_FULL', N'DEMO-SAVER-001', 1),
        ('SAVER_FULL', N'DEMO-SAVER-002', 2),
        ('SAVER_FULL', N'DEMO-SAVER-003', 3),
        ('SAVER_FULL', N'DEMO-SAVER-004', 4),
        ('SAVER_OPEN_FAR', N'DEMO-SAVER-005', 1),
        ('EXPRESS_01', N'DEMO-EXPRESS-001', 1),
        ('EXPRESS_02', N'DEMO-EXPRESS-002', 1),
        ('EXPRESS_03', N'DEMO-EXPRESS-003', 1),
        ('EXPRESS_04', N'DEMO-EXPRESS-004', 1)
    ) AS v (TripCode, OrderNumber, DropSequence)
    INNER JOIN @Trips AS t
        ON t.TripCode = v.TripCode
    INNER JOIN @Orders AS o
        ON o.OrderNumber = v.OrderNumber;

    UPDATE dbo.DeliveryTrips
    SET TripStatus = 'CLOSED',
        ClosedAt = @SaverBatchClosedAt
    WHERE TripId = (SELECT TripId FROM @Trips WHERE TripCode = 'SAVER_FULL');

    UPDATE dbo.DeliveryTrips
    SET TripStatus = 'COMPLETED',
        RiderUserId = @Rider01Id,
        AssignedAt = DATEADD(MINUTE, 25, @ExpressPlacedAt),
        CompletedAt = @ExpressCompletedAt
    WHERE TripId IN (
        SELECT TripId
        FROM @Trips
        WHERE TripCode LIKE 'EXPRESS_%'
    );

    INSERT INTO dbo.Payments
        (OrderId, PaymentMethod, PaymentStatus, Amount, CurrencyCode, CreatedAt, PaidAt)
    SELECT
        o.OrderId,
        'COD',
        CASE WHEN o.OrderStatus = 'DELIVERED' THEN 'PAID' ELSE 'PENDING' END,
        ord.GrandTotal,
        'INR',
        ord.PlacedAt,
        CASE WHEN o.OrderStatus = 'DELIVERED' THEN @ExpressCompletedAt ELSE NULL END
    FROM @Orders AS o
    INNER JOIN dbo.Orders AS ord
        ON ord.OrderId = o.OrderId;

    DECLARE @History table
    (
        OrderNumber nvarchar(40) NOT NULL,
        FromStatus varchar(24) NULL,
        ToStatus varchar(24) NOT NULL,
        ActorEmail nvarchar(254) NULL,
        ChangedAt datetime2(3) NOT NULL,
        Note nvarchar(250) NULL
    );

    INSERT INTO @History (OrderNumber, FromStatus, ToStatus, ActorEmail, ChangedAt, Note)
    VALUES
        (N'DEMO-SAVER-001', NULL, 'PLACED', NULL, DATEADD(SECOND, 10, @SaverBatchOpenedAt), N'Demo order placed'),
        (N'DEMO-SAVER-001', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', DATEADD(SECOND, 70, @SaverBatchOpenedAt), N'Demo restaurant accepted'),
        (N'DEMO-SAVER-001', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', DATEADD(SECOND, 80, @SaverBatchOpenedAt), N'Demo preparation started'),
        (N'DEMO-SAVER-002', NULL, 'PLACED', NULL, DATEADD(SECOND, 25, @SaverBatchOpenedAt), N'Demo order placed'),
        (N'DEMO-SAVER-002', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', DATEADD(SECOND, 70, @SaverBatchOpenedAt), N'Demo restaurant accepted'),
        (N'DEMO-SAVER-002', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', DATEADD(SECOND, 80, @SaverBatchOpenedAt), N'Demo preparation started'),
        (N'DEMO-SAVER-003', NULL, 'PLACED', NULL, DATEADD(SECOND, 40, @SaverBatchOpenedAt), N'Demo order placed'),
        (N'DEMO-SAVER-003', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', DATEADD(SECOND, 70, @SaverBatchOpenedAt), N'Demo restaurant accepted'),
        (N'DEMO-SAVER-003', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', DATEADD(SECOND, 80, @SaverBatchOpenedAt), N'Demo preparation started'),
        (N'DEMO-SAVER-004', NULL, 'PLACED', NULL, DATEADD(SECOND, 60, @SaverBatchOpenedAt), N'Demo order placed'),
        (N'DEMO-SAVER-004', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', DATEADD(SECOND, 70, @SaverBatchOpenedAt), N'Demo restaurant accepted'),
        (N'DEMO-SAVER-004', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', DATEADD(SECOND, 80, @SaverBatchOpenedAt), N'Demo preparation started'),
        (N'DEMO-SAVER-005', NULL, 'PLACED', NULL, DATEADD(SECOND, 15, @OpenTripOpenedAt), N'Demo order in a separate distant Saver batch'),
        (N'DEMO-EXPRESS-001', NULL, 'PLACED', NULL, @ExpressPlacedAt, N'Demo Express order placed'),
        (N'DEMO-EXPRESS-001', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', @ExpressAcceptedAt, N'Demo restaurant accepted'),
        (N'DEMO-EXPRESS-001', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', @ExpressPreparingAt, N'Demo preparation started'),
        (N'DEMO-EXPRESS-001', 'PREPARING', 'OUT_FOR_DELIVERY', N'demo.rider01@example.test', @ExpressOutForDeliveryAt, N'Demo rider picked up order'),
        (N'DEMO-EXPRESS-001', 'OUT_FOR_DELIVERY', 'DELIVERED', N'demo.rider01@example.test', @ExpressCompletedAt, N'Demo COD collected'),
        (N'DEMO-EXPRESS-002', NULL, 'PLACED', NULL, @ExpressPlacedAt, N'Demo Express order placed'),
        (N'DEMO-EXPRESS-002', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', @ExpressAcceptedAt, N'Demo restaurant accepted'),
        (N'DEMO-EXPRESS-002', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', @ExpressPreparingAt, N'Demo preparation started'),
        (N'DEMO-EXPRESS-002', 'PREPARING', 'OUT_FOR_DELIVERY', N'demo.rider01@example.test', @ExpressOutForDeliveryAt, N'Demo rider picked up order'),
        (N'DEMO-EXPRESS-002', 'OUT_FOR_DELIVERY', 'DELIVERED', N'demo.rider01@example.test', @ExpressCompletedAt, N'Demo COD collected'),
        (N'DEMO-EXPRESS-003', NULL, 'PLACED', NULL, @ExpressPlacedAt, N'Demo Express order placed'),
        (N'DEMO-EXPRESS-003', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', @ExpressAcceptedAt, N'Demo restaurant accepted'),
        (N'DEMO-EXPRESS-003', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', @ExpressPreparingAt, N'Demo preparation started'),
        (N'DEMO-EXPRESS-003', 'PREPARING', 'OUT_FOR_DELIVERY', N'demo.rider01@example.test', @ExpressOutForDeliveryAt, N'Demo rider picked up order'),
        (N'DEMO-EXPRESS-003', 'OUT_FOR_DELIVERY', 'DELIVERED', N'demo.rider01@example.test', @ExpressCompletedAt, N'Demo COD collected'),
        (N'DEMO-EXPRESS-004', NULL, 'PLACED', NULL, @ExpressPlacedAt, N'Demo Express order placed'),
        (N'DEMO-EXPRESS-004', 'PLACED', 'ACCEPTED', N'demo.restaurant01@example.test', @ExpressAcceptedAt, N'Demo restaurant accepted'),
        (N'DEMO-EXPRESS-004', 'ACCEPTED', 'PREPARING', N'demo.restaurant01@example.test', @ExpressPreparingAt, N'Demo preparation started'),
        (N'DEMO-EXPRESS-004', 'PREPARING', 'OUT_FOR_DELIVERY', N'demo.rider01@example.test', @ExpressOutForDeliveryAt, N'Demo rider picked up order'),
        (N'DEMO-EXPRESS-004', 'OUT_FOR_DELIVERY', 'DELIVERED', N'demo.rider01@example.test', @ExpressCompletedAt, N'Demo COD collected');

    INSERT INTO dbo.OrderStatusHistory
        (OrderId, ChangedByUserId, FromStatus, ToStatus, ChangedAt, Note)
    SELECT
        o.OrderId,
        u.UserId,
        h.FromStatus,
        h.ToStatus,
        h.ChangedAt,
        h.Note
    FROM @History AS h
    INNER JOIN @Orders AS o
        ON o.OrderNumber = h.OrderNumber
    LEFT JOIN @Users AS u
        ON u.Email = h.ActorEmail;

    INSERT INTO dbo.CustomerReviews
        (OrderId, CustomerUserId, RestaurantId, Rating, Comment, CreatedAt)
    SELECT
        o.OrderId,
        o.CustomerUserId,
        o.RestaurantId,
        v.Rating,
        v.Comment,
        DATEADD(MINUTE, 60, @ExpressPlacedAt)
    FROM (VALUES
        (N'DEMO-EXPRESS-001', CONVERT(tinyint, 5), N'Demo review: great meal.'),
        (N'DEMO-EXPRESS-002', CONVERT(tinyint, 4), N'Demo review: delivered on time.'),
        (N'DEMO-EXPRESS-003', CONVERT(tinyint, 5), N'Demo review: would order again.'),
        (N'DEMO-EXPRESS-004', CONVERT(tinyint, 4), N'Demo review: tasty food.')
    ) AS v (OrderNumber, Rating, Comment)
    INNER JOIN @Orders AS o
        ON o.OrderNumber = v.OrderNumber;

    INSERT INTO dbo.SeedHistory (SeedName)
    VALUES (N'001_demo_data');

    COMMIT TRANSACTION;
    PRINT N'Demo data seed 001 applied successfully.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
