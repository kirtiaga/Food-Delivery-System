-- Adds password reset, in-app notifications, Stripe Checkout tracking,
-- and unique names among active menu items.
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
    WHERE MigrationVersion = 11
)
BEGIN
    THROW 51050, N'Apply migration 011 before migration 012.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1
        FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 12
    )
    BEGIN
        PRINT N'Migration 12 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    ALTER TABLE dbo.Users
        ADD CredentialVersion int NOT NULL
            CONSTRAINT DF_Users_CredentialVersion DEFAULT (0) WITH VALUES;

    CREATE TABLE dbo.PasswordResetTokens
    (
        PasswordResetTokenId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_PasswordResetTokens PRIMARY KEY,
        UserId bigint NOT NULL,
        TokenHash varchar(64) NOT NULL
            CONSTRAINT UQ_PasswordResetTokens_TokenHash UNIQUE,
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_PasswordResetTokens_CreatedAt DEFAULT SYSUTCDATETIME(),
        ExpiresAt datetime2(3) NOT NULL,
        UsedAt datetime2(3) NULL,
        CONSTRAINT FK_PasswordResetTokens_Users
            FOREIGN KEY (UserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT CK_PasswordResetTokens_Expiry
            CHECK (ExpiresAt > CreatedAt)
    );

    CREATE INDEX IX_PasswordResetTokens_UserId
        ON dbo.PasswordResetTokens (UserId);

    CREATE TABLE dbo.Notifications
    (
        NotificationId bigint IDENTITY(1,1) NOT NULL
            CONSTRAINT PK_Notifications PRIMARY KEY,
        UserId bigint NOT NULL,
        OrderId bigint NOT NULL,
        Message nvarchar(250) NOT NULL,
        IsRead bit NOT NULL
            CONSTRAINT DF_Notifications_IsRead DEFAULT (0),
        CreatedAt datetime2(3) NOT NULL
            CONSTRAINT DF_Notifications_CreatedAt DEFAULT SYSUTCDATETIME(),
        CONSTRAINT FK_Notifications_Users
            FOREIGN KEY (UserId) REFERENCES dbo.Users (UserId),
        CONSTRAINT FK_Notifications_Orders
            FOREIGN KEY (OrderId) REFERENCES dbo.Orders (OrderId)
    );

    CREATE INDEX IX_Notifications_User_CreatedAt
        ON dbo.Notifications (UserId, CreatedAt DESC, NotificationId DESC)
        INCLUDE (IsRead);

    CREATE TABLE dbo.StripePayments
    (
        PaymentId bigint NOT NULL
            CONSTRAINT PK_StripePayments PRIMARY KEY,
        CheckoutAttemptKey varchar(64) NOT NULL,
        CheckoutRequest nvarchar(max) NOT NULL,
        CheckoutSessionId nvarchar(255) NULL,
        CheckoutUrl nvarchar(2048) NULL,
        PaymentIntentId nvarchar(255) NULL,
        RefundId nvarchar(255) NULL,
        CONSTRAINT FK_StripePayments_Payments
            FOREIGN KEY (PaymentId) REFERENCES dbo.Payments (PaymentId)
    );

    CREATE UNIQUE INDEX UX_StripePayments_CheckoutSessionId
        ON dbo.StripePayments (CheckoutSessionId)
        WHERE CheckoutSessionId IS NOT NULL;

    ALTER TABLE dbo.MenuItems
        DROP CONSTRAINT UQ_MenuItems_Restaurant_Name;

    CREATE UNIQUE NONCLUSTERED INDEX UX_MenuItems_Restaurant_Active_Name
        ON dbo.MenuItems (RestaurantId, Name)
        WHERE IsActive = 1;

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (12, N'012_account_notifications_payments');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    THROW;
END CATCH;
GO
