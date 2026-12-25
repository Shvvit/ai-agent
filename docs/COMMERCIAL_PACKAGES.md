# Przykładowe pakiety usług Astra — szkic wewnętrzny

Status: propozycje do rozmowy i wyceny; nie są publicznym cennikiem, ofertą ani zobowiązaniem do realizacji.

## Aktualny zakres techniczny

Product Factory generuje obecnie statyczne, jednostronicowe strony HTML. Generator obsługuje nagłówek, opis, do 10 pozycji usług, CTA prowadzące do HTTPS lub kotwicy strony, cztery motywy, responsywny układ, statyczne QA oraz ZIP v2 z manifestem i weryfikacją integralności.

Nie należy sprzedawać jako gotowych funkcji:
- sklepu internetowego, koszyka ani obsługi płatności;
- logowania, panelu użytkownika ani dowolnego backendu;
- rezerwacji online, CMS ani formularza zapisującego dane na serwerze;
- automatycznych integracji z zewnętrznymi systemami;
- gwarantowanego hostingu, dostępności 24/7, wzrostu sprzedaży lub pozycji SEO.

## Bezpieczne przykłady zakresu

| Pakiet roboczy | Możliwy zakres | Bazowy przedział z estymatora |
|---|---|---:|
| Landing Start | Jedna statyczna strona, responsywny układ, opis firmy, do 10 pozycji usług, jeden CTA, QA i ZIP | 200–400 zł |
| Strona usługowa | Jedna rozbudowana strona prezentacyjna, sekcje oferty i informacji, CTA, QA i przekazanie źródeł | 350–800 zł |
| Portfolio | Jedna strona prezentująca profil i opisane przez klienta realizacje; zakres treści potwierdzany przed wyceną | 250–600 zł |

Przedziały odpowiadają wartościom bazowym z `business/pricing.py` dla złożoności standardowej. Estymator stosuje współczynnik 0,8 dla prostego zakresu, 1,0 dla standardowego i 1,5 dla zaawansowanego, a następnie zaokrągla do 10 zł. Ostateczna cena wymaga ręcznego oszacowania czasu, materiałów, ryzyka i wymagań klienta.

## Co musi być ustalone przed wyceną

1. Cel strony, grupa odbiorców i główna akcja CTA.
2. Liczba sekcji, treści, języków i wariantów urządzeń.
3. Kto dostarcza teksty, logo, zdjęcia i potwierdzenie praw do ich użycia.
4. Czy potrzebne są formularze, logowanie, rezerwacje, sklep, CMS lub integracje — jeśli tak, nie mieszczą się automatycznie w obecnym zakresie generatora.
5. Kto kupuje domenę/hosting i kto będzie właścicielem kont.
6. Termin, liczba rund poprawek, kryteria odbioru i zakres wsparcia po przekazaniu.
7. Wymagania prywatności, dostępności, SEO i przetwarzania danych.

## Wyłączenia i zasady

- Domeny, hosting, płatne API, licencje, copywriting, profesjonalne zdjęcia, utrzymanie i późniejsze zmiany nie są domyślnie wliczone.
- Estymator nie rozstrzyga VAT, podatków ani formy prawnej. Nie określa, czy kwota jest brutto czy netto — te warunki muszą być jawnie uzgodnione przed ofertą przez odpowiedzialnego dorosłego.
- Nie podawaj stałej ceny ani terminu bez poznania rzeczywistego briefu.
- Właściciel projektu jest niepełnoletni. Umowy, faktury, podatki i płatności wymagają odpowiedniego udziału rodzica/opiekuna prawnego i sprawdzenia obowiązujących przepisów.
- Nie wysyłaj oferty ani nie przyjmuj płatności bez osobnej zgody i weryfikacji prawnej/organizacyjnej.
- Northline Home i inne demonstracje są fikcyjne. Nie przedstawiaj ich jako prawdziwych klientów, referencji ani wykonanych zleceń.
