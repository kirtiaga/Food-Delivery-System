SET NOCOUNT ON;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.SeedHistory
    WHERE SeedName = N'002_indian_state_restaurants'
)
    THROW 51221, N'Expected the Indian state restaurant seed marker.', 1;

DECLARE @ExpectedStates table
(
    CityName nvarchar(100) NOT NULL,
    StateProvince nvarchar(100) NOT NULL PRIMARY KEY
);

INSERT INTO @ExpectedStates (CityName, StateProvince)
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

IF (SELECT COUNT(*) FROM @ExpectedStates) <> 28
    THROW 51222, N'The verification list must contain all 28 states.', 1;

IF EXISTS (
    SELECT 1
    FROM @ExpectedStates AS expected
    LEFT JOIN dbo.Cities AS city
        ON city.Name = expected.CityName
        AND city.StateProvince = expected.StateProvince
        AND city.CountryCode = 'IN'
        AND city.IsActive = 1
    LEFT JOIN dbo.Restaurants AS restaurant
        ON restaurant.CityId = city.CityId
        AND restaurant.Name = CONCAT(N'State Sample - ', expected.StateProvince)
        AND restaurant.IsActive = 1
    OUTER APPLY (
        SELECT COUNT(*) AS ActiveMenuItemCount
        FROM dbo.MenuItems AS item
        WHERE item.RestaurantId = restaurant.RestaurantId
            AND item.IsActive = 1
    ) AS menu
    WHERE restaurant.RestaurantId IS NULL
        OR menu.ActiveMenuItemCount < 2
)
    THROW 51223, N'Every Indian state must have an active sample restaurant with at least two active menu items.', 1;

IF (
    SELECT COUNT(*)
    FROM dbo.Restaurants
    WHERE Name LIKE N'State Sample - %'
        AND IsActive = 1
) <> 28
    THROW 51224, N'Expected exactly 28 active state sample restaurants.', 1;

PRINT N'All 28 Indian state restaurant samples and menu items are present.';
