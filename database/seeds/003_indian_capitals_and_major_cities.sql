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
        WHERE SeedName = N'003_indian_capitals_and_major_cities'
    )
    BEGIN
        PRINT N'Indian capital and major city seed 003 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations
        WHERE MigrationVersion = 4
    )
    BEGIN
        THROW 51230, N'Apply schema migrations 001 through 004 before this seed.', 1;
    END;

    DECLARE @CitySamples table
    (
        CityName nvarchar(100) NOT NULL,
        StateProvince nvarchar(100) NOT NULL,
        PRIMARY KEY (CityName, StateProvince)
    );

    INSERT INTO @CitySamples (CityName, StateProvince)
    VALUES
        (N'Amaravati', N'Andhra Pradesh'),
        (N'Visakhapatnam', N'Andhra Pradesh'),
        (N'Vijayawada', N'Andhra Pradesh'),
        (N'Tirupati', N'Andhra Pradesh'),
        (N'Itanagar', N'Arunachal Pradesh'),
        (N'Tawang', N'Arunachal Pradesh'),
        (N'Pasighat', N'Arunachal Pradesh'),
        (N'Dispur', N'Assam'),
        (N'Guwahati', N'Assam'),
        (N'Dibrugarh', N'Assam'),
        (N'Silchar', N'Assam'),
        (N'Patna', N'Bihar'),
        (N'Gaya', N'Bihar'),
        (N'Bhagalpur', N'Bihar'),
        (N'Muzaffarpur', N'Bihar'),
        (N'Raipur', N'Chhattisgarh'),
        (N'Bilaspur', N'Chhattisgarh'),
        (N'Bhilai', N'Chhattisgarh'),
        (N'Jagdalpur', N'Chhattisgarh'),
        (N'Panaji', N'Goa'),
        (N'Margao', N'Goa'),
        (N'Vasco da Gama', N'Goa'),
        (N'Mapusa', N'Goa'),
        (N'Gandhinagar', N'Gujarat'),
        (N'Ahmedabad', N'Gujarat'),
        (N'Surat', N'Gujarat'),
        (N'Vadodara', N'Gujarat'),
        (N'Rajkot', N'Gujarat'),
        (N'Chandigarh', N'Chandigarh'),
        (N'Gurugram', N'Haryana'),
        (N'Faridabad', N'Haryana'),
        (N'Panipat', N'Haryana'),
        (N'Hisar', N'Haryana'),
        (N'Shimla', N'Himachal Pradesh'),
        (N'Dharamshala', N'Himachal Pradesh'),
        (N'Manali', N'Himachal Pradesh'),
        (N'Solan', N'Himachal Pradesh'),
        (N'Mandi', N'Himachal Pradesh'),
        (N'Ranchi', N'Jharkhand'),
        (N'Jamshedpur', N'Jharkhand'),
        (N'Dhanbad', N'Jharkhand'),
        (N'Bokaro', N'Jharkhand'),
        (N'Bengaluru', N'Karnataka'),
        (N'Mysuru', N'Karnataka'),
        (N'Mangaluru', N'Karnataka'),
        (N'Hubballi', N'Karnataka'),
        (N'Thiruvananthapuram', N'Kerala'),
        (N'Kochi', N'Kerala'),
        (N'Kozhikode', N'Kerala'),
        (N'Thrissur', N'Kerala'),
        (N'Bhopal', N'Madhya Pradesh'),
        (N'Indore', N'Madhya Pradesh'),
        (N'Gwalior', N'Madhya Pradesh'),
        (N'Jabalpur', N'Madhya Pradesh'),
        (N'Ujjain', N'Madhya Pradesh'),
        (N'Mumbai', N'Maharashtra'),
        (N'Pune', N'Maharashtra'),
        (N'Nagpur', N'Maharashtra'),
        (N'Nashik', N'Maharashtra'),
        (N'Chhatrapati Sambhajinagar', N'Maharashtra'),
        (N'Imphal', N'Manipur'),
        (N'Churachandpur', N'Manipur'),
        (N'Thoubal', N'Manipur'),
        (N'Shillong', N'Meghalaya'),
        (N'Tura', N'Meghalaya'),
        (N'Jowai', N'Meghalaya'),
        (N'Aizawl', N'Mizoram'),
        (N'Lunglei', N'Mizoram'),
        (N'Champhai', N'Mizoram'),
        (N'Kohima', N'Nagaland'),
        (N'Dimapur', N'Nagaland'),
        (N'Mokokchung', N'Nagaland'),
        (N'Bhubaneswar', N'Odisha'),
        (N'Cuttack', N'Odisha'),
        (N'Puri', N'Odisha'),
        (N'Rourkela', N'Odisha'),
        (N'Amritsar', N'Punjab'),
        (N'Ludhiana', N'Punjab'),
        (N'Jalandhar', N'Punjab'),
        (N'Patiala', N'Punjab'),
        (N'Jaipur', N'Rajasthan'),
        (N'Jodhpur', N'Rajasthan'),
        (N'Udaipur', N'Rajasthan'),
        (N'Kota', N'Rajasthan'),
        (N'Jaisalmer', N'Rajasthan'),
        (N'Gangtok', N'Sikkim'),
        (N'Namchi', N'Sikkim'),
        (N'Gyalshing', N'Sikkim'),
        (N'Chennai', N'Tamil Nadu'),
        (N'Coimbatore', N'Tamil Nadu'),
        (N'Madurai', N'Tamil Nadu'),
        (N'Tiruchirappalli', N'Tamil Nadu'),
        (N'Salem', N'Tamil Nadu'),
        (N'Hyderabad', N'Telangana'),
        (N'Warangal', N'Telangana'),
        (N'Karimnagar', N'Telangana'),
        (N'Nizamabad', N'Telangana'),
        (N'Agartala', N'Tripura'),
        (N'Udaipur', N'Tripura'),
        (N'Dharmanagar', N'Tripura'),
        (N'Lucknow', N'Uttar Pradesh'),
        (N'Agra', N'Uttar Pradesh'),
        (N'Varanasi', N'Uttar Pradesh'),
        (N'Kanpur', N'Uttar Pradesh'),
        (N'Noida', N'Uttar Pradesh'),
        (N'Dehradun', N'Uttarakhand'),
        (N'Gairsain', N'Uttarakhand'),
        (N'Haridwar', N'Uttarakhand'),
        (N'Rishikesh', N'Uttarakhand'),
        (N'Nainital', N'Uttarakhand'),
        (N'Kolkata', N'West Bengal'),
        (N'Darjeeling', N'West Bengal'),
        (N'Siliguri', N'West Bengal'),
        (N'Durgapur', N'West Bengal');

    IF (SELECT COUNT(*) FROM @CitySamples) <> 114
        THROW 51231, N'The major city list must contain 114 locations.', 1;

    INSERT INTO dbo.Cities (Name, StateProvince, CountryCode)
    SELECT samples.CityName, samples.StateProvince, 'IN'
    FROM @CitySamples AS samples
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
        CONCAT(N'Major City Sample - ', samples.CityName),
        CONCAT(N'Demo location, ', samples.CityName)
    FROM @CitySamples AS samples
    INNER JOIN dbo.Cities AS city
        ON city.Name = samples.CityName
        AND city.StateProvince = samples.StateProvince
        AND city.CountryCode = 'IN'
    WHERE NOT EXISTS (
        SELECT 1
        FROM dbo.Restaurants AS restaurant WITH (UPDLOCK, HOLDLOCK)
        WHERE restaurant.CityId = city.CityId
            AND restaurant.Name = CONCAT(N'Major City Sample - ', samples.CityName)
    );

    INSERT INTO dbo.MenuItems (RestaurantId, Name, Description, CurrentPrice)
    SELECT
        restaurant.RestaurantId,
        menu.Name,
        N'Synthetic demo menu item for a major city sample',
        menu.CurrentPrice
    FROM @CitySamples AS samples
    INNER JOIN dbo.Cities AS city
        ON city.Name = samples.CityName
        AND city.StateProvince = samples.StateProvince
        AND city.CountryCode = 'IN'
    INNER JOIN dbo.Restaurants AS restaurant
        ON restaurant.CityId = city.CityId
        AND restaurant.Name = CONCAT(N'Major City Sample - ', samples.CityName)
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
    VALUES (N'003_indian_capitals_and_major_cities');

    COMMIT TRANSACTION;
    PRINT N'Added synthetic restaurants in 114 Indian capital and major city locations.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
