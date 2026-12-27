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
        WHERE SeedName = N'002_indian_state_restaurants'
    )
    BEGIN
        PRINT N'Indian state restaurant seed 002 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 4
    )
    BEGIN
        THROW 51220, N'Apply schema migrations 001 through 004 before this seed.', 1;
    END;

    DECLARE @StateSamples table
    (
        CityName nvarchar(100) NOT NULL,
        StateProvince nvarchar(100) NOT NULL PRIMARY KEY
    );

    INSERT INTO @StateSamples (CityName, StateProvince)
    VALUES
        (N'Amaravati', N'Andhra Pradesh'),
        (N'Itanagar', N'Arunachal Pradesh'),
        (N'Guwahati', N'Assam'),
        (N'Patna', N'Bihar'),
        (N'Raipur', N'Chhattisgarh'),
        (N'Panaji', N'Goa'),
        (N'Ahmedabad', N'Gujarat'),
        (N'Gurugram', N'Haryana'),
        (N'Shimla', N'Himachal Pradesh'),
        (N'Ranchi', N'Jharkhand'),
        (N'Bengaluru', N'Karnataka'),
        (N'Thiruvananthapuram', N'Kerala'),
        (N'Bhopal', N'Madhya Pradesh'),
        (N'Mumbai', N'Maharashtra'),
        (N'Imphal', N'Manipur'),
        (N'Shillong', N'Meghalaya'),
        (N'Aizawl', N'Mizoram'),
        (N'Kohima', N'Nagaland'),
        (N'Bhubaneswar', N'Odisha'),
        (N'Ludhiana', N'Punjab'),
        (N'Jaipur', N'Rajasthan'),
        (N'Gangtok', N'Sikkim'),
        (N'Chennai', N'Tamil Nadu'),
        (N'Hyderabad', N'Telangana'),
        (N'Agartala', N'Tripura'),
        (N'Lucknow', N'Uttar Pradesh'),
        (N'Dehradun', N'Uttarakhand'),
        (N'Kolkata', N'West Bengal');

    INSERT INTO dbo.Cities (Name, StateProvince, CountryCode)
    SELECT samples.CityName, samples.StateProvince, 'IN'
    FROM @StateSamples AS samples
    WHERE NOT EXISTS (
        SELECT 1
        FROM dbo.Cities AS city WITH (UPDLOCK, HOLDLOCK)
        WHERE city.Name = samples.CityName
            AND city.StateProvince = samples.StateProvince
            AND city.CountryCode = 'IN'
    );

    INSERT INTO dbo.Restaurants (CityId, Name, AddressText)
    SELECT
        city.CityId,
        CONCAT(N'State Sample - ', samples.StateProvince),
        CONCAT(N'Demo location, ', samples.CityName)
    FROM @StateSamples AS samples
    INNER JOIN dbo.Cities AS city
        ON city.Name = samples.CityName
        AND city.StateProvince = samples.StateProvince
        AND city.CountryCode = 'IN'
    WHERE NOT EXISTS (
        SELECT 1
        FROM dbo.Restaurants AS restaurant WITH (UPDLOCK, HOLDLOCK)
        WHERE restaurant.CityId = city.CityId
            AND restaurant.Name = CONCAT(N'State Sample - ', samples.StateProvince)
    );

    INSERT INTO dbo.MenuItems (RestaurantId, Name, Description, CurrentPrice)
    SELECT
        restaurant.RestaurantId,
        menu.Name,
        N'Synthetic demo menu item',
        menu.CurrentPrice
    FROM @StateSamples AS samples
    INNER JOIN dbo.Cities AS city
        ON city.Name = samples.CityName
        AND city.StateProvince = samples.StateProvince
        AND city.CountryCode = 'IN'
    INNER JOIN dbo.Restaurants AS restaurant
        ON restaurant.CityId = city.CityId
        AND restaurant.Name = CONCAT(N'State Sample - ', samples.StateProvince)
    CROSS JOIN (VALUES
        (N'Sample Veg Thali', CONVERT(decimal(10,2), 180.00)),
        (N'Sample Masala Dosa', CONVERT(decimal(10,2), 90.00))
    ) AS menu (Name, CurrentPrice)
    WHERE NOT EXISTS (
        SELECT 1
        FROM dbo.MenuItems AS item WITH (UPDLOCK, HOLDLOCK)
        WHERE item.RestaurantId = restaurant.RestaurantId
            AND item.Name = menu.Name
            AND item.IsActive = 1
    );

    INSERT INTO dbo.SeedHistory (SeedName)
    VALUES (N'002_indian_state_restaurants');

    COMMIT TRANSACTION;
    PRINT N'Added synthetic restaurant and menu samples for all 28 Indian states.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
