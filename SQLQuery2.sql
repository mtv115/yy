CREATE DATABASE APN_RentalDB;
GO

USE APN_RentalDB;
CREATE LOGIN apn_user WITH PASSWORD = 'StrongPassword123!';
CREATE USER apn_user FOR LOGIN apn_user;
EXEC sp_addrolemember 'db_owner', 'apn_user';

USE APN_RentalDB;
SELECT * FROM users;

ALTER TABLE users ADD role NVARCHAR(50) DEFAULT 'tenant' -- 'admin', 'landlord', 'tenant'
ALTER TABLE users ADD is_verified BIT DEFAULT 0
ALTER TABLE users ADD verification_token NVARCHAR(100)

UPDATE users SET role = 'admin' WHERE username = 'admin';


USE APN_RentalDB;
INSERT INTO listings (title, description, price, rooms, area, address, city, type, image_url, owner_id)
VALUES 
('1-комнатная квартира 45 м²', 'Светлая квартира в центре', 120000, 1, 45, 'пр. Бухар-Жырау 45', 'Караганда', 'apartment', '/static/assets/img/1.jpg', 1),
('Современный офис 82 м²', 'Офис в бизнес-центре', 195000, 3, 82, 'Жеңіс Даңғылы 1/2', 'Астана', 'office', '/static/assets/img/2.jpg', 1),
('Торговое помещение 110 м²', 'Помещение на первой линии', 280000, NULL, 110, 'ул. Воинов-Интернационалистов 31', 'Караганда', 'retail', '/static/assets/img/3.jpg', 1);

USE APN_RentalDB;
ALTER TABLE booking_requests ALTER COLUMN meeting_date DATETIME;