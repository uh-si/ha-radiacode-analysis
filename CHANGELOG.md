# Changelog / Änderungsprotokoll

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
