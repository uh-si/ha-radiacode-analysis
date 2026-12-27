from __future__ import annotations

import string

try:
    from homeassistant.exceptions import HomeAssistantError
except ImportError:
    HomeAssistantError = Exception

LANGS = ("de", "en")
_DEFAULT = {"lang": "de"}


def lang_of(code: str | None) -> str:
    return "de" if (code or "").lower().startswith("de") else "en"


def set_default_language(code: str | None) -> None:
    _DEFAULT["lang"] = lang_of(code)


def default_language() -> str:
    return _DEFAULT["lang"]


def is_txt(v) -> bool:
    return isinstance(v, dict) and "de" in v and "en" in v


def pick(v, lang: str | None = None):
    lang = lang or _DEFAULT["lang"]
    if is_txt(v):
        return v.get(lang) or v.get("de") or ""
    if isinstance(v, list):
        return [pick(x, lang) for x in v]
    return v


class _Fmt(string.Formatter):
    def __init__(self, lang: str) -> None:
        super().__init__()
        self.lang = lang

    def format_field(self, value, spec: str) -> str:
        if is_txt(value):
            value = value[self.lang]
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            s = format(value, spec) if spec else (f"{value:g}" if isinstance(value, float) else str(value))
            if self.lang == "de":
                s = s.translate(str.maketrans({",": ".", ".": ","}))
            return s
        return format(value, spec)


def _plural(tpl, n):
    if isinstance(tpl, tuple):
        return tpl[0] if n == 1 else tpl[1]
    return tpl


def T(key: str, n: int | None = None, **params) -> dict:
    entry = CATALOG[key]
    if n is not None:
        params = {"n": n, **params}
    return {lang: _Fmt(lang).format(_plural(entry[lang], n), **params) for lang in LANGS}


def L(de: str, en: str) -> dict:
    return {"de": de, "en": en}


def same(text: str) -> dict:
    return {"de": text, "en": text}


def cat(*parts) -> dict:
    return {lang: "".join(pick(p, lang) if is_txt(p) else str(p) for p in parts) for lang in LANGS}


def and_list(items) -> dict:
    out = {}
    for lang in LANGS:
        xs = [pick(x, lang) if is_txt(x) else str(x) for x in items]
        if len(xs) <= 1:
            out[lang] = "".join(xs)
        elif len(xs) == 2:
            out[lang] = f"{xs[0]} {'und' if lang == 'de' else 'and'} {xs[1]}"
        else:
            out[lang] = ", ".join(xs[:-1]) + (" und " if lang == "de" else ", and ") + xs[-1]
    return out


def comma_list(items) -> dict:
    out = {}
    for lang in LANGS:
        out[lang] = ", ".join(pick(x, lang) if is_txt(x) else str(x) for x in items)
    return out


def nums(values, spec: str = ".0f") -> dict:
    return and_list([{lang: _Fmt(lang).format_field(float(v), spec) for lang in LANGS} for v in values])


def name_of(entry: dict) -> dict:
    return {"de": entry["name"], "en": entry.get("name_en") or entry["name"]}


class LocalizedError(HomeAssistantError):

    def __init__(self, key_or_txt, n: int | None = None, **params) -> None:
        self.txt = key_or_txt if is_txt(key_or_txt) else T(key_or_txt, n=n, **params)
        super().__init__(pick(self.txt))

    def text(self, lang: str | None) -> str:
        return pick(self.txt, lang_of(lang) if lang else None)


