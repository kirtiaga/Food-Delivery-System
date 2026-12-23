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
        WHERE SeedName = N'004_restaurant_incoming_orders'
    )
    BEGIN
        PRINT N'Restaurant incoming-order seed has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    DECLARE @Now datetime2(3) = SYSUTCDATETIME();
    INSERT INTO dbo.MenuItems (RestaurantId, Name, Description, CurrentPrice)
    SELECT
        restaurant.RestaurantId,
        CONCAT(N'Demo incoming meal ', restaurant.RestaurantId),
        N'Demo menu item added for restaurant order operations',
        150.00
    FROM dbo.Restaurants AS restaurant
    WHERE restaurant.IsActive = 1
      AND EXISTS
      (
          SELECT 1
          FROM dbo.RestaurantUsers AS restaurantUser
          INNER JOIN dbo.Users AS restaurantUserAccount
              ON restaurantUserAccount.UserId = restaurantUser.UserId
          WHERE restaurantUser.RestaurantId = restaurant.RestaurantId
            AND restaurantUserAccount.UserRole = 'RESTAURANT'
            AND restaurantUserAccount.IsActive = 1
            AND restaurantUserAccount.ApprovalStatus = 'APPROVED'
      )
      AND NOT EXISTS
      (
          SELECT 1
          FROM dbo.MenuItems AS menuItem
          WHERE menuItem.RestaurantId = restaurant.RestaurantId
            AND menuItem.IsActive = 1
            AND menuItem.IsAvailable = 1
      );

    DECLARE @Eligible table
    (
        RestaurantId bigint NOT NULL PRIMARY KEY,
        CustomerUserId bigint NOT NULL,
        AddressId bigint NOT NULL,
        MenuItemId bigint NOT NULL,
        MenuItemName nvarchar(150) NOT NULL,
        UnitPrice decimal(10,2) NOT NULL,
        DeliveryAddress nvarchar(500) NOT NULL,
        DeliveryCity nvarchar(100) NOT NULL,
        Latitude decimal(9,6) NOT NULL,
        Longitude decimal(9,6) NOT NULL
    );

    INSERT INTO @Eligible
    SELECT
        r.RestaurantId,
        address.CustomerUserId,
        address.AddressId,
        menu.MenuItemId,
        menu.Name,
        menu.CurrentPrice,
        address.AddressText,
        city.Name,
        address.Latitude,
        address.Longitude
    FROM dbo.Restaurants AS r
    INNER JOIN dbo.Cities AS city
        ON city.CityId = r.CityId
        AND city.IsActive = 1
    CROSS APPLY
    (
        SELECT TOP (1)
            menuItem.MenuItemId,
            menuItem.Name,
            menuItem.CurrentPrice
        FROM dbo.MenuItems AS menuItem
        WHERE menuItem.RestaurantId = r.RestaurantId
          AND menuItem.IsActive = 1
          AND menuItem.IsAvailable = 1
        ORDER BY menuItem.MenuItemId
    ) AS menu
    CROSS APPLY
    (
        SELECT TOP (1)
            customerAddress.AddressId,
            customerAddress.CustomerUserId,
            customerAddress.AddressText,
            customerAddress.Latitude,
            customerAddress.Longitude
        FROM dbo.CustomerAddresses AS customerAddress
        INNER JOIN dbo.Users AS customer
            ON customer.UserId = customerAddress.CustomerUserId
            AND customer.UserRole = 'CUSTOMER'
            AND customer.IsActive = 1
            AND customer.ApprovalStatus = 'APPROVED'
        WHERE customerAddress.CityId = r.CityId
          AND customerAddress.IsActive = 1
        ORDER BY customerAddress.AddressId
    ) AS address
    WHERE r.IsActive = 1
      AND EXISTS
      (
          SELECT 1
          FROM dbo.RestaurantUsers AS restaurantUser
          INNER JOIN dbo.Users AS restaurantUserAccount
              ON restaurantUserAccount.UserId = restaurantUser.UserId
          WHERE restaurantUser.RestaurantId = r.RestaurantId
            AND restaurantUserAccount.UserRole = 'RESTAURANT'
            AND restaurantUserAccount.IsActive = 1
            AND restaurantUserAccount.ApprovalStatus = 'APPROVED'
      )
      AND NOT EXISTS
      (
          SELECT 1
          FROM dbo.Orders AS existingOrder
          WHERE existingOrder.OrderNumber = CONCAT(N'DEMO-REST-', r.RestaurantId)
      );

    DECLARE @Trips table
    (
        RestaurantId bigint NOT NULL PRIMARY KEY,
        TripId bigint NOT NULL UNIQUE
    );

    INSERT INTO dbo.DeliveryTrips
        (RestaurantId, DeliveryType, TripStatus, OpenedAt, ClosesAt, ClosedAt)
    OUTPUT INSERTED.RestaurantId, INSERTED.TripId
        INTO @Trips (RestaurantId, TripId)
    SELECT RestaurantId, 'EXPRESS', 'CLOSED', @Now, @Now, @Now
    FROM @Eligible;

    DECLARE @Orders table
    (
        RestaurantId bigint NOT NULL PRIMARY KEY,
        OrderId bigint NOT NULL UNIQUE,
        OrderNumber nvarchar(40) NOT NULL UNIQUE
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
    OUTPUT INSERTED.RestaurantId, INSERTED.OrderId, INSERTED.OrderNumber
        INTO @Orders (RestaurantId, OrderId, OrderNumber)
    SELECT
        CONCAT(N'DEMO-REST-', eligible.RestaurantId),
        eligible.CustomerUserId,
        eligible.RestaurantId,
        eligible.AddressId,
        'EXPRESS',
        'PLACED',
        eligible.UnitPrice,
        40.00,
        0,
        0,
        eligible.DeliveryAddress,
        eligible.DeliveryCity,
        eligible.Latitude,
        eligible.Longitude,
        @Now
    FROM @Eligible AS eligible;

    INSERT INTO dbo.OrderItems
        (OrderId, MenuItemId, ItemNameSnapshot, UnitPriceSnapshot, Quantity)
    SELECT
        orders.OrderId,
        eligible.MenuItemId,
        eligible.MenuItemName,
        eligible.UnitPrice,
        1
    FROM @Orders AS orders
    INNER JOIN @Eligible AS eligible
        ON eligible.RestaurantId = orders.RestaurantId;

    INSERT INTO dbo.TripOrders
        (TripId, OrderId, RestaurantId, DeliveryType, DropSequence)
    SELECT trips.TripId, orders.OrderId, orders.RestaurantId, 'EXPRESS', 1
    FROM @Orders AS orders
    INNER JOIN @Trips AS trips
        ON trips.RestaurantId = orders.RestaurantId;

    INSERT INTO dbo.Payments (OrderId, PaymentMethod, PaymentStatus, Amount, CurrencyCode)
    SELECT orders.OrderId, 'COD', 'PENDING', eligible.UnitPrice + 40.00, 'INR'
    FROM @Orders AS orders
    INNER JOIN @Eligible AS eligible
        ON eligible.RestaurantId = orders.RestaurantId;

    INSERT INTO dbo.OrderStatusHistory
        (OrderId, ChangedByUserId, FromStatus, ToStatus, ChangedAt, Note)
    SELECT OrderId, NULL, NULL, 'PLACED', @Now, N'Demo incoming order.'
    FROM @Orders;

    INSERT INTO dbo.SeedHistory (SeedName)
    VALUES (N'004_restaurant_incoming_orders');

    COMMIT TRANSACTION;

    SELECT
        restaurant.Name AS RestaurantName,
        orders.OrderNumber,
        orders.OrderId,
        orders.OrderStatus
    FROM @Orders AS seededOrders
    INNER JOIN dbo.Orders AS orders
        ON orders.OrderId = seededOrders.OrderId
    INNER JOIN dbo.Restaurants AS restaurant
        ON restaurant.RestaurantId = seededOrders.RestaurantId
    ORDER BY restaurant.Name;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
