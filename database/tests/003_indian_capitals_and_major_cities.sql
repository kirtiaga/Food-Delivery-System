SET NOCOUNT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SeedHistory
    WHERE SeedName = N'003_indian_capitals_and_major_cities'
)
    THROW 51232, N'Expected the Indian capital and major city seed marker.', 1;

DECLARE @StateCapitals table
(
    StateProvince nvarchar(100) NOT NULL PRIMARY KEY,
    CityName nvarchar(100) NOT NULL,
    CityStateProvince nvarchar(100) NOT NULL
);

INSERT INTO @StateCapitals (StateProvince, CityName, CityStateProvince)
VALUES
    (N'Andhra Pradesh', N'Amaravati', N'Andhra Pradesh'),
    (N'Arunachal Pradesh', N'Itanagar', N'Arunachal Pradesh'),
    (N'Assam', N'Dispur', N'Assam'),
    (N'Bihar', N'Patna', N'Bihar'),
    (N'Chhattisgarh', N'Raipur', N'Chhattisgarh'),
    (N'Goa', N'Panaji', N'Goa'),
    (N'Gujarat', N'Gandhinagar', N'Gujarat'),
    (N'Haryana', N'Chandigarh', N'Chandigarh'),
    (N'Himachal Pradesh', N'Shimla', N'Himachal Pradesh'),
    (N'Jharkhand', N'Ranchi', N'Jharkhand'),
    (N'Karnataka', N'Bengaluru', N'Karnataka'),
    (N'Kerala', N'Thiruvananthapuram', N'Kerala'),
    (N'Madhya Pradesh', N'Bhopal', N'Madhya Pradesh'),
    (N'Maharashtra', N'Mumbai', N'Maharashtra'),
    (N'Manipur', N'Imphal', N'Manipur'),
    (N'Meghalaya', N'Shillong', N'Meghalaya'),
    (N'Mizoram', N'Aizawl', N'Mizoram'),
    (N'Nagaland', N'Kohima', N'Nagaland'),
    (N'Odisha', N'Bhubaneswar', N'Odisha'),
    (N'Punjab', N'Chandigarh', N'Chandigarh'),
    (N'Rajasthan', N'Jaipur', N'Rajasthan'),
    (N'Sikkim', N'Gangtok', N'Sikkim'),
    (N'Tamil Nadu', N'Chennai', N'Tamil Nadu'),
    (N'Telangana', N'Hyderabad', N'Telangana'),
    (N'Tripura', N'Agartala', N'Tripura'),
    (N'Uttar Pradesh', N'Lucknow', N'Uttar Pradesh'),
    (N'Uttarakhand', N'Dehradun', N'Uttarakhand'),
    (N'West Bengal', N'Kolkata', N'West Bengal');

IF (SELECT COUNT(*) FROM @StateCapitals) <> 28
    THROW 51233, N'The capital verification list must contain all 28 states.', 1;

IF EXISTS (
    SELECT 1
    FROM @StateCapitals AS expected
    LEFT JOIN dbo.Cities AS city
        ON city.Name = expected.CityName
        AND city.StateProvince = expected.CityStateProvince
        AND city.CountryCode = 'IN'
        AND city.IsActive = 1
    LEFT JOIN dbo.Restaurants AS restaurant
        ON restaurant.CityId = city.CityId
        AND restaurant.Name = CONCAT(N'Major City Sample - ', expected.CityName)
        AND restaurant.IsActive = 1
    WHERE restaurant.RestaurantId IS NULL
)
    THROW 51234, N'Every state capital must have an active major-city sample restaurant.', 1;

IF (
    SELECT COUNT(*)
    FROM dbo.Restaurants
    WHERE Name LIKE N'Major City Sample - %'
        AND IsActive = 1
) <> 114
    THROW 51235, N'Expected exactly 114 active capital and major city sample restaurants.', 1;

IF EXISTS (
    SELECT restaurant.RestaurantId
    FROM dbo.Restaurants AS restaurant
    LEFT JOIN dbo.MenuItems AS item
        ON item.RestaurantId = restaurant.RestaurantId
        AND item.IsActive = 1
    WHERE restaurant.Name LIKE N'Major City Sample - %'
        AND restaurant.IsActive = 1
    GROUP BY restaurant.RestaurantId
    HAVING COUNT(item.MenuItemId) <> 2
)
    THROW 51236, N'Each major city sample restaurant must have exactly two active menu items.', 1;

PRINT N'All 28 state capitals and 114 major city restaurant samples are present.';
