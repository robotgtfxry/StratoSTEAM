# StratoSTEAM — szkic prezentacji dla sponsorów

**Format:** PowerPoint 16:9, **5 slajdów**, ok. 5–6 minut mówienia.
**Odbiorcy:** sponsorzy i partnerzy. Mają zrozumieć, co budujemy, że to działa i co zyskują, wspierając projekt.
**Zasada:** **na slajdzie prawie nic — obraz i kilka słów, cała treść w mówieniu.** Tekst „Mówimy” trafia do notatek prelegenta w PowerPoincie (widoczne tylko dla mówiącego).
**Obowiązkowo:** widok eksplodowany sondy w osi Z (model z Fusiona), **dane i obraz z prawdziwego lotu** oraz **zdjęcie z odzyskania sondy**.

Oznaczenia: `[DO UZUPEŁNIENIA]` — brakuje informacji; `[?]` — sprawdzić, czy prawdziwe.

---

## Wygląd

- Tło ciemne, „kosmiczne”: granat przechodzący w czerń. Ten sam kolor co panel stacji i aplikacja (`#0d1117`).
- Akcent: niebieski `#58a6ff`, zielony `#3fb950` do wyróżnień.
- Na slajdzie **najwyżej jedno zdanie** albo kilka liczb/podpisów — bez wypunktowań.
- Obrazy na cały ekran albo duże, rendery 3D na przezroczystym tle.
- W rogu małe logo StratoSTEAM; na ostatnim logotypy partnerów.

---

## Slajd 1 — Tytuł

**Na slajdzie:** **StratoSTEAM** + złożona sonda na tle krzywizny Ziemi. Nic więcej.

**Mówimy (~45 s):**
Kim jesteśmy i skąd `[DO UZUPEŁNIENIA]`. StratoSTEAM to sonda, którą sami zaprojektowaliśmy, złożyliśmy i zaprogramowaliśmy. Balon wynosi ją do stratosfery, na ok. `[DO UZUPEŁNIENIA]` km — tam niebo jest czarne, a temperatura spada do −50 °C. Przez cały lot sonda mierzy, nagrywa i na bieżąco wysyła nam dane na Ziemię. Opowiemy w pięć minut, jak to działa i jak możecie polecieć z nami.

---

## Slajd 2 — Sonda: co ma i jak jest zbudowana ★

**Na slajdzie:** widok eksplodowany w osi Z — części rozsunięte pionowo, przy każdej **jedno–dwa słowa**: „mózg”, „łączność”, „kamera”, „czujniki”, „zasilanie”, „obudowa”, „antena”. Nazwy ustalimy z komponentów w modelu z Fusiona.

**Animacja:** sonda złożona → kliknięcie → płynne rozsunięcie (przejście Morph) → podpisy pojawiają się kolejno. Zapasowo krótki film MP4.

**Mówimy (~90 s):** prowadzimy wzrok od góry do dołu, przy każdej części jedno–dwa zdania:
- **Raspberry Pi 5** — mózg sondy: zbiera dane z czujników, nagrywa film, wszystko zapisuje na karcie.
- **ESP32-S3 z GPS i radiem LoRa** — łączność: co sekundę wysyła pozycję i pomiary na Ziemię, odbiera nasze polecenia.
- **Kamery** — film Full HD przez cały lot i druga kamera do zdjęć.
- **Czujniki** — temperatura, ciśnienie, wilgotność, przyspieszenie `[?] które dokładnie`.
- **Bateria** — `[DO UZUPEŁNIENIA]` h pracy.
- **Obudowa** — `[DO UZUPEŁNIENIA]` materiał, chroni elektronikę przed mrozem i uderzeniem przy lądowaniu.
- **Antena 433 MHz** — zasięg `[?]` km.
Całość waży do 1 kg. Wszystko zaprojektowaliśmy sami — ten model jest prosto z naszego projektu w Fusionie.

---

## Slajd 3 — Misja: jak wyglądał lot i co nagraliśmy

**Na slajdzie:** **kadr z filmu z największej wysokości** (czarne niebo, krzywizna Ziemi) na cały ekran, a na nim trzy liczby z prawdziwego lotu:

**`[X]` km** najwyżej · **`[X]` °C** najzimniej · **`[X]` h** lotu

Ewentualnie w rogu mały wykres z dziennika lotu: wysokość i temperatura w czasie (widać wznoszenie, pęknięcie balonu, spadanie).

**Mówimy (~75 s):**
Jak wyglądał dzień startu `[DO UZUPEŁNIENIA]`: gdzie i kiedy, napełnianie balonu, start. Balon wznosił się ok. 5 m/s; na `[X]` km pękł i sonda wróciła na spadochronie. Przez cały czas mierzyliśmy temperaturę, ciśnienie i wilgotność — na wykresie widać, jak temperatura spada, a potem w stratosferze znów lekko rośnie `[?] jeśli tak wyszło w danych`. Kamera nagrała cały lot w Full HD, a zdjęcia przychodziły radiem jeszcze w trakcie lotu. Dla nas to nauka przez działanie: elektronika, programowanie, radio, mechanika i analiza danych w jednym projekcie — to jest właśnie STEAM.
`[DO UZUPEŁNIENIA]`: jedna ciekawostka z lotu (najlepszy kadr, coś niespodziewanego).

