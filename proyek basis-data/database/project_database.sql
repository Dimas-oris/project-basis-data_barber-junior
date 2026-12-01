-- =====================================================
-- project_database.sql
-- Basis Data Junior Barbershop (8 tabel, 3NF)
-- Bisa dijalankan ulang: database lama dihapus lalu dibuat kembali.
-- Kebutuhan: MySQL 8.0.16 atau lebih baru agar CHECK diterapkan.
-- =====================================================

DROP DATABASE IF EXISTS barber_junior;
CREATE DATABASE barber_junior
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE barber_junior;

CREATE TABLE BARBER (
  BarberID      VARCHAR(10)   NOT NULL,
  BarberName    VARCHAR(100)  NOT NULL,
  MonthlySalary DECIMAL(12,2) NOT NULL DEFAULT 0,
  PRIMARY KEY (BarberID),
  CONSTRAINT chk_barber_salary CHECK (MonthlySalary >= 0)
) ENGINE=InnoDB;

CREATE TABLE SHIFT (
  ShiftID   VARCHAR(10) NOT NULL,
  ShiftName VARCHAR(50) NOT NULL,
  StartTime TIME        NOT NULL,
  EndTime   TIME        NOT NULL,
  PRIMARY KEY (ShiftID)
) ENGINE=InnoDB;

CREATE TABLE SERVICE (
  ServiceID    VARCHAR(10)   NOT NULL,
  ServiceName  VARCHAR(100)  NOT NULL,
  ServiceGroup VARCHAR(50)   NOT NULL,
  MinPrice     DECIMAL(12,2) NOT NULL,
  MaxPrice     DECIMAL(12,2) NOT NULL,
  PRIMARY KEY (ServiceID),
  CONSTRAINT chk_service_price CHECK (MinPrice >= 0 AND MinPrice <= MaxPrice)
) ENGINE=InnoDB;

CREATE TABLE PRODUCT (
  ProductID   VARCHAR(10)   NOT NULL,
  ProductName VARCHAR(100)  NOT NULL,
  ListPrice   DECIMAL(12,2) NOT NULL,
  Stock       INT           NOT NULL DEFAULT 0,
  PRIMARY KEY (ProductID),
  CONSTRAINT chk_product_price CHECK (ListPrice >= 0),
  CONSTRAINT chk_product_stock CHECK (Stock >= 0)
) ENGINE=InnoDB;

CREATE TABLE SALE (
  SaleID    VARCHAR(15)  NOT NULL,
  Tanggal   DATE         NOT NULL,
  BarberID  VARCHAR(10)  NOT NULL,
  Bayar     VARCHAR(20)  NOT NULL,
  QRISRef   VARCHAR(100) NULL,
  PRIMARY KEY (SaleID),
  CONSTRAINT fk_sale_barber FOREIGN KEY (BarberID)
    REFERENCES BARBER (BarberID)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_bayar CHECK (Bayar IN ('Tunai', 'QRIS')),
  CONSTRAINT chk_qris CHECK ((Bayar = 'QRIS'  AND QRISRef IS NOT NULL)
                          OR (Bayar = 'Tunai' AND QRISRef IS NULL))
) ENGINE=InnoDB;

