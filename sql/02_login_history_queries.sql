-- Setup S3: MySQL queries for inspecting cafe_loginhistory
-- Note: Django stores all DateTimeField values in UTC when USE_TZ = True.
-- Using CONVERT_TZ(login_time, '+00:00', '+05:30') converts UTC to IST cleanly
-- even when MySQL named timezone tables are not loaded.

-- 1. All logins newest first with login time converted to IST
SELECT
  id,
  name,
  email,
  CONVERT_TZ(login_time, '+00:00', '+05:30') AS login_time_ist,
  ip_address,
  browser
FROM cafe_loginhistory
ORDER BY login_time DESC;

-- 2. Logins for a specific email address
SELECT
  id,
  name,
  email,
  CONVERT_TZ(login_time, '+00:00', '+05:30') AS login_time_ist,
  ip_address,
  browser
FROM cafe_loginhistory
WHERE email = 'customer@example.com'
ORDER BY login_time DESC;

-- 3. Logins between two dates in IST (example: 2026-12-01 to 2026-12-31 IST)
SELECT
  id,
  name,
  email,
  CONVERT_TZ(login_time, '+00:00', '+05:30') AS login_time_ist,
  ip_address,
  browser
FROM cafe_loginhistory
WHERE DATE(CONVERT_TZ(login_time, '+00:00', '+05:30'))
      BETWEEN '2026-12-01' AND '2026-12-31'
ORDER BY login_time DESC;

-- 4. One row per email with total logins and last login time in IST
SELECT
  email,
  COUNT(*) AS total_logins,
  CONVERT_TZ(MAX(login_time), '+00:00', '+05:30') AS last_login_ist
FROM cafe_loginhistory
GROUP BY email
ORDER BY total_logins DESC, last_login_ist DESC;
