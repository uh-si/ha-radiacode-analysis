# Changelog / Änderungsprotokoll

## 2.3.0 – 31.12.2026

### Neu

- **Verbindungsweg in der Kopfzeile:** Unter dem Bluetooth-Schalter steht, über welchen Bluetooth-Proxy oder Adapter das Gerät gerade verbunden ist („über BT-Proxy Wohnzimmer“). Angezeigt wird der Name aus der Geräteliste von Home Assistant; die Anzeige aktualisiert sich von selbst.
- **Stärkstes Signal:** Beim Verbinden und bei jedem Neuverbinden wählt Home Assistant den Proxy mit dem stärksten Signal und einem freien Verbindungsplatz. Neu: Sendet ein Gerät auch während der Verbindung weiter und empfängt ein anderer Proxy es mehrere Minuten lang deutlich stärker (mindestens 10 dB, dreimal im Minutenabstand bestätigt), verbindet sich die Erweiterung dorthin neu – frühestens 5 Minuten nach dem Verbinden und höchstens alle 15 Minuten. Der Radiacode 110 sendet während einer Verbindung nicht; bei ihm bleibt es bei der Wahl beim Verbinden. Der Stand steht in der Diagnose unter „roaming“.

### English

#### New

- **Connection path in the header:** below the Bluetooth switch you can see which Bluetooth proxy or adapter the device is currently connected through (“via BT-Proxy Wohnzimmer”). The name comes from the Home Assistant device list; the display updates by itself.
- **Strongest signal:** when connecting and on every reconnect, Home Assistant picks the proxy with the strongest signal and a free connection slot. New: if a device keeps advertising while connected and another proxy receives it clearly more strongly for several minutes (at least 10 dB, confirmed three times one minute apart), the integration reconnects through it – at the earliest 5 minutes after connecting and at most every 15 minutes. The Radiacode 110 does not advertise while connected; for it, the choice made when connecting applies. The state is shown in the diagnostics under “roaming”.

## 2.2.4 – 29.12.2026

### Verbessert

- Die Suche im Lexikon („In allen Nukliden suchen“, auch nach Energie) und das Nachschlagen von Linien beim Antippen im Spektrum-Labor laufen jetzt im Hintergrund, wie schon die Nukliddetails. Auf langsamer Hardware wie einem Raspberry Pi gibt es dabei keine kurzen Hänger von Home Assistant mehr (Hinweis aus der Marketplace-Prüfung).

### English

#### Improved

- The encyclopedia search (“Search all nuclides”, also by energy) and the line lookup when tapping the spectrum lab now run in the background, like the nuclide details already did. On slower hardware such as a Raspberry Pi this no longer causes short stalls in Home Assistant (feedback from the Marketplace review).

## 2.2.3 – 29.12.2026

### Behoben

- Die Prüfung, ob der Import-Ordner freigegeben ist, greift auf das Dateisystem zu und läuft jetzt im Hintergrund statt in der Ereignisschleife von Home Assistant – beim minütlichen Ordner-Import und beim Speichern der Optionen. Liegt der Ordner auf einem Netzlaufwerk oder einer langsamen Festplatte, kann er Home Assistant damit nicht mehr kurz blockieren (Hinweis aus der Marketplace-Prüfung).

### English

#### Fixed

- The check whether the import folder is allowed accesses the file system and now runs in the background instead of on the Home Assistant event loop – both for the folder import every minute and when saving the options. A folder on a network share or a slow disk can no longer briefly block Home Assistant (feedback from the Marketplace review).

## 2.2.2 – 27.12.2026

### Behoben

- **Sehr kurze Halbwertszeiten** wurden in Computerschreibweise angezeigt (etwa „1.0e-7 s“ bei Uran-236m). Jetzt stehen sie in Nanosekunden oder Pikosekunden („100 ns“, „280 ns“), noch kürzere als Zehnerpotenz mit Dezimalkomma („4,1 · 10⁻²² s“).
- Sehr kleine Linienanteile in der Energiesuche und in der Linienliste beim Antippen im Spektrum-Labor zeigen „< 0,001 %“ statt „0,00 %“.
- Die Achsenbeschriftung im PDF-Messprotokoll schreibt kleine Werte mit Dezimalkomma statt etwa „1e-05“.

