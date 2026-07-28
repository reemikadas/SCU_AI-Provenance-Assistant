# =========================================
# STEP 1: Create and Use a Database
# =========================================
CREATE DATABASE IF NOT EXISTS provenance_data;
USE provenance_data;

# =========================================
# STEP 2: Create a Table(s)
# =========================================

# TABLE 1: Art Data (Main Data) 
# =========================================
CREATE TABLE art_data (
    artwork_id               INT PRIMARY KEY,   -- unique ID per artwork

    archival_sources         TEXT,
    artist                   VARCHAR(255),
    aussee_no                VARCHAR(255),
    collection               TEXT,
    description              TEXT,
    framed                   VARCHAR(255),
    intake_date              VARCHAR(20),       -- original text date
    intake_place             TEXT,
    inventory_no             VARCHAR(255),
    linz_no                  VARCHAR(255),
    literature               TEXT,
    measurements             TEXT,
    medium                   VARCHAR(255),
    munich_no                VARCHAR(255),
    owner                    VARCHAR(255),
    provenance_and_comments  TEXT,
    repatriated_to_belgium   ENUM('Yes','No') NULL,
    repatriated_to_france    ENUM('Yes','No') NULL,
    repatriated_to_holland   ENUM('Yes','No') NULL,
    repatriation_date        VARCHAR(20),
    restituted               ENUM('Yes','No') NULL,
    restitution_date         VARCHAR(20),
    shipment_no              VARCHAR(255),
    signed                   VARCHAR(255),
    slated_for_destruction   ENUM('Yes','No') NULL,
    title                    TEXT,
    transfer_date            VARCHAR(20),
    transfer_place           VARCHAR(255),

    -- derived numeric fields (nullable)
    intake_year              INT NULL,
    intake_month             INT NULL,
    repatriation_year        INT NULL,
    repatriation_month       INT NULL,
    restitution_year         INT NULL,
    restitution_month        INT NULL,
    transfer_year            INT NULL,
    transfer_month           INT NULL
) CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
  
# TABLE 2: Art Images (Image Data) 
# =========================================
CREATE TABLE artwork_images (
   id         INT AUTO_INCREMENT PRIMARY KEY,
   artwork_id INT NOT NULL,
   image_id   INT NULL,
   image_url  VARCHAR(1024) NULL,
   CONSTRAINT fk_artwork_images_art
       FOREIGN KEY (artwork_id)
       REFERENCES art_data(artwork_id)
       ON DELETE CASCADE
   ) CHARACTER SET utf8mb4
     COLLATE utf8mb4_unicode_ci;
     
# =========================================
# STEP 3: Create User and Grant Permissions
# =========================================
CREATE USER 'art_user'@'localhost' IDENTIFIED BY 'Positive+1348';
GRANT ALL PRIVILEGES ON provenance_data.* TO 'art_user'@'localhost';

REVOKE ALL PRIVILEGES, GRANT OPTION FROM 'art_user'@'localhost';

GRANT SELECT, SHOW VIEW
ON provenance_data.*
TO 'art_user'@'localhost';

FLUSH PRIVILEGES;

SHOW GRANTS FOR 'art_user'@'localhost';