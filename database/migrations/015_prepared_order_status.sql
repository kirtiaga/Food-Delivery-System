-- Add the prepared order status between preparing and out for delivery.
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 13)
BEGIN
    THROW 51500, N'Apply migrations 001 through 013 before migration 015.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1 FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 15
    )
    BEGIN
        PRINT N'Migration 15 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    ALTER TABLE dbo.Orders DROP CONSTRAINT CK_Orders_OrderStatus;
    ALTER TABLE dbo.Orders WITH CHECK
        ADD CONSTRAINT CK_Orders_OrderStatus CHECK (
            OrderStatus IN (
                'PLACED', 'ACCEPTED', 'PREPARING', 'PREPARED',
                'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'
            )
        );

    ALTER TABLE dbo.OrderStatusHistory DROP CONSTRAINT CK_OrderStatusHistory_FromStatus;
    ALTER TABLE dbo.OrderStatusHistory WITH CHECK
        ADD CONSTRAINT CK_OrderStatusHistory_FromStatus CHECK (
            FromStatus IS NULL OR FromStatus IN (
                'PLACED', 'ACCEPTED', 'PREPARING', 'PREPARED',
                'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'
            )
        );

    ALTER TABLE dbo.OrderStatusHistory DROP CONSTRAINT CK_OrderStatusHistory_ToStatus;
    ALTER TABLE dbo.OrderStatusHistory WITH CHECK
        ADD CONSTRAINT CK_OrderStatusHistory_ToStatus CHECK (
            ToStatus IN (
                'PLACED', 'ACCEPTED', 'PREPARING', 'PREPARED',
                'OUT_FOR_DELIVERY', 'DELIVERED', 'CANCELLED'
            )
        );

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (15, N'015_prepared_order_status');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
