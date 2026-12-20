SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;

IF OBJECT_ID(N'dbo.SchemaMigrations', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.SchemaMigrations
    (
        MigrationVersion int NOT NULL
            CONSTRAINT PK_SchemaMigrations PRIMARY KEY,
        MigrationName nvarchar(200) NOT NULL
            CONSTRAINT UQ_SchemaMigrations_MigrationName UNIQUE,
        AppliedAt datetime2(3) NOT NULL
            CONSTRAINT DF_SchemaMigrations_AppliedAt DEFAULT SYSUTCDATETIME()
    );
END;
GO

SET NOCOUNT ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'dbo.SchemaMigrations', N'U') IS NOT NULL
       AND EXISTS (
            SELECT 1
            FROM dbo.SchemaMigrations
            WHERE MigrationVersion = 1
       )
    BEGIN
        PRINT N'Migration 1 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    IF OBJECT_ID(N'dbo.Cities', N'U') IS NOT NULL
       OR OBJECT_ID(N'dbo.Users', N'U') IS NOT NULL
       OR OBJECT_ID(N'dbo.Restaurants', N'U') IS NOT NULL
    BEGIN
        THROW 51001, N'Existing domain tables were found without migration history. Inspect the database before applying this migration.', 1;
    END;

    CREATE TABLE dbo.SeedHistory
    (
        SeedName nvarchar(100) NOT NULL
            CONSTRAINT PK_SeedHistory PRIMARY KEY,
        AppliedAt datetime2(3) NOT NULL
            CONSTRAINT DF_SeedHistory_AppliedAt DEFAULT SYSUTCDATETIME()
    );

    CREATE TABLE dbo.Cities
    (
        CityId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_Cities PRIMARY KEY,
        Name nvarchar(100) NOT NULL,
        StateProvince nvarchar(100) NOT NULL,
        CountryCode char(2) NOT NULL,
        IsActive bit NOT NULL
            CONSTRAINT DF_Cities_IsActive DEFAULT (1),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_Cities_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT UQ_Cities_Name_State_Country
            UNIQUE (Name, StateProvince, CountryCode),
        CONSTRAINT CK_Cities_CountryCode
            CHECK (CountryCode LIKE '[A-Z][A-Z]')
    );

    CREATE TABLE dbo.Users
    (
        UserId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_Users PRIMARY KEY,
        FullName nvarchar(120) NOT NULL,
        Email nvarchar(254) NOT NULL
            CONSTRAINT UQ_Users_Email UNIQUE,
        Phone nvarchar(20) NULL,
        PasswordHash nvarchar(255) NOT NULL,
        UserRole varchar(12) NOT NULL,
        IsActive bit NOT NULL
            CONSTRAINT DF_Users_IsActive DEFAULT (1),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_Users_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT CK_Users_UserRole
            CHECK (UserRole IN ('CUSTOMER', 'RESTAURANT', 'RIDER'))
    );

    CREATE UNIQUE INDEX UX_Users_Phone
        ON dbo.Users (Phone)
        WHERE Phone IS NOT NULL;

    CREATE TABLE dbo.Restaurants
    (
        RestaurantId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_Restaurants PRIMARY KEY,
        CityId bigint NOT NULL,
        Name nvarchar(150) NOT NULL,
        AddressText nvarchar(500) NOT NULL,
        Latitude decimal(9,6) NOT NULL,
        Longitude decimal(9,6) NOT NULL,
        IsActive bit NOT NULL
            CONSTRAINT DF_Restaurants_IsActive DEFAULT (1),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_Restaurants_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_Restaurants_Cities
            FOREIGN KEY (CityId) REFERENCES dbo.Cities (CityId),
        CONSTRAINT UQ_Restaurants_City_Name
            UNIQUE (CityId, Name),
        CONSTRAINT UQ_Restaurants_Id_City
            UNIQUE (RestaurantId, CityId),
        CONSTRAINT CK_Restaurants_Latitude
            CHECK (Latitude BETWEEN -90 AND 90),
        CONSTRAINT CK_Restaurants_Longitude
            CHECK (Longitude BETWEEN -180 AND 180)
    );

    CREATE TABLE dbo.CustomerAddresses
    (
        AddressId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_CustomerAddresses PRIMARY KEY,
        CustomerUserId bigint NOT NULL,
        CityId bigint NOT NULL,
        Label nvarchar(50) NOT NULL,
        AddressText nvarchar(500) NOT NULL,
        Latitude decimal(9,6) NOT NULL,
        Longitude decimal(9,6) NOT NULL,
        IsDefault bit NOT NULL
            CONSTRAINT DF_CustomerAddresses_IsDefault DEFAULT (0),
        IsActive bit NOT NULL
            CONSTRAINT DF_CustomerAddresses_IsActive DEFAULT (1),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_CustomerAddresses_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_CustomerAddresses_Users
            FOREIGN KEY (CustomerUserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT FK_CustomerAddresses_Cities
            FOREIGN KEY (CityId) REFERENCES dbo.Cities (CityId),
        CONSTRAINT UQ_CustomerAddresses_Customer_Label
            UNIQUE (CustomerUserId, Label),
        CONSTRAINT UQ_CustomerAddresses_Id_Customer
            UNIQUE (AddressId, CustomerUserId),
        CONSTRAINT CK_CustomerAddresses_Latitude
            CHECK (Latitude BETWEEN -90 AND 90),
        CONSTRAINT CK_CustomerAddresses_Longitude
            CHECK (Longitude BETWEEN -180 AND 180)
    );

    CREATE UNIQUE INDEX UX_CustomerAddresses_Default
        ON dbo.CustomerAddresses (CustomerUserId)
        WHERE IsDefault = 1 AND IsActive = 1;

    CREATE INDEX IX_CustomerAddresses_City
        ON dbo.CustomerAddresses (CityId, IsActive);

    CREATE TABLE dbo.RestaurantUsers
    (
        RestaurantId bigint NOT NULL,
        UserId bigint NOT NULL,
        StaffRole varchar(20) NOT NULL,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_RestaurantUsers_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_RestaurantUsers
            PRIMARY KEY (RestaurantId, UserId),
        CONSTRAINT FK_RestaurantUsers_Restaurants
            FOREIGN KEY (RestaurantId) REFERENCES dbo.Restaurants (RestaurantId),
        CONSTRAINT FK_RestaurantUsers_Users
            FOREIGN KEY (UserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT CK_RestaurantUsers_StaffRole
            CHECK (StaffRole IN ('OWNER', 'MANAGER', 'STAFF'))
    );

    CREATE INDEX IX_RestaurantUsers_User
        ON dbo.RestaurantUsers (UserId, RestaurantId);

    CREATE TABLE dbo.RiderProfiles
    (
        UserId bigint NOT NULL
            CONSTRAINT PK_RiderProfiles PRIMARY KEY,
        VehicleType varchar(30) NULL,
        IsAvailable bit NOT NULL
            CONSTRAINT DF_RiderProfiles_IsAvailable DEFAULT (0),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_RiderProfiles_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_RiderProfiles_Users
            FOREIGN KEY (UserId) REFERENCES dbo.Users (UserId)
    );

    CREATE TABLE dbo.MenuItems
    (
        MenuItemId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_MenuItems PRIMARY KEY,
        RestaurantId bigint NOT NULL,
        Name nvarchar(150) NOT NULL,
        Description nvarchar(500) NULL,
        CurrentPrice decimal(10,2) NOT NULL,
        IsAvailable bit NOT NULL
            CONSTRAINT DF_MenuItems_IsAvailable DEFAULT (1),
        IsActive bit NOT NULL
            CONSTRAINT DF_MenuItems_IsActive DEFAULT (1),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_MenuItems_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_MenuItems_Restaurants
            FOREIGN KEY (RestaurantId) REFERENCES dbo.Restaurants (RestaurantId),
        CONSTRAINT UQ_MenuItems_Restaurant_Name
            UNIQUE (RestaurantId, Name),
        CONSTRAINT UQ_MenuItems_Id_Restaurant
            UNIQUE (MenuItemId, RestaurantId),
        CONSTRAINT CK_MenuItems_CurrentPrice
            CHECK (CurrentPrice >= 0)
    );

    CREATE INDEX IX_MenuItems_Restaurant_Availability
        ON dbo.MenuItems (RestaurantId, IsActive, IsAvailable);

    CREATE TABLE dbo.DeliveryTrips
    (
        TripId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_DeliveryTrips PRIMARY KEY,
        RestaurantId bigint NOT NULL,
        RiderUserId bigint NULL,
        DeliveryType varchar(10) NOT NULL,
        TripStatus varchar(16) NOT NULL,
        AnchorLatitude decimal(9,6) NULL,
        AnchorLongitude decimal(9,6) NULL,
        OpenedAt datetime2(3) NOT NULL
            CONSTRAINT DF_DeliveryTrips_OpenedAt DEFAULT SYSUTCDATETIME(),
        ClosesAt datetime2(3) NOT NULL,
        ClosedAt datetime2(3) NULL,
        AssignedAt datetime2(3) NULL,
        CompletedAt datetime2(3) NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT FK_DeliveryTrips_Restaurants
            FOREIGN KEY (RestaurantId) REFERENCES dbo.Restaurants (RestaurantId),
        CONSTRAINT FK_DeliveryTrips_RiderProfiles
            FOREIGN KEY (RiderUserId) REFERENCES dbo.RiderProfiles (UserId),
        CONSTRAINT UQ_DeliveryTrips_Id_Restaurant_Type
            UNIQUE (TripId, RestaurantId, DeliveryType),
        CONSTRAINT CK_DeliveryTrips_DeliveryType
            CHECK (DeliveryType IN ('EXPRESS', 'SAVER')),
        CONSTRAINT CK_DeliveryTrips_TripStatus
            CHECK (TripStatus IN ('OPEN', 'CLOSED', 'ASSIGNED', 'IN_PROGRESS', 'COMPLETED', 'CANCELLED')),
        CONSTRAINT CK_DeliveryTrips_AnchorCoordinates
            CHECK (
                (AnchorLatitude IS NULL AND AnchorLongitude IS NULL)
                OR (
                    AnchorLatitude BETWEEN -90 AND 90
                    AND AnchorLongitude BETWEEN -180 AND 180
                )
            ),
        CONSTRAINT CK_DeliveryTrips_ClosesAt
            CHECK (ClosesAt >= OpenedAt)
    );

    CREATE INDEX IX_DeliveryTrips_Status_ClosesAt
        ON dbo.DeliveryTrips (TripStatus, ClosesAt)
        INCLUDE (RestaurantId, DeliveryType);

    CREATE INDEX IX_DeliveryTrips_Rider_Status
        ON dbo.DeliveryTrips (RiderUserId, TripStatus)
        WHERE RiderUserId IS NOT NULL;

    CREATE TABLE dbo.Orders
    (
        OrderId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_Orders PRIMARY KEY,
        OrderNumber nvarchar(40) NOT NULL
            CONSTRAINT UQ_Orders_OrderNumber UNIQUE,
        CustomerUserId bigint NOT NULL,
        RestaurantId bigint NOT NULL,
        CustomerAddressId bigint NULL,
        DeliveryType varchar(10) NOT NULL,
        OrderStatus varchar(24) NOT NULL,
        SubtotalAmount decimal(12,2) NOT NULL,
        DeliveryFee decimal(12,2) NOT NULL,
        TaxAmount decimal(12,2) NOT NULL
            CONSTRAINT DF_Orders_TaxAmount DEFAULT (0),
        DiscountAmount decimal(12,2) NOT NULL
            CONSTRAINT DF_Orders_DiscountAmount DEFAULT (0),
        GrandTotal AS (
            SubtotalAmount + DeliveryFee + TaxAmount - DiscountAmount
        ) PERSISTED,
        DeliveryAddressSnapshot nvarchar(500) NOT NULL,
        DeliveryCitySnapshot nvarchar(100) NOT NULL,
        DeliveryLatitude decimal(9,6) NOT NULL,
        DeliveryLongitude decimal(9,6) NOT NULL,
        PlacedAt datetime2(3) NOT NULL
            CONSTRAINT DF_Orders_PlacedAt DEFAULT SYSUTCDATETIME(),
        CancelledAt datetime2(3) NULL,
        CancellationReason nvarchar(250) NULL,
        RowVersion rowversion NOT NULL,
        CONSTRAINT FK_Orders_Users
            FOREIGN KEY (CustomerUserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT FK_Orders_Restaurants
            FOREIGN KEY (RestaurantId) REFERENCES dbo.Restaurants (RestaurantId),
        CONSTRAINT FK_Orders_CustomerAddressOwner
            FOREIGN KEY (CustomerAddressId, CustomerUserId)
            REFERENCES dbo.CustomerAddresses (AddressId, CustomerUserId),
        CONSTRAINT UQ_Orders_Id_Restaurant_Type
            UNIQUE (OrderId, RestaurantId, DeliveryType),
        CONSTRAINT UQ_Orders_Id_Customer_Restaurant
            UNIQUE (OrderId, CustomerUserId, RestaurantId),
        CONSTRAINT CK_Orders_DeliveryType
            CHECK (DeliveryType IN ('EXPRESS', 'SAVER')),
        CONSTRAINT CK_Orders_OrderStatus
            CHECK (OrderStatus IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')),
        CONSTRAINT CK_Orders_DeliveryFee
            CHECK (
                (DeliveryType = 'EXPRESS' AND DeliveryFee = 40.00)
                OR (DeliveryType = 'SAVER' AND DeliveryFee = 20.00)
            ),
        CONSTRAINT CK_Orders_Amounts
            CHECK (
                SubtotalAmount >= 0
                AND DeliveryFee >= 0
                AND TaxAmount >= 0
                AND DiscountAmount >= 0
                AND DiscountAmount <= SubtotalAmount + DeliveryFee + TaxAmount
            ),
        CONSTRAINT CK_Orders_DeliveryCoordinates
            CHECK (
                DeliveryLatitude BETWEEN -90 AND 90
                AND DeliveryLongitude BETWEEN -180 AND 180
            ),
        CONSTRAINT CK_Orders_CancellationDetails
            CHECK (
                (OrderStatus = 'CANCELLED' AND CancelledAt IS NOT NULL)
                OR (OrderStatus <> 'CANCELLED' AND CancelledAt IS NULL)
            )
    );

    CREATE INDEX IX_Orders_Customer_PlacedAt
        ON dbo.Orders (CustomerUserId, PlacedAt DESC);

    CREATE INDEX IX_Orders_Restaurant_Status_PlacedAt
        ON dbo.Orders (RestaurantId, OrderStatus, PlacedAt);

    CREATE TABLE dbo.TripOrders
    (
        TripId bigint NOT NULL,
        OrderId bigint NOT NULL,
        RestaurantId bigint NOT NULL,
        DeliveryType varchar(10) NOT NULL,
        DropSequence int NOT NULL,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_TripOrders_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_TripOrders
            PRIMARY KEY (TripId, OrderId),
        CONSTRAINT UQ_TripOrders_Order
            UNIQUE (OrderId),
        CONSTRAINT UQ_TripOrders_DropSequence
            UNIQUE (TripId, DropSequence),
        CONSTRAINT FK_TripOrders_TripRestaurantType
            FOREIGN KEY (TripId, RestaurantId, DeliveryType)
            REFERENCES dbo.DeliveryTrips (TripId, RestaurantId, DeliveryType),
        CONSTRAINT FK_TripOrders_OrderRestaurantType
            FOREIGN KEY (OrderId, RestaurantId, DeliveryType)
            REFERENCES dbo.Orders (OrderId, RestaurantId, DeliveryType),
        CONSTRAINT CK_TripOrders_DropSequence
            CHECK (DropSequence >= 1)
    );

    CREATE INDEX IX_TripOrders_Trip_Drop
        ON dbo.TripOrders (TripId, DropSequence)
        INCLUDE (OrderId);

    CREATE TABLE dbo.OrderItems
    (
        OrderItemId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_OrderItems PRIMARY KEY,
        OrderId bigint NOT NULL,
        MenuItemId bigint NULL,
        ItemNameSnapshot nvarchar(150) NOT NULL,
        UnitPriceSnapshot decimal(10,2) NOT NULL,
        Quantity int NOT NULL,
        LineTotal AS (UnitPriceSnapshot * Quantity) PERSISTED,
        CONSTRAINT FK_OrderItems_Orders
            FOREIGN KEY (OrderId) REFERENCES dbo.Orders (OrderId),
        CONSTRAINT FK_OrderItems_MenuItem
            FOREIGN KEY (MenuItemId) REFERENCES dbo.MenuItems (MenuItemId),
        CONSTRAINT CK_OrderItems_UnitPrice
            CHECK (UnitPriceSnapshot >= 0),
        CONSTRAINT CK_OrderItems_Quantity
            CHECK (Quantity > 0)
    );

    CREATE INDEX IX_OrderItems_Order
        ON dbo.OrderItems (OrderId);

    CREATE TABLE dbo.Payments
    (
        PaymentId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_Payments PRIMARY KEY,
        OrderId bigint NOT NULL,
        PaymentMethod varchar(10) NOT NULL,
        PaymentStatus varchar(12) NOT NULL,
        Amount decimal(12,2) NOT NULL,
        CurrencyCode char(3) NOT NULL
            CONSTRAINT DF_Payments_CurrencyCode DEFAULT ('INR'),
        ProviderReference nvarchar(100) NULL,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_Payments_CreatedAt DEFAULT SYSUTCDATETIME(),
        PaidAt datetime2(3) NULL,
        CONSTRAINT FK_Payments_Orders
            FOREIGN KEY (OrderId) REFERENCES dbo.Orders (OrderId),
        CONSTRAINT CK_Payments_Method
            CHECK (PaymentMethod IN ('COD', 'ONLINE')),
        CONSTRAINT CK_Payments_Status
            CHECK (PaymentStatus IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED', 'REFUNDED')),
        CONSTRAINT CK_Payments_Amount
            CHECK (Amount >= 0),
        CONSTRAINT CK_Payments_PaidAt
            CHECK (
                (PaymentStatus = 'PAID' AND PaidAt IS NOT NULL)
                OR (PaymentStatus <> 'PAID' AND PaidAt IS NULL)
            )
    );

    CREATE UNIQUE INDEX UX_Payments_Order_COD
        ON dbo.Payments (OrderId)
        WHERE PaymentMethod = 'COD';

    CREATE UNIQUE INDEX UX_Payments_ProviderReference
        ON dbo.Payments (ProviderReference)
        WHERE ProviderReference IS NOT NULL;

    CREATE INDEX IX_Payments_Order_Status
        ON dbo.Payments (OrderId, PaymentStatus);

    CREATE TABLE dbo.OrderStatusHistory
    (
        HistoryId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_OrderStatusHistory PRIMARY KEY,
        OrderId bigint NOT NULL,
        ChangedByUserId bigint NULL,
        FromStatus varchar(24) NULL,
        ToStatus varchar(24) NOT NULL,
        ChangedAt datetime2(3) NOT NULL
            CONSTRAINT DF_OrderStatusHistory_ChangedAt DEFAULT SYSUTCDATETIME(),
        Note nvarchar(250) NULL,
        CONSTRAINT FK_OrderStatusHistory_Orders
            FOREIGN KEY (OrderId) REFERENCES dbo.Orders (OrderId),
        CONSTRAINT FK_OrderStatusHistory_Users
            FOREIGN KEY (ChangedByUserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT CK_OrderStatusHistory_FromStatus
            CHECK (
                FromStatus IS NULL
                OR FromStatus IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')
            ),
        CONSTRAINT CK_OrderStatusHistory_ToStatus
            CHECK (ToStatus IN ('PLACED', 'ACCEPTED', 'PREPARING', 'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED')),
        CONSTRAINT CK_OrderStatusHistory_Change
            CHECK (FromStatus IS NULL OR FromStatus <> ToStatus)
    );

    CREATE INDEX IX_OrderStatusHistory_Order_ChangedAt
        ON dbo.OrderStatusHistory (OrderId, ChangedAt);

    CREATE TABLE dbo.CustomerReviews
    (
        ReviewId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_CustomerReviews PRIMARY KEY,
        OrderId bigint NOT NULL
            CONSTRAINT UQ_CustomerReviews_Order UNIQUE,
        CustomerUserId bigint NOT NULL,
        RestaurantId bigint NOT NULL,
        Rating tinyint NOT NULL,
        Comment nvarchar(1000) NULL,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_CustomerReviews_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_CustomerReviews_OrderOwnerRestaurant
            FOREIGN KEY (OrderId, CustomerUserId, RestaurantId)
            REFERENCES dbo.Orders (OrderId, CustomerUserId, RestaurantId),
        CONSTRAINT CK_CustomerReviews_Rating
            CHECK (Rating BETWEEN 1 AND 5)
    );

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (1, N'001_initial_schema');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