### English

#### Fixed

- **Very short half-lives** were shown in computer notation (e.g. “1.0e-7 s” for uranium-236m). They are now given in nanoseconds or picoseconds (“100 ns”, “280 ns”), even shorter ones as a power of ten (“4.1 · 10⁻²² s”).
- Very small line fractions in the energy search and in the line list when tapping the spectrum lab show “< 0.001 %” instead of “0.00 %”.
- The axis labels in the PDF measurement report no longer show small values as, e.g., “1e-05”.

## 2.2.1 – 27.12.2026

### Verbessert

- **Lexikon:** Linientabelle und Diagramm enthalten bei Nukliden mit kurzlebigen Töchtern deren Linien, so wie sie im Spektrum erscheinen – zum Beispiel 662 keV von Barium-137m bei Cäsium-137. Die Linien mit allen Folgeprodukten im Gleichgewicht lassen sich wie bisher aufklappen.

### Behoben

- Beim Öffnen eines Steckbriefs, eines Imports oder einer Messung verschwand die Überschrift unter der oberen Menüleiste von Home Assistant.

### English

#### Improved

- **Encyclopedia:** for nuclides with short-lived daughters, the line table and chart include their lines as they appear in the spectrum – for example 662 keV from barium-137m for caesium-137. The lines including all progeny in equilibrium can still be expanded.

#### Fixed

- When opening an entry, an import or a measurement, its heading disappeared under the Home Assistant top bar.

## 2.2.0 – 27.12.2026

### Neu

- **Lexikon:** Der Tab „Nuklid-Datenbank“ heißt jetzt „Lexikon“. 91 Steckbriefe zu den Nukliden, die einem mit dem Radiacode in der Praxis begegnen – natürliche Zerfallsreihen, Medizin, Fallout und Kerntechnik, Alltag und Industrie, darunter alle Quellen der automatischen Auswertung. Jeder Steckbrief beschreibt Vorkommen, Verwendung, das Aussehen im Spektrum des Radiacode mit möglichen Verwechslungen sowie Einordnung und Schutz, mit Quellenangaben. Alle Zahlen sind gegen die Nukliddatenbank geprüft.
- **Übersicht mit Filter:** Kategorien, Suche schon beim Tippen nach Name oder Symbol (auch ohne Umlaute, z. B. „Casium“ oder „Cs137“), Halbwertszeit und wichtigste Linien auf jeder Kachel. „In allen Nukliden suchen“ durchsucht weiterhin die ganze Datenbank, auch nach Energie.
- **Verknüpfung:** In den Ergebnissen der Analyse führt „Im Lexikon ansehen“ direkt zum Steckbrief.

### Geändert

- **Nukliddatenbank:** Die Linie bei 43,5 keV von Protactinium-234m ist entfernt; sie war in den Quelldaten mit rund 1 % viel zu stark angegeben (ENSDF führt sie ohne Intensität). Die Datenbank enthält jetzt 110.516 Linien.
- Kleine Anteile in den Linientabellen werden als „< 0,001 %“ statt „0,000 %“ angezeigt; Prozentwerte brechen auf dem Handy nicht mehr um.
- Nukliddetails werden im Hintergrund geladen und bremsen Home Assistant nicht.

### English

#### New

- **Encyclopedia:** the “Nuclide database” tab is now called “Encyclopedia”. 91 entries on the nuclides you meet with a Radiacode in practice – natural decay series, medicine, fallout and nuclear technology, everyday items and industry, including every source of the automatic analysis. Each entry describes occurrence, uses, how it looks in the Radiacode spectrum with possible confusions, and context and protection, with sources. All figures are checked against the nuclide database.
- **Overview with filter:** categories, search while you type by name or symbol (e.g. “cesium”, “caesium” or “Cs137”), half-life and the most important lines on every tile. “Search all nuclides” still searches the whole database, also by energy.
- **Link:** in the analysis results, “View in the encyclopedia” leads straight to the entry.

