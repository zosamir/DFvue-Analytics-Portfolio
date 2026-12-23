-- DFvue calibrated simulated usage dataset (calendar year 2025) | Microsoft SQL Server (T-SQL)
-- Run in SSMS. BEFORE running: copy the 6 CSV files to C:\dfvue\  (or change @folder below).
-- Why: the SQL Server service account usually cannot read files inside your Downloads folder.

IF DB_ID('dfvue') IS NULL CREATE DATABASE dfvue;
GO
USE dfvue;
GO

DROP TABLE IF EXISTS dbo.errors;
DROP TABLE IF EXISTS dbo.sessions;
DROP TABLE IF EXISTS dbo.language_downloads;
DROP TABLE IF EXISTS dbo.devices;
DROP TABLE IF EXISTS dbo.users;
DROP TABLE IF EXISTS dbo.languages;
GO

CREATE TABLE dbo.languages (
  language_code   VARCHAR(10) NOT NULL PRIMARY KEY,
  language_name   VARCHAR(50) NOT NULL,
  language_family VARCHAR(20) NOT NULL,
  is_rtl          TINYINT     NOT NULL,
  model_size_mb   INT         NOT NULL
);

CREATE TABLE dbo.users (
  user_id             CHAR(6)     NOT NULL PRIMARY KEY,
  signup_date         DATE        NOT NULL,
  country             VARCHAR(30) NOT NULL,
  age_group           VARCHAR(10) NOT NULL,
  gender              CHAR(1)     NOT NULL,
  hearing_level       VARCHAR(10) NOT NULL,
  user_segment        VARCHAR(15) NOT NULL,
  os                  VARCHAR(10) NOT NULL,
  acquisition_channel VARCHAR(25) NOT NULL,
  preferred_language  VARCHAR(10) NOT NULL REFERENCES dbo.languages(language_code),
  has_glasses         TINYINT     NOT NULL,
  caption_font_size   VARCHAR(10) NOT NULL,
  app_theme           VARCHAR(15) NOT NULL,
  account_status      VARCHAR(10) NOT NULL,
  deleted_date        DATE        NULL
);

CREATE TABLE dbo.devices (
  device_id            CHAR(5)    NOT NULL PRIMARY KEY,
  user_id              CHAR(6)    NOT NULL REFERENCES dbo.users(user_id),
  activation_date      DATE       NOT NULL,
  initial_firmware     VARCHAR(5) NOT NULL,
  updated_firmware     VARCHAR(5) NULL,
  firmware_update_date DATE       NULL,
  battery_capacity_mah INT        NOT NULL,
  frame_size           CHAR(1)    NOT NULL,
  haptic_enabled       TINYINT    NOT NULL
);

CREATE TABLE dbo.language_downloads (
  download_id    CHAR(6)       NOT NULL PRIMARY KEY,
  user_id        CHAR(6)       NOT NULL REFERENCES dbo.users(user_id),
  language_code  VARCHAR(10)   NOT NULL REFERENCES dbo.languages(language_code),
  download_date  DATE          NOT NULL,
  file_size_mb   DECIMAL(6,1)  NOT NULL,
  status         VARCHAR(10)   NOT NULL,
  failure_reason VARCHAR(30)   NULL
);

CREATE TABLE dbo.sessions (
  session_id         CHAR(7)      NOT NULL PRIMARY KEY,
  user_id            CHAR(6)      NOT NULL REFERENCES dbo.users(user_id),
  device_id          CHAR(5)      NULL REFERENCES dbo.devices(device_id),  -- NULL = app-only session
  firmware_version   VARCHAR(5)   NULL,       -- glasses sessions only
  session_start      DATETIME2(0) NOT NULL,
  duration_sec       INT          NOT NULL,
  environment        VARCHAR(20)  NOT NULL,
  noise_db           DECIMAL(4,1) NOT NULL,
  language_code      VARCHAR(10)  NOT NULL REFERENCES dbo.languages(language_code),
  connection_type    VARCHAR(12)  NOT NULL,
  translation_used   TINYINT      NOT NULL,
  words_transcribed  INT          NOT NULL,
  accuracy_pct       DECIMAL(4,1) NOT NULL,   -- 100 - word error rate
  avg_latency_ms     INT          NOT NULL,
  battery_start_pct  INT          NULL,       -- glasses sessions only
  battery_end_pct    INT          NULL,
  haptic_alerts      INT          NULL,       -- glasses sessions only
  user_rating        TINYINT      NULL        -- 1-5, only ~23% of sessions are rated
);

CREATE TABLE dbo.errors (
  error_id               CHAR(7)      NOT NULL PRIMARY KEY,
  session_id             CHAR(7)      NOT NULL REFERENCES dbo.sessions(session_id),
  error_time             DATETIME2(0) NOT NULL,
  error_type             VARCHAR(30)  NOT NULL,
  severity               VARCHAR(10)  NOT NULL,
  resolved_automatically TINYINT      NOT NULL
);

CREATE INDEX idx_sessions_start ON dbo.sessions(session_start);
CREATE INDEX idx_sessions_user  ON dbo.sessions(user_id);
GO

-- ------------------------------------------------------------------ load data
-- KEEPNULLS turns empty CSV cells into real NULLs. Load order matters (foreign keys).
DECLARE @folder NVARCHAR(300) = N'C:\dfvue\';   -- <- folder that holds the CSV files (keep the trailing \)
DECLARE @opts   NVARCHAR(200) = N'WITH (FIRSTROW = 2, FIELDTERMINATOR = '','', ROWTERMINATOR = ''0x0a'', KEEPNULLS, CHECK_CONSTRAINTS, TABLOCK);';
DECLARE @sql    NVARCHAR(MAX);

SET @sql = N'BULK INSERT dbo.languages          FROM ''' + @folder + N'languages.csv'' '          + @opts; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT dbo.users              FROM ''' + @folder + N'users.csv'' '              + @opts; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT dbo.devices            FROM ''' + @folder + N'devices.csv'' '            + @opts; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT dbo.language_downloads FROM ''' + @folder + N'language_downloads.csv'' ' + @opts; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT dbo.sessions           FROM ''' + @folder + N'sessions.csv'' '           + @opts; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT dbo.errors             FROM ''' + @folder + N'errors.csv'' '             + @opts; EXEC sp_executesql @sql;
GO

-- sanity check: expected 8 / 10000 / 3254 / 17827 / 234457 / 44934  (languages / users / devices / language_downloads / sessions / errors)
SELECT 'languages' AS tbl, COUNT(*) AS n FROM dbo.languages UNION ALL
SELECT 'users',              COUNT(*) FROM dbo.users UNION ALL
SELECT 'devices',            COUNT(*) FROM dbo.devices UNION ALL
SELECT 'language_downloads', COUNT(*) FROM dbo.language_downloads UNION ALL
SELECT 'sessions',           COUNT(*) FROM dbo.sessions UNION ALL
SELECT 'errors',             COUNT(*) FROM dbo.errors;
