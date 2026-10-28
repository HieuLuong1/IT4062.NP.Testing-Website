-- CHỈ dùng DB demo local. Đổi password 4 user seed thành DemoPass123!, không đổi role/status.
BEGIN;
UPDATE users SET password_hash='$2a$10$4uC7bKO1OhJmiKF5MAXE5e4m/tcuCfvDhX2SD4nftxbUcaTd6ydEe' WHERE username='admin';
UPDATE users SET password_hash='$2a$10$Ggo8Z2dH0DjMjQFcIwQQz.0RlreZbjOXqUCL9Wxevn1iBrx/w/OzW' WHERE username='teacher1';
UPDATE users SET password_hash='$2a$10$BGoTlRZDW2zjLZ1kB18NPeJaz.C3ijHhKPNqL/78.SUDxBMHZWKR2' WHERE username='student1';
UPDATE users SET password_hash='$2a$10$e/BwNnvI19DIDD6DinF4NeHIdn8FiA5Rybt0rQmCq0qMT7dSvDYmi' WHERE username='student2';
COMMIT;