#### Changed

- **Nuclide database:** the 43.5 keV line of protactinium-234m has been removed; the source data gave it as about 1 %, far too strong (ENSDF lists it without intensity). The database now contains 110,516 lines.
- Small fractions in the line tables are shown as “< 0.001 %” instead of “0.000 %”; percentages no longer wrap on phones.
- Nuclide details are loaded in the background and no longer slow down Home Assistant.

## 2.1.2 – 27.12.2026

### Behoben

- **Dunkle Karte:** Der Kartendienst CARTO lieferte nur noch den Hinweis „API KEY REQUIRED“. Die dunkle Karte ist jetzt die Karte von OpenStreetMap, im Browser dunkel eingefärbt – ohne weiteren Anbieter.

### English

#### Fixed

- **Dark map:** the CARTO map service only returned an “API KEY REQUIRED” notice. The dark map is now the OpenStreetMap map, recolored dark in the browser – without any other provider.

## 2.1.1 – 27.12.2026

### Behoben

- **Karte:** OpenStreetMap lieferte in Home Assistant statt der Kartenbilder den Hinweis „Access blocked“, weil Home Assistant keine Herkunftsangabe mitschickt. Die Karte sendet jetzt die Adresse von Home Assistant (ohne Pfad) mit, wie es die Nutzungsregeln von OpenStreetMap verlangen.
- **Import:** Wird eine Strecke ein zweites Mal gesendet, entsteht kein zusätzlicher Eintrag unter „Importe“ mehr; die Karte zeigt „Schon vorhanden“.
- **Radon-Mittelwerte:** Hinweis, solange noch keine Mittelwerte vorliegen (nach etwa 6 Messstunden).
- **Karte:** Beim Scrollen lag die Karte über der oberen Menüleiste von Home Assistant.
- **Hotspots:** Ohne Strecken im Zeitraum steht „Keine Strecken im Zeitraum“ statt „Keine Hotspots“.
- **Upload-Adresse:** Fehlerhafte Dateien bekommen eine verständliche Rückmeldung statt einer leeren Antwort; höchstens 20 Dateien und 50 MB je Sendung. Eine neu erzeugte Adresse wird sofort gespeichert.
- **Berechtigungen:** Die Upload-Adresse sehen und Strecken importieren können nur Administratoren.
- **Dosis am Standort:** zählt auch bei einer Abfrage der Messwerte seltener als alle 2 Minuten; verträgt eine einmal falsch gestellte Uhr.
- **Radon:** Bei anhaltendem Regen werden alle Stunden als „nach Regen“ erkannt; der Bezugswert bleibt über einen Neustart erhalten.
- **BfS-Vergleich:** nur Messstellen bis 50 km Entfernung; Fehlermeldungen übersetzt; Achsenbeschriftung im 7-Tage-Verlauf eindeutig.
- **Baustoff-Auswertung:** rechnet im Hintergrund und bremst Home Assistant nicht mehr.
- **Strecken:** Eine Strecke mit einer Zahl als Namen lässt sich importieren; „Auf der Karte zeigen“ öffnet immer die richtige Strecke; beim Löschen eines Imports bleibt eine Strecke erhalten, die ein anderer Import noch enthält; sehr lange Strecken werden auf dem Handy flüssig gezeichnet.
- **Karte:** Das Mausrad zoomt die Karte erst nach einem Klick hinein und scrollt sonst die Seite; Rückmeldungen nach dem Hochladen und geöffnete Anleitungen bleiben stehen; „1 Strecke im Zeitraum“.

### English

#### Fixed

