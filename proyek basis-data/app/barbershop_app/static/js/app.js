// Interaksi sisi klien: konfirmasi hapus, pencarian tabel, dan form transaksi.
(function () {
  "use strict";

  var rupiah = function (n) {
    return "Rp" + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  };

  // Konfirmasi sebelum menghapus
  document.querySelectorAll("form[data-confirm]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      if (!window.confirm(f.getAttribute("data-confirm"))) { e.preventDefault(); }
    });
  });

  // Pencarian cepat pada tabel master
  document.querySelectorAll("input[data-filter-table]").forEach(function (input) {
    var tabel = document.querySelector(input.getAttribute("data-filter-table"));
    input.addEventListener("input", function () {
      var kata = input.value.toLowerCase();
      tabel.querySelectorAll("tbody tr").forEach(function (tr) {
        tr.style.display = tr.textContent.toLowerCase().indexOf(kata) === -1 ? "none" : "";
      });
    });
  });

  // Form transaksi
  var form = document.getElementById("form-transaksi");
  if (!form) { return; }

  var bayar = document.getElementById("bayar");
  var qrisWrap = document.getElementById("qris-wrap");
  var qrisRef = document.getElementById("qris-ref");

  function aturQris() {
    var qris = bayar.value === "QRIS";
    qrisWrap.style.display = qris ? "" : "none";
    qrisRef.required = qris;
    if (!qris) { qrisRef.value = ""; }
  }

  function hitung() {
    var total = 0;
    form.querySelectorAll("tr.baris").forEach(function (tr) {
      var qty = parseFloat(tr.querySelector(".qty").value) || 0;
      var harga = parseFloat(tr.querySelector(".harga").value) || 0;
      var nilai = tr.querySelector(".pilih-item").value ? qty * harga : 0;
      tr.querySelector(".nilai-baris").textContent = rupiah(nilai);
      total += nilai;
    });
    document.getElementById("total-form").textContent = rupiah(total);
  }

  function pasangBaris(tr) {
    var pilih = tr.querySelector(".pilih-item");
    var harga = tr.querySelector(".harga");
    var hint = tr.querySelector(".hint");

    function perbaruiHint() {
      var opt = pilih.options[pilih.selectedIndex];
      hint.textContent = opt && opt.dataset.hint ? opt.dataset.hint : "";
    }
    pilih.addEventListener("change", function () {
      var opt = pilih.options[pilih.selectedIndex];
      if (opt && opt.dataset.price && harga.value === "") { harga.value = opt.dataset.price; }
      perbaruiHint();
      hitung();
    });
    tr.querySelector(".qty").addEventListener("input", hitung);
    harga.addEventListener("input", hitung);
    tr.querySelector(".hapus-baris").addEventListener("click", function () {
      tr.remove();
      hitung();
    });
    perbaruiHint();
  }

  form.querySelectorAll("tr.baris").forEach(pasangBaris);

  form.querySelectorAll(".tambah-baris").forEach(function (tombol) {
    tombol.addEventListener("click", function () {
      var kunci = tombol.getAttribute("data-target");
      var tpl = document.getElementById("tpl-" + kunci);
      var tbody = document.getElementById(kunci + "-rows");
      var klon = tpl.content.cloneNode(true);
      tbody.appendChild(klon);
      var tr = tbody.lastElementChild;
      pasangBaris(tr);
      tr.querySelector(".pilih-item").focus();
      hitung();
    });
  });

  // Validasi sisi klien: minimal satu item (R4)
  form.addEventListener("submit", function (e) {
    var ada = Array.prototype.some.call(form.querySelectorAll(".pilih-item"), function (s) {
      return s.value !== "";
    });
    if (!ada) {
      e.preventDefault();
      window.alert("Transaksi minimal memuat satu layanan atau produk.");
    }
  });

  bayar.addEventListener("change", aturQris);
  aturQris();
  hitung();
})();