---

## Slajd 4 — Odzyskanie

**Na slajdzie:** **zdjęcie z odzyskania sondy na cały ekran** `[DO UZUPEŁNIENIA — zdjęcie od zespołu]` i jedno zdanie, np. *„Znaleźliśmy ją.”* — ewentualnie mała pozycja GPS / godzina w rogu.

**Mówimy (~75 s):**
Tu opowiadamy, jak to działa, na przykładzie odzyskania. Sonda co sekundę nadaje radiem LoRa na 433 MHz. Stacja naziemna odbiera dane i wysyła je przez internet na nasz serwer, a my widzimy lot na żywo w aplikacji na telefonie: mapę, wysokość, temperaturę i zdjęcia. Po lądowaniu jedziemy za ostatnią pozycją GPS, a na miejscu pomaga brzęczyk w sondzie `[?]`. Nawet gdy po drodze stracimy zasięg, nic nie ginie — wszystko zapisuje się też na karcie w sondzie, a stacja dosyła sobie brakujące części zdjęć. Mamy też zapasowy odbiornik, który może uruchomić każdy z Raspberry i modułem radiowym.
`[DO UZUPEŁNIENIA]`: krótka historia z odzyskania (gdzie wylądowała, ile km od startu, jak ją znaleźliście) — to najlepiej zapamiętywana część.

---

## Slajd 5 — Partnerzy

**Na slajdzie:** **„Polećcie z nami”**, logotypy partnerów, kontakt. Ewentualnie zdjęcie zespołu z sondą.

**Mówimy (~45 s):**
Czego potrzebujemy `[DO UZUPEŁNIENIA]` (np. balon i hel, elektronika, transport). Co zyskuje partner `[DO UZUPEŁNIENIA]` (np. logo na sondzie i na zdjęciach z wysokości, wspomnienie w relacjach, zdjęcia i film z lotu do własnych materiałów). Dziękujemy, kontakt.

---

## Model 3D — części

Plik: `prezentacja/kula plastikowa złożona.obj` (z Fusiona, jednostki cm, oś Z = góra, kula Ø 35 cm).

| Bryła w pliku | Co to jest | Na render |
|---|---|---|
| Bryła1:1 | koszyk na spadochron (na górze) | tak |
| Bryła3 | górna kopuła (plastik) | tak |
| Bryła1 (1) | górny styrodur — **nie leci** | **usunąć** |
| akumulator | akumulator | tak |
| Bryła1 | dolna kopuła (plastik) | tak |
| Bryła1:2 | dolny styrodur (wewnątrz dolnej kopuły) | tak |
| Bryła1 (2) | stojak na kulę — **nie leci**, ale pokazujemy (osobno, pod sondą) | tak, odsunięty |
| Bryła1 (5) | okienko z pleksi Ø 150 mm na dole `[?]` | tak |
| Bryła1 (3) | ring na pleksi Ø 150 mm (na dole) | tak |
| Bryła5 | płytka (breadboard) pod kamerę, 25×24 mm | tak |
| Bryła4 | kamera — sensor | tak |
| Bryła1 (4), Bryła2, Bryła3:1 | drobne części 6–21 mm przy kamerze — traktuję jako część kamery `[?]` | razem z kamerą |

## Czego potrzebuję od zespołu

1. **Model 3D z Fusiona** — złożona sonda, File → Export → **OBJ** (jeden plik na bryłę) albo **STEP**; FBX niepotrzebny. Komponenty ponazywane, do `prezentacja/model/`. Napisać, która strona sondy jest górą.
2. **Z lotu:** film (albo kilka najlepszych kadrów, zwłaszcza z najwyższego punktu) i dziennik lotu — pliki `lot_*.csv` z karty sondy (`~/stratosteam-logi/`) albo zapis ze stacji (`~/stratosteam-odbior/`). Z nich policzę liczby i zrobię wykres. Jeśli balon albo stacja są w sieci, mogę je pobrać sam.
3. **Zdjęcie z odzyskania sondy** (najlepiej kilka do wyboru, w pełnej rozdzielczości) + historia: gdzie wylądowała, jak daleko od startu.
4. **Zdjęcie zespołu** (z sondą, jeśli jest).
5. **Logotypy:** StratoSTEAM, szkoła, partnerzy (PNG z przezroczystym tłem albo SVG).
6. **Liczby:** czas pracy baterii, materiał obudowy, nazwa szkoły / organizacji.
7. **Slajd 5:** czego potrzebujemy i co oferujemy partnerom.

## Do sprawdzenia `[?]`

- Czujniki na pokładzie: w kodzie kalibracji są BME280, BMP180 i MPU-6050, a w HARDWARE.md MS5611, BNO085 i INA219 — które faktycznie lecą?
- Czy w sondzie jest brzęczyk pomagający w szukaniu (na slajd 4)?
- Planowana / osiągnięta wysokość i zasięg radia.
