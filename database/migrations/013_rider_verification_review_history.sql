-- Stores private rider verification documents and administrator review history.
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF NOT EXISTS (SELECT 1 FROM dbo.SchemaMigrations WHERE MigrationVersion = 12)
BEGIN
    THROW 51300, N'Apply migration 012 before migration 013.', 1;
END;
GO

BEGIN TRY
    BEGIN TRANSACTION;

    IF EXISTS (
        SELECT 1 FROM dbo.SchemaMigrations WITH (UPDLOCK, HOLDLOCK)
        WHERE MigrationVersion = 13
    )
    BEGIN
        PRINT N'Migration 13 has already been applied.';
        COMMIT TRANSACTION;
        RETURN;
    END;

    CREATE TABLE dbo.RiderVerifications
    (
        UserId bigint NOT NULL CONSTRAINT PK_RiderVerifications PRIMARY KEY,
        AadhaarName nvarchar(120) NULL,
        SubmittedAt datetime2(3) NULL,
        ConsentAt datetime2(3) NULL,
        Revision int NOT NULL CONSTRAINT DF_RiderVerifications_Revision DEFAULT (0),
        CONSTRAINT FK_RiderVerifications_Users FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId)
    );

    CREATE TABLE dbo.RiderDocuments
    (
        UserId bigint NOT NULL,
        DocumentType varchar(30) NOT NULL,
        ContentType varchar(30) NOT NULL,
        Content varbinary(max) NOT NULL,
        UploadedAt datetime2(3) NOT NULL,
        CONSTRAINT PK_RiderDocuments PRIMARY KEY (UserId, DocumentType),
        CONSTRAINT FK_RiderDocuments_Users FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId),
        CONSTRAINT CK_RiderDocuments_Type CHECK
            (DocumentType IN ('AADHAAR', 'BIKE_REGISTRATION', 'DRIVING_LICENSE', 'PHOTO')),
        CONSTRAINT CK_RiderDocuments_ContentType CHECK
            (ContentType IN ('image/jpeg', 'image/png', 'application/pdf')),
        CONSTRAINT CK_RiderDocuments_Size CHECK
            (DATALENGTH(Content) BETWEEN 1 AND 5242880)
    );

    CREATE TABLE dbo.ApplicationReviews
    (
        ReviewId bigint IDENTITY(1,1) NOT NULL CONSTRAINT PK_ApplicationReviews PRIMARY KEY,
        UserId bigint NOT NULL,
        AdminUserId bigint NOT NULL,
        Decision varchar(10) NOT NULL,
        Reason nvarchar(500) NULL,
        AadhaarName nvarchar(120) NULL,
        ReviewedAt datetime2(3) NOT NULL,
        CONSTRAINT FK_ApplicationReviews_Users FOREIGN KEY (UserId) REFERENCES dbo.Users(UserId),
        CONSTRAINT FK_ApplicationReviews_Admins FOREIGN KEY (AdminUserId) REFERENCES dbo.Users(UserId),
        CONSTRAINT CK_ApplicationReviews_Decision CHECK (Decision IN ('APPROVED', 'REJECTED'))
    );

    CREATE INDEX IX_ApplicationReviews_User_Reviewed
        ON dbo.ApplicationReviews (UserId, ReviewId DESC);

    INSERT INTO dbo.SchemaMigrations (MigrationVersion, MigrationName)
    VALUES (13, N'013_rider_verification_review_history');

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
