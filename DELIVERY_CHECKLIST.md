# Teslim Öncesi Son Onay Listesi (Delivery Checklist)

Müşteriye proje dosyalarını teslim etmeden (ZIP veya Git deposu paylaşmadan) önce aşağıdaki **8 maddenin tamamını** doğrulayın:

- [ ] 1. **.env Hariç Tutma:** `.gitignore` dosyasının `.env` ve gizli kimlik dosyalarını engellediğini, pakette yalnızca yer tutucular içeren `.env.example` dosyasının bulunduğunu doğrulayın.
- [ ] 2. **Dummy Verilerin İzolasyonu ve Temizliği:** `dummy_data/` klasöründeki örnek verilerin tamamen sentetik (RFC 2606 `@example.com` vb.) olduğunu, gerçek müşteri verisi veya kişisel veri (PII) içermediğini kontrol edin.
- [ ] 3. **Hata Durumlarının Testi:** HTTP `429` rate-limit yeniden deneme (retry/backoff), zaman aşımı (`timeout`) ve API hata senaryolarının birim testlerle doğrulandığından emin olun.
- [ ] 4. **README.md Kurulum Adımları:** `README.md` içinde ortam hazırlığı, `.env.example` kopyalama, çalıştırma ve test komutlarının adım adım ve eksiksiz yazdığını kontrol edin.
- [ ] 5. **Gizli Anahtar ve PII Taraması:** Tüm kaynak kod, JSON workflow ve test dosyalarında hardcoded API key, token, şifre veya gerçek e-posta adresi bulunmadığını tarayın.
- [ ] 6. **Girdi Doğrulama (Input Validation):** Zorunlu alan kontrolü, tip/sınır doğrulaması ve geçersiz payload reddi mantığının aktif ve test edilmiş olduğunu onaylayın.
- [ ] 7. **Kapsam Uyumu:** Üretilen kodun, uç noktaların veya n8n akışının müşterinin onaylanan iş tanımı ve kabul kriterleriyle birebir uyuştuğunu doğrulayın.
- [ ] 8. **Paket Bütünlüğü:** Tüm birim testlerin (`unittest`) sıfır hatayla geçtiğini kontrol edin; `__pycache__/`, `.pytest_cache/` ve geçici test dosyalarını temizleyin.
