# Radiacode Analyse

[![Downloads](https://img.shields.io/github/downloads/uh-si/ha-radiacode-analysis/total?label=Downloads&color=0288d1)](https://github.com/uh-si/ha-radiacode-analysis/releases) [![Version](https://img.shields.io/github/v/release/uh-si/ha-radiacode-analysis?label=Version&color=43a047)](https://github.com/uh-si/ha-radiacode-analysis/releases/latest)

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/uhsi)

**Dein Radiacode-Strahlenmessgerät in Home Assistant – mit eigener Bluetooth-Anbindung und Nuklid-Erkennung: Messwerte und Einstellungen des Geräts, welche Quelle hinter der Strahlung steckt, Becquerel pro Kilogramm für Lebensmittel und Pilze, Radon-Anzeige, Messprotokolle als PDF und Importe aus der Radiacode-App – vollständig lokal, ohne Cloud.**

**[➜ In deinem Home Assistant Marketplace öffnen](https://my.home-assistant.io/redirect/marketplace_repository/?owner=uh-si&repository=ha-radiacode-analysis&category=integration)**

![Radiacode Analyse auf Tablet und Handy](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/overview.png)

*[English](#english)*

## Funktionen

### Gerät

- **Eigene Bluetooth-Anbindung:** Radiacode Analyse verbindet sich selbst mit dem Gerät – über den Bluetooth-Adapter von Home Assistant oder einen ESPHome-Bluetooth-Proxy. Das Gerät wird automatisch gefunden; eine weitere Integration ist nicht nötig.
- **Messwerte und Einstellungen:** Dosisleistung, Zählrate, Dosis, Akku, Temperatur, Strahlungshärte und Spektrum; Ton, Vibration, Anzeige, Beleuchtung, Helligkeit, Ausrichtung, Abschaltzeit und alle Alarmschwellen des Geräts; Dosis und Spektrum zurücksetzen. Wie oft Messwerte und Spektrum abgefragt werden, ist einstellbar.
- **Verbindung nur, wenn du willst:** Der Schalter **„Verbindung“** trennt die Bluetooth-Verbindung dauerhaft (auch über Neustarts) – so kannst du unterwegs die Radiacode-App nutzen. Messwerte aus der Zeit der Trennung gelangen nicht in den Hintergrund.
- **Alarmschwelle:** Ein Binärsensor fasst die drei Alarme des Geräts zusammen.
- **Detektor-Zustand:** Stündlich wird der K-40-Peak vermessen. Die Karte zeigt Auflösung, Abweichung der Energieskala und den Temperaturgang; der Sensor **„Detektor-Zustand“** meldet, wenn sich die Auflösung verschlechtert oder die Energieskala abweicht.

### Analyse

- **Nuklid-Erkennung im Gesamtspektrum:** Peaksuche, Abgleich mit einer Suchliste von **34 typischen Quellen** (natürlich, künstlich, medizinisch) und gemeinsame Anpassung aller Kandidaten. Wo die Auflösung des Kristalls zwei Nuklide nicht trennen kann, nennt die Karte Alternativen („auch möglich“) statt falscher Sicherheit. Jeder verworfene Kandidat steht mit Begründung unter **„Warum nicht …?“**.
- **Laufende Auswertung:** Die letzten 30 Minuten (einstellbar) werden mit deinem eigenen Hintergrund verglichen – eine neue Quelle in der Nähe fällt nach wenigen Minuten auf. Der Binärsensor **„Künstliches Nuklid erkannt“** schaltet bei einem deutlichen Treffer sofort, sonst nach zwei Bestätigungen in Folge – ideal für eine Push-Benachrichtigung.
- **Energiekorrektur:** lernt die Abweichung der Energieskala deines Geräts automatisch aus K-40, Tl-208 und Bi-214 und wendet sie auf alle Auswertungen und Importe an.
- **Probe messen:** Lebensmittel, Pilze, Uranglas, Glühstrumpf … – ausgewertet wird nur, was über den Hintergrund hinausgeht, **ohne das Spektrum am Gerät zurückzusetzen**. Schirmt die Probe einen Teil der Umgebungsstrahlung ab, rechnet die Auswertung das heraus.
- **Aktivität in Bq/kg:** Eine Kalibriermessung mit **Kaliumchlorid** im selben Gefäß reicht. Danach gibt jede Probenmessung mit Masse die Aktivität von Cäsium-137 und Kalium-40 (bei einem Fund auch von Cäsium-134, Iod-131 und Cobalt-60) in Becquerel pro Kilogramm an – mit Unsicherheit, Nachweisgrenze und dem Vergleich mit den Höchstwerten der EU (600 Bq/kg, 370 Bq/kg für Milch und Säuglingsnahrung).
- **Radon-Anzeige:** Die Folgeprodukte Blei-214 und Bismut-214 der letzten 3 Stunden im Verhältnis zum Hintergrund in Prozent. Der Binärsensor **„Radon erhöht“** schaltet ab 150 %. Mit einem Regensensor vermerkt die Erweiterung, wenn die Werte kurz nach Regen steigen – das ist natürlich.
- **Messprotokoll als PDF:** auf Deutsch oder Englisch mit Ergebnis, Aktivität, Kalibrierung und Spektrum – zum Herunterladen, im Medienordner oder per Dienst.
- **Spektrum-Labor:** Spektrum linear oder logarithmisch, Kontinuum, Nuklidlinien und Zoom-Bereiche. Antippen zeigt alle Nuklide mit Linien an dieser Stelle; die Linien-Suche findet Nuklide zu einer Energie; **„Nuklid prüfen“** beantwortet Fragen wie *„Passt Cs-137?“*. Zwei Spektren lassen sich übereinander **vergleichen**.
- **Export:** Spektren, Messungen und Importe als **N42** (ANSI N42.42) oder **CSV**, z. B. für InterSpec oder eine Tabellenkalkulation.
- **Spektrogramm:** Ansicht von 1 Stunde bis 30 Tage, aufbewahrt werden 90 Tage (einstellbar). Die Ansicht „Veränderung“ zeigt jede Änderung der Spektrumsform – eine Quelle als hellen Streifen bei ihren Linien, Radon nach Regen bei 352 und 609 keV.
- **Import aus der Radiacode-App:** Spektren (XML, CSV), Spektrogramme (.rcspg, auch das JSON-Format der iOS-App), Strecken (.rctrk, GPX) und ZIP-Archive – per Dateiauswahl, Ziehen und Ablegen oder **automatisch aus einem Ordner**, z. B. `/media/radiacode`.
- **Gespeichertes Spektrum als Hintergrund** – wie in der App: aus einem Import, einem gespeicherten Spektrum oder einer Probenmessung, **fest** oder **als Startwert** zum Weitersammeln. Der vorherige Hintergrund bleibt erhalten und lässt sich zurückholen.
- **Nuklid-Datenbank:** 4.072 Nuklide mit 110.517 Gamma- und Röntgenlinien, Zerfallsketten und Halbwertszeiten – offline.
- **Zweisprachig:** Karte, Sensoren, Meldungen und Protokolle auf Deutsch oder Englisch – automatisch nach der Sprache von Home Assistant.

![Funktionen](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/features.png)

![Spektrum-Labor und Analyse](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/analysis.png)

![Verlauf und Importe](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/history.png)

## Voraussetzungen

- **Home Assistant 2026.9.4 oder neuer.** Ab Home Assistant 2026.11 ist der Marketplace eingebaut.
- Ein **Radiacode-Gerät** in Bluetooth-Reichweite von Home Assistant – über einen Bluetooth-Adapter oder einen **ESPHome-Bluetooth-Proxy** mit aktiven Verbindungen.
- Am ausführlichsten getestet ist die Erweiterung mit dem **Radiacode 110**. Die Energiekorrektur lernt sie für jedes Gerät selbst.

## Installation

1. Den Link oben verwenden oder **Einstellungen → Marketplace → Über Link hinzufügen** wählen und `https://github.com/uh-si/ha-radiacode-analysis` eingeben, dann **Installieren**. Danach Home Assistant neu starten.
2. Das Gerät erscheint unter **Einstellungen → Geräte & Dienste** als gefunden – **Hinzufügen** wählen. Erscheint es nicht: **Integration hinzufügen → Radiacode Analyse** und das Gerät aus der Liste wählen oder seine Bluetooth-Adresse eingeben.
3. Unter **Konfigurieren** lassen sich später ändern: Zeitfenster der laufenden Auswertung (30 Minuten), Auswertung des Gesamtspektrums (alle 10 Minuten), Aufbewahrung des Spektrogramms (90 Tage), Abfrage der Messwerte (alle 5 Sekunden) und des Spektrums (alle 60 Sekunden), **Regensensor** und **Ordner für den automatischen Import**.
4. Dashboard bearbeiten → **Karte hinzufügen** → **Radiacode Analyse**. Die Karte wird von der Erweiterung selbst geladen – eine Dashboard-Ressource ist nicht nötig.

Die Erweiterung braucht einige Stunden Messzeit für einen ersten Hintergrund (mindestens 6 Stunden); bis dahin zeigt die Karte den Fortschritt. Alternativ setzt du im Tab **Importe** ein gespeichertes Hintergrundspektrum aus der Radiacode-App.

**Bedienungsanleitungen:** [Deutsch](docs/Radiacode-Analyse-Anleitung.pdf) · [English](docs/Radiacode-Analysis-Manual-EN.pdf)

### Umstieg von der Integration „Radiacode“ (303Bryan/ha-radiacode)

Radiacode Analyse enthält die Bluetooth-Anbindung dieser Integration und ersetzt sie. Zwei Integrationen können nicht gleichzeitig mit dem Gerät verbunden sein. Ist die alte Integration für dasselbe Gerät noch eingerichtet, erscheint unter **Einstellungen → Reparaturen** der Eintrag **„Alte Radiacode-Integration übernehmen“**:

1. Den Eintrag öffnen und mit **OK** bestätigen. Die bisherigen Entitäten kommen mit ihren **Entitäts-IDs, ihrem Verlauf und deinen Anpassungen** (Namen, Bereiche, Symbole) zu Radiacode Analyse; die alte Integration wird danach entfernt.
2. Im **Marketplace** die Integration „Radiacode“ öffnen und **Entfernen** wählen.

Bitte beachten: Die Alarm-Sensoren des Geräts haben jetzt die Zustände `none`, `l1` und `l2` (angezeigt als „Kein Alarm“, „Alarmstufe 1“, „Alarmstufe 2“) statt `No Alarm`, `L1 Alarm` und `L2 Alarm` – Automationen, die diese Zustände abfragen, bitte anpassen. Den Schalter „BLE Connection“ ersetzt der Schalter **„Verbindung“**.

### Kartenoptionen (YAML, alle optional)

```yaml
type: custom:radiacode-analyse-card
tab: analyse        # Start-Tab: live | analyse | labor | messung | verlauf | importe | datenbank | geraet
entry_id: 01J…      # nur bei mehreren Geräten: Eintrags-ID der gewünschten Radiacode Analyse
```

### Automationen

Die Entitäts-IDs richten sich nach dem Gerätenamen und der Sprache bei der Einrichtung. Beispiele für Deutsch und das Gerät „Radiacode 110“:

| Entität | Bedeutung |
|---|---|
| `binary_sensor.radiacode_110_kunstliches_nuklid_erkannt` | an, wenn ein künstliches oder medizinisches Nuklid sicher erkannt ist (Attribut `nuclides`) |
| `binary_sensor.radiacode_110_alarmschwelle_erreicht` | an, wenn eine Alarmschwelle des Geräts erreicht ist |
| `binary_sensor.radiacode_110_radon_erhoht` | an, wenn die Radon-Folgeprodukte deutlich über dem Hintergrund liegen (Attribut `after_rain`) |
| `sensor.radiacode_110_dosisleistung` | Dosisleistung in µSv/h |
| `sensor.radiacode_110_analyse` | Ergebnis des Gesamtspektrums |
| `sensor.radiacode_110_laufende_auswertung` | Ergebnis der laufenden Auswertung |
| `sensor.radiacode_110_messung` | Probenmessung: bereit, läuft, fertig oder abgebrochen |
| `sensor.radiacode_110_radon_folgeprodukte` | Radon-Folgeprodukte in Prozent des Hintergrunds |
| `sensor.radiacode_110_detektor_zustand` | In Ordnung, Auflösung verschlechtert oder Energieskala weicht ab |
| `switch.radiacode_110_verbindung` | Bluetooth-Verbindung zum Gerät ein/aus |

**Dienste:**

| Dienst | Wirkung |
|---|---|
| `radiacode_analysis.start_measurement` | Probenmessung starten. Optional: `name`, `duration` (Sekunden), `mass` (g), `geometry` (Kalibrierung), `calibration: true` mit `potassium` (Kaliumanteil in %) für eine Kalibriermessung |
| `radiacode_analysis.stop_measurement` | Messung beenden und speichern (gibt das Ergebnis zurück) |
| `radiacode_analysis.cancel_measurement` | Messung ohne Speichern abbrechen |
| `radiacode_analysis.create_report` | Messprotokoll als PDF im Medienordner ablegen (`measurement_id`, `language`) |
| `radiacode_analysis.get_spectrum` | Spektrum direkt vom Gerät lesen (`accumulated`) |
| `radiacode_analysis.reset_background` | Hintergrund neu beginnen (nur Administratoren) |

**Ereignisse:** `radiacode_analysis_measurement_finished` nach jeder Probenmessung, `radiacode_analysis_import_finished` nach jedem Import.

```yaml
alias: Künstliches Nuklid erkannt
triggers:
  - trigger: state
    entity_id: binary_sensor.radiacode_110_kunstliches_nuklid_erkannt
    to: "on"
actions:
  - action: notify.mobile_app_mein_handy
    data:
      title: ☢ Künstliches Nuklid erkannt
      message: "{{ state_attr(trigger.entity_id, 'nuclides') | join(', ') }}"
```

## Wichtige Hinweise

- Die Erweiterung liefert **Hinweise, keine amtlichen Messergebnisse**. Ein kleiner Szintillationskristall hat eine begrenzte Auflösung; Nuklide mit ähnlichen Linien lassen sich nicht immer unterscheiden. Die Karte nennt deshalb Sicherheit („sicher“/„wahrscheinlich“) und Alternativen.
- Die **Bq/kg-Werte** gelten nur für Proben im Gefäß und in der Lage der Kalibrierung. Sie ersetzen keine Messung eines amtlichen Labors.
- Sie ersetzt **kein Dosimeter** und keine Strahlenschutz-Beratung. Im Ernstfall gelten die Anweisungen der Behörden.
- Dies ist ein inoffizielles Projekt und **kein Produkt der Radiacode Ltd.** „Radiacode“ ist ein Name des Herstellers und wird hier nur zur Beschreibung der unterstützten Geräte verwendet.

## Datenschutz & Internetzugriff

Alles bleibt in deinem Home Assistant: Das Gerät wird lokal per Bluetooth abgefragt; Spektren, Messungen, Importe und Strecken werden lokal ausgewertet und gespeichert. Es gibt **keine Verbindung ins Internet** und kein Cloud-Konto. Die Nuklid-Datenbank ist in der Erweiterung enthalten. Nur wenn du bei einer importierten Strecke auf **„auf der Karte zeigen“** tippst, öffnet dein Browser OpenStreetMap mit den Koordinaten des Höchstwerts.

## Updates und deine Daten

Updates erscheinen unter **Einstellungen → Updates**. Hintergrund, Energiekorrektur, Kalibrierungen und Einstellungen liegen in `.storage/radiacode_analysis.<Eintrags-ID>`, Spektrogramm, Messungen und Importe im Ordner `/config/radiacode_analysis/`, Messprotokolle unter `/media/radiacode_analysis/reports/`. Alles bleibt bei jedem Update erhalten und ist Teil jeder Home-Assistant-Sicherung.

## Deinstallieren

1. **Einstellungen → Geräte & Dienste → Radiacode Analyse → Löschen**.
2. Im **Marketplace** Radiacode Analyse öffnen und **Entfernen** wählen.
3. Wer auch die gespeicherten Daten loswerden möchte, löscht die Ordner `/config/radiacode_analysis/` und `/media/radiacode_analysis/` sowie die Datei `.storage/radiacode_analysis.<Eintrags-ID>`.

## Hilfe

Probleme und Ideen bitte im [Issue-Tracker](https://github.com/uh-si/ha-radiacode-analysis/issues) melden. Bei Problemen bitte die Diagnose-Datei anhängen (*Einstellungen → Geräte & Dienste → Radiacode Analyse → ⋮ → Diagnose herunterladen*) – sie enthält nur technische Angaben, keine Spektren, Seriennummern, Bluetooth-Adressen oder Standorte.

Radiacode Analyse ist kostenlos. Wenn sie dir gefällt, freue ich mich über einen [Kaffee ☕](https://buymeacoffee.com/uhsi) – das hilft, sie weiter zu pflegen.

Dies ist ein Community-Projekt. Es wird nicht vom Home-Assistant-Projekt erstellt, getestet oder unterstützt.

---

## English

**Your Radiacode radiation detector in Home Assistant – with its own Bluetooth connection and nuclide identification: readings and device settings, which source is behind the radiation, becquerels per kilogram for food and mushrooms, a radon indicator, PDF measurement reports and imports from the Radiacode app – fully local, no cloud.**

**[➜ Open in your Home Assistant Marketplace](https://my.home-assistant.io/redirect/marketplace_repository/?owner=uh-si&repository=ha-radiacode-analysis&category=integration)**

![Radiacode Analysis on tablet and phone](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/en/overview.png)

### Features

#### Device

- **Its own Bluetooth connection:** Radiacode Analysis connects to the device itself – through the Home Assistant Bluetooth adapter or an ESPHome Bluetooth proxy. The device is discovered automatically; no other integration is needed.
- **Readings and settings:** dose rate, count rate, dose, battery, temperature, radiation hardness and spectrum; sound, vibration, display, backlight, brightness, orientation, display timeout and all alarm thresholds of the device; reset the dose and the spectrum. How often readings and the spectrum are read is adjustable.
- **Connected only when you want:** the **“Connection”** switch disconnects the Bluetooth connection permanently (also across restarts) – so you can use the Radiacode app on the go. Readings from the time of the disconnection are not added to the background.
- **Alarm threshold:** a binary sensor combines the three alarms of the device.
- **Detector condition:** the K-40 peak is measured every hour. The card shows the resolution, the deviation of the energy scale and the temperature dependence; the **“Detector condition”** sensor reports when the resolution degrades or the energy scale deviates.

#### Analysis

- **Nuclide identification in the total spectrum:** peak search, comparison with a search list of **34 typical sources** (natural, artificial, medical) and a joint fit of all candidates. Where the crystal's resolution cannot separate two nuclides, the card names alternatives (“also possible”) instead of false certainty. Every rejected candidate is listed with its reason under **“Why not …?”**.
- **Live analysis:** the last 30 minutes (adjustable) are compared with your own background – a new source nearby stands out within minutes. The binary sensor **“Artificial nuclide detected”** turns on immediately for a clear hit, otherwise after two confirmations in a row – ideal for a push notification.
- **Energy correction:** learns the deviation of your device's energy scale automatically from K-40, Tl-208 and Bi-214 and applies it to all analyses and imports.
- **Measure samples:** food, mushrooms, uranium glass, gas mantles … – only what exceeds the background is analyzed, **without resetting the spectrum on the device**. If the sample shields part of the ambient radiation, the analysis corrects for it.
- **Activity in Bq/kg:** one calibration measurement with **potassium chloride** in the same container is enough. After that, every sample measurement with a mass reports the activity of cesium-137 and potassium-40 (and of cesium-134, iodine-131 and cobalt-60 when found) in becquerels per kilogram – with uncertainty, detection limit and a comparison with the EU maximum levels (600 Bq/kg, 370 Bq/kg for milk and infant food).
- **Radon indicator:** the progeny lead-214 and bismuth-214 of the last 3 hours relative to the background in percent. The binary sensor **“Radon elevated”** turns on at 150 %. With a rain sensor, the integration notes when the values rise shortly after rain – which is natural.
- **PDF measurement report:** in English or German with result, activity, calibration and spectrum – to download, in the media folder or via an action.
- **Spectrum lab:** linear or logarithmic spectrum, continuum, nuclide lines and zoom ranges. Tapping shows all nuclides with lines at that energy; the line search finds nuclides for an energy; **“Check a nuclide”** answers questions such as *“Does Cs-137 match?”*. Two spectra can be **compared** on top of each other.
- **Export:** spectra, measurements and imports as **N42** (ANSI N42.42) or **CSV**, for example for InterSpec or a spreadsheet.
- **Spectrogram:** views from 1 hour to 30 days, stored for 90 days (adjustable). The “Change” view shows every change in the shape of the spectrum – a source as a bright stripe at its lines, radon after rain at 352 and 609 keV.
- **Import from the Radiacode app:** spectra (XML, CSV), spectrograms (.rcspg, including the JSON format of the iOS app), tracks (.rctrk, GPX) and ZIP archives – via the file picker, drag and drop or **automatically from a folder**, for example `/media/radiacode`.
- **Saved spectrum as background** – as in the app: from an import, a saved spectrum or a sample measurement, **fixed** or **as a starting point** that keeps collecting. The previous background is kept and can be restored.
- **Nuclide database:** 4,072 nuclides with 110,517 gamma and X-ray lines, decay chains and half-lives – offline.
- **Bilingual:** card, sensors, messages and reports in English or German – chosen automatically from the Home Assistant language.

![Features](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/en/features.png)

![Spectrum lab and analysis](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/en/analysis.png)

![History and imports](https://raw.githubusercontent.com/uh-si/ha-radiacode-analysis/main/images/en/history.png)

### Requirements

- **Home Assistant 2026.9.4 or newer.** On Home Assistant 2026.11 and newer the Marketplace is built in.
- A **Radiacode device** within Bluetooth range of Home Assistant – through a Bluetooth adapter or an **ESPHome Bluetooth proxy** with active connections.
- The integration has been tested most extensively with the **Radiacode 110**. It learns the energy correction for each device by itself.

### Installation

1. Use the link at the top, or open **Settings → Marketplace**, choose **Add from link** and enter `https://github.com/uh-si/ha-radiacode-analysis`. Then select **Install** and restart Home Assistant.
2. The device appears as discovered under **Settings → Devices & services** – select **Add**. If it does not appear, select **Add integration → Radiacode Analysis** and choose the device from the list or enter its Bluetooth address.
3. Under **Configure** you can change later: the live analysis window (30 minutes), the total spectrum analysis (every 10 minutes), the spectrogram retention (90 days), how often readings (every 5 seconds) and the spectrum (every 60 seconds) are read, a **rain sensor** and a **folder for automatic import**.
4. Edit a dashboard, select **Add card** and choose **Radiacode Analysis**. The integration loads the card itself – no dashboard resource needed.

The integration needs a few hours of measurement for a first background (at least 6 hours); until then the card shows the progress. Alternatively, set a saved background spectrum from the Radiacode app in the **Imports** tab.

**User manuals:** [English](docs/Radiacode-Analysis-Manual-EN.pdf) · [Deutsch](docs/Radiacode-Analyse-Anleitung.pdf)

#### Switching from the “Radiacode” integration (303Bryan/ha-radiacode)

Radiacode Analysis includes the Bluetooth connection of that integration and replaces it. Two integrations cannot be connected to the device at the same time. If the old integration is still set up for the same device, **Settings → Repairs** shows **“Take over the old Radiacode integration”**:

1. Open it and confirm with **OK**. The existing entities move to Radiacode Analysis with their **entity IDs, history and your customizations** (names, areas, icons); the old integration is removed afterwards.
2. In the **Marketplace**, open the “Radiacode” integration and select **Remove**.

Please note: the device's alarm sensors now have the states `none`, `l1` and `l2` (shown as “No alarm”, “Level 1 alarm”, “Level 2 alarm”) instead of `No Alarm`, `L1 Alarm` and `L2 Alarm` – please adjust automations that check these states. The **“Connection”** switch replaces the “BLE Connection” switch.

#### Card options (YAML, all optional)

```yaml
type: custom:radiacode-analyse-card
tab: analyse        # start tab: live | analyse | labor | messung | verlauf | importe | datenbank | geraet
entry_id: 01J…      # only with several devices: entry ID of the Radiacode Analysis to show
```

The tab names are internal identifiers: `live` = Live, `analyse` = Analysis, `labor` = Spectrum lab, `messung` = Measure sample, `verlauf` = History, `importe` = Imports, `datenbank` = Nuclide database, `geraet` = Device.

#### Automations

The entity IDs depend on the device name and the language at setup. Examples for English and the device “Radiacode 110”:

| Entity | Meaning |
|---|---|
| `binary_sensor.radiacode_110_artificial_nuclide_detected` | on when an artificial or medical nuclide is identified with certainty (attribute `nuclides`) |
| `binary_sensor.radiacode_110_alarm_threshold_reached` | on when an alarm threshold of the device is reached |
| `binary_sensor.radiacode_110_radon_elevated` | on when the radon progeny are clearly above the background (attribute `after_rain`) |
| `sensor.radiacode_110_dose_rate` | dose rate in µSv/h |
| `sensor.radiacode_110_analysis` | result of the total spectrum |
| `sensor.radiacode_110_live_analysis` | result of the live analysis |
| `sensor.radiacode_110_measurement` | sample measurement: ready, running, finished or canceled |
| `sensor.radiacode_110_radon_progeny` | radon progeny in percent of the background |
| `sensor.radiacode_110_detector_condition` | OK, resolution degraded or energy scale deviates |
| `switch.radiacode_110_connection` | Bluetooth connection to the device on/off |

**Actions:**

| Action | Effect |
|---|---|
| `radiacode_analysis.start_measurement` | Start a sample measurement. Optional: `name`, `duration` (seconds), `mass` (g), `geometry` (calibration), `calibration: true` with `potassium` (potassium content in %) for a calibration measurement |
| `radiacode_analysis.stop_measurement` | Stop and save the measurement (returns the result) |
| `radiacode_analysis.cancel_measurement` | Cancel the measurement without saving |
| `radiacode_analysis.create_report` | Save a PDF measurement report in the media folder (`measurement_id`, `language`) |
| `radiacode_analysis.get_spectrum` | Read a spectrum directly from the device (`accumulated`) |
| `radiacode_analysis.reset_background` | Start a new background (administrators only) |

**Events:** `radiacode_analysis_measurement_finished` after every sample measurement, `radiacode_analysis_import_finished` after every import.

```yaml
alias: Artificial nuclide detected
triggers:
  - trigger: state
    entity_id: binary_sensor.radiacode_110_artificial_nuclide_detected
    to: "on"
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: ☢ Artificial nuclide detected
      message: "{{ state_attr(trigger.entity_id, 'nuclides') | join(', ') }}"
```

### Important notes

- The integration provides **indications, not official measurement results**. A small scintillation crystal has a limited resolution; nuclides with similar lines cannot always be told apart. That is why the card states the certainty (“certain”/“probable”) and alternatives.
- The **Bq/kg values** only apply to samples in the container and position of the calibration. They do not replace a measurement by an official laboratory.
- It does **not replace a dosimeter** or radiation protection advice. In an emergency, follow the instructions of the authorities.
- This is an unofficial project and **not a product of Radiacode Ltd.** “Radiacode” is a name of the manufacturer and is used here only to describe the supported devices.

### Privacy & internet access

Everything stays in your Home Assistant: the device is read locally via Bluetooth; spectra, measurements, imports and tracks are analyzed and stored locally. There is **no internet connection** and no cloud account. The nuclide database is included in the integration. Only when you tap **“show on the map”** for an imported track does your browser open OpenStreetMap with the coordinates of the maximum.

### Updates and your data

Updates are offered under **Settings → Updates**. The background, the energy correction, calibrations and the settings are stored in `.storage/radiacode_analysis.<entry ID>`; the spectrogram, measurements and imports in the folder `/config/radiacode_analysis/`; reports in `/media/radiacode_analysis/reports/`. Everything is kept on every update and is part of every Home Assistant backup.

### Uninstall

1. **Settings → Devices & services → Radiacode Analysis → Delete**.
2. In the **Marketplace**, open Radiacode Analysis and select **Remove**.
3. To remove the stored data as well, delete the folders `/config/radiacode_analysis/` and `/media/radiacode_analysis/` and the file `.storage/radiacode_analysis.<entry ID>`.

### Support

Please report problems and ideas in the [issue tracker](https://github.com/uh-si/ha-radiacode-analysis/issues). For problems, please attach the diagnostics file (*Settings → Devices & services → Radiacode Analysis → ⋮ → Download diagnostics*) – it contains only technical information, no spectra, serial numbers, Bluetooth addresses or locations.

Radiacode Analysis is free. If you like it, I'd appreciate a [coffee ☕](https://buymeacoffee.com/uhsi) – it helps me keep improving it.

This is a community project. It is not made, tested or supported by the Home Assistant project.

---

## Lizenz / License

[MIT](LICENSE) – © 2026 U. Hartung.

Die Bluetooth-Anbindung beruht auf [ha-radiacode](https://github.com/303Bryan/ha-radiacode) von Bryan Fleming, das wiederum auf den Protokoll-Arbeiten von Maxim Andreev ([cdump/radiacode](https://github.com/cdump/radiacode)) und Markus Geiger ([mkgeiger/RadiaCode](https://github.com/mkgeiger/RadiaCode)) aufbaut – alle unter der MIT-Lizenz. Die Nukliddaten (`nuclides.json.gz`) stammen aus SandiaDecay und stehen unter der LGPL v2.1. Details und Lizenztexte: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) und [LICENSES](LICENSES/).

The Bluetooth connection is based on [ha-radiacode](https://github.com/303Bryan/ha-radiacode) by Bryan Fleming, which in turn builds on the protocol work of Maxim Andreev ([cdump/radiacode](https://github.com/cdump/radiacode)) and Markus Geiger ([mkgeiger/RadiaCode](https://github.com/mkgeiger/RadiaCode)) – all under the MIT license. The nuclide data (`nuclides.json.gz`) comes from SandiaDecay and is licensed under the LGPL v2.1. Details and license texts: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and [LICENSES](LICENSES/).