CREATE TABLE WORK_SCHEDULE (
  BarberID  VARCHAR(10) NOT NULL,
  DayOfWeek INT         NOT NULL,
  ShiftID   VARCHAR(10) NOT NULL,
  PRIMARY KEY (BarberID, DayOfWeek),
  CONSTRAINT chk_dayofweek CHECK (DayOfWeek BETWEEN 1 AND 7),
  CONSTRAINT fk_ws_barber FOREIGN KEY (BarberID)
    REFERENCES BARBER (BarberID)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_ws_shift FOREIGN KEY (ShiftID)
    REFERENCES SHIFT (ShiftID)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE SALE_SERVICE (
  SaleID       VARCHAR(15)   NOT NULL,
  ServiceID    VARCHAR(10)   NOT NULL,
  Qty          INT           NOT NULL DEFAULT 1,
  PriceCharged DECIMAL(12,2) NOT NULL,
  PRIMARY KEY (SaleID, ServiceID),
  CONSTRAINT chk_ss_qty   CHECK (Qty > 0),
  CONSTRAINT chk_ss_price CHECK (PriceCharged >= 0),
  CONSTRAINT fk_ss_sale FOREIGN KEY (SaleID)
    REFERENCES SALE (SaleID)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_ss_service FOREIGN KEY (ServiceID)
    REFERENCES SERVICE (ServiceID)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE SALE_PRODUCT (
  SaleID       VARCHAR(15)   NOT NULL,
  ProductID    VARCHAR(10)   NOT NULL,
  Qty          INT           NOT NULL DEFAULT 1,
  PriceCharged DECIMAL(12,2) NOT NULL,
  PRIMARY KEY (SaleID, ProductID),
  CONSTRAINT chk_sp_qty   CHECK (Qty > 0),
  CONSTRAINT chk_sp_price CHECK (PriceCharged >= 0),
  CONSTRAINT fk_sp_sale FOREIGN KEY (SaleID)
    REFERENCES SALE (SaleID)
    ON UPDATE CASCADE ON DELETE CASCADE,
  CONSTRAINT fk_sp_product FOREIGN KEY (ProductID)
    REFERENCES PRODUCT (ProductID)
    ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

-- =====================================================
-- DATA CONTOH
-- T101-T104 sama dengan contoh di Laporan I; T105-T124 tambahan.
-- Harga dan stok produk adalah data dummy (K3 belum dikonfirmasi).
-- =====================================================
START TRANSACTION;

INSERT INTO BARBER (BarberID, BarberName, MonthlySalary) VALUES
  ('B01', 'Angga', 3500000), ('B02', 'Umbu',  3500000),
  ('B03', 'Tian',  3500000), ('B04', 'Acho',  3500000),
  ('B05', 'Gusti', 3500000), ('B06', 'Erdo',  3500000);

INSERT INTO SHIFT (ShiftID, ShiftName, StartTime, EndTime) VALUES
  ('SH1', 'Shift 09-21', '09:00:00', '21:00:00'),
  ('SH2', 'Shift 10-22', '10:00:00', '22:00:00');

INSERT INTO SERVICE (ServiceID, ServiceName, ServiceGroup, MinPrice, MaxPrice) VALUES
  ('S01', 'Dewasa',                  'Potong rambut', 30000,  30000),
  ('S02', 'Anak-anak',               'Potong rambut', 25000,  25000),
  ('S03', 'Cukur + keramas',         'Potong rambut', 35000,  35000),
  ('S04', 'Cukur + keramas + pijat', 'Potong rambut', 40000,  40000),
  ('S05', 'Botak licin',             'Potong rambut', 35000,  35000),
  ('S06', 'Cukur kumis',             'Potong rambut', 10000,  10000),
  ('S07', 'Semir hitam',             'Warna rambut',  50000,  50000),
  ('S08', 'Bleaching',               'Warna rambut',  150000, 400000),
  ('S09', 'Highlight',               'Warna rambut',  150000, 300000),
  ('S10', 'Tindik telinga',          'Lainnya',       35000,  35000);

INSERT INTO PRODUCT (ProductID, ProductName, ListPrice, Stock) VALUES
  ('P01', 'Pomade',   60000, 20),
  ('P02', 'Hair Oil', 45000, 15),
  ('P03', 'Serum',    70000, 10);

-- 1 = Senin ... 7 = Minggu; hari libur tidak memiliki baris
INSERT INTO WORK_SCHEDULE (BarberID, DayOfWeek, ShiftID) VALUES
  ('B01', 2, 'SH1'), ('B01', 3, 'SH1'), ('B01', 4, 'SH1'),
  ('B01', 5, 'SH2'), ('B01', 6, 'SH2'), ('B01', 7, 'SH2'),
  ('B02', 1, 'SH2'), ('B02', 3, 'SH2'), ('B02', 4, 'SH2'),
  ('B02', 5, 'SH1'), ('B02', 6, 'SH1'), ('B02', 7, 'SH1'),
  ('B03', 1, 'SH2'), ('B03', 2, 'SH2'), ('B03', 4, 'SH2'),
  ('B03', 5, 'SH1'), ('B03', 6, 'SH1'), ('B03', 7, 'SH1'),
  ('B04', 1, 'SH1'), ('B04', 2, 'SH1'), ('B04', 3, 'SH1'),
  ('B04', 5, 'SH2'), ('B04', 6, 'SH2'), ('B04', 7, 'SH2'),
  ('B05', 1, 'SH1'), ('B05', 2, 'SH2'), ('B05', 3, 'SH2'),
  ('B05', 4, 'SH2'), ('B05', 6, 'SH1'), ('B05', 7, 'SH1'),
  ('B06', 1, 'SH2'), ('B06', 2, 'SH1'), ('B06', 3, 'SH1'),
  ('B06', 4, 'SH1'), ('B06', 5, 'SH2'), ('B06', 7, 'SH2');

INSERT INTO SALE (SaleID, Tanggal, BarberID, Bayar, QRISRef) VALUES
  ('T101', '2026-10-01', 'B01', 'Tunai', NULL),
  ('T102', '2026-10-01', 'B02', 'QRIS',  'QR-0001'),
  ('T103', '2026-10-02', 'B01', 'Tunai', NULL),
  ('T104', '2026-10-02', 'B02', 'QRIS',  'QR-0002');

INSERT INTO SALE_SERVICE (SaleID, ServiceID, Qty, PriceCharged) VALUES
  ('T101', 'S01', 1, 30000),  ('T101', 'S06', 1, 10000),
  ('T102', 'S08', 1, 250000), ('T103', 'S01', 1, 30000),
  ('T104', 'S08', 1, 300000);

INSERT INTO SALE_PRODUCT (SaleID, ProductID, Qty, PriceCharged) VALUES
  ('T102', 'P01', 1, 60000),
  ('T103', 'P02', 2, 45000);

-- Transaksi tambahan T105-T124
INSERT INTO SALE (SaleID, Tanggal, BarberID, Bayar, QRISRef) VALUES
  ('T105', '2026-10-03', 'B03', 'Tunai', NULL),
  ('T106', '2026-10-03', 'B05', 'QRIS',  'QR-0003'),
  ('T107', '2026-10-04', 'B06', 'Tunai', NULL),
  ('T108', '2026-10-04', 'B04', 'QRIS',  'QR-0004'),
  ('T109', '2026-10-05', 'B02', 'Tunai', NULL),
  ('T110', '2026-10-05', 'B05', 'QRIS',  'QR-0005'),
  ('T111', '2026-10-06', 'B01', 'Tunai', NULL),
  ('T112', '2026-10-07', 'B04', 'QRIS',  'QR-0006'),
  ('T113', '2026-10-08', 'B06', 'Tunai', NULL),
  ('T114', '2026-10-09', 'B03', 'QRIS',  'QR-0007'),
  ('T115', '2026-10-10', 'B01', 'Tunai', NULL),
  ('T116', '2026-10-10', 'B02', 'QRIS',  'QR-0008'),
  ('T117', '2026-10-11', 'B05', 'Tunai', NULL),
  ('T118', '2026-10-12', 'B06', 'QRIS',  'QR-0009'),
  ('T119', '2026-10-13', 'B04', 'Tunai', NULL),
  ('T120', '2026-10-14', 'B02', 'Tunai', NULL),
  ('T121', '2026-10-15', 'B03', 'QRIS',  'QR-0010'),
  ('T122', '2026-10-16', 'B01', 'Tunai', NULL),
  ('T123', '2026-10-17', 'B04', 'Tunai', NULL),
  ('T124', '2026-10-18', 'B02', 'QRIS',  'QR-0011');

INSERT INTO SALE_SERVICE (SaleID, ServiceID, Qty, PriceCharged) VALUES
  ('T105', 'S01', 1, 30000),
  ('T106', 'S03', 1, 35000),  ('T106', 'S06', 1, 10000),
  ('T107', 'S02', 1, 25000),
  ('T108', 'S07', 1, 50000),
  ('T109', 'S01', 1, 30000),
  ('T110', 'S04', 1, 40000),
  ('T111', 'S05', 1, 35000),
  ('T112', 'S09', 1, 220000),
  ('T113', 'S01', 1, 30000),  ('T113', 'S06', 1, 10000),
  ('T114', 'S08', 1, 350000),
  ('T115', 'S03', 1, 35000),
  ('T116', 'S01', 1, 30000),  ('T116', 'S07', 1, 50000),
  ('T117', 'S10', 1, 35000),
  ('T118', 'S01', 1, 30000),
  ('T120', 'S02', 1, 25000),
  ('T121', 'S04', 1, 40000),
  ('T122', 'S01', 1, 30000),  ('T122', 'S06', 1, 10000),
  ('T123', 'S09', 1, 180000),
  ('T124', 'S08', 1, 300000);

INSERT INTO SALE_PRODUCT (SaleID, ProductID, Qty, PriceCharged) VALUES
  ('T109', 'P01', 1, 60000),
  ('T118', 'P03', 1, 70000),
  ('T119', 'P01', 2, 60000),
  ('T124', 'P02', 1, 45000);

COMMIT;