- **Map:** OpenStreetMap returned an “Access blocked” notice instead of the map images in Home Assistant, because Home Assistant sends no referrer. The map now sends the address of Home Assistant (without a path), as required by the OpenStreetMap usage policy.
- **Import:** sending a track a second time no longer creates an additional entry under “Imports”; the card shows “Already there”.
- **Radon averages:** a note while no averages are available yet (after about 6 measuring hours).
- **Map:** when scrolling, the map covered the top bar of Home Assistant.
- **Hotspots:** without tracks in the period, the card shows “No tracks in this period” instead of “No hotspots”.
- **Upload address:** faulty files get an understandable reply instead of an empty answer; at most 20 files and 50 MB per upload. A newly created address is saved at once.
- **Permissions:** only administrators can see the upload address and import tracks.
- **Dose at your location:** also counts when readings are polled less often than every 2 minutes; copes with a clock that was once set wrong.
- **Radon:** during lasting rain, all hours are recognized as “after rain”; the reference value survives a restart.
- **BfS comparison:** only stations up to 50 km away; error messages translated; unambiguous axis labels in the 7-day history.
- **Building material analysis:** runs in the background and no longer slows down Home Assistant.
- **Tracks:** a track with a number as its name can be imported; “Show on the map” always opens the right track; deleting an import keeps a track that another import still contains; very long tracks are drawn smoothly on phones.
- **Map:** the mouse wheel only zooms the map after a click and otherwise scrolls the page; feedback after uploading and opened instructions stay visible; “1 track in this period”.

## 2.1.0 – 27.12.2026

### Neu

- **Strecken auf der Karte:** neuer Tab „Karte“ mit allen importierten Strecken, Zeitraum 7 Tage bis alles, Raster von 15 m bis 1 km, Farben nach µSv/h oder relativ zur Umgebung, Tagesübersicht mit Zeit nach Intensität und statistisch geprüften Hotspots. Einzelne Strecken mit Diagramm entlang des Wegs.
- **Aufbereitung der Strecken:** Entfernen von GPS-Ausreißern und hängenden Werten, Ausgleich der Verzögerung des Geräts, Streckenlänge ohne GPS-Zittern, Erkennen doppelt importierter Strecken.
- **Import per Teilen-Menü:** geheime Upload-Adresse für den Kurzbefehl auf dem iPhone und die App „HTTP Shortcuts“ auf Android, mit Rückmeldung nach dem Import; Anleitung direkt in der Karte. Die Adresse lässt sich jederzeit neu erzeugen.
- **Dosis am Standort:** Dosis heute, diesen Monat und dieses Jahr – gesamt und über dem üblichen Wert – und Hochrechnung aufs Jahr, jeweils als Sensor.
- **Radon-Mittelwerte:** 24 Stunden, 7 Tage, 30 Tage und 1 Jahr als Sensoren, Tagesgang der letzten 30 Tage und Regeneffekt.
- **Schneesensor (optional):** Zeiten mit Schneedecke werden in der Dosis-Statistik vermerkt, mit dem mittleren Effekt auf die Dosisleistung.
- **Probenart:** Lebensmittel mit **Verzehrdosis** (Dosiskoeffizienten für Erwachsene), Baustoff oder Gestein mit **Aktivitätsindex I** nach Richtlinie 2013/59/Euratom aus Ra-226, Th-232 und K-40 und Einordnung für massive Verwendung oder Oberflächen. Auch im Messprotokoll und im Dienst `start_measurement` (`kind`, `intake`, `usage`).
- **Abklingprognose** für kurzlebige künstliche und medizinische Nuklide in der laufenden Auswertung, bei Probenmessungen, im Messprotokoll und im Attribut `decay`.
- **Vergleich mit der BfS-Messstelle (optional):** Ortsdosisleistung der nächsten oder einer gewählten Messstelle des Bundesamts für Strahlenschutz mit 7-Tage-Verlauf und Einordnung; zwei Sensoren. Der eigene Standort wird nicht übertragen.

### Verbessert

