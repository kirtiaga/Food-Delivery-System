SET NOCOUNT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 8
      AND MigrationName = N'008_auth_ordering_schema_compatibility'
)
BEGIN
    THROW 51051, N'Migration 008 is not recorded in dbo.SchemaMigrations.', 1;
END;

IF OBJECT_ID(N'dbo.AuthRateLimits', N'U') IS NULL
   OR OBJECT_ID(N'dbo.CustomerCarts', N'U') IS NULL
   OR OBJECT_ID(N'dbo.CustomerCartItems', N'U') IS NULL
   OR OBJECT_ID(N'dbo.RevokedJWTs', N'U') IS NULL
BEGIN
    THROW 51052, N'The authentication and customer-ordering tables are incomplete.', 1;
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'dbo.RevokedJWTs')
      AND name = N'IX_RevokedJWTs_ExpiresAt'
)
BEGIN
    THROW 51053, N'The JWT expiry cleanup index is missing.', 1;
END;

IF NOT EXISTS (
    SELECT 1
    FROM sys.foreign_keys
    WHERE name = N'FK_CustomerCartItems_Carts'
      AND parent_object_id = OBJECT_ID(N'dbo.CustomerCartItems')
)
   OR NOT EXISTS (
    SELECT 1
    FROM sys.foreign_keys
    WHERE name = N'FK_CustomerCartItems_MenuItems'
      AND parent_object_id = OBJECT_ID(N'dbo.CustomerCartItems')
)
BEGIN
    THROW 51054, N'Customer cart item ownership constraints are missing.', 1;
END;

PRINT N'Authentication, cart, and order prerequisites are present.';
GO
