-- =====================================================
-- queries.sql
-- Query analitis Junior Barbershop (Tahap 5)
-- Jalankan setelah project_database.sql
-- =====================================================

USE barber_junior;

-- Q1 (I1) Pendapatan harian
WITH sale_total AS (
  SELECT SaleID, SUM(Qty * PriceCharged) AS total
  FROM (SELECT SaleID, Qty, PriceCharged FROM SALE_SERVICE
        UNION ALL
        SELECT SaleID, Qty, PriceCharged FROM SALE_PRODUCT) AS d
  GROUP BY SaleID)
SELECT s.Tanggal, COUNT(*) AS jumlah_transaksi, SUM(t.total) AS pendapatan
FROM SALE s
JOIN sale_total t ON t.SaleID = s.SaleID
GROUP BY s.Tanggal
ORDER BY s.Tanggal;

-- Q2 (I1) Pendapatan bulanan
WITH sale_total AS (
  SELECT SaleID, SUM(Qty * PriceCharged) AS total
  FROM (SELECT SaleID, Qty, PriceCharged FROM SALE_SERVICE
        UNION ALL
        SELECT SaleID, Qty, PriceCharged FROM SALE_PRODUCT) AS d
  GROUP BY SaleID)
SELECT DATE_FORMAT(s.Tanggal, '%Y-%m') AS bulan, COUNT(*) AS jumlah_transaksi,
       SUM(t.total) AS pendapatan, AVG(t.total) AS rata_rata_transaksi,
       MIN(t.total) AS terkecil, MAX(t.total) AS terbesar
FROM SALE s
JOIN sale_total t ON t.SaleID = s.SaleID
GROUP BY DATE_FORMAT(s.Tanggal, '%Y-%m');

-- Q3 (I2) 5 layanan paling banyak dipesan (LEFT JOIN)
SELECT v.ServiceName, COALESCE(SUM(ss.Qty), 0) AS jumlah_dipesan
FROM SERVICE v
LEFT JOIN SALE_SERVICE ss ON ss.ServiceID = v.ServiceID
GROUP BY v.ServiceID, v.ServiceName
ORDER BY jumlah_dipesan DESC, v.ServiceName
LIMIT 5;

-- Q4 (I3) Pendapatan menurut metode bayar
WITH sale_total AS (
  SELECT SaleID, SUM(Qty * PriceCharged) AS total
  FROM (SELECT SaleID, Qty, PriceCharged FROM SALE_SERVICE
        UNION ALL
        SELECT SaleID, Qty, PriceCharged FROM SALE_PRODUCT) AS d
  GROUP BY SaleID)
SELECT s.Bayar, COUNT(*) AS jumlah_transaksi, SUM(t.total) AS pendapatan
FROM SALE s
JOIN sale_total t ON t.SaleID = s.SaleID
GROUP BY s.Bayar;

-- Q5 (I4) Transaksi QRIS beserta rujukan buktinya
WITH sale_total AS (
  SELECT SaleID, SUM(Qty * PriceCharged) AS total
  FROM (SELECT SaleID, Qty, PriceCharged FROM SALE_SERVICE
        UNION ALL
        SELECT SaleID, Qty, PriceCharged FROM SALE_PRODUCT) AS d
  GROUP BY SaleID)
SELECT s.SaleID, s.Tanggal, b.BarberName, s.QRISRef, t.total
FROM SALE s
JOIN BARBER b ON b.BarberID = s.BarberID
JOIN sale_total t ON t.SaleID = s.SaleID
WHERE s.Bayar = 'QRIS'
ORDER BY s.Tanggal, s.SaleID;

-- Q6 (I5) Barber yang bertugas pada hari tertentu (1 = Senin ... 7 = Minggu)
SELECT b.BarberName, sh.ShiftName, sh.StartTime, sh.EndTime
FROM WORK_SCHEDULE w
JOIN BARBER b ON b.BarberID = w.BarberID
JOIN SHIFT sh ON sh.ShiftID = w.ShiftID
WHERE w.DayOfWeek = 1
ORDER BY sh.StartTime, b.BarberName;

-- Q7 (I5) Barber yang libur pada hari tertentu
SELECT b.BarberName
FROM BARBER b
LEFT JOIN WORK_SCHEDULE w ON w.BarberID = b.BarberID AND w.DayOfWeek = 1
WHERE w.BarberID IS NULL;

-- Q8 (I6) Harga bleaching dan highlight: rata-rata, terendah, tertinggi
SELECT v.ServiceName, COUNT(*) AS jumlah, AVG(ss.PriceCharged) AS rata_rata,
       MIN(ss.PriceCharged) AS terendah, MAX(ss.PriceCharged) AS tertinggi
FROM SALE_SERVICE ss
JOIN SERVICE v ON v.ServiceID = ss.ServiceID
WHERE v.ServiceID IN ('S08', 'S09')
GROUP BY v.ServiceID, v.ServiceName;

-- Q9 (I7) Produk terlaris dan stoknya
SELECT p.ProductName, COALESCE(SUM(sp.Qty), 0) AS terjual, p.Stock
FROM PRODUCT p
LEFT JOIN SALE_PRODUCT sp ON sp.ProductID = p.ProductID
GROUP BY p.ProductID, p.ProductName, p.Stock
ORDER BY terjual DESC;

-- Q10 (I8) Jumlah transaksi per barber
SELECT b.BarberName, COUNT(s.SaleID) AS jumlah_transaksi
FROM BARBER b
LEFT JOIN SALE s ON s.BarberID = b.BarberID
GROUP BY b.BarberID,