- Die Liste der früheren Messungen zeigt den Index I bzw. die Verzehrdosis.
- Die Diagnose-Datei enthält den Import-Ordner und die BfS-Kennung nicht mehr.
- Anleitungen, README und Bilder für alle neuen Funktionen überarbeitet.

### English

#### New

- **Tracks on a map:** new “Map” tab with all imported tracks, periods from 7 days to all, grid from 15 m to 1 km, colors by µSv/h or relative to the surroundings, daily overview with time by intensity and statistically tested hotspots. Single tracks with a chart along the way.
- **Track processing:** removal of GPS outliers and stuck values, compensation of the device delay, distance without GPS jitter, detection of tracks imported twice.
- **Import from the share menu:** secret upload address for a shortcut on the iPhone and the “HTTP Shortcuts” app on Android, with feedback after the import; instructions right in the card. The address can be renewed at any time.
- **Dose at your location:** dose today, this month and this year – total and above the usual value – and a projection for the year, each as a sensor.
- **Radon averages:** 24 hours, 7 days, 30 days and 1 year as sensors, daily cycle of the last 30 days and rain effect.
- **Snow sensor (optional):** times with snow cover are noted in the dose statistics, with the average effect on the dose rate.
- **Sample type:** food with the **ingestion dose** (dose coefficients for adults), building material or rock with the **activity concentration index I** according to Directive 2013/59/Euratom from Ra-226, Th-232 and K-40, assessed for bulk use or surfaces. Also in the measurement report and the `start_measurement` action (`kind`, `intake`, `usage`).
- **Decay forecast** for short-lived artificial and medical nuclides in the live analysis, sample measurements, the measurement report and the `decay` attribute.
- **Comparison with the BfS station (optional):** ambient dose rate of the nearest or a chosen station of the German Federal Office for Radiation Protection with a 7-day history and an assessment; two sensors. Your own location is not sent.

#### Improved

- The list of earlier measurements shows the index I or the ingestion dose.
- The diagnostics file no longer contains the import folder or the BfS station ID.
- Manuals, README and images revised for all new features.

## 2.0.0 – 26.12.2026

Erste öffentliche Version.

### Gerät

- Eigene Bluetooth-Anbindung an das Radiacode-Gerät (Bluetooth-Adapter oder ESPHome-Bluetooth-Proxy), automatische Erkennung oder Eingabe der Bluetooth-Adresse. Eine weitere Integration ist nicht nötig.
- Messwerte, Spektrum, Einstellungen und Alarmschwellen des Geräts als Entitäten; Dosis und Spektrum zurücksetzen; Abfrageabstand für Messwerte und Spektrum einstellbar; Dienst `get_spectrum`.
- Schalter „Verbindung“ zum Freigeben des Geräts für die Radiacode-App, auch über Neustarts.
- Detektor-Zustand: stündliche Vermessung des K-40-Peaks mit Auflösung, Abweichung der Energieskala und Temperaturgang; Sensor „Detektor-Zustand“.
- Umstieg von der Integration „Radiacode“ (303Bryan/ha-radiacode) über eine Reparatur: Entitäts-IDs, Verlauf und Anpassungen bleiben erhalten. Die Alarm-Sensoren des Geräts haben jetzt die Zustände `none`, `l1` und `l2`.

### Analyse

