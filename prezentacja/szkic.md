# StratoSTEAM — szkic prezentacji dla sponsorów

**Format:** PowerPoint 16:9, **5 slajdów**, ok. 5–6 minut mówienia.
**Odbiorcy:** sponsorzy i partnerzy. Mają zrozumieć, co budujemy, że to działa i co zyskują, wspierając projekt.
**Zasada:** **na slajdzie prawie nic — obraz i kilka słów, cała treść w mówieniu.** Tekst „Mówimy” trafia do notatek prelegenta w PowerPoincie (widoczne tylko dla mówiącego).
**Obowiązkowo:** widok eksplodowany sondy w osi Z (model z Fusiona) oraz **dane i zdjęcia z prawdziwego lotu (6.12.2026)**. Sonda nie została (jeszcze) odnaleziona — slajd 4 to historia spoofingu GPS z raportu.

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

**Na slajdzie:** widok eksplodowany w osi Z — części rozsunięte pionowo, przy każdej **jedno–dwa słowa**, od góry: „komora spadochronu”, „kopuła”, „elektronika” i „Raspberry Pi 5” (obok siebie, na tej samej wysokości), „zasilanie”, „izolacja”, „obudowa”, „kamera”, „okno”, „stojak”. Płytki z elektroniką i RPi 5 nie ma w modelu z Fusiona — w renderze są uproszczone bryły o prawdziwych wymiarach.

**Animacja:** sonda złożona → kliknięcie → płynne rozsunięcie (przejście Morph) → podpisy pojawiają się kolejno. Zapasowo krótki film MP4.

**Mówimy (~90 s):** prowadzimy wzrok od góry do dołu, przy każdej części jedno–dwa zdania:
- **Komora spadochronu** — na samej górze, spadochron otwiera się po pęknięciu balonu.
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

**Lot: 6 grudnia 2026, start ok. 13:14 czasu polskiego, ok. 30 km na zachód od Lublina.** W kuli: nasza elektronika (Raspberry Pi, ESP32, LoRa, kamery) + zapasowy tracker HF8HAY (RS41). Źródła: nasz serwer (287 pakietów LoRa) + raport techniczny GNSS (`raport/raport_gps_v2.pdf`).

**Na slajdzie:** zdjęcie przysłane radiem z 450 m na cały ekran (`zdjecia-z-lotu/lot_20261206_131538.png` — pole startowe, auto, plandeka), na nim trzy liczby:

**~26 km** pęknięcie balonu · **5,7 m/s** wznoszenie · **1 h 50 min** lotu

W rogu wykres całego lotu (`zdjecia-z-lotu/wykres_wysokosc.png`): linia ciągła — nasze radio, przerywana — tracker HAY i model z raportu.

| Liczba | Skąd |
|---|---|
| ~26 km | model z raportu (Hwoyee 800, 1,8 kg): pęknięcie 26–28 km ok. 14:31 |
| 5,7 m/s | nasz barometr (27 m → 5985 m w 17,5 min) i GPS trackera HAY — oba to samo |
| 1 h 50 min | start 13:14 → lądowanie (model) ok. 15:03 |

**Mówimy (~75 s):**
6 grudnia wypuściliśmy sondę spod Lublina. Balon wznosił się równo, prawie 6 metrów na sekundę. Co sekundę dostawaliśmy pomiary: ciśnienie, temperaturę, wilgotność, przechylenie sondy i stan baterii — bateria trzymała równe 5,4 V, sonda prawie się nie kołysała. Jeszcze w trakcie lotu radiem przyszły zdjęcia — to jest widok z 450 metrów: nasze pole startowe, auto i plandeka. Balon pękł na ok. 26 km — to ponad dwa razy wyżej niż latają samoloty, a sonda po niecałych dwóch godzinach wylądowała na spadochronie pod Stalową Wolą.

---

## Slajd 4 — Ktoś oszukał nasz GPS

**Na slajdzie:** z lewej *„Ktoś oszukał nasz GPS.”* i jedno zdanie *„Fałszywy sygnał na 8,6 km. Nadajnik działał do końca.”*; z prawej mapa z raportu (`raport/mapa_ladowania.png`: tor lotu, utrata GPS, pęknięcie, strefa lądowania). W tle przyciemnione zdjęcie spadochronu.
Jeśli sonda się znajdzie → dokładamy zdjęcie z odzyskania.

**Mówimy (~75 s):**
Na 8,6 km nasz zapasowy tracker nagle stracił pozycję GPS — i nie odzyskał jej do końca lotu. Nadajnik działał dalej, bateria była dobra, ale zamiast pozycji wysyłał zera, a jego zegar co 12 minut cofał się do godziny 4 rano. Przeanalizowaliśmy telemetrię i oprogramowanie, porównaliśmy z innymi sondami tego dnia i z danymi samolotów: najbardziej prawdopodobny jest fałszywy sygnał GPS (spoofing) nad Lubelszczyzną — ten sam los spotkał drugi balon wypuszczony z tego samego miejsca, a sondy 120 km dalej działały normalnie. Szukaliśmy jej nocą w lesie — bez skutku. Wylądowała na poligonie wojskowym w Nowej Dębie, a znalazło ją wojsko i zadzwoniło pod numer z naklejki na sondzie. Najprostsze zabezpieczenie okazało się najskuteczniejsze.
Czego się nauczyliśmy: przed startem sprawdzać mapy zakłóceń GPS, czujnik ciśnienia do wysokości niezależnie od GPS (mamy go w sondzie), sygnał do namierzania albo lokalizator GSM, lepsze anteny LoRa.

---

## Slajd 5 — Ranking wsparcia

**Na slajdzie:** **„Ranking wsparcia.”** i pod spodem satyryczny wykres „Kto pomógł nam polecieć?”: my, skill Kamila i naklejka — a „Szkoła i Sobczak” na minusie, czerwony słupek ucieka za lewą krawędź slajdu („skala nie wystarczyła”). Na dole: „Sondę i tak wysłaliśmy na 26 km.”

**Mówimy (~45 s):**
Na koniec — kto nam pomógł. My, skill Kamila i naklejka, którą sami wydrukowaliśmy. I chcielibyśmy szczególnie podziękować naszej szkole. Za to, że dała nam pełną swobodę — tak pełną, że nie dostaliśmy ani złotówki, ani godziny, ani pomocy. Szczególne podziękowania dla Sobczak, który/która dopilnował(a), żeby nic nie przyszło nam za łatwo. Mimo to sonda poleciała na 26 km. Wszystko, co widzieliście, zrobiliśmy sami. Dziękujemy.

---

## Model 3D — części

Plik: `prezentacja/kula plastikowa złożona.obj` (z Fusiona, jednostki cm, oś Z = góra, kula Ø 35 cm).

| Bryła w pliku | Co to jest | Na render |
|---|---|---|
| Bryła1:1 | komora spadochronu (na górze) | tak |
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
