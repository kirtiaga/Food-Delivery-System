SET NOCOUNT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 5
        AND MigrationName = N'005_customer_carts'
)
    THROW 51051, N'Expected migration 005 to be recorded.', 1;

IF OBJECT_ID(N'dbo.CustomerCarts', N'U') IS NULL
   OR OBJECT_ID(N'dbo.CustomerCartItems', N'U') IS NULL
    THROW 51052, N'Expected both persistent customer cart tables.', 1;

IF COL_LENGTH(N'dbo.CustomerCarts', N'CustomerUserId') IS NULL
   OR COL_LENGTH(N'dbo.CustomerCarts', N'RestaurantId') IS NULL
   OR COL_LENGTH(N'dbo.CustomerCartItems', N'MenuItemId') IS NULL
   OR COL_LENGTH(N'dbo.CustomerCartItems', N'Quantity') IS NULL
    THROW 51053, N'Expected the customer, restaurant, menu item, and quantity columns.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM sys.key_constraints
    WHERE name = N'UQ_CustomerCarts_Customer'
        AND parent_object_id = OBJECT_ID(N'dbo.CustomerCarts')
)
    THROW 51054, N'Expected one cart per customer.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM sys.foreign_keys
    WHERE name = N'FK_CustomerCartItems_MenuItems'
        AND parent_object_id = OBJECT_ID(N'dbo.CustomerCartItems')
)
   OR NOT EXISTS (
        SELECT 1
        FROM sys.foreign_keys
        WHERE name = N'FK_CustomerCartItems_Carts'
            AND parent_object_id = OBJECT_ID(N'dbo.CustomerCartItems')
   )
    THROW 51055, N'Expected cart item restaurant, menu, and cart ownership constraints.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM sys.check_constraints
    WHERE name = N'CK_CustomerCartItems_Quantity'
        AND parent_object_id = OBJECT_ID(N'dbo.CustomerCartItems')
)
    THROW 51056, N'Expected a database constraint limiting cart item quantities.', 1;

PRINT N'Persistent customer cart schema checks passed.';