- Nuklid-Erkennung im Gesamtspektrum mit einer Suchliste von 34 typischen Quellen (natürlich, künstlich, medizinisch), gemeinsamer Anpassung aller Kandidaten, Alternativen („auch möglich“) und Begründungen („Warum nicht …?“).
- Laufende Auswertung der letzten 30 Minuten gegen den eigenen Hintergrund; Binärsensor „Künstliches Nuklid erkannt“ für Push-Benachrichtigungen.
- Automatische Energiekorrektur je Gerät aus K-40, Tl-208, Bi-214 und dem Blei-Röntgenpeak.
- Probenmessungen ohne Zurücksetzen des Gerätespektrums, mit Korrektur der Abschirmung durch die Probe, Diensten und Ereignis für Automationen.
- Aktivität in Bq/kg mit einer Kalibriermessung mit Kaliumchlorid: Cs-137 und K-40, bei einem Fund auch Cs-134, I-131 und Co-60, mit Unsicherheit, Nachweisgrenze und Vergleich mit den Höchstwerten der EU.
- Radon-Anzeige aus Pb-214 und Bi-214 in Prozent des Hintergrunds, Binärsensor „Radon erhöht“ und Abgleich mit einem Regensensor.
- Messprotokoll als PDF auf Deutsch oder Englisch, zum Herunterladen, im Medienordner oder per Dienst `create_report`.
- Spektrum-Labor mit Linien-Suche, „Nuklid prüfen“ und Vergleich zweier Spektren; Export als N42 und CSV.
- Spektrogramm mit den Ansichten „Veränderung“ und „Zählrate“ sowie Verlauf der Radon-Anzeige.
- Import von Spektren (XML, CSV), Spektrogrammen (.rcspg, auch JSON der iOS-App), Strecken (.rctrk, GPX) und ZIP-Archiven aus der Radiacode-App – auch automatisch aus einem Ordner.
- Gespeichertes Spektrum als Hintergrund, fest oder als Startwert; vorheriger Hintergrund wiederherstellbar.
- Nuklid-Datenbank mit 4.072 Nukliden und 110.517 Linien (SandiaDecay).
- Deutsch und Englisch, automatisch nach der Sprache von Home Assistant; Diagnose-Download.

### English

First public release.

#### Device

- Its own Bluetooth connection to the Radiacode device (Bluetooth adapter or ESPHome Bluetooth proxy), automatic discovery or entry of the Bluetooth address. No other integration is needed.
- Readings, spectrum, settings and alarm thresholds of the device as entities; reset the dose and the spectrum; adjustable intervals for readings and the spectrum; `get_spectrum` action.
- “Connection” switch to release the device for the Radiacode app, also across restarts.
- Detector condition: hourly measurement of the K-40 peak with resolution, energy scale deviation and temperature dependence; “Detector condition” sensor.
- Switching from the “Radiacode” integration (303Bryan/ha-radiacode) through a repair: entity IDs, history and customizations are kept. The device's alarm sensors now have the states `none`, `l1` and `l2`.

#### Analysis

- Nuclide identification in the total spectrum with a search list of 34 typical sources (natural, artificial, medical), a joint fit of all candidates, alternatives (“also possible”) and reasons (“Why not …?”).
- Live analysis of the last 30 minutes against your own background; binary sensor “Artificial nuclide detected” for push notifications.
- Automatic energy correction per device from K-40, Tl-208, Bi-214 and the lead X-ray peak.
- Sample measurements without resetting the device spectrum, with a correction for shielding by the sample, actions and an event for automations.
- Activity in Bq/kg with a calibration measurement using potassium chloride: Cs-137 and K-40, and Cs-134, I-131 and Co-60 when found, with uncertainty, detection limit and a comparison with the EU maximum levels.
- Radon indicator from Pb-214 and Bi-214 in percent of the background, “Radon elevated” binary sensor and a check against a rain sensor.
- PDF measurement report in English or German, to download, in the media folder or via the `create_report` action.
- Spectrum lab with line search, “Check a nuclide” and comparison of two spectra; export as N42 and CSV.
- Spectrogram with the “Change” and “Count rate” views and a history of the radon indicator.
- Import of spectra (XML, CSV), spectrograms (.rcspg, including the iOS app's JSON), tracks (.rctrk, GPX) and ZIP archives from the Radiacode app – also automatically from a folder.
- Saved spectrum as background, fixed or as a starting point; the previous background can be restored.
- Nuclide database with 4,072 nuclides and 110,517 lines (SandiaDecay).
- English and German, chosen automatically from the Home Assistant language; diagnostics download.
