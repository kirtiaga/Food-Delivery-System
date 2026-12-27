SET NOCOUNT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SchemaMigrations
    WHERE MigrationVersion = 9
      AND MigrationName = N'009_customer_reviews_restaurant_index'
)
BEGIN
    THROW 51055, N'Migration 009 is not recorded in dbo.SchemaMigrations.', 1;
END;

DECLARE @IndexId int =
(
    SELECT index_id
    FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'dbo.CustomerReviews')
      AND name = N'IX_CustomerReviews_RestaurantId'
      AND type_desc = N'NONCLUSTERED'
      AND is_unique = 0
      AND is_disabled = 0
      AND has_filter = 0
);

IF @IndexId IS NULL
   OR (SELECT COUNT(*) FROM sys.index_columns
       WHERE object_id = OBJECT_ID(N'dbo.CustomerReviews')
         AND index_id = @IndexId) <> 2
   OR NOT EXISTS (
       SELECT 1
       FROM sys.index_columns AS ic
       JOIN sys.columns AS c
         ON c.object_id = ic.object_id AND c.column_id = ic.column_id
       WHERE ic.object_id = OBJECT_ID(N'dbo.CustomerReviews')
         AND ic.index_id = @IndexId
         AND c.name = N'RestaurantId'
         AND ic.key_ordinal = 1
         AND ic.is_included_column = 0
   )
   OR NOT EXISTS (
       SELECT 1
       FROM sys.index_columns AS ic
       JOIN sys.columns AS c
         ON c.object_id = ic.object_id AND c.column_id = ic.column_id
       WHERE ic.object_id = OBJECT_ID(N'dbo.CustomerReviews')
         AND ic.index_id = @IndexId
         AND c.name = N'Rating'
         AND ic.is_included_column = 1
   )
BEGIN
    THROW 51056, N'The customer review restaurant rating index is missing or incorrect.', 1;
END;

PRINT N'The customer review restaurant rating index is present.';
GO