CATALOG: dict[str, dict] = {
    "art.sum": {"de": "Summenpeak {a:.0f} + {b:.0f} keV", "en": "Sum peak {a:.0f} + {b:.0f} keV"},
    "art.back": {"de": "Rückstreuung von {e:.0f} keV", "en": "Backscatter of {e:.0f} keV"},
    "art.compton": {"de": "Compton-Kante von {e:.0f} keV", "en": "Compton edge of {e:.0f} keV"},
    "art.escape": {"de": "Escape-Peak von {e:.0f} keV", "en": "Escape peak of {e:.0f} keV"},
    "peak.pb": {"de": "Blei-Röntgenstrahlung aus der Umgebung", "en": "Lead X-rays from the surroundings"},
    "rej.below_range": {"de": "Hauptlinie bei {e:.1f} keV liegt unter {m:.0f} keV und ist hier nicht auswertbar",
                        "en": "main line at {e:.1f} keV is below {m:.0f} keV and cannot be evaluated here"},
    "rej.no_line": {"de": "keine Linie gefunden, erwartet bei {e:.0f} keV",
                    "en": "no line found, expected at {e:.0f} keV"},
    "rej.main_missing": {"de": "stärkste Linie bei {e:.0f} keV fehlt",
                         "en": "strongest line at {e:.0f} keV is missing"},
    "rej.xray": {"de": "Peak bei {e:.0f} keV ist nicht von Röntgenstrahlung aus Umgebung oder Probe zu trennen "
                       "(mit Hintergrundabzug messen)",
                 "en": "peak at {e:.0f} keV cannot be separated from X-rays from the surroundings or the sample "
                       "(measure with background subtraction)"},
    "rej.artifact": {"de": "Peak bei {e:.0f} keV ist ein Artefakt ({art})",
                     "en": "peak at {e:.0f} keV is an artifact ({art})"},
    "rej.top2_missing": {"de": ("eine der zwei stärksten Linien fehlt ({lines} keV)",
                                "die zwei stärksten Linien fehlen ({lines} keV)"),
                         "en": ("one of the two strongest lines is missing ({lines} keV)",
                                "the two strongest lines are missing ({lines} keV)")},
    "rej.expected_missing": {"de": ("erwartete Linie bei {lines} keV fehlt",
                                    "erwartete Linien bei {lines} keV fehlen"),
                             "en": ("expected line at {lines} keV is missing",
                                    "expected lines at {lines} keV are missing")},
    "rej.single_line": {"de": "nur eine Linie gefunden ({e:.0f} keV), weitere wären sichtbar",
                        "en": "only one line found ({e:.0f} keV), although further lines would be visible"},
    "rej.pb_band": {"de": "die kennzeichnenden Linien liegen im Bereich der Blei-Röntgenstrahlung (70–90 keV); "
                          "ohne Linie über 100 keV im Gesamtspektrum nicht zuzuordnen",
                    "en": "the characteristic lines lie in the range of lead X-rays (70–90 keV); without a line "
                          "above 100 keV they cannot be assigned in the total spectrum"},
    "rej.weak_low": {"de": "nur ein schwacher Peak bei {e:.0f} keV – im Gesamtspektrum nicht von Streustrahlung "
                           "zu trennen (mit Hintergrundabzug messen)",
                     "en": "only a weak peak at {e:.0f} keV – in the total spectrum it cannot be separated from "
                           "scattered radiation (measure with background subtraction)"},
    "rej.small_low": {"de": "Peak bei {e:.0f} keV zu klein neben den starken Linien darüber (vermutlich Streustrahlung)",
                      "en": "peak at {e:.0f} keV is too small next to the strong lines above it "
                            "(probably scattered radiation)"},
    "rej.belongs_to": {"de": ("Linie gehört zu {name}", "Linien gehören zu {name}"),
                       "en": ("line belongs to {name}", "lines belong to {name}")},
    "rej.shared_line": {"de": "einzige erkennbare Linie ({e:.0f} keV) gehört schon zu {name}",
                        "en": "its only detectable line ({e:.0f} keV) already belongs to {name}"},
    "rej.coincides": {"de": ("Linie fällt mit denen von {name} zusammen, kein eigenständiger Überschuss",
                             "Linien fallen mit denen von {name} zusammen, kein eigenständiger Überschuss"),
                      "en": ("line coincides with those of {name}, no independent excess",
                             "lines coincide with those of {name}, no independent excess")},
    "rej.on_natural": {"de": ("gefundene Linie fällt mit natürlichen Linien zusammen (z. B. Radon-Folgeprodukte), "
                              "Nachweis dafür zu schwach",
                              "gefundene Linien fallen mit natürlichen Linien zusammen (z. B. Radon-Folgeprodukte), "
                              "Nachweis dafür zu schwach"),
                       "en": ("the line found coincides with natural lines (e.g. radon progeny); "
                              "the evidence is too weak",
                              "the lines found coincide with natural lines (e.g. radon progeny); "
                              "the evidence is too weak")},
    "rej.shoulder": {"de": "Hauptlinie liegt in der Flanke eines Nachbarpeaks, übrige Linien reichen als Nachweis nicht aus",
                     "en": "main line lies on the flank of a neighboring peak; the remaining lines are not "
                           "sufficient as evidence"},
    "rej.no_better": {"de": "erklärt das Spektrum nicht besser als die übrigen Nuklide",
                      "en": "does not explain the spectrum better than the other nuclides"},
    "rej.u238_part": {"de": "Teil der Uran-238-Reihe, diese wurde nicht bestätigt",
                      "en": "part of the uranium-238 series, which was not confirmed"},
    "note.gain_searched": {"de": "Energieskala um {g:+.1f} % korrigiert (keine Bezugslinien im Spektrum, "
                                 "nach bester Übereinstimmung der Linien gewählt)",
                           "en": "Energy scale corrected by {g:+.1f} % (no reference lines in the spectrum; "
                                 "chosen by the best match of the lines)"},
    "note.gain": {"de": "Energieskala um {g:+.1f} % korrigiert", "en": "Energy scale corrected by {g:+.1f} %"},
    "note.low": {"de": "Tiefe Energien zusätzlich um {l:+.1f} % korrigiert (Blei-Röntgenpeak)",
                 "en": "Low energies additionally corrected by {l:+.1f} % (lead X-ray peak)"},
    "note.pb": {"de": "Peak um 75 keV: Blei-Röntgenstrahlung aus der Umgebung, wird nicht zugeordnet",
                "en": "Peak around 75 keV: lead X-rays from the surroundings; it is not assigned"},
    "note.shielded": {"de": "Weniger Umgebungsstrahlung als im Hintergrund (bis {x:.0f} % bei niedrigen Energien, z. B. "
                             "durch Abschirmung der Probe) – der Hintergrund wurde entsprechend angepasst",
                       "en": "Less ambient radiation than in the background (up to {x:.0f} % at low energies, for example "
                             "because the sample shields the detector) – the background was adjusted accordingly"},
    "note.excess": {"de": "Gesamtzählrate {x:+.0f} % gegenüber dem Hintergrund",
                    "en": "Total count rate {x:+.0f} % compared with the background"},
    "note.cal_from_device": {"de": "Energieskala des Geräts aus dessen Langzeitspektrum übernommen",
                             "en": "Energy scale of the device taken from its long-term spectrum"},
    "note.rebinned": {"de": "auf die Energieskala des Geräts umgerechnet (bei 662 keV {d:.1f} keV Unterschied)",
                      "en": "converted to the energy scale of the device (difference of {d:.1f} keV at 662 keV)"},
    "note.other_device": {"de": "Spektrum von einem anderen Gerät gleicher Bauart",
                          "en": "spectrum from another device of the same model"},
    "note.saved_device": {"de": "In Home Assistant gespeichert (Gerätespektrum)",
                          "en": "Saved in Home Assistant (device spectrum)"},
    "note.saved_background": {"de": "In Home Assistant gespeichert (Hintergrund)",
                              "en": "Saved in Home Assistant (background)"},
    "sum.too_few": {"de": "Zu wenig Impulse für eine Auswertung", "en": "Too few counts for an analysis"},
    "sum.found": {"de": "Gefunden: {names}", "en": "Found: {names}"},
    "sum.natural": {"de": "Natürlicher Untergrund", "en": "Natural background"},
    "sum.none": {"de": "Keine Linie sicher zugeordnet", "en": "No line reliably assigned"},
    "sum.no_data": {"de": "Noch keine Messdaten", "en": "No measurement data yet"},
    "sum.above_bg": {"de": "Über dem Hintergrund: {names}", "en": "Above the background: {names}"},
    "sum.nothing_above": {"de": "Nichts über dem Hintergrund erkennbar", "en": "Nothing detectable above the background"},
    "sum.empty": {"de": "Leeres Spektrum", "en": "Empty spectrum"},
    "sum.no_data_file": {"de": "Keine Daten", "en": "No data"},
    "sum.track": {"de": ("{n} Punkt, {km:.1f} km", "{n} Punkte, {km:.1f} km"),
                  "en": ("{n} point, {km:.1f} km", "{n} points, {km:.1f} km")},
    "sum.track_max": {"de": ", höchstens {d:.3f} µSv/h", "en": ", maximum {d:.3f} µSv/h"},
    "sum.hotspot": {"de": "Abschnitt mit erhöhter Zählrate: {s}", "en": "Section with increased count rate: {s}"},
    "chk.no_line_in_range": {"de": "keine auswertbare Linie im Messbereich",
                             "en": "no evaluable line within the measuring range"},
    "chk.missing": {"de": ("Linie bei {lines} keV fehlt", "Linien bei {lines} keV fehlen"),
                    "en": ("line at {lines} keV is missing", "lines at {lines} keV are missing")},
    "chk.none": {"de": "keine Linie gefunden (stärkste bei {e:.0f} keV)",
                 "en": "no line found (strongest at {e:.0f} keV)"},
    "live.collecting": {"de": "Hintergrund wird noch gesammelt", "en": "The background is still being collected"},
    "live.restarted": {"de": "Hintergrund wird neu gesammelt (mindestens 6 Stunden)",
                       "en": "A new background is being collected (at least 6 hours)"},
    "live.new_bg": {"de": "Neuer Hintergrund gesetzt – die laufende Auswertung folgt mit den nächsten Daten",
                    "en": "New background set – the live analysis will follow with the next data"},
    "live.prev_restored": {"de": "Vorheriger Hintergrund wiederhergestellt", "en": "Previous background restored"},
    "src.live": {"de": "Laufende Auswertung", "en": "Live analysis"},
    "src.measurement": {"de": "Probenmessung", "en": "Sample measurement"},
    "err.refresh": {"de": "Direktabfrage beim Gerät fehlgeschlagen ({why})",
                    "en": "Direct query to the device failed ({why})"},
    "why.incomplete": {"de": "Bluetooth-Übertragung unvollständig", "en": "incomplete Bluetooth transfer"},
    "why.unreachable": {"de": "Gerät nicht erreichbar", "en": "device not reachable"},
    "why.no_answer": {"de": "keine Antwort vom Gerät", "en": "no response from the device"},
    "meas.reset": {"de": "Das Spektrum wurde am Gerät zurückgesetzt.", "en": "The spectrum was reset on the device."},
    "meas.default_name": {"de": "Probe {date}", "en": "Sample {date}"},
    "err.meas_running": {"de": "Es läuft bereits eine Messung", "en": "A measurement is already running"},
    "err.no_device": {"de": "Das Gerät antwortet nicht – ist es mit Home Assistant verbunden?",
                      "en": "The device is not responding – is it connected to Home Assistant?"},
    "err.bg_short": {"de": "Der Hintergrund reicht noch nicht (mindestens 6 Stunden gesammelt oder ein "
                           "gespeichertes Spektrum ab 1 Stunde)",
                     "en": "The background is not sufficient yet (at least 6 hours collected, or a saved "
                           "spectrum of at least 1 hour)"},
    "err.no_meas": {"de": "Es läuft keine Messung", "en": "No measurement is running"},
    "err.meas_not_found": {"de": "Messung nicht gefunden", "en": "Measurement not found"},
    "err.import_not_found": {"de": "Import nicht gefunden", "en": "Import not found"},
    "err.nuclide_not_found": {"de": "Nuklid nicht gefunden", "en": "Nuclide not found"},
    "err.bg_during_meas": {"de": "Während einer Probenmessung lässt sich der Hintergrund nicht ändern",
                           "en": "The background cannot be changed during a sample measurement"},
    "err.no_prev": {"de": "Es gibt keinen vorherigen Hintergrund", "en": "There is no previous background"},
    "err.no_scale": {"de": "Noch kein Spektrum vom Gerät – Energieskala unbekannt",
                     "en": "No spectrum from the device yet – energy scale unknown"},
    "err.meas_not_done": {"de": "Messung nicht gefunden oder noch nicht abgeschlossen",
                          "en": "Measurement not found or not finished yet"},
    "err.meas_no_spectrum": {"de": "Diese Messung enthält kein Spektrum", "en": "This measurement contains no spectrum"},
    "err.saved_not_found": {"de": "Gespeichertes Spektrum nicht gefunden", "en": "Saved spectrum not found"},
    "err.spectrum_not_found": {"de": "Spektrum nicht gefunden", "en": "Spectrum not found"},
    "err.entry_no_spectrum": {"de": "Dieser Eintrag enthält kein Spektrum", "en": "This entry contains no spectrum"},
    "err.unknown_source": {"de": "Unbekannte Herkunft", "en": "Unknown source"},
    "err.too_short": {"de": "Das Spektrum ist zu kurz – als Hintergrund braucht es mindestens 1 Stunde",
                      "en": "The spectrum is too short – a background needs at least 1 hour"},
    "err.other_model": {"de": "Das Spektrum stammt von einem {m}; als Hintergrund für das {own} passt es nicht "
                              "(anderer Detektor)",
                        "en": "The spectrum comes from an {m}; it is not suitable as a background for the {own} "
                              "(different detector)"},
    "err.unknown_scale": {"de": "Energieskala des Spektrums unbekannt", "en": "Energy scale of the spectrum unknown"},
    "err.bad_scale": {"de": "Die Energieskala des Spektrums ist nicht verwendbar",
                      "en": "The energy scale of the spectrum is not usable"},
    "err.no_spectrum": {"de": "Noch kein Spektrum vom Gerät", "en": "No spectrum from the device yet"},
    "err.no_bg_yet": {"de": "Es ist noch kein Hintergrund gesammelt", "en": "No background has been collected yet"},
    "name.measurement": {"de": "Messung", "en": "Measurement"},
    "name.spectrum": {"de": "Spektrum", "en": "Spectrum"},
    "name.included_bg": {"de": " (mitgelieferter Hintergrund)", "en": " (included background)"},
    "title.device": {"de": "Gerätespektrum {date} ({h} h)", "en": "Device spectrum {date} ({h} h)"},
    "title.background": {"de": "Hintergrund {date} ({h} h)", "en": "Background {date} ({h} h)"},
    "err.not_loaded": {"de": "Radiacode Analyse ist nicht eingerichtet oder nicht geladen",
                       "en": "Radiacode Analysis is not set up or not loaded"},
    "imp.xml_bad": {"de": "XML-Datei nicht lesbar", "en": "XML file is not readable"},
    "imp.not_rc_xml": {"de": "keine Radiacode-Spektrumdatei (ResultDataFile fehlt)",
                       "en": "not a Radiacode spectrum file (ResultDataFile is missing)"},
    "imp.no_cal": {"de": "Energiekalibrierung fehlt in der Datei", "en": "the energy calibration is missing in the file"},
    "imp.no_spectrum": {"de": "die Datei enthält kein Spektrum", "en": "the file contains no spectrum"},
    "imp.csv_pairs": {"de": "die CSV-Datei enthält keine Kanal-/Impulspaare",
                      "en": "the CSV file contains no channel/count pairs"},
    "imp.no_spg_head": {"de": "keine Spektrogrammdatei (Kopfzeile fehlt)",
                        "en": "not a spectrogram file (header line is missing)"},
    "imp.spg_no_total": {"de": "Spektrogramm ohne Gesamtspektrum", "en": "spectrogram without a total spectrum"},
    "imp.spg_empty": {"de": "das Spektrogramm enthält keine Zeitabschnitte",
                      "en": "the spectrogram contains no time intervals"},
    "imp.json_bad": {"de": "JSON-Datei nicht lesbar", "en": "JSON file is not readable"},
    "imp.json_empty": {"de": "die JSON-Datei enthält weder eine Strecke noch Spektren",
                       "en": "the JSON file contains neither a track nor spectra"},
    "imp.no_track_file": {"de": "keine Streckendatei", "en": "not a track file"},
    "imp.track_empty": {"de": "die Strecke enthält keine Punkte", "en": "the track contains no points"},
    "imp.gpx_bad": {"de": "GPX-Datei nicht lesbar", "en": "GPX file is not readable"},
    "imp.gpx_empty": {"de": "die GPX-Datei enthält keine Streckenpunkte", "en": "the GPX file contains no track points"},
    "imp.too_big": {"de": "die Datei ist größer als 50 MB", "en": "the file is larger than 50 MB"},
    "imp.kmz": {"de": "KMZ wird nicht unterstützt, bitte als .rctrk oder .gpx exportieren",
                "en": "KMZ is not supported; please export as .rctrk or .gpx"},
    "imp.nested": {"de": "verschachteltes Archiv", "en": "nested archive"},
    "imp.zip_empty": {"de": "im Archiv war keine lesbare Radiacode-Datei",
                      "en": "the archive contained no readable Radiacode file"},
    "imp.unknown": {"de": "Dateiformat nicht erkannt", "en": "file format not recognized"},
    "bfs.no_station": {"de": "keine Messstelle im Umkreis von {km} km", "en": "no station within {km} km"},
    "bfs.not_found": {"de": "Messstelle nicht gefunden", "en": "station not found"},
    "imp.unreadable": {"de": "Datei nicht lesbar", "en": "file is not readable"},
    "imp.no_file": {"de": "keine Datei im Upload", "en": "no file in the upload"},
    "imp.unit_gpx": {"de": "µR/h (aus der GPX-Höhenangabe)", "en": "µR/h (from the GPX elevation field)"},
    "imp.note_csv": {"de": "Die CSV-Datei enthält keine Energiekalibrierung; es wird die des eigenen Geräts verwendet.",
                     "en": "The CSV file contains no energy calibration; the calibration of your own device "
                           "is used."},
    "imp.note_csv_time": {"de": "Die Messzeit fehlt im Dateinamen.", "en": "The measuring time is missing from the file name."},
    "imp.note_ios": {"de": "iOS-Format: Aufbau nicht öffentlich dokumentiert, bitte Ergebnis prüfen",
                     "en": "iOS format: the structure is not publicly documented; please check the result"},
    "state.running": {"de": "läuft", "en": "running"},
    "state.ready": {"de": "bereit", "en": "ready"},
    "state.finished": {"de": "fertig", "en": "finished"},
    "state.cancelled": {"de": "abgebrochen", "en": "canceled"},
    "rep.title": {"de": "Messprotokoll", "en": "Measurement report"},
    "rep.file": {"de": "Messprotokoll", "en": "Measurement report"},
    "rep.field": {"de": "Angabe", "en": "Item"},
    "rep.value": {"de": "Wert", "en": "Value"},
    "rep.sample": {"de": "Probe", "en": "Sample"},
    "rep.device": {"de": "Gerät", "en": "Device"},
    "rep.start": {"de": "Beginn", "en": "Start"},
    "rep.end": {"de": "Ende", "en": "End"},
    "rep.time": {"de": "Messzeit", "en": "Measuring time"},
    "rep.status": {"de": "Status", "en": "Status"},
    "rep.background": {"de": "Hintergrund", "en": "Background"},
    "rep.bg_auto": {"de": "automatisch gesammelt ({h} Stunden)", "en": "collected automatically ({h} hours)"},
    "rep.bg_fixed": {"de": "fest: {name} ({h} Stunden)", "en": "fixed: {name} ({h} hours)"},
    "rep.bg_continued": {"de": "ab {name} weitergesammelt ({h} Stunden)", "en": "continued from {name} ({h} hours)"},
    "rep.mass": {"de": "Masse", "en": "Mass"},
    "rep.geometry": {"de": "Kalibrierung", "en": "Calibration"},
    "rep.result": {"de": "Ergebnis", "en": "Result"},
    "rep.col.nuclide": {"de": "Nuklid", "en": "Nuclide"},
    "rep.col.group": {"de": "Gruppe", "en": "Group"},
    "rep.col.level": {"de": "Sicherheit", "en": "Certainty"},
    "rep.col.sig": {"de": "Signifikanz", "en": "Significance"},
    "rep.col.lines": {"de": "Linien (keV)", "en": "Lines (keV)"},
    "rep.col.line": {"de": "Linie (keV)", "en": "Line (keV)"},
    "rep.col.activity": {"de": "Aktivität (Bq/kg)", "en": "Activity (Bq/kg)"},
    "rep.col.mda": {"de": "Nachweisgrenze (Bq/kg)", "en": "Detection limit (Bq/kg)"},
    "rep.grp.natürlich": {"de": "natürlich", "en": "natural"},
    "rep.grp.künstlich": {"de": "künstlich", "en": "artificial"},
    "rep.grp.medizinisch": {"de": "medizinisch", "en": "medical"},
    "rep.lvl.sicher": {"de": "sicher", "en": "certain"},
    "rep.lvl.wahrscheinlich": {"de": "wahrscheinlich", "en": "probable"},
    "rep.activity": {"de": "Aktivität", "en": "Activity"},
    "rep.below": {"de": "< {v} (nicht nachgewiesen)", "en": "< {v} (not detected)"},
    "rep.cs_sum": {"de": "Radiocäsium (Cs-134 + Cs-137): {v} ± {s} Bq/kg",
                   "en": "Radiocesium (Cs-134 + Cs-137): {v} ± {s} Bq/kg"},
    "rep.cs_below": {"de": "unter dem Höchstwert von {limit} Bq/kg für Lebensmittel",
                     "en": "below the maximum level of {limit} Bq/kg for food"},
    "rep.cs_above": {"de": "über dem Höchstwert von {limit} Bq/kg für Lebensmittel",
                     "en": "above the maximum level of {limit} Bq/kg for food"},
    "rep.cs_none": {"de": "Radiocäsium (Cs-134 + Cs-137): nicht nachgewiesen (Nachweisgrenze {v} Bq/kg)",
                    "en": "Radiocesium (Cs-134 + Cs-137): not detected (detection limit {v} Bq/kg)"},
    "rep.act_note": {"de": "Bezogen auf die angegebene Masse von {m} g (Frischmasse) und die Kalibrierung „{g}“. "
                           "Höchstwerte nach der Durchführungsverordnung (EU) 2020/1158: 600 Bq/kg für Lebensmittel "
                           "allgemein, {milk} Bq/kg für Milch, Milcherzeugnisse und Säuglingsnahrung. Unsicherheit "
                           "1 σ; für andere Energien als 1461 keV einschließlich 15 % für die Übertragung des "
                           "Ansprechvermögens. Eine Abschätzung, keine amtliche Messung.",
                     "en": "Relative to the stated mass of {m} g (fresh weight) and the calibration “{g}”. Maximum "
                           "levels under Implementing Regulation (EU) 2020/1158: 600 Bq/kg for food in general, "
                           "{milk} Bq/kg for milk, dairy products and infant food. Uncertainty 1 σ; for energies other "
                           "than 1461 keV including 15 % for transferring the detection efficiency. An estimate, "
                           "not an official measurement."},
    "rep.calibration": {"de": "Kalibrierung", "en": "Calibration"},
    "rep.cal_material": {"de": "Kalibrierstoff", "en": "Calibration material"},
    "rep.cal_material_val": {"de": "{m} g Kaliumchlorid mit {k} % Kalium", "en": "{m} g potassium chloride with {k} % potassium"},
    "rep.cal_text": {"de": "Ansprechvermögen bei 1461 keV: {e} % (± {s} %); Kalium-40-Aktivität des Kalibrierstoffs: {a} Bq.",
                     "en": "Detection efficiency at 1461 keV: {e} % (± {s} %); potassium-40 activity of the "
                           "calibration material: {a} Bq."},
    "rep.notes": {"de": "Hinweise", "en": "Notes"},
    "rep.spectrum": {"de": "Spektrum", "en": "Spectrum"},
    "rep.counts": {"de": "Impulse", "en": "Counts"},
    "rep.chart_note": {"de": "Grün: gemessen während der Probe, orange: was der Hintergrund in derselben Zeit erwarten lässt.",
                       "en": "Green: measured during the sample measurement; orange: what the background would "
                             "produce in the same time."},
    "rep.footer": {"de": "Radiacode Analyse {v} · erstellt am {date} · Hinweise, keine amtlichen Messergebnisse",
                   "en": "Radiacode Analysis {v} · created on {date} · indications, not official measurement results"},
    "rep.page": {"de": "Seite {n} von {m}", "en": "Page {n} of {m}"},
    "cal.no_peak": {"de": "Kein K-40-Peak bei 1461 keV gefunden – liegt der Kalibrierstoff am Gerät?",
                    "en": "No K-40 peak found at 1461 keV – is the calibration material on the device?"},
    "cal.too_weak": {"de": "K-40-Peak zu schwach für eine genaue Kalibrierung ({z:.1f} σ, nötig sind 10 σ) – bitte länger messen",
                     "en": "K-40 peak too weak for an accurate calibration ({z:.1f} σ, 10 σ needed) – please measure longer"},
    "err.no_geometry": {"de": "Kalibrierung nicht gefunden", "en": "Calibration not found"},
    "err.cal_input": {"de": "Für die Kalibrierung bitte die Masse und den Kaliumgehalt (über 0 bis 100 %) angeben",
                      "en": "For the calibration, please enter the mass and the potassium content (above 0 up to 100 %)"},
    "meas.cal_default_name": {"de": "Kalibrierung {date}", "en": "Calibration {date}"},
    "err.dev_disconnected": {"de": "Die Verbindung ist ausgeschaltet – bitte zuerst „Verbindung“ einschalten.",
                             "en": "The connection is switched off – please turn on “Connection” first."},
    "err.dev_not_connected": {"de": "Das Gerät ist nicht verbunden. Ist es eingeschaltet und in Reichweite?",
                              "en": "The device is not connected. Is it switched on and within range?"},
    "err.dev_write": {"de": "Das Gerät hat die Einstellung nicht übernommen. Bitte erneut versuchen.",
                      "en": "The device did not accept the setting. Please try again."},
    "err.dev_reset": {"de": "Das Gerät hat das Zurücksetzen nicht bestätigt. Bitte erneut versuchen.",
                      "en": "The device did not confirm the reset. Please try again."},
    "err.dev_spectrum": {"de": "Das Spektrum konnte nicht gelesen werden. Bitte erneut versuchen.",
                         "en": "The spectrum could not be read. Please try again."},
    "err.dev_none": {"de": "Kein passendes Radiacode-Gerät geladen", "en": "No matching Radiacode device is loaded"},
    "err.dev_multiple": {"de": "Mehrere Radiacode-Geräte eingerichtet – bitte die Bluetooth-Adresse angeben",
                         "en": "Several Radiacode devices are set up – please enter the Bluetooth address"},
    "cmp.device": {"de": "Gerätespektrum", "en": "Device spectrum"},
    "cmp.background": {"de": "Hintergrund", "en": "Background"},
    "imp.folder_not_allowed": {"de": "Der Ordner {path} ist für Home Assistant nicht freigegeben (allowlist_external_dirs)",
                               "en": "The folder {path} is not allowed for Home Assistant (allowlist_external_dirs)"},
    "imp.folder_error": {"de": "Ordner nicht lesbar: {err}", "en": "Folder not readable: {err}"},
    "db.source": {"de": "SandiaDecay (Sandia National Laboratories), abgeleitet aus ENSDF",
                  "en": "SandiaDecay (Sandia National Laboratories), derived from ENSDF"},
    "err.track_not_found": {"de": "Strecke nicht gefunden", "en": "Track not found"},
    "hook.track": {"de": ("Importiert: {name} – {km:.1f} km, höchstens {d:.2f} µSv/h, {n} Hotspot",
                          "Importiert: {name} – {km:.1f} km, höchstens {d:.2f} µSv/h, {n} Hotspots"),
                   "en": ("Imported: {name} – {km:.1f} km, maximum {d:.2f} µSv/h, {n} hotspot",
                          "Imported: {name} – {km:.1f} km, maximum {d:.2f} µSv/h, {n} hotspots")},
    "hook.track_dup": {"de": "Schon vorhanden: {name}", "en": "Already there: {name}"},
    "mat.Ra-226": {"de": "Radium-226 (über Pb-214/Bi-214)", "en": "Radium-226 (via Pb-214/Bi-214)"},
    "mat.Th-232": {"de": "Thorium-232 (über Ac-228/Tl-208)", "en": "Thorium-232 (via Ac-228/Tl-208)"},
    "mat.K-40": {"de": "Kalium-40", "en": "Potassium-40"},
    "rep.kind": {"de": "Probenart", "en": "Sample type"},
    "rep.kind.food": {"de": "Lebensmittel", "en": "Food"},
    "rep.kind.material": {"de": "Baustoff oder Gestein", "en": "Building material or rock"},
    "rep.kind.other": {"de": "Sonstiges", "en": "Other"},
    "rep.decay": {"de": "Abklingprognose", "en": "Decay forecast"},
    "rep.col.half_life": {"de": "Halbwertszeit", "en": "Half-life"},
    "rep.col.until": {"de": "Voraussichtlich nicht mehr nachweisbar ab", "en": "Probably undetectable from"},
    "rep.decay_note": {"de": "Schätzung aus Halbwertszeit und Signifikanz (Nachweisgrenze 5 sigma) für eine gleich lange "
                             "Messung derselben Probe am selben Platz.",
                       "en": "Estimate from the half-life and the significance (detection limit 5 sigma) for a measurement "
                             "of the same sample at the same place and of the same length."},
    "rep.decay_now": {"de": "an der Nachweisgrenze", "en": "at the detection limit"},
    "rep.intake": {"de": "Verzehrdosis", "en": "Ingestion dose"},
    "rep.intake_text": {"de": "Bei {g} g pro Woche ({kg} kg im Jahr) ergibt sich eine zusätzliche Dosis von {v} ± {s} µSv "
                              "pro Jahr.",
                        "en": "At {g} g per week ({kg} kg per year), this gives an additional dose of {v} ± {s} µSv per "
                              "year."},
    "rep.intake_none": {"de": "Bei {g} g pro Woche ({kg} kg im Jahr): kein Radiocäsium nachgewiesen, die zusätzliche Dosis "
                              "liegt unter {v} µSv pro Jahr.",
                        "en": "At {g} g per week ({kg} kg per year): no radiocesium detected; the additional dose is "
                              "below {v} µSv per year."},
    "rep.intake_note": {"de": "Dosiskoeffizienten für Erwachsene: Cs-137 0,013 µSv/Bq, Cs-134 0,019 µSv/Bq, I-131 "
                              "0,022 µSv/Bq, Co-60 0,0034 µSv/Bq. Für Kinder gelten andere Werte, bei I-131 deutlich "
                              "höhere. Kalium-40 ist nicht enthalten, weil der Körper seinen Kaliumgehalt selbst "
                              "regelt. Zum Vergleich: Die natürliche Strahlenexposition in Deutschland beträgt im Mittel "
                              "etwa 2100 µSv (2,1 mSv) pro Jahr.",
                        "en": "Dose coefficients for adults: Cs-137 0.013 µSv/Bq, Cs-134 0.019 µSv/Bq, I-131 "
                              "0.022 µSv/Bq, Co-60 0.0034 µSv/Bq. Other values apply to children, much higher ones for "
                              "I-131. Potassium-40 is not included because the body regulates its potassium content "
                              "itself. For comparison: natural radiation exposure in Germany averages about 2100 µSv "
                              "(2.1 mSv) per year."},
    "rep.material": {"de": "Baustoff-Bewertung", "en": "Building material assessment"},
    "rep.index": {"de": "Aktivitätskonzentrationsindex I = {v} ± {s}", "en": "Activity concentration index I = {v} ± {s}"},
    "rep.index_max": {"de": "Aktivitätskonzentrationsindex I: höchstens {v}", "en": "Activity concentration index I: at most {v}"},
    "rep.usage.bulk": {"de": "massiv verbaut (z. B. Beton, Mauerwerk)", "en": "used in bulk (e.g. concrete, masonry)"},
    "rep.usage.surface": {"de": "als Oberfläche (z. B. Fliesen, Platten, Arbeitsplatten)",
                          "en": "as a surface (e.g. tiles, slabs, worktops)"},
    "rep.usage": {"de": "Verwendung", "en": "Use"},
    "rep.level.low": {"de": "bis {a}: unter 0,3 mSv pro Jahr zusätzlich (Befreiungskriterium)",
                      "en": "up to {a}: below 0.3 mSv per year in addition (exemption criterion)"},
    "rep.level.medium": {"de": "zwischen {a} und {b}: 0,3 bis 1 mSv pro Jahr zusätzlich möglich",
                         "en": "between {a} and {b}: 0.3 to 1 mSv per year in addition possible"},
    "rep.level.high": {"de": "über {b}: mehr als 1 mSv pro Jahr möglich (Referenzwert) – eine genauere Prüfung ist sinnvoll",
                       "en": "above {b}: more than 1 mSv per year possible (reference level) – a closer check makes sense"},
    "rep.material_note": {"de": "Index nach Anhang VIII der Richtlinie 2013/59/Euratom: I = C(Ra-226)/300 + C(Th-232)/200 "
                                "+ C(K-40)/3000, Aktivitäten in Bq/kg. Schwellen nach „Strahlenschutz 112“ der "
                                "EU-Kommission: massiv verbaut 0,5 und 1, als Oberfläche 2 und 6. Nicht nachgewiesene "
                                "Nuklide gehen mit ihrer Nachweisgrenze ein. Radium-226 wird über die Folgeprodukte "
                                "bestimmt: die Probe luftdicht verschließen und etwa 3 Wochen warten, sonst fällt der Wert "
                                "zu niedrig aus. Unsicherheit 1 sigma, einschließlich 20 % für die Übertragung des "
                                "Ansprechvermögens. Eine Abschätzung, keine amtliche Messung.",
                          "en": "Index according to Annex VIII of Directive 2013/59/Euratom: I = C(Ra-226)/300 + "
                                "C(Th-232)/200 + C(K-40)/3000, activities in Bq/kg. Thresholds according to the "
                                "European Commission’s “Radiation Protection 112”: in bulk 0.5 and 1, as a surface 2 and 6. "
                                "Nuclides that were not detected count with their detection limit. Radium-226 is "
                                "determined via its progeny: seal the sample airtight and wait about 3 weeks, otherwise "
                                "the value comes out too low. Uncertainty 1 sigma, including 20 % for transferring the "
                                "detection efficiency. An estimate, not an official measurement."},
}
