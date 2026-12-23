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
    WHERE MigrationVersion = 4
)
BEGIN
    THROW 51050, N'Apply migrations 001 through 004 before migration 005.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 5
    )
    BEGIN
        PRINT N'Migration 5 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    CREATE TABLE dbo.CustomerCarts
    (
        CartId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_CustomerCarts PRIMARY KEY,
        CustomerUserId bigint NOT NULL,
        RestaurantId bigint NOT NULL,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_CustomerCarts_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_CustomerCarts_UpdatedAt DEFAULT SYSUTCDATETIME(),
        RowVersion rowversion NOT NULL,
        CONSTRAINT FK_CustomerCarts_Users
            FOREIGN KEY (CustomerUserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT FK_CustomerCarts_Restaurants
            FOREIGN KEY (RestaurantId) REFERENCES dbo.Restaurants (RestaurantId),
        CONSTRAINT UQ_CustomerCarts_Customer
            UNIQUE (CustomerUserId),
        CONSTRAINT UQ_CustomerCarts_Id_Restaurant
            UNIQUE (CartId, RestaurantId)
    );

    CREATE TABLE dbo.CustomerCartItems
    (
        CartItemId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_CustomerCartItems PRIMARY KEY,
        CartId bigint NOT NULL,
        RestaurantId bigint NOT NULL,
        MenuItemId bigint NOT NULL,
        Quantity int NOT NULL,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_CustomerCartItems_CreatedAt DEFAULT SYSUTCDATETIME(),
        UpdatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_CustomerCartItems_UpdatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_CustomerCartItems_Carts
            FOREIGN KEY (CartId, RestaurantId)
            REFERENCES dbo.CustomerCarts (CartId, RestaurantId),
        CONSTRAINT FK_CustomerCartItems_MenuItems
            FOREIGN KEY (MenuItemId, RestaurantId)
            REFERENCES dbo.MenuItems (MenuItemId, RestaurantId),
        CONSTRAINT UQ_CustomerCartItems_Cart_MenuItem
            UNIQUE (CartId, MenuItemId),
        CONSTRAINT CK_CustomerCartItems_Quantity
            CHECK (Quantity BETWEEN 1 AND 99)
    );

    CREATE INDEX IX_CustomerCartItems_Cart
        ON dbo.CustomerCartItems (CartId, MenuItemId);

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (5, N'005_customer_carts');

    COMMIT TRANSACTION;
    PRINT N'Migration 5 created persistent customer carts.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
