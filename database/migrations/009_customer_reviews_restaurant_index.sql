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
    WHERE MigrationVersion = 8
)
BEGIN
    THROW 51050, N'Apply migration 008 before migration 009.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 9
    )
    BEGIN
        PRINT N'Migration 9 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    CREATE NONCLUSTERED INDEX IX_CustomerReviews_RestaurantId
        ON dbo.CustomerReviews (RestaurantId)
        INCLUDE (Rating);

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (9, N'009_customer_reviews_restaurant_index');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
