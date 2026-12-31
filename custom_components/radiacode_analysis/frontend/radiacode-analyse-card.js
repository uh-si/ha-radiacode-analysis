(() => {
  "use strict";
  const VERSION = "2.3.0";
  const TAG = "radiacode-analyse-card";
  if (customElements.get(TAG)) return;
  const D = "radiacode_analysis";
  const STATIC = "/radiacode_analysis_static";
  let LEAFLET = null;
  const loadLeaflet = () => LEAFLET || (LEAFLET = new Promise((res, rej) => {
    if (window.L && window.L.map && window.L.circleMarker) { res(window.L); return; }
    const sc = document.createElement("script");
    sc.src = `${STATIC}/leaflet/leaflet.js?v=${VERSION}`;
    sc.onload = () => (window.L ? res(window.L) : rej(new Error("Leaflet")));
    sc.onerror = () => { LEAFLET = null; rej(new Error("leaflet.js")); };
    document.head.appendChild(sc);
  }));
  const I18N = {
    de: {
      "tab.live": "Aktuell", "tab.analyse": "Analyse", "tab.labor": "Spektrum-Labor", "tab.messung": "Probe messen",
      "tab.verlauf": "Verlauf", "tab.importe": "Importe", "tab.datenbank": "Lexikon", "tab.geraet": "Gerät",
      "u.day": "Tag", "u.days": "Tage", "u.hours": "Stunden", "u.hour": "Stunde", "u.minute": "Minute", "u.minutes": "Minuten",
      "hl.stable": "stabil", "hl.gy": "Mrd. Jahre", "hl.my": "Mio. Jahre", "hl.y": "Jahre", "hl.d": "Tage", "hl.h": "Stunden",
      "hl.min": "Minuten", "hl.s": "Sekunden",
      "grp.natürlich": "natürlich", "grp.künstlich": "künstlich", "grp.medizinisch": "medizinisch",
      "lvl.sicher": "sicher", "lvl.wahrscheinlich": "wahrscheinlich",
      "chk.passt": "passt", "chk.ausgeschlossen": "ausgeschlossen", "chk.unbekannt": "unbekannt",
      "st.live": "Verbunden", "st.cached": "Letzter Messwert", "st.stale": "Messwerte veraltet", "st.reconnecting": "Verbinde neu …",
      "st.waiting_for_advertisement": "Suche Gerät …", "st.waiting_for_measurement": "Warte auf Messwert …",
      "st.disabled": "Für die App freigegeben", "st.none": "keine Verbindung", "st.other": "unbekannter Zustand",
      "kind.spectrum": "Spektrum", "kind.spectrogram": "Spektrogramm", "kind.track": "Strecke", "kind.background": "Hintergrund",
      "mode.ec": "ε (Elektroneneinfang)", "mode.it": "Isomerieübergang", "mode.sf": "Spontanspaltung",
      "alarm.dose_rate": "Dosisleistung", "alarm.count_rate": "Zählrate", "alarm.accumulated_dose": "Dosis", "alarm.level": "Stufe {n}",
      "chart.no_values": "keine Werte im Zeitraum", "chart.counts": "Impulse",
      "sg.empty": "Noch keine Daten – das Spektrogramm füllt sich, sobald neue Spektren vom Gerät kommen.",
      "root.no_answer": "Die Erweiterung antwortet nicht: {err}<br>Ist „Radiacode Analyse“ eingerichtet?", "root.loading": "Lade …",
      "hd.disconnected": "Verbindung getrennt", "hd.battery": "Akku", "hd.conn_label": "Verbindung zum Gerät",
      "hd.switch_failed": "Umschalten fehlgeschlagen: {err}",
      "ban.artificial": "☢ Künstliches Nuklid erkannt: {names}", "ban.artificial_none": "☢ Künstliches Nuklid erkannt", "ban.alarm": "Alarmschwelle des Geräts erreicht: {what}",
      "live.count_rate": "Zählrate", "live.dose": "Dosis (Gerät)", "live.temperature": "Temperatur", "live.spectrum_from": "Spektrum vom",
      "bg.none": "noch keiner", "bg.fixed": "fest: {name} ({h})", "bg.continued": "ab {name} weitergesammelt ({h})",
      "bg.auto": "automatisch gesammelt, {h} seit {since}",
      "bg.use": "Als Hintergrund verwenden …", "bg.use_included": "Mitgelieferten Hintergrund verwenden …",
      "bg.too_short": "zu kurz (mindestens 1 Stunde)", "bg.choose_title": "Als Hintergrund verwenden",
      "bg.choose_fixed": "<b>Fest:</b> genau dieses Spektrum, wie in der Radiacode-App.",
      "bg.choose_continue": "<b>Als Startwert:</b> dieses Spektrum, dazu kommen ab jetzt saubere neue Daten von zu Hause.",
      "bg.choose_keep": "Der bisherige Hintergrund bleibt erhalten und lässt sich im Tab „Gerät“ zurückholen.",
      "bg.btn_fixed": "Fest verwenden", "bg.btn_continue": "Als Startwert, weitersammeln", "btn.cancel": "Abbrechen",
      "bg.toast": "Neuer Hintergrund: {desc}", "bg.active": "aktiver Hintergrund",
      "live.disconnected": "Verbindung getrennt – die laufende Auswertung ruht. Letzte Daten vom Gerät: {t}.",
      "live.disconnected_note": "Was das Gerät in dieser Zeit misst, kommt beim Wiederverbinden weder in den Hintergrund noch in die laufende Auswertung – der Ort ist ja unbekannt. Aufzeichnungen aus der Radiacode-App kannst du unter „Importe“ auswerten.",
      "live.first": "Die erste Auswertung folgt, sobald 5 Minuten neue Daten vom Gerät da sind.",
      "live.collecting": "Hintergrund wird gesammelt: {have} von {need}. Die laufende Auswertung startet nach weiteren {rest} verbundener Messzeit.",
      "live.stand": "Stand {t}, {m} min Daten", "live.now": "Jetzt", "live.title": "Laufende Auswertung",
      "live.window": "(letzte {n} min gegen den Hintergrund)", "live.bg_collected": "Hintergrund: {h} gesammelt",
      "live.bg_collecting": "Hintergrund: wird noch gesammelt", "live.total": "Gesamtspektrum: {s}", "live.dose_rate": "Dosisleistung",
      "r.1h": "1 Std", "r.6h": "6 Std", "r.24h": "24 Std", "r.3d": "3 Tage", "r.7d": "7 Tage", "r.30d": "30 Tage",
      "r.4h": "4 Std", "r.until_stop": "bis Stopp",
      "nb.none": "Noch keine Auswertung", "nb.also": "auch möglich: {list}", "nb.lines": "Linien: {lines} keV", "nb.typical": "typisch: {src}",
      "an.total": "Gesamtspektrum des Geräts", "an.total_sub": "({h}, {n} Impulse)", "an.why_not": "Warum nicht …? ({n} geprüfte Kandidaten)",
      "an.nuclide": "Nuklid", "an.reason": "Grund", "an.peaks": "Gefundene Peaks", "an.sig": "Signifikanz", "an.assign": "Zuordnung",
      "an.tap_peak": "Tippe einen Peak an, um zu sehen, welche Nuklide dort Linien haben.", "an.scale": "Energieskala",
      "an.correction": "Korrektur", "an.low": "tiefe Energien", "an.determined": "bestimmt", "an.source": "Quelle",
      "an.source_val": "K-40, Tl-208, Bi-214, Blei-Röntgenpeak",
      "an.scale_note": "Die Energieskala des Geräts weicht um einige Prozent ab (normal bei CsI-Kristallen und Temperatureinflüssen). Die Analyse rechnet das aus den natürlichen Linien heraus und verwendet die Korrektur auch für Messungen und Importe dieses Geräts.",
      "lk.searching": "Suche Linien bei {e} keV …", "lk.title": "Linien bei {e} ± {w} keV", "lk.line": "Linie keV",
      "lk.intensity": "Intensität", "lk.half_life": "Halbwertszeit", "lk.found": "gefunden",
      "lab.no_spectrum": "Noch kein Spektrum vom Gerät.", "lab.all": "gesamt", "lab.log": "logarithmisch", "lab.cont": "Kontinuum",
      "lab.nuc": "Nuklidlinien", "lab.help": "Tippen: Linien an dieser Stelle · Ziehen: vergrößern · Doppeltippen: alles",
      "lab.info": "Gerätespektrum seit dem letzten Zurücksetzen am Gerät: {h} · {n} Impulse · Stand {t}", "lab.corrected": " · Energieskala korrigiert um {x} %", "lab.save": "Spektrum speichern",
      "lab.find": "Linien suchen", "lab.find_note": "Tippe ins Spektrum oder gib eine Energie ein.", "btn.search": "Suchen",
      "lab.check": "Nuklid prüfen", "lab.check_note": "Passt ein bestimmtes Nuklid zu den Peaks im Gesamtspektrum?",
      "lab.check_ph": "z. B. Cs-137, Ra226, Eu152", "btn.check": "Prüfen", "lab.readout": "{e} keV · {n} Impulse",
      "saved.toast": "Gespeichert als „{name}“ – zu finden unter „Importe“.",
      "chk.checking": "Prüfe …", "chk.not_found": "Kein Nuklid „{q}“ gefunden.", "chk.found": "gefunden: {lines} keV",
      "m.stop": "Beenden und speichern", "m.discard": "Verwerfen", "m.running_since": "läuft seit", "m.time": "Messzeit",
      "m.planned": "geplant", "m.background": "Hintergrund", "m.first": "Erste Auswertung nach dem nächsten Spektrum vom Gerät (alle 30 s).",
      "m.legend": "Grün: gemessen während der Probe, gelb: was der Hintergrund in derselben Zeit erwarten lässt. Ausgewertet wird der Unterschied. Das Spektrum am Gerät wird dafür nicht zurückgesetzt.",
      "m.new": "Neue Probenmessung",
      "m.new_note": "Probe direkt an das Gerät legen, Messung starten. Ausgewertet wird nur, was über den Hintergrund hinausgeht. Hintergrund: {bg}.",
      "m.name_ph": "Name der Probe", "m.start": "Messung starten",
      "m.tip": "Je länger, desto schwächere Quellen werden sichtbar. Für Lebensmittel und Pilze sind mehrere Stunden sinnvoll, für Uranglas oder Glühstrümpfe reichen wenige Minuten.",
      "m.previous": "Frühere Messungen", "m.sample": "Probe", "m.result": "Ergebnis", "m.duration": "Dauer", "m.none": "Noch keine Messungen.",
      "m.confirm_discard": "Messung verwerfen, ohne zu speichern?",
      "btn.close": "Schließen", "btn.delete": "Löschen", "m.confirm_delete": "Messung „{name}“ endgültig löschen?",
      "v.change": "Veränderung", "v.rate": "Zählrate",
      "v.note": "Waagerecht die Energie, senkrecht die Zeit (neueste oben). „Veränderung“ zeigt, wie stark die Form des Spektrums vom gesammelten Hintergrund abweicht – bezogen auf die jeweilige Gesamtzählrate (dunkel: wie immer, gelb bis weiß: mehr, blau: weniger; Zufallsschwankungen unter 2 σ bleiben dunkel, volle Farbe ab 7 σ). Eine neue Quelle erscheint als heller senkrechter Streifen bei ihren Linien, Radon nach Regen bei 352 und 609 keV. Orange am linken Rand: Probenmessungen.",
      "v.rate_title": "Zählrate im Zeitraum",
      "i.title": "Aufnahmen aus der Radiacode-App importieren", "i.drop": "Dateien hierher ziehen", "i.or": "oder", "i.pick": "Datei wählen",
      "i.note": "iPhone: in der Radiacode-App Spektrum, Spektrogramm oder Strecke öffnen → Teilen → „In Dateien sichern“, dann hier auf „Datei wählen“ tippen. Gelesen werden Spektren (XML, CSV), Spektrogramme (.rcspg, auch das JSON-Format der iOS-App), Strecken (.rctrk, GPX) und ZIP-Archive. Spektren werden mit der Energiekorrektur des Geräts ausgewertet.",
      "i.list": "Gespeicherte Spektren und Importe", "i.file": "Datei", "i.result": "Ergebnis", "i.saved": "in Home Assistant gespeichert",
      "i.none": "Noch nichts gespeichert oder importiert.",
      "i.save_note": "Eigene Spektren speichern: im Spektrum-Labor „Spektrum speichern“, den Hintergrund im Tab „Gerät“.",
      "i.uploading_one": "Lade 1 Datei hoch und werte sie aus …", "i.uploading": "Lade {n} Dateien hoch und werte sie aus …",
      "i.dup": "Schon vorhanden:",
      "i.upload_failed": "Hochladen fehlgeschlagen: {err}", "i.confirm_delete": "Import „{name}“ endgültig löschen?",
      "i.points": "Punkte", "i.distance": "Strecke", "i.mean": "Mittel", "i.max": "Höchstwert",
      "i.map_note": "Roter Punkt: Höchstwert ({t}) – <a {link}>auf der Karte zeigen</a>. Weißer Punkt: Start.",
      "i.hotspot": "Abschnitt mit erhöhter Zählrate", "i.intervals": "{n} Zeitabschnitte",
      "lx.ph": "Suchen, z. B. Cäsium oder Cs-137", "lx.search_db": "In allen Nukliden suchen", "lx.all": "Alle",
      "lx.stats": "{w} Steckbriefe · Datenbank mit {n} Nukliden und {m} Gamma- und Röntgenlinien zum Suchen nach Name oder Energie in keV · {src}",
      "lx.nothing": "Kein Steckbrief gefunden. „In allen Nukliden suchen“ durchsucht die ganze Datenbank, auch nach Energie in keV.",
      "lx.no_gamma": "keine nutzbare Gammalinie", "lx.open": "Im Lexikon ansehen →",
      "wk.cat.natural": "Natürlich", "wk.cat.medical": "Medizin", "wk.cat.fallout": "Fallout und Kerntechnik",
      "wk.cat.everyday": "Alltag", "wk.cat.industry": "Industrie",
      "wk.occurs": "Wo kommt es vor?", "wk.uses": "Verwendung", "wk.spectrum": "Im Spektrum des Radiacode",
      "wk.safety": "Einordnung und Schutz", "wk.refs": "Quellen",
      "db.nothing": "Nichts gefunden.",
      "db.detail_sub": "Z = {z}, A = {a} · Halbwertszeit {hl}", "db.positrons": " · Positronen {x} % je Zerfall",
      "db.in_list": "In der Suchliste als {name} ({group}): {src}", "db.decay": "Zerfall", "db.mode": "Art", "db.daughter": "Tochter",
      "db.branch": "Anteil", "db.daughter_hl": "Halbwertszeit der Tochter", "db.lines": "Gamma- und Röntgenlinien des Nuklids",
      "db.lines_short": "Gamma- und Röntgenlinien mit kurzlebigen Folgeprodukten",
      "db.per_decay": "je Zerfall", "db.chain": "Linien mit Folgeprodukten im Gleichgewicht ({n})", "db.per_parent": "je Zerfall der Mutter",
      "db.source": "Quelle: {src}",
      "dev.device": "Gerät", "dev.sound": "Ton", "dev.vibration": "Vibration", "dev.display": "Anzeige", "dev.backlight": "Beleuchtung",
      "dev.brightness": "Helligkeit", "dev.direction": "Ausrichtung der Anzeige", "dev.off_time": "Anzeige aus nach",
      "dev.thresholds": "Alarmschwellen am Gerät", "dev.dr1": "Dosisleistung Stufe 1", "dev.dr2": "Dosisleistung Stufe 2",
      "dev.cr1": "Zählrate Stufe 1", "dev.cr2": "Zählrate Stufe 2", "dev.ds1": "Dosis Stufe 1", "dev.ds2": "Dosis Stufe 2",
      "dev.connection": "Verbindung", "dev.connect": "Gerät mit Home Assistant verbinden",
      "hd.via": "über {n}",
      "dev.connect_note": "Aus: Home Assistant trennt die Bluetooth-Verbindung und verbindet sich auch nach einem Neustart nicht von selbst. Das Gerät ist dann frei für die Radiacode-App.",
      "dev.analysis": "Analyse", "dev.background": "Hintergrund", "dev.set": "gesetzt", "dev.since": "seit", "dev.gain": "Energiekorrektur",
      "dev.model": "Modell", "dev.bg_line": "Hintergrund: {desc}.", "dev.prev_line": "Vorheriger Hintergrund: {desc}.",
      "dev.refresh": "Spektrum jetzt abfragen", "dev.save_bg": "Hintergrund speichern", "dev.restore": "Vorherigen Hintergrund wiederherstellen",
      "dev.reset": "Hintergrund neu beginnen",
      "dev.note": "Ein gespeichertes Spektrum als Hintergrund wählst du unter „Importe“ (gespeicherte Spektren und App-Aufnahmen) oder bei einer früheren Probenmessung. Den Hintergrund nur neu beginnen, wenn das Gerät dauerhaft an einen anderen Ort kommt; danach sammelt die Analyse mindestens 6 Stunden, bevor sie wieder vergleicht. Version {v}.",
      "dev.no_answer": "Das Gerät hat nicht geantwortet (ist es verbunden?).",
      "dev.confirm_reset": "Hintergrund neu beginnen? Der bisherige bleibt als „vorheriger Hintergrund“ erhalten.",
      "dev.confirm_restore": "Vorherigen Hintergrund wiederherstellen ({desc})?",
      "opt.auto": "Automatisch", "opt.right": "Rechts", "opt.left": "Links",
      "rn.title": "Radon-Folgeprodukte", "rn.sub": "(letzte {h} Std, relativ zum Hintergrund)", "rn.high": "erhöht",
      "rn.rain": "vermutlich durch Regen ausgewaschen", "rn.none": "Noch kein Wert – dafür braucht es mindestens 1 Stunde Daten und einen Hintergrund.",
      "rn.note": "100 % entspricht dem Mittel während der Hintergrundmessung. Ausgewertet werden die Linien von Pb-214 und Bi-214 (295, 352, 609 und 1120 keV); die benachbarten Linien der Thorium-Reihe werden dabei herausgerechnet.",
      "rn.paused": "Pausiert, solange ein künstliches Nuklid erkannt ist.", "v.radon_title": "Radon-Folgeprodukte im Zeitraum (relativ zum Hintergrund)",
      "m.mass": "Masse (g)", "m.mass_ph": "z. B. 400", "m.geometry": "Kalibrierung für Bq/kg", "m.geo_none": "ohne (keine Bq/kg)",
      "m.calibrate": "Kalibriermessung mit Kaliumchlorid", "m.k_pct": "Kaliumgehalt (%)",
      "m.cal_note": "Kaliumchlorid (KCl, als Diätsalz oder aus der Apotheke) in das Gefäß füllen, das du später für Proben verwendest – gleiche Füllhöhe, gleiche Lage am Gerät. Reines KCl enthält 52,4 % Kalium; bei Mischsalzen den Kaliumgehalt laut Packung eintragen. Messzeit mindestens 1 Stunde.",
      "m.act_title": "Aktivität", "m.act_hint": "Für Bq/kg eine Kalibrierung wählen und die Masse der Probe angeben.",
      "m.act_cs": "Radiocäsium (Cs-134 + Cs-137)", "m.act_below_limit": "unter dem Höchstwert von {l} Bq/kg", "m.act_above_limit": "über dem Höchstwert von {l} Bq/kg",
      "m.act_nd": "nicht nachgewiesen (Nachweisgrenze {v} Bq/kg)", "m.act_col_line": "Linie", "m.act_col_value": "Bq/kg", "m.act_col_mda": "Nachweisgrenze",
      "m.act_below": "< {v}",
      "m.act_note": "Bezogen auf {m} g Frischmasse und die Kalibrierung {g}. Höchstwerte nach der EU-Verordnung 2020/1158: 600 Bq/kg für Lebensmittel allgemein, 370 Bq/kg für Milch und Säuglingsnahrung. Eine Abschätzung, keine amtliche Messung.",
      "m.recalc": "Masse oder Kalibrierung nachtragen", "m.recalc_btn": "Berechnen",
      "m.cal_ok": "Kalibrierung gespeichert: Ansprechvermögen {e} % bei 1461 keV (± {s} %), Kalium-40 im Kalibrierstoff {a} Bq.", "m.cal_failed": "Kalibrierung fehlgeschlagen: {r}",
      "m.geos": "Kalibrierungen für Bq/kg", "m.geos_none": "Noch keine Kalibrierung. Starte dafür eine Kalibriermessung mit Kaliumchlorid.",
      "m.geo_line": "{e} % bei 1461 keV · {m} g KCl mit {k} % Kalium · {d}", "m.geo_confirm_delete": "Kalibrierung {name} löschen?",
      "m.report": "Messprotokoll (PDF)", "m.report_saved": "Messprotokoll gespeichert unter Medien › radiacode_analysis › reports.",
      "m.cal_tag": "Kalibrierung",
      "x.export": "Exportieren:", "cmp.label": "Vergleichen mit", "cmp.device": "Gerätespektrum", "cmp.background": "Hintergrund",
      "cmp.note": "Beide Spektren als Impulse je Sekunde – grün: Gerätespektrum, violett: {name}.", "chart.cps": "Impulse/s",
      "dl.failed": "Download fehlgeschlagen: {err}",
      "i.auto": "automatisch importiert", "i.folder": "Automatischer Import aus {path}", "i.folder_last": "zuletzt geprüft {t}, seit dem letzten Neustart {n} Dateien importiert",
      "i.folder_off": "Automatischer Import aus einem Ordner: aus. Einschalten unter Einstellungen → Geräte & Dienste → Radiacode Analyse → Konfigurieren.",
      "h.title": "Detektor-Zustand", "h.status": "Zustand", "h.ok": "in Ordnung", "h.resolution": "Auflösung verschlechtert", "h.drift": "Energieskala weicht ab",
      "h.unknown": "noch keine Daten", "h.res": "Auflösung bei 1461 keV", "h.ref_device": "Bezugswert {e} % (erste Werte dieses Geräts)", "h.ref_model": "typisch {e} % für dieses Modell", "h.dev": "Abweichung von der Energiekorrektur",
      "h.coef": "Temperaturgang", "h.coef_val": "{v} % je °C", "h.coef_none": "braucht mindestens 3 Tage Messwerte und 3 °C Temperaturunterschied innerhalb von 7 Tagen",
      "m.report_media": "In Medien speichern", "m.need_mass": "Für Bq/kg bitte auch die Masse der Probe angeben.",
      "cmp.open": "Im Labor vergleichen", "cmp.off": "nichts",
      "lab.readout_cmp": "{e} keV · {a} Impulse/s · Vergleich {b} Impulse/s", "m.act_col_nuc": "Nuklid",
      "m.cal_input": "Für die Kalibrierung bitte die Masse und den Kaliumgehalt (über 0 bis 100 %) angeben.",
      "m.mass_range": "Die Masse muss zwischen 1 g und 100 kg liegen.", "m.report_failed": "Messprotokoll konnte nicht gespeichert werden: {err}",
      "i.folder_last_one": "zuletzt geprüft {t}, seit dem letzten Neustart 1 Datei importiert",
      "i.folder_error": "Fehler beim automatischen Import: {err}", "rn.updated": "Stand {t}",
      "h.note": "Aus dem K-40-Peak der letzten 6 Stunden, stündlich neu bestimmt. Die Abweichung vergleicht die Lage dieses Peaks mit der Energiekorrektur aus dem Gesamtspektrum; positive Werte heißen, das Gerät zeigt die Energien derzeit etwas zu niedrig an. Bezugswert der Auflösung ist der Median der ersten 24 Werte dieses Geräts; „Auflösung verschlechtert“ erscheint ab 20 % darüber. Bis dahin gilt der typische Wert für das Modell, mit einer Grenze von 45 % darüber. Die Temperatur kommt vom Gerät.",
      "h.chart_dev": "Abweichung von der Energiekorrektur (%), letzte 7 Tage", "h.chart_temp": "Temperatur des Geräts (°C), letzte 7 Tage",
      "h.none": "Noch keine Werte – der erste folgt nach etwa 6 Stunden verbundener Messzeit.",
      "tab.karte": "Karte",
      "ds.title": "Dosis am Standort",
      "ds.today": "Heute",
      "ds.month": "Dieser Monat",
      "ds.year": "Dieses Jahr",
      "ds.total": "gesamt",
      "ds.excess": "über Hintergrund",
      "ds.estimate": "Hochrechnung aufs Jahr",
      "ds.basis": "aus {h} Messstunden der letzten 30 Tage",
      "ds.baseline": "Üblicher Wert hier: {v} µSv/h (Median der Stundenmittel, 30 Tage)",
      "ds.baseline_none": "Der übliche Wert für „über Hintergrund“ steht nach 24 Messstunden fest.",
      "ds.coverage": "heute {p} % der Zeit erfasst",
      "ds.snow": "Schneedecke: Die Strahlung aus dem Boden wird teilweise abgeschirmt.",
      "ds.snow_effect": "Bei Schnee im Mittel {v} % gegenüber Zeiten ohne Schnee (30 Tage).",
      "ds.none": "Noch keine Werte – sie entstehen aus der Dosisleistung, solange das Gerät verbunden ist.",
      "ds.note": "Summe der Dosisleistung über die verbundene Zeit, ohne Probenmessungen. „Über Hintergrund“ zählt je Tag nur, was über dem üblichen Wert dieses Standorts liegt. Erfasst wird nur die äußere Strahlung am Gerät; Radon in der Atemluft und die Nahrung kommen hinzu. Die gesamte natürliche Strahlenexposition beträgt in Deutschland im Mittel etwa 2,1 mSv pro Jahr.",
      "rn.avg": "Mittelwerte",
      "rn.a24h": "24 Std",
      "rn.a7d": "7 Tage",
      "rn.a30d": "30 Tage",
      "rn.a1y": "1 Jahr",
      "rn.avg_note": "Bezogen auf den aktuellen Hintergrund; aus Stundenwerten, für das Jahresmittel aus Tageswerten.",
      "rn.profile": "Tagesgang (letzte 30 Tage)",
      "rn.profile_note": "Am höchsten gegen {a} Uhr, am niedrigsten gegen {b} Uhr. Nachts sammeln sich Radon und seine Folgeprodukte bei ruhiger Luft (Inversion) in Bodennähe, tagsüber mischt die Luft sie wieder auf.",
      "rn.avg_none": "Die Mittelwerte erscheinen nach etwa 6 vollen Messstunden ohne Probenmessung.",
      "rn.profile_none": "Der Tagesgang erscheint, sobald zu jeder Stunde mindestens 3 Werte vorliegen.",
      "rn.rain_effect": "Nach Regen im Mittel {v} % gegenüber trockenen Stunden (30 Tage).",
      "bfs.title": "Vergleich mit der BfS-Messstelle",
      "bfs.station": "{name}, {d} km entfernt",
      "bfs.value": "Messstelle",
      "bfs.own": "Hier (letzte Stunde)",
      "bfs.change": "{v} % gegenüber dem üblichen Wert",
      "bfs.state.normal": "Normal – keine auffällige Erhöhung.",
      "bfs.state.local": "Nur hier erhöht – die Ursache liegt vermutlich in der Nähe des Geräts.",
      "bfs.state.regional": "Hier und an der Messstelle erhöht – vermutlich ein regionaler Effekt, etwa Regen.",
      "bfs.state.station": "Nur an der Messstelle erhöht – zum Beispiel Regen im Freien, der drinnen kaum ankommt.",
      "bfs.state.none": "Für den Vergleich fehlen noch Werte (hier: mindestens 24 Messstunden).",
      "bfs.ratio": "Verhältnis hier zu Messstelle (24 Std): {v}",
      "bfs.end": "Stand {t}",
      "bfs.stale": "Der letzte Wert der Messstelle ist älter als 6 Stunden.",
      "bfs.error": "BfS-Daten nicht abrufbar: {err}",
      "bfs.chart": "Messstelle, letzte 7 Tage (µSv/h)",
      "bfs.note": "Daten: {src}. „Erhöht“ heißt mindestens 15 % über dem jeweils üblichen Wert. Die Messstelle misst im Freien 1 m über dem Boden; drinnen liegen die Werte oft anders – das Verhältnis zeigt, wie stark.",
      "dc.line": "Halbwertszeit {hl} · voraussichtlich bis {t} nachweisbar",
      "dc.now": "Halbwertszeit {hl} · an der Nachweisgrenze",
      "dc.note": "Abklingprognose: Schätzung aus Halbwertszeit und Signifikanz; gilt, solange die Quelle am selben Platz bleibt.",
      "m.kind": "Probenart",
      "m.kind_food": "Lebensmittel",
      "m.kind_material": "Baustoff oder Gestein",
      "m.kind_other": "Sonstiges",
      "m.intake": "Verzehr pro Woche (g)",
      "m.intake_ph": "z. B. 200",
      "m.usage": "Verwendung",
      "m.usage_bulk": "massiv verbaut (Beton, Mauerwerk)",
      "m.usage_surface": "als Oberfläche (Fliesen, Platten)",
      "m.intake_title": "Verzehrdosis",
      "m.intake_val": "Bei {g} g pro Woche: <b>{v} µSv</b> zusätzlich pro Jahr (± {s})",
      "m.intake_nd": "Bei {g} g pro Woche: unter {v} µSv pro Jahr (nichts nachgewiesen)",
      "m.intake_note": "Dosiskoeffizienten für Erwachsene (Cs-137: 0,013 µSv/Bq); für Kinder gelten andere Werte. Kalium-40 zählt nicht mit, weil der Körper seinen Kaliumgehalt selbst regelt. Zum Vergleich: Die natürliche Strahlenexposition in Deutschland beträgt etwa 2100 µSv pro Jahr.",
      "m.mat_title": "Baustoff-Bewertung",
      "m.mat_index": "Index I = <b>{v}</b> ± {s}",
      "m.mat_index_max": "Index I: höchstens <b>{v}</b>",
      "m.mat_low": "bis {a}: unter 0,3 mSv pro Jahr zusätzlich",
      "m.mat_medium": "zwischen {a} und {b}: 0,3 bis 1 mSv pro Jahr zusätzlich möglich",
      "m.mat_high": "über {b}: mehr als 1 mSv pro Jahr möglich – genauer prüfen lassen",
      "m.mat_note": "Index nach Richtlinie 2013/59/Euratom: I = Ra-226/300 + Th-232/200 + K-40/3000 (in Bq/kg); nicht Nachgewiesenes zählt mit der Nachweisgrenze. Probe zerkleinert in das kalibrierte Gefäß füllen, luftdicht verschließen und etwa 3 Wochen warten, damit sich die Radon-Folgeprodukte einstellen. Messzeit mehrere Stunden. Eine Abschätzung, keine amtliche Messung.",
      "k.r7d": "7 Tage",
      "k.r30d": "30 Tage",
      "k.r1y": "Jahr",
      "k.rall": "Alles",
      "k.color_abs": "Farben nach µSv/h",
      "k.color_rel": "Farben relativ zur Umgebung",
      "k.min": "nur ab µSv/h",
      "k.back": "Zur Übersicht",
      "c.loading": "Wird geladen …",
      "k.loading": "Karte wird geladen …",
      "k.none": "Noch keine Strecken. Importiere eine Aufzeichnung der Radiacode-App (.rctrk oder GPX) – am einfachsten über das Teilen-Menü, siehe unten.",
      "k.map_failed": "Die Karte konnte nicht geladen werden: {err}",
      "k.days": "Tagesübersicht",
      "k.track": "Strecke",
      "k.tracks": "Strecken",
      "k.intensity": "Zeit nach Intensität",
      "k.hotspots": "Hotspots",
      "k.hot_empty": "Keine Strecken im Zeitraum.",
      "k.hot_none": "Keine Hotspots – nichts liegt deutlich über der Umgebung.",
      "k.hot_line": "{v} µSv/h · {r}× Umgebung",
      "k.show": "Zeigen",
      "k.km": "Strecke",
      "k.dur": "Dauer",
      "k.mean": "Mittel",
      "k.max": "Höchstwert",
      "k.dose": "Dosis unterwegs",
      "k.speed": "Tempo (Durchschnitt)",
      "k.chart": "Dosisleistung entlang der Strecke (µSv/h) – antippen zeigt die Stelle auf der Karte",
      "k.removed": "Bereinigt: {g} GPS-Ausreißer, {s} hängende Werte",
      "k.lag": "Verzögerung des Geräts ausgeglichen: {s} s",
      "k.lag_none": "Verzögerung nicht bestimmbar – dafür braucht es einen Hotspot, der aus verschiedenen Richtungen passiert wurde.",
      "k.flight": "Flug",
      "k.delete_confirm": "Strecke {name} löschen?",
      "k.grid_note": "Raster {m} m: Mittelwert je Zelle, mehrfach begangene Wege werden gemittelt. Hotspot heißt: mindestens 25 % über der Umgebung und statistisch gesichert (4 σ).",
      "k.track_note": "Punkte in Aufnahme-Reihenfolge, Farbe nach Dosisleistung. Rot umrandet: Hotspots.",
      "k.legend_rel": "Faktor zur Umgebung",
      "k.popup": "{v} µSv/h im Mittel · höchstens {max} · {n} Messpunkte",
      "k.popup_pt": "{v} µSv/h · {t}",
      "k.in_period": "{n} Strecken im Zeitraum", "k.in_period_one": "1 Strecke im Zeitraum",
      "k.admin_only": "Strecken importieren und die Upload-Adresse sehen können nur Administratoren.",
      "k.import_title": "Strecken importieren",
      "k.import_pick": "Datei wählen",
      "k.hook": "Upload-Adresse",
      "k.hook_copy": "Kopieren",
      "k.hook_copied": "Adresse kopiert",
      "k.hook_renew": "Neue Adresse erzeugen",
      "k.hook_renew_confirm": "Neue Upload-Adresse erzeugen? Die bisherige funktioniert danach nicht mehr – Kurzbefehle müssen angepasst werden.",
      "k.hook_ext": "Funktioniert auch unterwegs.",
      "k.hook_int": "Nur im Heimnetz erreichbar. Für unterwegs in Home Assistant eine externe Adresse oder Home Assistant Cloud einrichten.",
      "k.hook_secret": "Die Adresse ist geheim: Wer sie kennt, kann Dateien importieren. Bei Bedarf eine neue erzeugen.",
      "k.ios_title": "iPhone: Kurzbefehl einrichten (einmalig)",
      "k.ios_steps": "<ol><li>App <b>Kurzbefehle</b> öffnen, mit <b>+</b> einen neuen Kurzbefehl anlegen und „An Radiacode Analyse“ nennen.</li><li>Auf <b>ⓘ</b> tippen und <b>Im Share-Sheet anzeigen</b> einschalten.</li><li>Aktion <b>Inhalte von URL abrufen</b> hinzufügen: die kopierte Adresse einsetzen, Methode <b>POST</b>, Anfragetext <b>Formular</b>, ein Feld vom Typ <b>Datei</b> mit dem Schlüssel <b>file</b> und dem Wert <b>Kurzbefehleingabe</b>.</li><li>Aktion <b>Hinweis zeigen</b> hinzufügen und als Text <b>Inhalte von URL</b> wählen – so erscheint nach dem Import die Rückmeldung.</li><li>In der Radiacode-App eine Strecke öffnen → <b>Teilen</b> → <b>An Radiacode Analyse</b>.</li></ol>",
      "k.android_title": "Android: App „HTTP Shortcuts“ einrichten (einmalig)",
      "k.android_steps": "<ol><li>Die kostenlose App <b>HTTP Shortcuts</b> installieren (Google Play oder F-Droid).</li><li>Neuen Shortcut anlegen, Name „An Radiacode Analyse“, Methode <b>POST</b>, als URL die kopierte Adresse.</li><li>Unter <b>Request Body / Parameters</b> den Typ <b>Parameters (form-data)</b> wählen und einen Parameter vom Typ <b>Single File</b> mit dem Schlüssel <b>file</b> anlegen.</li><li>In der Radiacode-App eine Strecke teilen → <b>HTTP Shortcuts</b> („Send to…“) → <b>An Radiacode Analyse</b>. Die Antwort erscheint als Meldung.</li></ol><p>Alternativ: Dateien mit Syncthing o. ä. in den Ordner für den automatischen Import legen.</p>",
      "k.privacy": "Die Strecken bleiben in Home Assistant. Nur die Kartenbilder werden von OpenStreetMap geladen.",
      "k.open_map": "Auf der Karte zeigen",
      "k.dup": "schon vorhanden", "k.points": "Messpunkte",
      "k.layer_osm": "Straßenkarte",
      "k.layer_dark": "Dunkel",
      "card.name": "Radiacode Analyse", "card.desc": "Nuklid-Erkennung, Spektrum-Labor, Messungen, Spektrogramm und Importe",
    },
    en: {
      "tab.live": "Live", "tab.analyse": "Analysis", "tab.labor": "Spectrum lab", "tab.messung": "Measure sample",
      "tab.verlauf": "History", "tab.importe": "Imports", "tab.datenbank": "Encyclopedia", "tab.geraet": "Device",
      "u.day": "day", "u.days": "days", "u.hours": "hours", "u.hour": "hour", "u.minute": "minute", "u.minutes": "minutes",
      "hl.stable": "stable", "hl.gy": "billion years", "hl.my": "million years", "hl.y": "years", "hl.d": "days", "hl.h": "hours",
      "hl.min": "minutes", "hl.s": "seconds",
      "grp.natürlich": "natural", "grp.künstlich": "artificial", "grp.medizinisch": "medical",
      "lvl.sicher": "certain", "lvl.wahrscheinlich": "probable",
      "chk.passt": "matches", "chk.ausgeschlossen": "ruled out", "chk.unbekannt": "unknown",
      "st.live": "Connected", "st.cached": "Last reading", "st.stale": "Readings outdated", "st.reconnecting": "Reconnecting …",
      "st.waiting_for_advertisement": "Searching for the device …", "st.waiting_for_measurement": "Waiting for a reading …",
      "st.disabled": "Released for the app", "st.none": "no connection", "st.other": "unknown state",
      "kind.spectrum": "Spectrum", "kind.spectrogram": "Spectrogram", "kind.track": "Track", "kind.background": "Background",
      "mode.ec": "ε (electron capture)", "mode.it": "isomeric transition", "mode.sf": "spontaneous fission",
      "alarm.dose_rate": "dose rate", "alarm.count_rate": "count rate", "alarm.accumulated_dose": "dose", "alarm.level": "level {n}",
      "chart.no_values": "no values in this period", "chart.counts": "Counts",
      "sg.empty": "No data yet – the spectrogram fills up as soon as new spectra arrive from the device.",
      "root.no_answer": "The integration is not responding: {err}<br>Is “Radiacode Analysis” set up?", "root.loading": "Loading …",
      "hd.disconnected": "Disconnected", "hd.battery": "Battery", "hd.conn_label": "Connection to the device",
      "hd.switch_failed": "Switching failed: {err}",
      "ban.artificial": "☢ Artificial nuclide detected: {names}", "ban.artificial_none": "☢ Artificial nuclide detected", "ban.alarm": "Device alarm threshold reached: {what}",
      "live.count_rate": "Count rate", "live.dose": "Dose (device)", "live.temperature": "Temperature", "live.spectrum_from": "Spectrum from",
      "bg.none": "none yet", "bg.fixed": "fixed: {name} ({h})", "bg.continued": "continued from {name} ({h})",
      "bg.auto": "collected automatically, {h} since {since}",
      "bg.use": "Use as background …", "bg.use_included": "Use the included background …",
      "bg.too_short": "too short (at least 1 hour)", "bg.choose_title": "Use as background",
      "bg.choose_fixed": "<b>Fixed:</b> exactly this spectrum, as in the Radiacode app.",
      "bg.choose_continue": "<b>As a starting point:</b> this spectrum, plus clean new data from home from now on.",
      "bg.choose_keep": "The previous background is kept and can be restored in the “Device” tab.",
      "bg.btn_fixed": "Use as fixed", "bg.btn_continue": "Use as starting point, keep collecting", "btn.cancel": "Cancel",
      "bg.toast": "New background: {desc}", "bg.active": "active background",
      "live.disconnected": "Disconnected – the live analysis is paused. Last data from the device: {t}.",
      "live.disconnected_note": "Whatever the device measures during this time is added neither to the background nor to the live analysis after reconnecting – its location is unknown. You can analyze recordings from the Radiacode app under “Imports”.",
      "live.first": "The first analysis follows as soon as 5 minutes of new data from the device are available.",
      "live.collecting": "Collecting the background: {have} of {need}. The live analysis starts after another {rest} of connected measuring time.",
      "live.stand": "As of {t}, {m} min of data", "live.now": "Now", "live.title": "Live analysis",
      "live.window": "(last {n} min against the background)", "live.bg_collected": "Background: {h} collected",
      "live.bg_collecting": "Background: still being collected", "live.total": "Total spectrum: {s}", "live.dose_rate": "Dose rate",
      "r.1h": "1 h", "r.6h": "6 h", "r.24h": "24 h", "r.3d": "3 days", "r.7d": "7 days", "r.30d": "30 days",
      "r.4h": "4 h", "r.until_stop": "until stopped",
      "nb.none": "No analysis yet", "nb.also": "also possible: {list}", "nb.lines": "Lines: {lines} keV", "nb.typical": "typical: {src}",
      "an.total": "Total spectrum of the device", "an.total_sub": "({h}, {n} counts)", "an.why_not": "Why not …? ({n} candidates checked)",
      "an.nuclide": "Nuclide", "an.reason": "Reason", "an.peaks": "Peaks found", "an.sig": "Significance", "an.assign": "Assignment",
      "an.tap_peak": "Tap a peak to see which nuclides have lines there.", "an.scale": "Energy scale",
      "an.correction": "Correction", "an.low": "low energies", "an.determined": "determined", "an.source": "Source",
      "an.source_val": "K-40, Tl-208, Bi-214, lead X-ray peak",
      "an.scale_note": "The energy scale of the device deviates by a few percent (normal for CsI crystals and temperature effects). The analysis corrects this using the natural lines and also applies the correction to measurements and imports from this device.",
      "lk.searching": "Searching for lines at {e} keV …", "lk.title": "Lines at {e} ± {w} keV", "lk.line": "Line keV",
      "lk.intensity": "Intensity", "lk.half_life": "Half-life", "lk.found": "found",
      "lab.no_spectrum": "No spectrum from the device yet.", "lab.all": "all", "lab.log": "logarithmic", "lab.cont": "Continuum",
      "lab.nuc": "Nuclide lines", "lab.help": "Tap: lines at this point · Drag: zoom in · Double-tap: show all",
      "lab.info": "Device spectrum since the last reset on the device: {h} · {n} counts · as of {t}", "lab.corrected": " · energy scale corrected by {x} %", "lab.save": "Save spectrum",
      "lab.find": "Find lines", "lab.find_note": "Tap the spectrum or enter an energy.", "btn.search": "Search",
      "lab.check": "Check nuclide", "lab.check_note": "Does a particular nuclide match the peaks in the total spectrum?",
      "lab.check_ph": "e.g. Cs-137, Ra226, Eu152", "btn.check": "Check", "lab.readout": "{e} keV · {n} counts",
      "saved.toast": "Saved as “{name}” – you can find it under “Imports”.",
      "chk.checking": "Checking …", "chk.not_found": "No nuclide “{q}” found.", "chk.found": "found: {lines} keV",
      "m.stop": "Stop and save", "m.discard": "Discard", "m.running_since": "running since", "m.time": "Measuring time",
      "m.planned": "planned", "m.background": "Background", "m.first": "First analysis after the next spectrum from the device (every 30 s).",
      "m.legend": "Green: measured during the sample measurement; yellow: what the background would produce in the same time. The difference is analyzed. The spectrum on the device is not reset for this.",
      "m.new": "New sample measurement",
      "m.new_note": "Place the sample directly on the device and start the measurement. Only what exceeds the background is analyzed. Background: {bg}.",
      "m.name_ph": "Sample name", "m.start": "Start measurement",
      "m.tip": "The longer the measurement, the weaker the sources that become visible. For food and mushrooms several hours are useful; for uranium glass or gas mantles a few minutes are enough.",
      "m.previous": "Previous measurements", "m.sample": "Sample", "m.result": "Result", "m.duration": "Duration", "m.none": "No measurements yet.",
      "m.confirm_discard": "Discard the measurement without saving?",
      "btn.close": "Close", "btn.delete": "Delete", "m.confirm_delete": "Permanently delete the measurement “{name}”?",
      "v.change": "Change", "v.rate": "Count rate",
      "v.note": "Horizontal: energy; vertical: time (newest at the top). “Change” shows how much the shape of the spectrum deviates from the collected background – relative to the total count rate of each row (dark: as usual; yellow to white: more; blue: less; random fluctuations below 2 σ stay dark, full color from 7 σ). A new source appears as a bright vertical stripe at its lines, radon after rain at 352 and 609 keV. Orange at the left edge: sample measurements.",
      "v.rate_title": "Count rate in this period",
      "i.title": "Import recordings from the Radiacode app", "i.drop": "Drag files here", "i.or": "or", "i.pick": "Choose file",
      "i.note": "iPhone: in the Radiacode app, open a spectrum, spectrogram or track → Share → “Save to Files”, then tap “Choose file” here. Supported are spectra (XML, CSV), spectrograms (.rcspg, including the JSON format of the iOS app), tracks (.rctrk, GPX) and ZIP archives. Spectra are analyzed with the energy correction of the device.",
      "i.list": "Saved spectra and imports", "i.file": "File", "i.result": "Result", "i.saved": "saved in Home Assistant",
      "i.none": "Nothing saved or imported yet.",
      "i.save_note": "To save your own spectra: “Save spectrum” in the spectrum lab; the background in the “Device” tab.",
      "i.uploading_one": "Uploading and analyzing 1 file …", "i.uploading": "Uploading and analyzing {n} files …",
      "i.dup": "Already there:",
      "i.upload_failed": "Upload failed: {err}", "i.confirm_delete": "Permanently delete the import “{name}”?",
      "i.points": "Points", "i.distance": "Distance", "i.mean": "Average", "i.max": "Maximum",
      "i.map_note": "Red dot: maximum ({t}) – <a {link}>show on the map</a>. White dot: start.",
      "i.hotspot": "Section with increased count rate", "i.intervals": "{n} time intervals",
      "lx.ph": "Search, e.g. caesium or Cs-137", "lx.search_db": "Search all nuclides", "lx.all": "All",
      "lx.stats": "{w} entries · database with {n} nuclides and {m} gamma and X-ray lines to search by name or energy in keV · {src}",
      "lx.nothing": "No entry found. “Search all nuclides” searches the whole database, also by energy in keV.",
      "lx.no_gamma": "no usable gamma line", "lx.open": "View in the encyclopedia →",
      "wk.cat.natural": "Natural", "wk.cat.medical": "Medicine", "wk.cat.fallout": "Fallout and nuclear technology",
      "wk.cat.everyday": "Everyday items", "wk.cat.industry": "Industry",
      "wk.occurs": "Where does it occur?", "wk.uses": "Uses", "wk.spectrum": "In the Radiacode spectrum",
      "wk.safety": "Context and protection", "wk.refs": "Sources",
      "db.nothing": "Nothing found.",
      "db.detail_sub": "Z = {z}, A = {a} · half-life {hl}", "db.positrons": " · positrons {x} % per decay",
      "db.in_list": "In the search list as {name} ({group}): {src}", "db.decay": "Decay", "db.mode": "Mode", "db.daughter": "Daughter",
      "db.branch": "Branching", "db.daughter_hl": "Half-life of the daughter", "db.lines": "Gamma and X-ray lines of the nuclide",
      "db.lines_short": "Gamma and X-ray lines including short-lived progeny",
      "db.per_decay": "per decay", "db.chain": "Lines including progeny in equilibrium ({n})", "db.per_parent": "per decay of the parent",
      "db.source": "Source: {src}",
      "dev.device": "Device", "dev.sound": "Sound", "dev.vibration": "Vibration", "dev.display": "Display", "dev.backlight": "Backlight",
      "dev.brightness": "Brightness", "dev.direction": "Display orientation", "dev.off_time": "Display off after",
      "dev.thresholds": "Alarm thresholds on the device", "dev.dr1": "Dose rate level 1", "dev.dr2": "Dose rate level 2",
      "dev.cr1": "Count rate level 1", "dev.cr2": "Count rate level 2", "dev.ds1": "Dose level 1", "dev.ds2": "Dose level 2",
      "dev.connection": "Connection", "dev.connect": "Connect the device to Home Assistant",
      "hd.via": "via {n}",
      "dev.connect_note": "Off: Home Assistant drops the Bluetooth connection and does not reconnect by itself, even after a restart. The device is then free for the Radiacode app.",
      "dev.analysis": "Analysis", "dev.background": "Background", "dev.set": "set", "dev.since": "since", "dev.gain": "Energy correction",
      "dev.model": "Model", "dev.bg_line": "Background: {desc}.", "dev.prev_line": "Previous background: {desc}.",
      "dev.refresh": "Query spectrum now", "dev.save_bg": "Save background", "dev.restore": "Restore previous background",
      "dev.reset": "Start a new background",
      "dev.note": "You can choose a saved spectrum as the background under “Imports” (saved spectra and app recordings) or for a previous sample measurement. Only start a new background if the device is moved to a different place permanently; the analysis then collects for at least 6 hours before comparing again. Version {v}.",
      "dev.no_answer": "The device did not respond (is it connected?).",
      "dev.confirm_reset": "Start a new background? The current one is kept as the “previous background”.",
      "dev.confirm_restore": "Restore the previous background ({desc})?",
      "opt.auto": "Automatic", "opt.right": "Right", "opt.left": "Left",
      "rn.title": "Radon progeny", "rn.sub": "(last {h} h, relative to the background)", "rn.high": "elevated",
      "rn.rain": "probably washed out by rain", "rn.none": "No value yet – this needs at least 1 hour of data and a background.",
      "rn.note": "100 % corresponds to the average during the background measurement. The lines of Pb-214 and Bi-214 (295, 352, 609 and 1120 keV) are evaluated; the neighboring lines of the thorium series are separated out.",
      "rn.paused": "Paused while an artificial nuclide is detected.", "v.radon_title": "Radon progeny in this period (relative to the background)",
      "m.mass": "Mass (g)", "m.mass_ph": "e.g. 400", "m.geometry": "Calibration for Bq/kg", "m.geo_none": "none (no Bq/kg)",
      "m.calibrate": "Calibration measurement with potassium chloride", "m.k_pct": "Potassium content (%)",
      "m.cal_note": "Fill potassium chloride (KCl, sold as low-sodium salt or at the pharmacy) into the container you will later use for samples – same filling height, same position on the device. Pure KCl contains 52.4 % potassium; for salt mixtures, enter the potassium content stated on the package. Measuring time at least 1 hour.",
      "m.act_title": "Activity", "m.act_hint": "To get Bq/kg, choose a calibration and enter the mass of the sample.",
      "m.act_cs": "Radiocesium (Cs-134 + Cs-137)", "m.act_below_limit": "below the maximum level of {l} Bq/kg", "m.act_above_limit": "above the maximum level of {l} Bq/kg",
      "m.act_nd": "not detected (detection limit {v} Bq/kg)", "m.act_col_line": "Line", "m.act_col_value": "Bq/kg", "m.act_col_mda": "Detection limit",
      "m.act_below": "< {v}",
      "m.act_note": "Relative to {m} g fresh weight and the calibration {g}. Maximum levels under EU Regulation 2020/1158: 600 Bq/kg for food in general, 370 Bq/kg for milk and infant food. An estimate, not an official measurement.",
      "m.recalc": "Add or change mass and calibration", "m.recalc_btn": "Calculate",
      "m.cal_ok": "Calibration saved: detection efficiency {e} % at 1461 keV (± {s} %), potassium-40 in the calibration material {a} Bq.", "m.cal_failed": "Calibration failed: {r}",
      "m.geos": "Calibrations for Bq/kg", "m.geos_none": "No calibration yet. Start a calibration measurement with potassium chloride for this.",
      "m.geo_line": "{e} % at 1461 keV · {m} g KCl with {k} % potassium · {d}", "m.geo_confirm_delete": "Delete the calibration {name}?",
      "m.report": "Measurement report (PDF)", "m.report_saved": "Measurement report saved under Media › radiacode_analysis › reports.",
      "m.cal_tag": "Calibration",
      "x.export": "Export:", "cmp.label": "Compare with", "cmp.device": "Device spectrum", "cmp.background": "Background",
      "cmp.note": "Both spectra as counts per second – green: device spectrum, purple: {name}.", "chart.cps": "Counts/s",
      "dl.failed": "Download failed: {err}",
      "i.auto": "imported automatically", "i.folder": "Automatic import from {path}", "i.folder_last": "last checked {t}, {n} files imported since the last restart",
      "i.folder_off": "Automatic import from a folder: off. Turn it on under Settings → Devices & services → Radiacode Analysis → Configure.",
      "h.title": "Detector condition", "h.status": "Condition", "h.ok": "OK", "h.resolution": "Resolution degraded", "h.drift": "Energy scale deviates",
      "h.unknown": "No data yet", "h.res": "Resolution at 1461 keV", "h.ref_device": "reference {e} % (first values of this device)", "h.ref_model": "typical {e} % for this model", "h.dev": "Deviation from the energy correction",
      "h.coef": "Temperature dependence", "h.coef_val": "{v} % per °C", "h.coef_none": "needs at least 3 days of values and a temperature difference of 3 °C within 7 days",
      "m.report_media": "Save to media", "m.need_mass": "For Bq/kg, please also enter the mass of the sample.",
      "cmp.open": "Compare in the lab", "cmp.off": "nothing",
      "lab.readout_cmp": "{e} keV · {a} counts/s · comparison {b} counts/s", "m.act_col_nuc": "Nuclide",
      "m.cal_input": "For the calibration, please enter the mass and the potassium content (above 0 up to 100 %).",
      "m.mass_range": "The mass must be between 1 g and 100 kg.", "m.report_failed": "Could not save the measurement report: {err}",
      "i.folder_last_one": "last checked {t}, 1 file imported since the last restart",
      "i.folder_error": "Error during automatic import: {err}", "rn.updated": "as of {t}",
      "h.note": "From the K-40 peak of the last 6 hours, determined again every hour. The deviation compares the position of this peak with the energy correction from the total spectrum; positive values mean the device currently shows the energies slightly too low. The reference for the resolution is the median of the first 24 values of this device; “Resolution degraded” appears from 20 % above it. Until then, the typical value for this model applies, with a limit of 45 % above it. The temperature comes from the device.",
      "h.chart_dev": "Deviation from the energy correction (%), last 7 days", "h.chart_temp": "Device temperature (°C), last 7 days",
      "h.none": "No values yet – the first one follows after about 6 hours of connected measuring time.",
      "tab.karte": "Map",
      "ds.title": "Dose at this location",
      "ds.today": "Today",
      "ds.month": "This month",
      "ds.year": "This year",
      "ds.total": "total",
      "ds.excess": "above background",
      "ds.estimate": "Projected for the year",
      "ds.basis": "from {h} measuring hours of the last 30 days",
      "ds.baseline": "Usual value here: {v} µSv/h (median of the hourly means, 30 days)",
      "ds.baseline_none": "The usual value for “above background” is known after 24 measuring hours.",
      "ds.coverage": "{p} % of today recorded",
      "ds.snow": "Snow cover: the radiation from the ground is partly shielded.",
      "ds.snow_effect": "With snow, on average {v} % compared with times without snow (30 days).",
      "ds.none": "No values yet – they are built from the dose rate while the device is connected.",
      "ds.note": "Sum of the dose rate over the connected time, without sample measurements. “Above background” only counts, per day, what lies above the usual value of this location. Only the external radiation at the device is recorded; radon in the air we breathe and food come on top. The total natural radiation exposure in Germany averages about 2.1 mSv per year.",
      "rn.avg": "Averages",
      "rn.a24h": "24 h",
      "rn.a7d": "7 days",
      "rn.a30d": "30 days",
      "rn.a1y": "1 year",
      "rn.avg_note": "Relative to the current background; from hourly values, for the annual average from daily values.",
      "rn.profile": "Daily cycle (last 30 days)",
      "rn.profile_note": "Highest around {a}:00, lowest around {b}:00. At night, radon and its progeny collect near the ground in calm air (inversion); during the day, the air mixes them up again.",
      "rn.avg_none": "The averages appear after about 6 full measuring hours without a sample measurement.",
      "rn.profile_none": "The daily cycle appears once there are at least 3 values for every hour.",
      "rn.rain_effect": "After rain, on average {v} % compared with dry hours (30 days).",
      "bfs.title": "Comparison with the BfS measuring station",
      "bfs.station": "{name}, {d} km away",
      "bfs.value": "Station",
      "bfs.own": "Here (last hour)",
      "bfs.change": "{v} % against the usual value",
      "bfs.state.normal": "Normal – no noticeable increase.",
      "bfs.state.local": "Elevated only here – the cause is probably close to the device.",
      "bfs.state.regional": "Elevated here and at the station – probably a regional effect, such as rain.",
      "bfs.state.station": "Elevated only at the station – for example rain outdoors that hardly reaches indoors.",
      "bfs.state.none": "Values are still missing for the comparison (here: at least 24 measuring hours).",
      "bfs.ratio": "Ratio here to station (24 h): {v}",
      "bfs.end": "as of {t}",
      "bfs.stale": "The station's last value is older than 6 hours.",
      "bfs.error": "BfS data not available: {err}",
      "bfs.chart": "Station, last 7 days (µSv/h)",
      "bfs.note": "Data: {src}. “Elevated” means at least 15 % above the usual value. The station measures outdoors 1 m above the ground; indoor values often differ – the ratio shows by how much.",
      "dc.line": "Half-life {hl} · probably detectable until {t}",
      "dc.now": "Half-life {hl} · at the detection limit",
      "dc.note": "Decay forecast: estimate from half-life and significance; valid as long as the source stays in the same place.",
      "m.kind": "Sample type",
      "m.kind_food": "Food",
      "m.kind_material": "Building material or rock",
      "m.kind_other": "Other",
      "m.intake": "Consumption per week (g)",
      "m.intake_ph": "e.g. 200",
      "m.usage": "Use",
      "m.usage_bulk": "in bulk (concrete, masonry)",
      "m.usage_surface": "as a surface (tiles, slabs)",
      "m.intake_title": "Ingestion dose",
      "m.intake_val": "At {g} g per week: <b>{v} µSv</b> extra per year (± {s})",
      "m.intake_nd": "At {g} g per week: below {v} µSv per year (nothing detected)",
      "m.intake_note": "Dose coefficients for adults (Cs-137: 0.013 µSv/Bq); other values apply to children. Potassium-40 does not count because the body regulates its potassium content itself. For comparison: natural radiation exposure in Germany is about 2100 µSv per year.",
      "m.mat_title": "Building material assessment",
      "m.mat_index": "Index I = <b>{v}</b> ± {s}",
      "m.mat_index_max": "Index I: at most <b>{v}</b>",
      "m.mat_low": "up to {a}: below 0.3 mSv per year in addition",
      "m.mat_medium": "between {a} and {b}: 0.3 to 1 mSv per year in addition possible",
      "m.mat_high": "above {b}: more than 1 mSv per year possible – have it checked more closely",
      "m.mat_note": "Index according to Directive 2013/59/Euratom: I = Ra-226/300 + Th-232/200 + K-40/3000 (in Bq/kg); what was not detected counts with its detection limit. Fill the crushed sample into the calibrated container, seal it airtight and wait about 3 weeks so that the radon progeny build up. Measuring time several hours. An estimate, not an official measurement.",
      "k.r7d": "7 days",
      "k.r30d": "30 days",
      "k.r1y": "Year",
      "k.rall": "All",
      "k.color_abs": "Colors by µSv/h",
      "k.color_rel": "Colors relative to surroundings",
      "k.min": "only from µSv/h",
      "k.back": "Back to overview",
      "c.loading": "Loading …",
      "k.loading": "Loading map …",
      "k.none": "No tracks yet. Import a recording from the Radiacode app (.rctrk or GPX) – easiest via the share menu, see below.",
      "k.map_failed": "The map could not be loaded: {err}",
      "k.days": "Daily overview",
      "k.track": "track",
      "k.tracks": "tracks",
      "k.intensity": "Time by intensity",
      "k.hotspots": "Hotspots",
      "k.hot_empty": "No tracks in this period.",
      "k.hot_none": "No hotspots – nothing is clearly above the surroundings.",
      "k.hot_line": "{v} µSv/h · {r}× surroundings",
      "k.show": "Show",
      "k.km": "Distance",
      "k.dur": "Duration",
      "k.mean": "Mean",
      "k.max": "Maximum",
      "k.dose": "Dose on the way",
      "k.speed": "Speed (average)",
      "k.chart": "Dose rate along the track (µSv/h) – tap to show the spot on the map",
      "k.removed": "Cleaned: {g} GPS outliers, {s} stuck values",
      "k.lag": "Device delay compensated: {s} s",
      "k.lag_none": "Delay not determinable – this needs a hotspot that was passed from different directions.",
      "k.flight": "Flight",
      "k.delete_confirm": "Delete track {name}?",
      "k.grid_note": "Grid {m} m: mean per cell, paths walked several times are averaged. Hotspot means: at least 25 % above the surroundings and statistically confirmed (4 σ).",
      "k.track_note": "Points in recording order, color by dose rate. Red outline: hotspots.",
      "k.legend_rel": "Factor vs. surroundings",
      "k.popup": "{v} µSv/h on average · maximum {max} · {n} measuring points",
      "k.popup_pt": "{v} µSv/h · {t}",
      "k.in_period": "{n} tracks in this period", "k.in_period_one": "1 track in this period",
      "k.admin_only": "Only administrators can import tracks and see the upload address.",
      "k.import_title": "Import tracks",
      "k.import_pick": "Choose file",
      "k.hook": "Upload address",
      "k.hook_copy": "Copy",
      "k.hook_copied": "Address copied",
      "k.hook_renew": "Create new address",
      "k.hook_renew_confirm": "Create a new upload address? The previous one will stop working – shortcuts must be updated.",
      "k.hook_ext": "Also works on the go.",
      "k.hook_int": "Only reachable in the home network. For use on the go, set up an external address or Home Assistant Cloud in Home Assistant.",
      "k.hook_secret": "The address is secret: anyone who knows it can import files. Create a new one if needed.",
      "k.ios_title": "iPhone: set up a shortcut (once)",
      "k.ios_steps": "<ol><li>Open the <b>Shortcuts</b> app, create a new shortcut with <b>+</b> and name it “To Radiacode Analysis”.</li><li>Tap <b>ⓘ</b> and turn on <b>Show in Share Sheet</b>.</li><li>Add the action <b>Get Contents of URL</b>: paste the copied address, method <b>POST</b>, request body <b>Form</b>, one field of type <b>File</b> with the key <b>file</b> and the value <b>Shortcut Input</b>.</li><li>Add the action <b>Show Alert</b> and choose <b>Contents of URL</b> as its text – this shows the feedback after the import.</li><li>In the Radiacode app, open a track → <b>Share</b> → <b>To Radiacode Analysis</b>.</li></ol>",
      "k.android_title": "Android: set up the “HTTP Shortcuts” app (once)",
      "k.android_steps": "<ol><li>Install the free app <b>HTTP Shortcuts</b> (Google Play or F-Droid).</li><li>Create a new shortcut named “To Radiacode Analysis”, method <b>POST</b>, with the copied address as URL.</li><li>Under <b>Request Body / Parameters</b>, choose the type <b>Parameters (form-data)</b> and add a parameter of type <b>Single File</b> with the key <b>file</b>.</li><li>In the Radiacode app, share a track → <b>HTTP Shortcuts</b> (“Send to…”) → <b>To Radiacode Analysis</b>. The answer appears as a message.</li></ol><p>Alternatively: put the files into the folder for automatic import with Syncthing or similar.</p>",
      "k.privacy": "The tracks stay in Home Assistant. Only the map images are loaded from OpenStreetMap.",
      "k.open_map": "Show on the map",
      "k.dup": "already there", "k.points": "measuring points",
      "k.layer_osm": "Street map",
      "k.layer_dark": "Dark",
      "card.name": "Radiacode Analysis", "card.desc": "Nuclide identification, spectrum lab, measurements, spectrogram and imports",
    },
  };

  let LANG = "de";
  const setLang = (h) => {
    const l = String((h && (h.language || (h.locale && h.locale.language))) || (document.documentElement && document.documentElement.lang) || "en").toLowerCase();
    LANG = l.startsWith("de") ? "de" : "en";
    return LANG;
  };
  const LOC = () => (LANG === "de" ? "de-DE" : "en-US");
  const t = (k, p) => {
    let s = I18N[LANG][k];
    if (s == null) s = I18N.en[k] != null ? I18N.en[k] : k;
    return p ? s.replace(/\{(\w+)\}/g, (m, n) => (p[n] != null ? p[n] : m)) : s;
  };
  const tx = (v) => (v == null ? "" : typeof v === "object" && !Array.isArray(v) ? (v[LANG] != null ? v[LANG] : v.de || "") : String(v));
  const nm = (x) => (x ? (LANG === "en" && x.name_en ? x.name_en : x.name) : "");
  const quote = (s) => (LANG === "de" ? `„${s}“` : `“${s}”`);
  const lcFirst = (s) => (s && !/^.[A-Z0-9]/.test(s) ? s[0].toLowerCase() + s.slice(1) : s);
  const plain = (s) => String(s).replace(/<[^>]+>/g, "");

  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (m) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  const nf = (v, d = 0) => v == null || !Number.isFinite(+v) ? "–"
    : (+v).toLocaleString(LOC(), { minimumFractionDigits: d, maximumFractionDigits: d });
  const num = (st) => { const v = st ? Number(st.state) : NaN; return Number.isFinite(v) ? v : null; };
  const hms = (s) => {
    if (s == null || !Number.isFinite(s)) return "–";
    s = Math.max(0, Math.round(s));
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60;
    return h ? `${h} h ${String(m).padStart(2, "0")} min` : m ? `${m} min ${String(x).padStart(2, "0")} s` : `${x} s`;
  };
  const when = (iso) => {
    if (!iso) return "–";
    const d = new Date(iso);
    if (isNaN(d)) return esc(iso);
    const today = new Date().toDateString() === d.toDateString();
    return today ? d.toLocaleTimeString(LOC(), { hour: "2-digit", minute: "2-digit" })
      : d.toLocaleString(LOC(), { day: "2-digit", month: "2-digit", year: "2-digit", hour: "2-digit", minute: "2-digit" });
  };

  const span = (h) => {
    if (h == null || !Number.isFinite(+h)) return "–";
    if (h >= 48) { const v = Math.round(h / 24); return `${nf(v, 0)} ${t(v === 1 ? "u.day" : "u.days")}`; }
    if (h >= 1) return `${nf(h, 1)} ${t("u.hours")}`;
    const m = Math.round(h * 60);
    return `${nf(m, 0)} ${t(m === 1 ? "u.minute" : "u.minutes")}`;
  };
  const halfLife = (s) => {
    if (s == null) return t("hl.stable");
    const u = [[31557600e9, t("hl.gy")], [31557600e6, t("hl.my")], [31557600, t("hl.y")], [86400, t("hl.d")],
      [3600, t("hl.h")], [60, t("hl.min")], [1, t("hl.s")], [1e-3, "ms"], [1e-6, "µs"], [1e-9, "ns"], [1e-12, "ps"]];
    for (const [f, n] of u) if (s >= f * 0.9995) { const v = s / f; return `${nf(v, v >= 99.95 ? 0 : v >= 9.995 ? 1 : 2)} ${n}`; }
    if (!(s > 0)) return "–";
    let ex = Math.floor(Math.log10(s)), m = s / 10 ** ex;
    if (m >= 9.95) { m /= 10; ex += 1; }
    const sup = String(ex).replace(/[-0-9]/g, (c) => "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"["-0123456789".indexOf(c)]);
    return `${nf(m, 1)} · 10${sup} s`;
  };
  const niceStep = (span, n) => {
    const raw = span / Math.max(1, n), m = Math.pow(10, Math.floor(Math.log10(raw)));
    const f = raw / m;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * m;
  };
  const GROUP = { "natürlich": "nat", "künstlich": "art", "medizinisch": "med" };
  const grpLabel = (g) => (GROUP[g] ? t("grp." + g) : g || "");
  const pctN = (v) => (v < 1e-5 ? `< ${nf(0.001, 3)}` : nf(v * 100, v < 0.01 ? 3 : 2));
  const WCAT = { natural: "nat", medical: "med", fallout: "art", everyday: "evd", industry: "ind" };
  const LEXALIAS = [["cesium", "caesium"], ["jod", "iod"], ["wismut", "bismut"], ["kobalt", "cobalt"], ["zirkonium", "zirconium"], ["aluminum", "aluminium"]];
  const LEXCATS = ["natural", "medical", "fallout", "everyday", "industry"];
  const lexSym = (x) => (x && (x.parent || String(x.key || "").replace("-", ""))) || "";
  const lexTitle = (x) => tx(x && x.title) || (x && x.name) || "";
  const lexHead = (title, name) => (!name || title.includes(name) ? title : `${title} (${name})`);
  const fold = (v) => String(v || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[\s\-–]/g, "");
  const DECAY = (m) => (m === "ec" || m === "it" || m === "sf" ? t("mode." + m)
    : String(m || "").replace(/ec/g, "ε").replace(/b-/g, "β⁻").replace(/b\+/g, "β⁺").replace(/a/g, "α"));
  const ROLES = {
    dose_rate: ["sensor", "dose_rate"], count_rate: ["sensor", "count_rate"], dose: ["sensor", "accumulated_dose"],
    battery: ["sensor", "battery"], temperature: ["sensor", "temperature"], status: ["sensor", "monitoring_status"],
    rssi: ["sensor", "signal_strength"], hardness: ["sensor", "hardness"],
    alarm_dr: ["sensor", "dose_rate_alarm"], alarm_cr: ["sensor", "count_rate_alarm"], alarm_ds: ["sensor", "accumulated_dose_alarm"],
    sound: ["switch", "sound_on"], vibration: ["switch", "vibro_on"], display: ["switch", "display_on"], backlight: ["switch", "display_backlight_on"],
    brightness: ["number", "display_brightness"], dr_l1: ["number", "dr_alarm_level1"], dr_l2: ["number", "dr_alarm_level2"],
    cr_l1: ["number", "cr_alarm_level1"], cr_l2: ["number", "cr_alarm_level2"],
    ds_l1: ["number", "ds_alarm_level1"], ds_l2: ["number", "ds_alarm_level2"],
    direction: ["select", "display_direction"], off_time: ["select", "display_off_time"],
    reset_dose: ["button", "dose_reset"], reset_spectrum: ["button", "spectrum_reset"],
  };
  const OWN = { analysis: "sensor", live: "sensor", gain: "sensor", measurement: "sensor", background: "sensor",
    artificial: "binary_sensor", alarm: "binary_sensor", connection: "switch" };
  const STATUS = { live: "ok", cached: "ok", stale: "bad", reconnecting: "warn", waiting_for_advertisement: "warn",
    waiting_for_measurement: "warn", disabled: "off" };
  const TABS = ["live", "analyse", "labor", "messung", "verlauf", "karte", "importe", "datenbank", "geraet"];
  const KCOL = ["#4cd964", "#b4e35a", "#ffd24a", "#ff9f0a", "#ff453a", "#c49bff"];
  const KREL = [1.1, 1.3, 1.6, 2.5, 5];
  const C = { grid: "#24303a", axis: "#8b9aa6", spec: "#4cd964", fill: "rgba(76,217,100,.16)", cont: "#5aa9ff",
    bg: "#ffd24a", mark: "#ff9f0a", nat: "#4cd964", art: "#ff453a", med: "#c49bff", cross: "#e8eef2", dose: "#ffd24a" };

  const CMAP = [[12, 17, 21], [24, 48, 89], [31, 104, 145], [38, 163, 140], [126, 212, 87], [253, 231, 37], [255, 255, 255]];
  const cmap = (t) => {
    t = Math.max(0, Math.min(1, t)) * (CMAP.length - 1);
    const i = Math.min(CMAP.length - 2, Math.floor(t)), f = t - i, a = CMAP[i], b = CMAP[i + 1];
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
  };

  const DMAP = [[90, 160, 255], [30, 70, 140], [16, 22, 28], [16, 22, 28], [150, 110, 20], [255, 210, 74], [255, 255, 255]];
  const DIV = (t) => {
    t = Math.max(0, Math.min(1, t)) * (DMAP.length - 1);
    const i = Math.min(DMAP.length - 2, Math.floor(t)), f = t - i, a = DMAP[i], b = DMAP[i + 1];
    return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f];
  };

  function setupCanvas(cv, h) {
    const dpr = window.devicePixelRatio || 1, w = cv.clientWidth || 600;
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); cv.style.height = h + "px";
    const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
    return [g, w, h];
  }

  function drawSpectrum(cv, opts) {
    const [g, W, H] = setupCanvas(cv, opts.height || 300);
    const L = 54, R = 10, T = 10, B = 30, w = W - L - R, h = H - T - B;
    g.clearRect(0, 0, W, H);
    const x0 = opts.x0, x1 = opts.x1;
    let ymax = 0, ymin = Infinity;
    for (const s of opts.series) for (let i = 0; i < s.e.length; i++) {
      if (s.e[i] < x0 || s.e[i] > x1) continue;
      const v = s.y[i]; if (v > ymax) ymax = v; if (v > 0 && v < ymin) ymin = v;
    }
    if (!(ymax > 0)) ymax = 1;
    const log = !!opts.log;
    const lo = log ? Math.max(Math.min(ymin, ymax / 10), ymax * 1e-6) : 0;
    const Y = (v) => log ? T + h - (Math.log10(Math.max(v, lo)) - Math.log10(lo)) / (Math.log10(ymax * 1.6) - Math.log10(lo)) * h
      : T + h - v / (ymax * 1.08) * h;
    const X = (e) => L + (e - x0) / (x1 - x0) * w;
    g.font = "11px Roboto,system-ui,sans-serif"; g.fillStyle = C.axis; g.strokeStyle = C.grid; g.lineWidth = 1;

    const xs = niceStep(x1 - x0, Math.max(3, Math.floor(w / 80)));
    g.textAlign = "center";
    for (let e = Math.ceil(x0 / xs) * xs; e <= x1; e += xs) {
      const x = X(e); g.beginPath(); g.moveTo(x, T); g.lineTo(x, T + h); g.stroke();
      g.fillText(nf(e), x, H - 12);
    }
    g.fillText("keV", L + w - 12, H - 1);
    g.textAlign = "right";
    if (log) {
      const dec = Math.log10(ymax * 1.6) - Math.log10(lo);
      const mult = dec < 2.5 ? [1, 2, 5] : [1];
      const lbl = (v) => v >= 1e6 ? nf(v / 1e6) + " M" : v >= 1e3 ? nf(v / 1e3) + " k" : v >= 1 ? nf(v)
        : v >= 1e-5 ? nf(v, Math.min(6, Math.ceil(-Math.log10(v) - 1e-9))) : v.toExponential(0);
      for (let p = Math.floor(Math.log10(lo)); p <= Math.log10(ymax * 1.6); p++) {
        for (const k of mult) {
          const v = k * Math.pow(10, p);
          if (v < lo || v > ymax * 1.6) continue;
          const y = Y(v); g.beginPath(); g.moveTo(L, y); g.lineTo(L + w, y); g.stroke();
          g.fillText(lbl(v), L - 5, y + 4);
        }
      }
    } else {
      const ys = niceStep(ymax, 4);
      for (let v = 0; v <= ymax * 1.08; v += ys) {
        const y = Y(v); g.beginPath(); g.moveTo(L, y); g.lineTo(L + w, y); g.stroke();
        g.fillText(v >= 1e6 ? nf(v / 1e6, 1) + " M" : v >= 1e3 ? nf(v / 1e3, 1) + " k" : nf(v, v < 10 && v % 1 ? 2 : 0), L - 5, y + 4);
      }
    }
    if (opts.yLabel) { g.save(); g.translate(11, T + h / 2); g.rotate(-Math.PI / 2); g.textAlign = "center"; g.fillText(opts.yLabel, 0, 0); g.restore(); }

    g.save(); g.beginPath(); g.rect(L, T, w, h); g.clip();
    for (const s of opts.series) {
      g.beginPath(); let first = true;
      for (let i = 0; i < s.e.length; i++) {
        if (s.e[i] < x0 - 20 || s.e[i] > x1 + 20) continue;
        const x = X(s.e[i]), y = Y(Math.max(s.y[i], log ? lo : 0));
        if (first) { g.moveTo(x, y); first = false; } else g.lineTo(x, y);
      }
      if (s.fill) { g.lineTo(X(Math.min(x1, s.e[s.e.length - 1])), T + h); g.lineTo(X(Math.max(x0, s.e[0])), T + h); g.closePath(); g.fillStyle = s.fill; g.fill(); }
      if (s.fill) {
        g.beginPath(); first = true;
        for (let i = 0; i < s.e.length; i++) {
          if (s.e[i] < x0 - 20 || s.e[i] > x1 + 20) continue;
          const x = X(s.e[i]), y = Y(Math.max(s.y[i], log ? lo : 0));
          if (first) { g.moveTo(x, y); first = false; } else g.lineTo(x, y);
        }
      }
      g.strokeStyle = s.color; g.lineWidth = s.width || 1.4; g.setLineDash(s.dash || []); g.stroke(); g.setLineDash([]);
    }

    g.textAlign = "left";
    const rowEnd = [-1e9, -1e9, -1e9];
    for (const m of (opts.markers || []).slice().sort((a, b) => a.e - b.e)) {
      if (m.e < x0 || m.e > x1) continue;
      const x = X(m.e);
      g.strokeStyle = m.color || C.mark; g.globalAlpha = 0.75; g.setLineDash([3, 3]);
      g.beginPath(); g.moveTo(x, T); g.lineTo(x, T + h); g.stroke(); g.setLineDash([]); g.globalAlpha = 1;
      const tw = g.measureText(m.label).width || m.label.length * 6;
      const lx = Math.min(x + 3, L + w - tw - 2);
      const r = rowEnd.findIndex((end) => lx > end + 4);
      if (r < 0) continue;
      rowEnd[r] = lx + tw;
      g.fillStyle = m.color || C.mark; g.fillText(m.label, lx, T + 12 + r * 13);
    }
    g.restore();
    cv._map = { L, R, T, B, w, h, x0, x1, X, inv: (px) => x0 + (px - L) / w * (x1 - x0) };
  }

  function drawSeries(cv, pts, opts) {
    const [g, W, H] = setupCanvas(cv, opts.height || 160);
    const L = 54, R = 10, T = 10, B = 24, w = W - L - R, h = H - T - B;
    g.clearRect(0, 0, W, H);
    g.font = "11px Roboto,system-ui,sans-serif"; g.fillStyle = C.axis; g.strokeStyle = C.grid;
    const vals = pts.filter((p) => p[1] != null && Number.isFinite(p[1]));
    if (!vals.length) { g.textAlign = "center"; g.fillText(t("chart.no_values"), W / 2, H / 2); return; }
    const t0 = opts.t0, t1 = opts.t1 > opts.t0 ? opts.t1 : opts.t0 + 1;
    let ymin = 0, ymax = 0;
    if (opts.range) [ymin, ymax] = opts.range;
    else {
      for (const p of vals) ymax = Math.max(ymax, p[1]);
      if (opts.ref != null) ymax = Math.max(ymax, opts.ref);
      ymax = ymax * 1.15 || 1;
    }
    if (opts.l1) ymax = Math.max(ymax, Math.min(opts.l1 * 1.1, ymax * 3));
    const X = (tm) => L + (tm - t0) / (t1 - t0) * w, Y = (v) => T + h - Math.min(1, Math.max(0, (v - ymin) / (ymax - ymin))) * h;
    const ys = niceStep(ymax - ymin, 3); g.textAlign = "right";
    let yd = 0;
    while (yd < 4 && Math.abs(Math.round(ys * 10 ** yd) - ys * 10 ** yd) > 1e-6) yd++;
    for (let i = Math.ceil(ymin / ys - 1e-9); i * ys <= ymax + 1e-9; i++) {
      const v = Math.abs(i) < 1e-9 ? 0 : i * ys, y = Y(v);
      g.beginPath(); g.moveTo(L, y); g.lineTo(L + w, y); g.stroke(); g.fillText(nf(v, yd), L - 5, y + 4);
    }
    g.textAlign = "center";
    const span = t1 - t0, days = Math.round(span / 86400e3);
    const n = span > 2 * 86400e3 ? Math.max(2, Math.min(Math.floor(w / 60), days)) : Math.max(2, Math.floor(w / 90));
    for (let i = 0; i <= n; i++) {
      const tm = t0 + span * i / n, d = new Date(tm);
      g.fillText(span > 2 * 86400e3 ? d.toLocaleDateString(LOC(), { day: "2-digit", month: "2-digit" })
        : d.toLocaleTimeString(LOC(), { hour: "2-digit", minute: "2-digit" }), X(tm), H - 6);
    }
    if (opts.l1 && opts.l1 < ymax) { g.strokeStyle = "#ff9f0a"; g.setLineDash([5, 4]); g.beginPath(); g.moveTo(L, Y(opts.l1)); g.lineTo(L + w, Y(opts.l1)); g.stroke(); g.setLineDash([]); }
    if (opts.ref != null && opts.ref > ymin && opts.ref < ymax) { g.strokeStyle = C.axis; g.setLineDash([3, 4]); g.beginPath(); g.moveTo(L, Y(opts.ref)); g.lineTo(L + w, Y(opts.ref)); g.stroke(); g.setLineDash([]); }
    g.strokeStyle = opts.color || C.dose; g.lineWidth = 1.5; g.beginPath();
    let pen = false;
    for (const p of pts) {
      if (p[1] == null || !Number.isFinite(p[1])) { pen = false; continue; }
      if (pen) g.lineTo(X(p[0]), Y(p[1])); else { g.moveTo(X(p[0]), Y(p[1])); pen = true; }
    }
    if (vals.length === 1) { g.fillStyle = opts.color || C.dose; g.beginPath(); g.arc(X(vals[0][0]), Y(vals[0][1]), 2.5, 0, 2 * Math.PI); g.fill(); }
    g.stroke();
  }

  function drawSpectrogram(cv, d, opts) {
    const [g, W, H] = setupCanvas(cv, opts.height || 360);
    const L = 54, R = 10, T = 8, B = 30, w = W - L - R, h = H - T - B;
    g.clearRect(0, 0, W, H);
    g.font = "11px Roboto,system-ui,sans-serif"; g.fillStyle = C.axis; g.strokeStyle = C.grid;
    const rows = d.rows || [], E = d.energies || [];
    if (!rows.length || !E.length) { g.textAlign = "center"; g.fillText(t("sg.empty"), W / 2, H / 2); return; }
    const x0 = opts.x0, x1 = opts.x1;
    const cols = []; for (let i = 0; i < E.length; i++) if (E[i] >= x0 && E[i] <= x1) cols.push(i);

    const ref = d.ref && d.ref.length === E.length ? d.ref : null;
    const bw = E.length > 1 ? (E[E.length - 1] - E[0]) / (E.length - 1) : 10;
    const half = E.map((e) => Math.max(1, Math.round(0.6 * 0.084 * 662 * Math.sqrt(Math.max(e, 30) / 662) / bw)));
    const sm = (arr, c) => { let s = 0; for (let j = Math.max(0, c - half[c]); j <= Math.min(arr.length - 1, c + half[c]); j++) s += arr[j] || 0; return s; };
    const refTot = ref ? cols.reduce((a, c) => a + (ref[c] || 0), 0) : 0;
    const img = g.createImageData(Math.max(1, Math.round(w)), Math.max(1, Math.round(h)));
    const iw = img.width, ih = img.height;
    const colOf = new Array(iw);
    for (let px = 0; px < iw; px++) {
      const e = x0 + (px + 0.5) / iw * (x1 - x0);
      let k = 0; while (k < cols.length - 1 && E[cols[k + 1]] < e) k++;
      colOf[px] = cols[k];
    }
    const cache = new Map();
    for (let py = 0; py < ih; py++) {
      const ri = Math.max(0, rows.length - 1 - Math.floor(py / ih * rows.length));
      let line = cache.get(ri);
      if (!line) {
        const r = rows[ri], dt = (d.dt && d.dt[ri]) || 1;
        const rowTot = cols.reduce((a, cc) => a + (r[cc] || 0), 0);
        line = new Array(E.length);
        for (const c of cols) {
          if (opts.mode === "ratio" && ref && refTot > 0) {
            const o = sm(r, c) * dt, x = sm(ref, c) * (rowTot / refTot) * dt;
            const z = (o - x) / Math.sqrt(x + 1);
            const zz = Math.sign(z) * Math.max(0, Math.abs(z) - 2);
            line[c] = DIV(Math.max(-5, Math.min(5, zz)) / 10 + 0.5);
          } else {
            line[c] = cmap(Math.log10((r[c] || 0) + 1e-4) / 2 + 1);
          }
        }
        cache.set(ri, line);
      }
      for (let px = 0; px < iw; px++) {
        const [cr, cg, cb] = line[colOf[px]];
        const o = (py * iw + px) * 4; img.data[o] = cr; img.data[o + 1] = cg; img.data[o + 2] = cb; img.data[o + 3] = 255;
      }
    }
    const tmp = document.createElement("canvas"); tmp.width = iw; tmp.height = ih; tmp.getContext("2d").putImageData(img, 0, 0);
    g.imageSmoothingEnabled = false; g.drawImage(tmp, L, T, w, h);

    g.textAlign = "center"; g.fillStyle = C.axis;
    const xs = niceStep(x1 - x0, Math.max(3, Math.floor(w / 80)));
    for (let e = Math.ceil(x0 / xs) * xs; e <= x1; e += xs) { const x = L + (e - x0) / (x1 - x0) * w; g.fillText(nf(e), x, H - 12); }
    g.fillText("keV", L + w - 12, H - 1);
    g.textAlign = "right";
    const ts = d.t || [];
    for (let i = 0; i <= 4; i++) {
      const ri = Math.round((rows.length - 1) * (1 - i / 4)), y = T + h * i / 4;
      const tt = ts[ri] ? new Date(ts[ri]) : null;
      if (tt) g.fillText(opts.hours > 48 ? tt.toLocaleDateString(LOC(), { day: "2-digit", month: "2-digit" }) + " " + tt.toLocaleTimeString(LOC(), { hour: "2-digit" })
        : tt.toLocaleTimeString(LOC(), { hour: "2-digit", minute: "2-digit" }), L - 4, Math.min(H - B, y + 10));
    }

    if (d.meas && d.meas.some(Boolean)) {
      g.fillStyle = "rgba(255,159,10,.85)";
      d.meas.forEach((m, i) => { if (m) { const y = T + h * (1 - (i + 1) / rows.length); g.fillRect(L - 3, y, 3, Math.max(1, h / rows.length)); } });
    }
    cv._map = { L, T, w, h, x0, x1, rows: rows.length, inv: (px) => x0 + (px - L) / w * (x1 - x0) };
  }

  function drawTrack(cv, pts) {
    const [g, W, H] = setupCanvas(cv, 320);
    g.clearRect(0, 0, W, H);
    const ok = pts.filter((p) => p.lat != null && p.lon != null);
    if (ok.length < 2) return;
    let a = Infinity, b = -Infinity, c = Infinity, d = -Infinity;
    for (const p of ok) { a = Math.min(a, p.lat); b = Math.max(b, p.lat); c = Math.min(c, p.lon); d = Math.max(d, p.lon); }
    const k = Math.cos((a + b) / 2 * Math.PI / 180), pad = 16;
    const sx = (W - 2 * pad) / Math.max((d - c) * k, 1e-9), sy = (H - 2 * pad) / Math.max(b - a, 1e-9), s = Math.min(sx, sy);
    const X = (p) => pad + ((p.lon - c) * k) * s + (W - 2 * pad - (d - c) * k * s) / 2;
    const Y = (p) => H - pad - (p.lat - a) * s - (H - 2 * pad - (b - a) * s) / 2;
    const doses = ok.map((p) => p.dose).filter((v) => v != null);
    const lo = Math.min(...doses), hi = Math.max(...doses);
    g.lineWidth = 4; g.lineCap = "round";
    for (let i = 1; i < ok.length; i++) {
      const v = ok[i].dose == null ? lo : ok[i].dose, [r, gg, bb] = cmap(0.3 + 0.7 * (hi > lo ? (v - lo) / (hi - lo) : 0));
      g.strokeStyle = `rgb(${r | 0},${gg | 0},${bb | 0})`;
      g.beginPath(); g.moveTo(X(ok[i - 1]), Y(ok[i - 1])); g.lineTo(X(ok[i]), Y(ok[i])); g.stroke();
    }
    const mx = ok.reduce((m, p) => (p.dose ?? -1) > (m.dose ?? -1) ? p : m, ok[0]);
    g.fillStyle = "#ff453a"; g.beginPath(); g.arc(X(mx), Y(mx), 6, 0, 7); g.fill();
    g.fillStyle = "#e8eef2"; g.beginPath(); g.arc(X(ok[0]), Y(ok[0]), 4, 0, 7); g.fill();
  }

  const CSS = `
  :host{display:block;--bg:#0c1115;--panel:#141b21;--panel2:#1a232b;--line:#24303a;--tx:#e8eef2;--mut:#8b9aa6;
    --green:#4cd964;--yellow:#ffd24a;--l1:#ff9f0a;--l2:#ff453a;--blue:#5aa9ff;--violet:#c49bff}
  *{box-sizing:border-box}
  .wrap{background:var(--bg);color:var(--tx);padding:14px;border-radius:var(--ha-card-border-radius,12px);min-height:calc(100vh - var(--header-height, 56px));
    font-family:Roboto,system-ui,-apple-system,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums}
  .in{max-width:1240px;margin:0 auto}
  button,select,input{font:inherit;color:inherit}
  button{cursor:pointer;touch-action:manipulation}
  :focus-visible{outline:2px solid var(--blue);outline-offset:2px}
  h2{font-size:19px;font-weight:600;margin:0}
  h3{font-size:15px;font-weight:600;margin:0 0 8px}
  .hd{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:10px}
  .hd .id{flex:1 1 160px;min-width:0}
  .sub{font-size:13px;color:var(--mut)}
  .chips{display:flex;gap:14px;font-size:13px;color:var(--mut);flex-wrap:wrap;align-items:center}
  .chips b{color:var(--tx);font-weight:500}
  .dot{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--mut);margin-right:6px}
  .dot.ok{background:var(--green)}.dot.warn{background:var(--l1)}.dot.bad{background:var(--l2)}
  .tabs{display:flex;border-bottom:1px solid var(--line);margin-bottom:12px;overflow-x:auto;scrollbar-width:none}
  .tabs button{flex:1 0 auto;background:none;border:0;border-bottom:3px solid transparent;color:var(--mut);
    padding:12px 12px;font-size:14px;font-weight:500;min-height:46px;white-space:nowrap}
  .tabs button[aria-selected=true]{color:var(--tx);border-color:var(--green)}
  .banner{border-radius:10px;padding:11px 14px;margin-bottom:12px;font-weight:600;display:flex;gap:10px;align-items:center}
  .banner.art{background:var(--l2);color:#fff}.banner.l1{background:var(--l1);color:#160b00}.banner.info{background:var(--panel2);color:var(--tx);font-weight:400}
  .grid{display:grid;gap:12px;grid-template-columns:1fr}
  .g2{display:grid;gap:12px;grid-template-columns:1fr}
  .p{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px;min-width:0}
  .big{font-size:40px;font-weight:600;line-height:1.05}
  .big small{font-size:15px;color:var(--mut);font-weight:400;margin-left:6px}
  .kv{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 16px}
  .kv .k{font-size:12.5px;color:var(--mut)}.kv .v{font-size:17px;font-weight:600}
  .seg{display:flex;gap:6px;flex-wrap:wrap}
  .btn,.seg button{background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:9px 13px;font-size:14px;min-height:42px;white-space:nowrap}
  .seg button[aria-pressed=true]{background:#1f3a29;border-color:var(--green)}
  .btn.pri{background:#2c9c45;border-color:#2c9c45;color:#fff;font-weight:600}
  .btn.warn{background:var(--l2);border-color:var(--l2);color:#fff}
  .btn:disabled{opacity:.45;cursor:default}
  .bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px}
  .bar .sp{flex:1}
  canvas{display:block;width:100%;touch-action:pan-y}
  .note{color:var(--mut);font-size:13px;line-height:1.5;margin:8px 0 0}
  .empty{padding:26px 16px;text-align:center;color:var(--mut);line-height:1.6}
  .nuc{border:1px solid var(--line);border-left:4px solid var(--green);border-radius:8px;padding:10px 12px;margin-bottom:8px;background:var(--panel2)}
  .nuc.art{border-left-color:var(--l2)}.nuc.med{border-left-color:var(--violet)}
  .nuc .t{display:flex;justify-content:space-between;gap:10px;align-items:baseline;flex-wrap:wrap}
  .nuc .t b{font-size:16px}
  .tag{display:inline-block;font-size:12px;border-radius:20px;padding:2px 9px;border:1px solid var(--line);color:var(--mut);margin-left:6px}
  .tag.nat{color:var(--green);border-color:#2a5a37}.tag.art{color:#ff8a80;border-color:#6b2a26}.tag.med{color:var(--violet);border-color:#4b3a6b}
  .tag.sure{color:#fff;background:#2c6e3e;border-color:#2c6e3e}
  .tag.evd{color:var(--yellow);border-color:#6b5a1f}.tag.ind{color:var(--blue);border-color:#264a6b}
  .lines{font-size:13px;color:var(--mut);margin-top:4px;line-height:1.5}
  .lines .ok{color:var(--tx)}.lines .miss{color:#ff8a80;text-decoration:line-through}
  details{margin-top:8px}
  summary{cursor:pointer;color:var(--mut);font-size:13.5px;padding:6px 0}
  table{border-collapse:collapse;width:100%;font-size:13.5px}
  th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);vertical-align:top}
  th{color:var(--mut);font-weight:500;font-size:12.5px}
  td.r,th.r{text-align:right}td.r{white-space:nowrap}
  tr.click{cursor:pointer}tr.click:hover td{background:var(--panel2)}
  input[type=text],input[type=search],input[type=number],select{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:9px 10px;font-size:16px;min-width:0}
  .row{display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:50px;border-bottom:1px solid var(--line)}
  .row:last-child{border:0}.row .l small{display:block;color:var(--mut);font-size:12.5px;margin-top:2px}
  .sw{width:52px;height:30px;border-radius:15px;border:1px solid var(--line);background:#2b363f;position:relative;flex:none;padding:0}
  .sw::after{content:"";position:absolute;width:22px;height:22px;border-radius:50%;background:#cdd6dc;top:3px;left:4px;transition:left .15s}
  .sw[aria-checked=true]{background:#2c9c45}.sw[aria-checked=true]::after{left:25px;background:#fff}
  .connwrap{display:flex;flex-direction:column;align-items:flex-end;gap:4px;max-width:100%}
  .via{font-size:12px;color:var(--mut);text-align:right;max-width:260px;overflow-wrap:anywhere}
  .conn{display:flex;align-items:center;gap:10px;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:6px 10px 6px 12px}
  .prog{height:8px;border-radius:4px;background:var(--panel2);overflow:hidden;margin:8px 0}
  .prog div{height:100%;background:var(--green)}
  .drop{border:2px dashed var(--line);border-radius:10px;padding:22px;text-align:center;color:var(--mut)}
  .drop.on{border-color:var(--green);color:var(--tx)}
  .readout{font-size:13px;color:var(--mut);min-height:18px;margin-top:4px}
  .hint{font-size:12.5px;color:var(--mut)}
  .err{color:#ff8a80;font-size:13.5px;margin-top:6px}
  .chk{display:flex;align-items:center;gap:10px;margin-top:12px;font-size:14px;cursor:pointer}
  .chk input{width:20px;height:20px;margin:0;accent-color:#2c9c45}
  .fields{display:flex;gap:12px;flex-wrap:wrap;margin-top:10px}
  .fields label{display:flex;flex-direction:column;gap:4px;font-size:12.5px;color:var(--mut);flex:1 1 180px;min-width:0}
  .fields label input,.fields label select{color:var(--tx)}
  .btn.sm{padding:6px 10px;min-height:34px;font-size:13px}
  .act{margin-top:10px}.act .cs{font-size:15px;margin:4px 0 8px}
  .v.wv{color:var(--l1)}.tag.warn{color:#160b00;background:var(--l1);border-color:var(--l1)}
  .rn{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}.rn .n{font-size:28px;font-weight:600}
  .toast{background:#16301f;border:1px solid #2c9c45;color:var(--tx);border-radius:10px;padding:9px 12px;margin:0 0 10px;font-size:13.5px}
  .lib{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:8px}
  .lib button{text-align:left;background:var(--panel2);border:1px solid var(--line);border-left:4px solid var(--green);border-radius:8px;padding:8px 10px}
  .lib button.art{border-left-color:var(--l2)}.lib button.med{border-left-color:var(--violet)}
  .lib button.evd{border-left-color:var(--yellow)}.lib button.ind{border-left-color:var(--blue)}
  .wiki{margin:12px 0 4px;font-size:14px;line-height:1.55}
  .wiki .lead{font-size:15px;margin:8px 0 0}
  .wiki h4{margin:14px 0 4px;font-size:14px;font-weight:600}
  .wiki p{margin:0}
  .wiki ul{margin:4px 0 0;padding-left:18px;font-size:13px}
  .wiki a{color:var(--blue);overflow-wrap:anywhere}
  :host{scroll-margin-top:calc(var(--header-height, 56px) + env(safe-area-inset-top, 0px))}
  #mdetail,#idetail,#dbdetail{scroll-margin-top:calc(var(--header-height, 56px) + env(safe-area-inset-top, 0px) + 8px)}
  .lexlink{display:inline-block;background:none;border:0;padding:6px 0 2px;color:var(--blue);font-size:13.5px;text-align:left}
  .lib button small{display:block;color:var(--mut);font-size:12px;margin-top:2px}
  .map{position:relative;z-index:0;isolation:isolate;height:460px;border-radius:8px;overflow:hidden;background:#0f1418;border:1px solid var(--line)}
  .map .leaflet-container{background:#0f1418}
  .map .kdark{filter:invert(1) hue-rotate(180deg) brightness(.9) contrast(.9) saturate(.6)}
  .legend{display:flex;gap:10px;flex-wrap:wrap;font-size:12.5px;color:var(--mut);margin-top:8px;align-items:center}
  .legend i{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:4px;vertical-align:-1px}
  .cls{display:flex;height:10px;border-radius:5px;overflow:hidden;background:var(--panel2);min-width:80px}
  .cls span{display:block;height:100%}
  .day{border-bottom:1px solid var(--line);padding:8px 0}
  .day .dh{display:flex;justify-content:space-between;gap:8px;align-items:center;cursor:pointer;flex-wrap:wrap}
  .trk{display:flex;justify-content:space-between;gap:8px;padding:7px 8px;margin-top:6px;border-radius:8px;background:var(--panel2);cursor:pointer;flex-wrap:wrap}
  .trk.sel{outline:2px solid var(--green)}
  .url{font-family:ui-monospace,monospace;font-size:12.5px;word-break:break-all;background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:8px 10px}
  .steps ol{margin:6px 0 0;padding-left:20px;line-height:1.55;font-size:13.5px}
  .steps p{margin:6px 0 0;font-size:13.5px;line-height:1.55}
  .prof{display:flex;align-items:flex-end;gap:2px;height:46px;margin-top:6px}
  .prof span{flex:1;background:#2f5f8f;border-radius:2px 2px 0 0;min-height:2px}
  .prof span.pk{background:var(--blue)}
  .avg{display:flex;gap:14px;flex-wrap:wrap;font-size:13.5px;margin-top:8px}
  .avg b{font-size:15px}
  .leaflet-popup-content{color:#111;font-size:13px}
  @media(max-width:600px){.map{height:360px}}
  @media(min-width:900px){
    .g2{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
    .g21{grid-template-columns:minmax(0,1.6fr) minmax(0,1fr)}
    .kv{grid-template-columns:repeat(4,minmax(0,1fr))}
  }
  @media(prefers-reduced-motion:reduce){.sw::after{transition:none}}
  `;

  class RadiacodeAnalyseCard extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.addEventListener("click", (e) => {
        const b = e.target && e.target.closest ? e.target.closest("[data-lex]") : null;
        if (b) { e.preventDefault(); this._dbOpen(b.dataset.lex); }
      });
      this._tab = "live";
      this._st = null; this._spec = null; this._sg = null; this._lib = null;
      this._view = { log: true, x0: 20, x1: 3000, hours: 24, sgMode: "ratio", range: 6 * 3600, sel: null };
      this._busy = false; this._err = null; this._lookup = null; this._dbItem = null; this._dbList = null;
      this._imp = null; this._meas = null; this._hist = null; this._built = false;
    }
    setConfig(c) { this._cfg = c || {}; if (c && TABS.includes(c.tab)) this._tab = c.tab; }
    static getStubConfig() { return {}; }
    getCardSize() { return 16; }
    getGridOptions() { return { columns: "full", rows: "auto" }; }

    set hass(h) {
      const first = !this._hass;
      this._hass = h;
      const prev = this._lang;
      this._lang = setLang(h);
      if (first) { this._init(); return; }
      if (prev && prev !== this._lang) { this._built = false; this._render(); return; }
      this._liveTick();
    }

    connectedCallback() { if (this._hass && !this._unsub) this._subscribe(); }
    disconnectedCallback() { if (this._unsub) { this._unsub.then((u) => u && u()).catch(() => {}); this._unsub = null; } }

    async _init() {
      this._render();
      await this._load();
      this._subscribe();
    }

    _msg(type, extra) {
      const m = { type: `${D}/${type}`, lang: LANG, ...(extra || {}) };
      if (this._cfg && this._cfg.entry_id) m.entry_id = this._cfg.entry_id;
      return this._hass.callWS(m);
    }

    _subscribe() {
      if (!this._hass || this._unsub) return;
      const m = { type: `${D}/subscribe` };
      if (this._cfg && this._cfg.entry_id) m.entry_id = this._cfg.entry_id;
      this._unsub = this._hass.connection.subscribeMessage(() => this._debouncedLoad(), m).catch((e) => { this._err = e.message; this._unsub = null; });
    }

    _debouncedLoad() { clearTimeout(this._dl); this._dl = setTimeout(() => this._load(), 400); }

    async _load() {
      try {
        this._st = await this._msg("state");
        this._err = null;
      } catch (e) { this._err = e.message || String(e); this._st = null; }
      if (this._tab === "labor" || this._tab === "messung") await this._loadSpectrum();
      if (this._tab === "verlauf") await this._loadSpectrogram();
      if (this._tab === "karte") await this._loadTracks();
      if (this._typing()) { this._deferRender(); return; }
      this._render();
    }

    _typing() {
      const a = this.shadowRoot.activeElement;
      return !!a && (a.tagName === "TEXTAREA" || a.tagName === "SELECT" || (a.tagName === "INPUT" && /^(text|number|search)$/.test(a.type)));
    }

    _deferRender() {
      if (this._deferred) return;
      this._deferred = true;
      const again = () => setTimeout(() => {
        if (this._typing()) { this.shadowRoot.addEventListener("focusout", again, { once: true }); return; }
        this._deferred = false; this._render();
      }, 250);
      this.shadowRoot.addEventListener("focusout", again, { once: true });
    }
    async _loadSpectrum() { try { this._spec = await this._msg("spectrum"); } catch (e) { this._spec = null; } }
    async _loadSpectrogram() { try { this._sg = await this._msg("spectrogram", { hours: this._view.hours }); } catch (e) { this._sg = { error: e.message }; } }

    _ents() {
      const h = this._hass, out = { rc: {}, own: {} };
      if (!h || !h.entities) return out;
      const dev = this._st && this._st.device_id;
      for (const e of Object.values(h.entities)) {
        if (e.platform !== D || (dev && e.device_id !== dev)) continue;
        const tk = e.translation_key;
        for (const [role, [dom, key]] of Object.entries(ROLES))
          if (tk === key && e.entity_id.startsWith(dom + ".") && !out.rc[role]) out.rc[role] = e.entity_id;
        for (const [key, dom] of Object.entries(OWN))
          if (tk === key && e.entity_id.startsWith(dom + ".") && !out.own[key]) out.own[key] = e.entity_id;
      }
      return out;
    }
    _s(id) { return id ? this._hass.states[id] : null; }

    _liveTick() {
      if (!this._built) return;
      const now = Date.now();
      if (this._lastTick && now - this._lastTick < 1000) return;
      this._lastTick = now;
      const hd = this.shadowRoot.getElementById("hd");
      if (hd) hd.innerHTML = this._header();
      this._wireHeader();
      const ban = this.shadowRoot.getElementById("ban");
      if (ban) { const b = this._banners(); if (ban.innerHTML !== b) ban.innerHTML = b; }
      if (this._tab === "live") {
        const lv = this.shadowRoot.getElementById("livevals");
        if (lv) lv.innerHTML = this._liveValues();

        const c = this._s(this._ents().own.connection), cs = c ? c.state : null;
        const lb = this.shadowRoot.getElementById("livebody");
        if (lb && this._st && cs !== this._connState) lb.innerHTML = this._liveBody(this._st, this._st.live || {});
      }
      if (this._tab === "geraet") {
        const el = this.shadowRoot.getElementById("devrows");
        if (el && !el.contains(this.shadowRoot.activeElement)) { el.innerHTML = this._deviceRows(); this._wireDevice(); }
      }
    }

    _render() {
      const root = this.shadowRoot;
      if (!this._built) {
        root.innerHTML = `<style>${CSS}</style><div class="wrap"><div class="in"><div id="hd" class="hd"></div><div id="ban"></div><div id="toast"></div>
          <div class="tabs" role="tablist">${TABS.map((k) => `<button role="tab" data-tab="${k}">${t("tab." + k)}</button>`).join("")}</div>
          <div id="body"></div></div></div>`;
        root.querySelectorAll("[data-tab]").forEach((b) => b.addEventListener("click", () => this._setTab(b.dataset.tab)));
        this._built = true;
      }
      root.querySelectorAll("[data-tab]").forEach((b) => b.setAttribute("aria-selected", b.dataset.tab === this._tab));
      root.getElementById("hd").innerHTML = this._header();
      this._wireHeader();
      root.getElementById("ban").innerHTML = this._banners();
      const body = root.getElementById("body");
      if (!this._st) {
        body.innerHTML = `<div class="p empty">${this._err ? t("root.no_answer", { err: `<b>${esc(this._err)}</b>` })
          : t("root.loading")}</div>`;
        return;
      }
      const fn = { live: this._tLive, analyse: this._tAnalyse, labor: this._tLabor, messung: this._tMessung, verlauf: this._tVerlauf,
        karte: this._tKarte, importe: this._tImporte, datenbank: this._tDatenbank, geraet: this._tGeraet }[this._tab] || this._tLive;
      if (this._tab !== "karte") this._dropMap();
      fn.call(this, body);
    }

    async _setTab(tab) {
      this._tab = tab; this._render();
      if (tab === "labor" || tab === "messung") {
        await this._loadSpectrum();
        if (tab === "labor" && this._view.cmp) await this._loadCmp();
        this._render();
      }
      if (tab === "verlauf" && !this._sg) { await this._loadSpectrogram(); this._render(); }
      if (tab === "karte") { await this._loadTracks(); this._render(); }
      if (tab === "datenbank" && (!this._wiki || !this._lib)) { await this._loadWiki(); this._render(); }
    }

    _header() {
      const st = this._st || {}, E = this._ents(), s = (r) => this._s(E.rc[r]);
      const status = s("status"), code = status && status.state;
      const scls = STATUS[code] || "warn", stxt = STATUS[code] ? t("st." + code) : t(status ? "st.other" : "st.none");
      const conn = this._s(E.own.connection);
      const on = conn ? conn.state === "on" : true;
      const dr = num(s("dose_rate")), bat = num(s("battery"));
      const via = on && status && status.attributes && status.attributes.ble_connected !== false ? status.attributes.active_connection_via : null;
      return `<div class="id"><h2>${esc(st.device || "Radiacode")}</h2>
          <div class="chips"><span><span class="dot ${on ? scls : "off"}"></span>${on ? esc(stxt) : t("hd.disconnected")}</span>
          ${dr != null && on ? `<span><b>${nf(dr, dr < 1 ? 3 : 2)}</b> µSv/h</span>` : ""}
          ${bat != null && on ? `<span>${t("hd.battery")} <b>${nf(bat)} %</b></span>` : ""}
          ${st.serial ? `<span>${esc(st.serial)}</span>` : ""}</div></div>
        ${conn ? `<div class="connwrap"><div class="conn"><span class="sub">Bluetooth</span><button class="sw" id="connsw" role="switch" aria-checked="${on}"
          aria-label="${t("hd.conn_label")}"></button></div>${via ? `<div class="via">${t("hd.via", { n: esc(via) })}</div>` : ""}</div>` : ""}`;
    }
    _wireHeader() {
      const b = this.shadowRoot.getElementById("connsw");
      if (!b || b._w) return; b._w = true;
      b.addEventListener("click", async () => {
        const E = this._ents(), on = b.getAttribute("aria-checked") === "true";
        b.disabled = true;
        try { await this._hass.callService("switch", on ? "turn_off" : "turn_on", { entity_id: E.own.connection }); }
        catch (e) { alert(t("hd.switch_failed", { err: e.message || e })); }
        b.disabled = false;
      });
    }

    _banners() {
      const st = this._st, E = this._ents(), out = [];
      if (!st) return "";
      const a = st.artificial || {};
      const art = this._s(E.own.artificial);
      const ms = st.measurement && st.measurement.result;
      const msNames = ms ? (ms.nuclides || []).filter((n) => n.group !== "natürlich" && n.level === "sicher").map(nm) : [];
      if (a.on || msNames.length || (art && art.state === "on")) {
        const names = [...new Set([...(a.names || []).map(tx), ...msNames])];
        const src = a.on ? esc(tx(a.source)) : msNames.length ? quote(esc(tx(st.measurement.name))) : "";
        const head = names.length ? t("ban.artificial", { names: esc(names.join(", ")) }) : t("ban.artificial_none");
        out.push(`<div class="banner art">${head}<span class="sp"></span><span class="sub" style="color:#fff">${src}</span></div>`);
      }
      const al = this._s(E.own.alarm);
      if (al && al.state === "on") {
        const what = (al.attributes.alarms || []).map((x) => {
          const kind = ["accumulated_dose", "dose_rate", "count_rate"].includes(x.kind) ? x.kind : null;
          const lvl = (String(x.state).match(/^l(\d)$/) || [])[1];
          return `${kind ? t("alarm." + kind) : ""} ${lvl ? t("alarm.level", { n: lvl }) : ""}`.trim();
        }).filter(Boolean);
        out.push(`<div class="banner l1">${t("ban.alarm", { what: esc(what.join(", ")) })}</div>`);
      }
      if (st.last_error) out.push(`<div class="banner info">${esc(tx(st.last_error))}${st.last_error_at ? ` – ${when(st.last_error_at)}` : ""}</div>`);
      return out.join("");
    }

    _liveValues() {
      const E = this._ents(), s = (r) => this._s(E.rc[r]);
      const dr = num(s("dose_rate")), cr = num(s("count_rate")), dose = num(s("dose")), temp = num(s("temperature"));
      const st = this._st || {};
      return `<div class="big">${nf(dr, dr != null && dr < 1 ? 3 : 2)}<small>µSv/h</small></div>
        <div class="kv" style="margin-top:12px">
          <div><div class="k">${t("live.count_rate")}</div><div class="v">${nf(cr, 1)} cps</div></div>
          <div><div class="k">${t("live.dose")}</div><div class="v">${nf(dose, dose != null && dose < 10 ? 3 : 1)} µSv</div></div>
          <div><div class="k">${t("live.temperature")}</div><div class="v">${nf(temp, 1)} °C</div></div>
          <div><div class="k">${t("live.spectrum_from")}</div><div class="v">${when(st.spectrum_updated)}</div></div>
        </div>`;
    }

    _bgDesc(bg) {
      if (!bg) return t("bg.none");
      const src = bg.source;
      if (src && bg.mode === "fixed") return t("bg.fixed", { name: quote(esc(tx(src.name))), h: span(bg.hours) });
      if (src) return t("bg.continued", { name: quote(esc(tx(src.name))), h: span(bg.hours) });
      return t("bg.auto", { h: span(bg.hours), since: when(bg.since) });
    }

    _short(key) {
      const e = (this._lib || []).find((x) => x.key === key);
      if (e) return LANG === "en" ? e.short_en || e.short || key : e.short || key;
      return String(key).replace(/-Reihe$/, "").replace(/^Uran ohne Folgeprodukte$/, LANG === "en" ? "Uranium" : "Uran")
        .replace(/^Radon-Folgeprodukte$/, "Radon").replace(/^Annihilation$/, "511 keV");
    }

    _isActiveBg(kind, id, item, part) {
      const s = (this._st.background || {}).source;
      return !!s && s.kind === kind && s.id === id && (s.item || 0) === (item || 0) && (s.part || "spectrum") === (part || "spectrum");
    }

    _bgButton(attrs, durS, label) {
      const short = !(durS >= 3600);
      return `<button class="btn" data-bgset ${attrs} ${short ? "disabled" : ""}>${label || t("bg.use")}</button>${short ? `<span class="hint"> ${t("bg.too_short")}</span>` : ""}`;
    }

    _wireBgButtons(root) {
      root.querySelectorAll("[data-bgset]").forEach((b) => b.addEventListener("click", () => {
        const host = b.closest(".bgwrap"), box = host && host.querySelector(".bgch");
        if (!box) return;
        if (box.innerHTML) { box.innerHTML = ""; return; }
        const payload = { source: b.dataset.src, ref_id: b.dataset.id, item: +(b.dataset.item || 0), part: b.dataset.part || "spectrum" };
        box.innerHTML = `<div class="nuc" style="margin-top:8px"><div class="t"><b>${t("bg.choose_title")}</b></div>
          <div class="lines">${t("bg.choose_fixed")}<br>${t("bg.choose_continue")}<br>${t("bg.choose_keep")}</div>
          <div class="bar" style="margin-top:8px"><button class="btn pri" data-mode="fixed">${t("bg.btn_fixed")}</button>
          <button class="btn" data-mode="continue">${t("bg.btn_continue")}</button><button class="btn" data-cancel>${t("btn.cancel")}</button></div>
          <div class="bgres"></div></div>`;
        box.querySelector("[data-cancel]").addEventListener("click", () => { box.innerHTML = ""; });
        box.querySelectorAll("[data-mode]").forEach((mb) => mb.addEventListener("click", async () => {
          box.querySelectorAll("button").forEach((x) => { x.disabled = true; });
          try {
            const r = await this._msg("background_set", { ...payload, mode: mb.dataset.mode });
            await this._load();
            this._toast(t("bg.toast", { desc: this._bgDesc(r.background) }) + ((r.notes || []).length ? " · " + r.notes.map((x) => esc(tx(x))).join(" · ") : ""));
          } catch (e) {
            const res = box.querySelector(".bgres"); if (res) res.innerHTML = `<div class="err">${esc(e.message)}</div>`;
            box.querySelectorAll("button").forEach((x) => { x.disabled = false; });
          }
        }));
      }));
    }

    async _download(path, params) {
      const q = new URLSearchParams({ lang: LANG });
      for (const [k, val] of Object.entries(params || {})) if (val != null && val !== "") q.set(k, String(val));
      if (this._cfg && this._cfg.entry_id) q.set("entry_id", this._cfg.entry_id);
      const r = await this._hass.fetchWithAuth(`/api/${D}/${path}?${q.toString()}`);
      if (!r.ok) {
        let m = r.statusText || String(r.status);
        try { const j = await r.json(); if (j && j.message) m = j.message; } catch (e) { m = r.statusText || String(r.status); }
        throw new Error(m);
      }
      const blob = await r.blob();
      const cd = r.headers.get("Content-Disposition") || "";
      const f = cd.match(/filename\*=UTF-8''([^;]+)/i), g = cd.match(/filename="([^"]+)"/i);
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = f ? decodeURIComponent(f[1]) : g ? g[1] : "radiacode"; a.rel = "noopener";
      document.body.appendChild(a); a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 30000);
    }

    _wireDl(root) {
      root.querySelectorAll("[data-dl]").forEach((b) => b.addEventListener("click", async (ev) => {
        ev.stopPropagation(); b.disabled = true;
        try { await this._download(b.dataset.dl, JSON.parse(b.dataset.q || "{}")); }
        catch (e) { this._toast(`<span class="err">${t("dl.failed", { err: esc(e.message) })}</span>`); }
        b.disabled = false;
      }));
    }

    _exportBar(q, extra) {
      const j = (fmt) => esc(JSON.stringify({ ...q, format: fmt }));
      return `<div class="bar" style="margin-top:8px"><span class="hint">${t("x.export")}</span>
        <button class="btn sm" data-dl="export" data-q="${j("n42")}">N42</button><button class="btn sm" data-dl="export" data-q="${j("csv")}">CSV</button>${extra || ""}</div>`;
    }

    _kindFields(pre, kind, intake, usage) {
      return `<div class="fields"><label>${t("m.kind")}<select id="${pre}kind">${["food", "material", "other"].map((k) =>
          `<option value="${k}" ${k === kind ? "selected" : ""}>${t("m.kind_" + k)}</option>`).join("")}</select></label>
        ${kind === "food" ? `<label>${t("m.intake")}<input type="number" id="${pre}intake" min="0" max="100000" step="any" inputmode="decimal" placeholder="${t("m.intake_ph")}" value="${esc(intake ?? "")}"></label>` : ""}
        ${kind === "material" ? `<label>${t("m.usage")}<select id="${pre}usage">${["bulk", "surface"].map((k) =>
          `<option value="${k}" ${k === usage ? "selected" : ""}>${t("m.usage_" + k)}</option>`).join("")}</select></label>` : ""}</div>
        ${kind === "material" ? `<p class="note">${t("m.mat_note")}</p>` : ""}`;
    }

    _materialBlock(act) {
      const m = act.material;
      if (!m) return "";
      const bq = (v) => nf(v, Math.abs(v) < 10 ? 1 : 0);
      const extra = (act.items || []).filter((it) => it.key !== "K-40" && it.detected);
      const [a, b] = m.limits;
      const idx = m.upper_bound ? t("m.mat_index_max", { v: nf(m.index, 2) }) : t("m.mat_index", { v: nf(m.index, 2), s: nf(m.index_sigma, 2) });
      return `<div class="act"><h3>${t("m.mat_title")}</h3>
        <div class="cs">${idx} – <span class="${m.level === "high" ? "err" : ""}">${t("m.mat_" + m.level, { a: nf(a, 1), b: nf(b, 0) })}</span>
          <div class="hint">${t("m.usage")}: ${t("m.usage_" + m.usage)}</div></div>
        <table><tr><th>${t("m.act_col_nuc")}</th><th class="r">${t("m.act_col_value")}</th><th class="r">${t("m.act_col_mda")}</th></tr>
        ${m.items.concat(extra).map((it) => `<tr><td>${esc(tx(it.name) || it.key)}</td>
          <td class="r">${it.detected ? `${bq(it.bq_kg)} ± ${bq(it.sigma)}` : t("m.act_below", { v: bq(it.mda) })}</td><td class="r">${bq(it.mda)}</td></tr>`).join("")}</table>
        <p class="note">${t("m.mat_note")}</p></div>`;
    }

    _intakeBlock(act) {
      const it = act.intake;
      if (!it) return "";
      const g = nf(it.g_week, it.g_week % 1 ? 1 : 0), v = (x) => nf(x, x < 10 ? 2 : 1);
      const up = (it.items || []).filter((x) => !x.detected && (x.key === "Cs-137" || x.key === "Cs-134")).reduce((a, x) => a + (x.below || 0), 0);
      return `<div class="act"><h3>${t("m.intake_title")}</h3><div class="cs">${it.detected ? t("m.intake_val", { g, v: v(it.usv), s: v(it.sigma) })
        : t("m.intake_nd", { g, v: v(up) })}</div><p class="note">${t("m.intake_note")}</p></div>`;
    }

    _activityBlock(act) {
      if (act && act.kind === "material" && act.material) return this._materialBlock(act);
      return this._activityBlockFood(act) + (act ? this._intakeBlock(act) : "");
    }

    _activityBlockFood(act) {
      if (!act || !(act.items || []).length) return "";
      const bq = (v) => nf(v, Math.abs(v) < 10 ? 1 : 0);
      const lim = (act.limits && act.limits.general) || 600;
      const cs = act.radiocesium_detected
        ? `${t("m.act_cs")}: <b>${bq(act.radiocesium)} ± ${bq(act.radiocesium_sigma)} Bq/kg</b> – ${t(act.radiocesium > lim ? "m.act_above_limit" : "m.act_below_limit", { l: nf(lim, 0) })}`
        : `${t("m.act_cs")}: ${t("m.act_nd", { v: bq(act.radiocesium_mda) })}`;
      const mass = act.mass_g;
      return `<div class="act"><h3>${t("m.act_title")}</h3><div class="cs">${cs}</div>
        <table><tr><th>${t("m.act_col_nuc")}</th><th class="r">${t("m.act_col_line")}</th><th class="r">${t("m.act_col_value")}</th><th class="r">${t("m.act_col_mda")}</th></tr>
        ${act.items.map((it) => `<tr><td>${esc(tx(it.name) || it.key)}</td><td class="r">${nf(it.line, 1)} keV</td>
          <td class="r">${it.detected ? `${bq(it.bq_kg)} ± ${bq(it.sigma)}` : t("m.act_below", { v: bq(it.mda) })}</td><td class="r">${bq(it.mda)}</td></tr>`).join("")}</table>
        <p class="note">${t("m.act_note", { m: nf(mass, mass % 1 ? 1 : 0), g: quote(esc(tx(act.geometry))) })}</p></div>`;
    }

    _radonBox() {
      const st = this._st || {}, r = st.radon, h = st.radon_high || {};
      const hh = r ? Math.round(r.hours * 10) / 10 : 0;
      let out = `<h3 style="margin-top:16px">${t("rn.title")}${r ? ` <span class="sub">${t("rn.sub", { h: nf(hh, Number.isInteger(hh) ? 0 : 1) })}</span>` : ""}</h3>`;
      if (!r) return out + `<p class="note">${t("rn.none")}</p>`;
      out += `<div class="rn"><span class="n">${nf(r.index, 0)} %</span><span class="hint">± ${nf(r.sigma, 0)} %</span>
        ${h.on ? `<span class="tag warn">${t("rn.high")}</span>` : ""}<span class="hint">· ${t("rn.updated", { t: when(r.updated) })}</span></div>`;
      if (h.on && h.after_rain) out += `<p class="note">${t("rn.rain")}</p>`;
      if ((st.artificial || {}).on) out += `<p class="note">${t("rn.paused")}</p>`;
      return out + `<p class="note">${t("rn.note")}</p>`;
    }

    _radonStats() {
      const rs = (this._st || {}).radon_stats || {}, av = rs.averages || {};
      const keys = ["24h", "7d", "30d", "1y"];
      let out = "";
      if (keys.some((k) => av[k])) {
        out += `<div class="avg"><span class="hint">${t("rn.avg")}:</span>${keys.map((k) => `<span>${t("rn.a" + k)} <b>${av[k] ? nf(av[k].index, 0) + " %" : "–"}</b></span>`).join("")}</div>
          <p class="note">${t("rn.avg_note")}</p>`;
      } else out += `<p class="note">${t("rn.avg_none")}</p>`;
      const pr = rs.profile;
      if (pr && pr.values) {
        const mx = Math.max(...pr.values, 1);
        out += `<h3 style="margin-top:12px">${t("rn.profile")}</h3><div class="prof">${pr.values.map((v, i) =>
          `<span class="${i === pr.peak_hour ? "pk" : ""}" style="height:${Math.max(4, v / mx * 100)}%" title="${i}:00 · ${nf(v, 0)} %"></span>`).join("")}</div>
          <div class="legend" style="justify-content:space-between"><span>0</span><span>6</span><span>12</span><span>18</span><span>23</span></div>
          <p class="note">${t("rn.profile_note", { a: pr.peak_hour, b: pr.low_hour })}</p>`;
      } else if ((rs.hours || 0) > 0) out += `<p class="note">${t("rn.profile_none")}</p>`;
      if (rs.rain_effect != null) out += `<p class="note">${t("rn.rain_effect", { v: (rs.rain_effect > 0 ? "+" : "") + nf(rs.rain_effect, 0) })}</p>`;
      return out;
    }

    _dosePanel() {
      const d = (this._st || {}).dose || {};
      const day = d.day || {}, mon = d.month || {}, yr = d.year || {}, est = d.estimate || {};
      const v = (x) => (x == null ? "–" : nf(x, x < 10 ? 2 : x < 100 ? 1 : 0));
      if (day.dose == null && !(mon.days || yr.days)) return `<div class="p"><h3>${t("ds.title")}</h3><div class="empty">${t("ds.none")}</div><p class="note">${t("ds.note")}</p></div>`;
      const cell = (lbl, p) => `<div><div class="k">${lbl}</div><div class="v">${v(p.dose)} µSv</div>
        <div class="hint">${t("ds.excess")}: ${v(p.excess)} µSv</div></div>`;
      return `<div class="p"><h3>${t("ds.title")}</h3>
        <div class="kv">${cell(t("ds.today"), day)}${cell(t("ds.month"), mon)}${cell(t("ds.year"), yr)}
          <div><div class="k">${t("ds.estimate")}</div><div class="v">${est.msv_year != null ? nf(est.msv_year, 2) + " mSv/a" : "–"}</div>
          <div class="hint">${t("ds.basis", { h: nf(est.basis_hours || 0, 0) })}</div></div></div>
        <p class="note">${d.baseline != null ? t("ds.baseline", { v: nf(d.baseline, 3) }) : t("ds.baseline_none")}
          · ${t("ds.coverage", { p: nf((day.coverage || 0) * 100, 0) })}</p>
        ${d.snow ? `<p class="note">❄ ${t("ds.snow")}</p>` : ""}
        ${d.snow_effect != null ? `<p class="note">${t("ds.snow_effect", { v: (d.snow_effect > 0 ? "+" : "") + nf(d.snow_effect, 0) })}</p>` : ""}
        <p class="note">${t("ds.note")}</p></div>`;
    }

    _bfsPanel() {
      const b = (this._st || {}).bfs;
      if (!b) return "";
      const src = `<a style="color:var(--blue)" href="${esc(b.source_url)}" target="_blank" rel="noopener">${esc(b.attribution)}</a>`;
      if (!b.name) return `<div class="p" style="grid-column:1/-1"><h3>${t("bfs.title")}</h3>
        ${b.error ? `<div class="err">${t("bfs.error", { err: esc(tx(b.error)) })}</div>` : `<div class="empty">${t("c.loading")}</div>`}
        <p class="note">${t("bfs.note", { src })}</p></div>`;
      const ch = (x) => (x == null ? "" : `<div class="hint">${t("bfs.change", { v: (x > 0 ? "+" : "") + nf(x, 0) })}</div>`);
      const state = b.state ? t("bfs.state." + b.state) : t("bfs.state.none");
      return `<div class="p" style="grid-column:1/-1"><h3>${t("bfs.title")} <span class="sub">${t("bfs.station", { name: esc(b.name), d: nf(b.distance_km, 1) })}</span></h3>
        <div class="kv"><div><div class="k">${t("bfs.value")}</div><div class="v">${nf(b.value, 3)} µSv/h</div>${ch(b.station_change)}</div>
          <div><div class="k">${t("bfs.own")}</div><div class="v">${nf(b.own_rate, 3)} µSv/h</div>${ch(b.own_change)}</div>
          <div style="grid-column:span 2"><div class="k">${t("bfs.end", { t: when(b.end) })}</div><div class="v${b.state === "local" || b.state === "regional" ? " wv" : ""}" style="font-size:15px">${state}</div>
          ${b.ratio != null ? `<div class="hint">${t("bfs.ratio", { v: nf(b.ratio, 2) })}</div>` : ""}</div></div>
        ${b.stale ? `<p class="note">${t("bfs.stale")}</p>` : ""}${b.error ? `<div class="err">${t("bfs.error", { err: esc(tx(b.error)) })}</div>` : ""}
        ${(b.series || []).length ? `<h3 style="margin-top:12px">${t("bfs.chart")}</h3><canvas id="bfsc"></canvas>` : ""}
        <p class="note">${t("bfs.note", { src })}</p></div>`;
    }

    _healthPanel() {
      const h = (this._st || {}).health || {}, pts = h.points || [], s = h.status || "unknown";
      const sign = (v, d) => (v > 0 ? "+" : "") + nf(v, d);
      return `<div class="p" style="margin-top:12px"><h3>${t("h.title")}</h3>
        <div class="kv"><div><div class="k">${t("h.status")}</div><div class="v${s === "resolution" || s === "drift" ? " wv" : ""}">${t("h." + s)}</div></div>
          <div><div class="k">${t("h.res")}</div><div class="v">${h.resolution != null ? nf(h.resolution, 1) + " %" : "–"}</div>
            ${h.reference != null ? `<div class="hint">${t(h.reference_kind === "device" ? "h.ref_device" : "h.ref_model", { e: nf(h.reference, 1) })}</div>` : ""}</div>
          <div><div class="k">${t("h.dev")}</div><div class="v">${h.drift != null ? sign(h.drift, 2) + " %" : "–"}</div></div>
          <div><div class="k">${t("h.coef")}</div><div class="v">${h.temp_coef != null ? t("h.coef_val", { v: `${sign(h.temp_coef, 3)} ± ${nf(h.temp_coef_sigma, 3)}` }) : "–"}</div>
            ${h.temp_coef == null && pts.length ? `<div class="hint">${t("h.coef_none")}</div>` : ""}</div></div>
        ${pts.length ? `<h3 style="margin-top:14px">${t("h.chart_dev")}</h3><canvas id="hdev"></canvas>
          ${pts.some((p) => p[3] != null) ? `<h3 style="margin-top:12px">${t("h.chart_temp")}</h3><canvas id="htemp"></canvas>` : ""}`
          : `<div class="empty">${t("h.none")}</div>`}
        <p class="note">${t("h.note")}</p></div>`;
    }

    _drawHealth(root) {
      const pts = ((this._st || {}).health || {}).points || [];
      if (!pts.length) return;
      const t1 = Date.now(), t0 = t1 - 7 * 86400e3;
      const gaps = (arr) => arr.flatMap((p, i) => (i && p[0] - arr[i - 1][0] > 2.5 * 3600e3 ? [[p[0] - 1, null], p] : [p]));
      const dv = gaps(pts.map((p) => [p[0] * 1000, p[1]]));
      const lim = Math.max(1, ...pts.map((p) => Math.abs(p[1]))) * 1.25;
      const c1 = root.querySelector("#hdev");
      if (c1) drawSeries(c1, dv, { t0, t1, color: C.cont, height: 130, range: [-lim, lim], ref: 0 });
      const tp = pts.filter((p) => p[3] != null).map((p) => [p[0] * 1000, p[3]]);
      const c2 = root.querySelector("#htemp");
      if (c2 && tp.length) {
        const lo = Math.min(...tp.map((p) => p[1])), hi = Math.max(...tp.map((p) => p[1]));
        drawSeries(c2, gaps(tp), { t0, t1, color: C.dose, height: 120, range: [Math.floor(lo - 1), Math.ceil(hi + 1)] });
      }
    }

    _cmpOptions() {
      const st = this._st || {}, out = [];
      if (st.background && st.background.hours > 0) out.push({ key: "background", label: t("cmp.background"), q: { source: "background" } });
      for (const m of st.measurements || []) if (!m.error) out.push({ key: "m:" + m.id, label: tx(m.name), q: { source: "measurement", ref_id: m.id } });
      const ci = this._view.cmpImp;
      if (ci) out.push(ci);
      return out;
    }

    async _loadCmp() {
      const o = this._cmpOptions().find((x) => x.key === this._view.cmp);
      if (!o) { this._cmp = null; return; }
      try { this._cmp = { key: o.key, data: await this._msg("spectrum_get", o.q) }; }
      catch (e) { this._cmp = { key: o.key, error: e.message }; }
    }

    _compareIn(key, label, q) {
      if (q.source === "import") this._view.cmpImp = { key, label, q };
      this._view.cmp = key; this._cmp = null;
      this._setTab("labor");
      if (this.scrollIntoView) this.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    _toast(text) {
      const box = this.shadowRoot.getElementById("toast");
      if (!box) return;
      const d = document.createElement("div");
      d.className = "toast"; d.innerHTML = text;
      box.appendChild(d); setTimeout(() => d.remove(), 9000);
    }

    _liveBody(st, lv) {
      const conn = this._s(this._ents().own.connection);
      this._connState = conn ? conn.state : null;
      const bgH = st.background ? st.background.hours : 0;
      if (conn && conn.state === "off") {
        return `<div class="empty">${t("live.disconnected", { t: when(st.spectrum_updated) })}</div>
          <p class="note">${t("live.disconnected_note")}</p>`;
      }
      if (!st.live) return `<div class="empty">${t("live.first")}</div>`;
      if (lv.ok === false && lv.waiting_for_background) {
        const need = (st.background && st.background.min_hours) || 6, rest = Math.max(0, need - bgH);
        const needTxt = Number.isInteger(need) ? `${nf(need, 0)} ${t(need === 1 ? "u.hour" : "u.hours")}` : span(need);
        return `<div class="empty">${t("live.collecting", { have: span(bgH), need: needTxt, rest: span(rest) })}</div>`;
      }
      const stand = lv.updated && lv.window_s ? `<p class="note">${t("live.stand", { t: when(lv.updated), m: nf(lv.window_s / 60, 0) })}</p>` : "";
      return (lv.ok === false ? `<div class="empty">${esc(tx(lv.summary))}</div>` : this._nuclideBlock(lv, true)) + stand;
    }

    _tLive(body) {
      const st = this._st, lv = st.live || {}, lt = st.longterm || {};
      const ranges = [[3600, t("r.1h")], [6 * 3600, t("r.6h")], [86400, t("r.24h")], [7 * 86400, t("r.7d")]];
      body.innerHTML = `<div class="grid g2">
        <div class="p"><h3>${t("live.now")}</h3><div id="livevals">${this._liveValues()}</div><div id="radon">${this._radonBox()}</div></div>
        <div class="p"><h3>${t("live.title")} <span class="sub">${t("live.window", { n: esc(st.live_window_min) })}</span></h3>
          <div id="livebody">${this._liveBody(st, lv)}</div>
          <p class="note">${st.background ? t("live.bg_collected", { h: span(st.background.hours) }) : t("live.bg_collecting")}
          · ${t("live.total", { s: esc(tx(lt.summary) || "–") })}</p></div>
        <div class="p" style="grid-column:1/-1"><div class="bar"><h3 style="margin:0">${t("live.dose_rate")}</h3><span class="sp"></span>
          <div class="seg">${ranges.map(([r, l]) => `<button data-range="${r}" aria-pressed="${this._view.range === r}">${l}</button>`).join("")}</div></div>
          <canvas id="dose"></canvas></div>
        ${this._dosePanel()}<div class="p"><h3>${t("rn.title")} – ${t("rn.avg")}</h3>${this._radonStats()}</div>
        ${this._bfsPanel()}</div>`;
      body.querySelectorAll("[data-range]").forEach((b) => b.addEventListener("click", () => { this._view.range = +b.dataset.range; this._hist = null; this._render(); }));
      this._drawDose();
      const bc = body.querySelector("#bfsc"), bs = ((this._st || {}).bfs || {}).series || [];
      if (bc && bs.length) {
        const vs = bs.map((p) => p[1]), lo = Math.min(...vs), hi = Math.max(...vs), pad = Math.max((hi - lo) * 0.3, hi * 0.05);
        drawSeries(bc, bs.map((p) => [p[0] * 1000, p[1]]), { t0: bs[0][0] * 1000, t1: bs[bs.length - 1][0] * 1000, color: C.cont, height: 130,
          ref: this._st.bfs.median_7d, range: [Math.max(0, lo - pad), hi + pad] });
      }
    }

    async _drawDose() {
      const E = this._ents(), id = E.rc.dose_rate, cv = this.shadowRoot.getElementById("dose");
      if (!cv || !id) return;
      const t1 = Date.now(), t0 = t1 - this._view.range * 1000;
      const key = `${id}|${this._view.range}`;
      if (!this._hist || this._hist.key !== key || t1 - this._hist.at > 60000) {
        try {
          const r = await this._hass.callWS({ type: "history/history_during_period", start_time: new Date(t0).toISOString(),
            end_time: new Date(t1).toISOString(), entity_ids: [id], minimal_response: true, no_attributes: true });
          const raw = (r[id] || []).map((x) => [((x.lu || x.lc) * 1000) || Date.parse(x.last_updated || x.last_changed), Number(x.s ?? x.state)])
            .filter((p) => Number.isFinite(p[1]));
          this._hist = { key, at: t1, pts: raw };
        } catch (e) { this._hist = { key, at: t1, pts: [] }; }
      }
      const l1 = num(this._s(E.rc.dr_l1));
      const c2 = this.shadowRoot.getElementById("dose");
      if (c2) drawSeries(c2, this._hist.pts, { t0, t1, l1, height: 190 });
    }

    _nuclideBlock(res, compact) {
      if (!res || !res.ok) return `<div class="empty">${esc((res && tx(res.summary)) || t("nb.none"))}</div>`;
      const n = res.nuclides || [];
      let h = `<div style="font-size:17px;font-weight:600;margin-bottom:8px">${esc(tx(res.summary))}</div>`;
      for (const x of n) {
        const gc = GROUP[x.group] || "nat";
        const src = LANG === "en" && x.src_en ? lcFirst(x.src_en) : x.src;
        h += `<div class="nuc ${gc}"><div class="t"><b>${esc(nm(x))}</b><span>
          <span class="tag ${gc}">${esc(grpLabel(x.group))}</span><span class="tag ${x.level === "sicher" ? "sure" : ""}">${esc(x.level ? t("lvl." + x.level) : "")}</span>
          ${x.fit_sigma != null ? `<span class="tag">${nf(x.fit_sigma, 1)} σ</span>` : ""}</span></div>
          ${x.also && x.also.length ? `<div class="lines">${t("nb.also", { list: esc(x.also.map(tx).join(", ")) })}</div>` : ""}
          ${compact ? "" : `<div class="lines">${t("nb.lines", { lines: (x.lines_expected || x.lines_found || []).map((e) =>
            `<span class="${(x.lines_missing || []).includes(e) ? "miss" : "ok"}">${nf(e, 1)}</span>`).join(" · ") })}
            ${src ? `<br>${t("nb.typical", { src: esc(src) })}` : ""}</div>`}
          ${this._decayLine(res, x)}
          ${!compact && lexSym(x) ? `<button class="lexlink" data-lex="${esc(lexSym(x))}">${t("lx.open")}</button>` : ""}</div>`;
      }
      if ((res.decay || []).length) h += `<p class="note">${t("dc.note")}</p>`;
      if (!compact && res.notes && res.notes.length) h += `<p class="note">${res.notes.map((x) => esc(tx(x))).join("<br>")}</p>`;
      return h;
    }

    _decayLine(res, x) {
      const d = (res.decay || []).find((y) => y.key === x.key);
      if (!d) return "";
      const hl = halfLife(d.half_life_s);
      return `<div class="lines">⏳ ${d.seconds > 0 ? t("dc.line", { hl, t: when(d.until) }) : t("dc.now", { hl })}</div>`;
    }

    _tAnalyse(body) {
      const st = this._st, lt = st.longterm || {}, cal = st.calibration || {};
      const rej = lt.rejected || [];
      body.innerHTML = `<div class="grid g2 g21">
        <div class="p"><h3>${t("an.total")} <span class="sub">${t("an.total_sub", { h: span(lt.basis_hours), n: nf(lt.total_counts, 0) })}</span></h3>
          ${this._nuclideBlock(lt, false)}
          <details><summary>${t("an.why_not", { n: nf(rej.length, 0) })}</summary>
            <table><tr><th>${t("an.nuclide")}</th><th>${t("an.reason")}</th></tr>${rej.map((r) => `<tr><td>${esc(nm(r))}</td><td>${esc(tx(r.reason))}</td></tr>`).join("")}</table></details></div>
        <div class="p"><h3>${t("an.peaks")}</h3>
          <table><tr><th class="r">keV</th><th class="r">${t("an.sig")}</th><th class="r">cps</th><th>${t("an.assign")}</th></tr>
          ${(lt.peaks || []).map((p) => `<tr class="click" data-e="${p.energy}"><td class="r">${nf(p.energy, 1)}</td><td class="r">${nf(p.sig, 1)} σ</td>
            <td class="r">${nf(p.cps, 3)}</td><td>${(p.assigned || []).length ? esc(p.assigned.map(tx).join(", "))
              : `<span class="hint">${esc(tx(p.note || p.artifact))}</span>`}</td></tr>`).join("")}</table>
          <p class="note">${t("an.tap_peak")}</p>
          <div id="lk"></div>
          <h3 style="margin-top:14px">${t("an.scale")}</h3>
          <div class="kv"><div><div class="k">${t("an.correction")}</div><div class="v">${cal.gain ? nf((cal.gain - 1) * 100, 2) + " %" : "–"}</div></div>
            <div><div class="k">${t("an.low")}</div><div class="v">${cal.low ? nf((cal.low - 1) * 100, 2) + " %" : "–"}</div></div>
            <div><div class="k">${t("an.determined")}</div><div class="v">${when(cal.updated)}</div></div>
            <div><div class="k">${t("an.source")}</div><div class="v">${t("an.source_val")}</div></div></div>
          <p class="note">${t("an.scale_note")}</p></div></div>`;
      body.querySelectorAll("tr[data-e]").forEach((tr) => tr.addEventListener("click", () => this._doLookup(+tr.dataset.e, body.querySelector("#lk"))));
    }

    async _doLookup(e, el) {
      if (!el) return;
      el.innerHTML = `<p class="note">${t("lk.searching", { e: nf(e, 1) })}</p>`;
      try {
        const r = await this._msg("lookup", { energy: e });

        const res = this._st && this._st.longterm || {};
        const known = new Set((res.nuclides || []).flatMap((n) => [n.name, ...(n.also || []).map((a) => (a && a.de) || a)]));
        const isKnown = (l) => !!l.library && known.has(l.library.de || l.library);
        r.lines.sort((a, b) => (isKnown(b) ? 1 : 0) - (isKnown(a) ? 1 : 0));
        el.innerHTML = `<h3 style="margin-top:10px">${t("lk.title", { e: nf(e, 1), w: nf(r.window, 0) })}</h3>
          <table><tr><th>${t("an.nuclide")}</th><th class="r">${t("lk.line")}</th><th class="r">${t("lk.intensity")}</th><th>${t("lk.half_life")}</th></tr>
          ${r.lines.slice(0, 25).map((l) => `<tr class="click" data-sym="${esc(l.symbol)}"><td>${esc(l.name)}${l.annihilation ? " (β⁺)" : ""}
            ${l.library && tx(l.library) !== l.name ? `<br><span class="hint">${esc(tx(l.library))}${isKnown(l) ? " · " + t("lk.found") : ""}</span>` : ""}</td><td class="r">${nf(l.energy, 1)}</td>
            <td class="r">${pctN(l.intensity)} %</td><td>${halfLife(l.half_life)}</td></tr>`).join("")}</table>`;
        el.querySelectorAll("tr[data-sym]").forEach((tr) => tr.addEventListener("click", () => { this._dbOpen(tr.dataset.sym); }));
      } catch (err) { el.innerHTML = `<div class="err">${esc(err.message)}</div>`; }
    }

    _tLabor(body) {
      const sp = this._spec, v = this._view, lt = this._st.longterm || {};
      if (!sp) { body.innerHTML = `<div class="p empty">${t("lab.no_spectrum")}</div>`; return; }
      const presets = [[20, 3000, t("lab.all")], [20, 400, "20–400"], [300, 1000, "300–1000"], [900, 3000, "900–3000"]];
      const cmpOpts = this._cmpOptions();
      if (v.cmp && !cmpOpts.some((o) => o.key === v.cmp)) { v.cmp = ""; this._cmp = null; }
      const cmp = v.cmp && this._cmp && this._cmp.key === v.cmp && this._cmp.data ? this._cmp.data : null;
      body.innerHTML = `<div class="p">
        <div class="bar"><div class="seg">${presets.map(([a, b, l]) => `<button data-x="${a},${b}" aria-pressed="${v.x0 === a && v.x1 === b}">${l}</button>`).join("")}</div>
          <span class="sp"></span>
          <div class="seg"><button id="log" aria-pressed="${v.log}">${t("lab.log")}</button>
            <button id="sh-c" aria-pressed="${v.showCont !== false}">${t("lab.cont")}</button>
            <button id="sh-n" aria-pressed="${v.showNuc !== false}">${t("lab.nuc")}</button></div></div>
        <div class="bar"><label class="hint" for="cmp">${t("cmp.label")}</label><select id="cmp" style="flex:0 1 320px"><option value="">${t("cmp.off")}</option>
          ${cmpOpts.map((o) => `<option value="${esc(o.key)}" ${o.key === v.cmp ? "selected" : ""}>${esc(o.label)}</option>`).join("")}</select></div>
        ${this._cmp && this._cmp.error && v.cmp ? `<div class="err">${esc(this._cmp.error)}</div>` : ""}
        <canvas id="spec"></canvas><div class="readout" id="ro">${t("lab.help")}</div>
        <p class="note">${t("lab.info", { h: span(sp.duration / 3600), n: nf(sp.counts.reduce((a, b) => a + b, 0)), t: when(sp.updated) })}${sp.gain ? t("lab.corrected", { x: nf((sp.gain - 1) * 100, 2) }) : ""}${cmp ? `<br>${t("cmp.note", { name: quote(esc(tx(cmp.name))) })}` : ""}</p>
        <div class="bar"><button class="btn" id="spsave">${t("lab.save")}</button><span class="hint" id="spsaveres"></span></div>
        ${this._exportBar({ source: "device" })}</div>
        <div class="grid g2" style="margin-top:12px"><div class="p" id="lk"><h3>${t("lab.find")}</h3><p class="note">${t("lab.find_note")}</p>
          <div class="bar"><input type="number" id="en" placeholder="keV" style="width:120px"><button class="btn" id="go">${t("btn.search")}</button></div><div id="lkres"></div></div>
          <div class="p"><h3>${t("lab.check")}</h3><p class="note">${t("lab.check_note")}</p>
          <div class="bar"><input type="text" id="chk" placeholder="${t("lab.check_ph")}" style="flex:1"><button class="btn" id="chkgo">${t("btn.check")}</button></div><div id="chkres"></div></div></div>`;
      body.querySelectorAll("[data-x]").forEach((b) => b.addEventListener("click", () => { const [a, c] = b.dataset.x.split(",").map(Number); v.x0 = a; v.x1 = c; this._render(); }));
      body.querySelector("#log").addEventListener("click", () => { v.log = !v.log; this._render(); });
      body.querySelector("#sh-c").addEventListener("click", () => { v.showCont = v.showCont === false; this._render(); });
      body.querySelector("#sh-n").addEventListener("click", () => { v.showNuc = v.showNuc === false; this._render(); });
      body.querySelector("#go").addEventListener("click", () => { const e = +body.querySelector("#en").value; if (e > 0) this._doLookup(e, body.querySelector("#lkres")); });
      body.querySelector("#chkgo").addEventListener("click", () => this._doCheck(body.querySelector("#chk").value, body.querySelector("#chkres")));
      body.querySelector("#cmp").addEventListener("change", async (ev) => {
        v.cmp = ev.target.value; this._cmp = null; ev.target.blur();
        if (v.cmp) await this._loadCmp();
        this._render();
      });
      this._wireDl(body);
      body.querySelector("#spsave").addEventListener("click", async (ev) => {
        ev.target.disabled = true;
        try {
          const r = await this._msg("spectrum_save", { what: "device" });
          this._toast(t("saved.toast", { name: esc(tx(r.name)) })); await this._load();
        }
        catch (e) { body.querySelector("#spsaveres").textContent = e.message; ev.target.disabled = false; }
      });
      const markers = [];
      if (v.showNuc !== false) for (const n of lt.nuclides || []) for (const e of (n.lines_found || []).slice(0, 4))
        markers.push({ e, label: `${this._short(n.key)} ${nf(e, 0)}`, color: n.group === "natürlich" ? C.nat : n.group === "medizinisch" ? C.med : C.art });
      const k = cmp ? 1 / Math.max(sp.duration, 1) : 1;
      const series = [{ e: sp.energies, y: cmp ? sp.counts.map((x) => x * k) : sp.counts, color: C.spec, fill: C.fill }];
      if (v.showCont !== false && sp.continuum) series.push({ e: sp.energies, y: cmp ? sp.continuum.map((x) => x * k) : sp.continuum, color: C.cont, width: 1, dash: [4, 3] });
      if (cmp) series.push({ e: cmp.energies, y: cmp.counts.map((x) => x / Math.max(cmp.duration, 1)), color: C.med, width: 1.3 });
      const cv = body.querySelector("#spec");
      drawSpectrum(cv, { series, log: v.log, x0: v.x0, x1: v.x1, markers, height: 340, yLabel: cmp ? t("chart.cps") : t("chart.counts") });
      this._wireZoom(cv, body.querySelector("#ro"), (e) => this._doLookup(e, body.querySelector("#lkres")), cmp ? { ...sp, cmp } : sp);
    }

    _wireZoom(cv, ro, onTap, sp) {
      let down = null;
      const ex = (ev) => { const r = cv.getBoundingClientRect(); return ev.clientX - r.left; };
      cv.addEventListener("pointerdown", (ev) => { down = ex(ev); cv.setPointerCapture(ev.pointerId); });
      cv.addEventListener("pointermove", (ev) => {
        if (!cv._map) return;
        const e = cv._map.inv(ex(ev));
        if (ro && sp && e >= cv._map.x0 && e <= cv._map.x1) {
          let k = 0; while (k < sp.energies.length - 1 && sp.energies[k] < e) k++;
          if (sp.cmp) {
            const c = sp.cmp; let j = 0; while (j < c.energies.length - 1 && c.energies[j] < e) j++;
            const r3 = (x) => nf(x, x >= 100 ? 0 : x >= 10 ? 1 : x >= 1 ? 2 : 3);
            ro.textContent = t("lab.readout_cmp", { e: nf(e, 1), a: r3(sp.counts[k] / Math.max(sp.duration, 1)), b: r3(c.counts[j] / Math.max(c.duration, 1)) });
          } else ro.textContent = t("lab.readout", { e: nf(e, 1), n: nf(sp.counts[k]) });
        }
      });
      cv.addEventListener("pointerup", (ev) => {
        if (down == null || !cv._map) return;
        const a = cv._map.inv(down), b = cv._map.inv(ex(ev)); down = null;
        if (Math.abs(b - a) > (cv._map.x1 - cv._map.x0) * 0.02) {
          this._view.x0 = Math.max(0, Math.round(Math.min(a, b))); this._view.x1 = Math.round(Math.max(a, b)); this._render();
        } else onTap(Math.round(a * 10) / 10);
      });
      cv.addEventListener("dblclick", () => { this._view.x0 = 20; this._view.x1 = 3000; this._render(); });
    }

    async _doCheck(text, el) {
      const q = String(text || "").trim();
      if (!q) return;
      el.innerHTML = `<p class="note">${t("chk.checking")}</p>`;
      try {
        const found = await this._msg("nuclide_search", { query: q.replace(/\s/g, "") });
        const sym = found.length ? found.find((f) => f.name.toLowerCase() === q.toLowerCase().replace(/\s/g, "") || f.symbol.toLowerCase() === q.toLowerCase().replace(/[-\s]/g, ""))?.symbol || found[0].symbol : null;
        if (!sym) { el.innerHTML = `<div class="err">${t("chk.not_found", { q: esc(q) })}</div>`; return; }
        const r = await this._msg("check", { symbol: sym });
        const ok = r.status === "passt";
        el.innerHTML = `<div class="nuc ${ok ? "" : "art"}"><div class="t"><b>${esc(sym.replace(/(\D+)(\d+)/, "$1-$2"))}</b><span class="tag">${esc(t("chk." + r.status))}</span></div>
          <div class="lines">${r.found ? t("chk.found", { lines: r.found.map((e) => nf(e, 1)).join(", ") }) + "<br>" : ""}${esc(tx(r.reason))}</div></div>`;
      } catch (err) { el.innerHTML = `<div class="err">${esc(err.message)}</div>`; }
    }

    _tMessung(body) {
      const st = this._st, m = st.measurement, list = st.measurements || [];
      const durs = [[300, "5 min"], [900, "15 min"], [1800, "30 min"], [3600, t("r.1h")], [4 * 3600, t("r.4h")], [0, t("r.until_stop")]];
      const sel = this._view.mdur ?? 1800;
      let top;
      if (m) {
        const res = m.result || {}, pr = m.target_s ? Math.min(100, m.elapsed / m.target_s * 100) : null;
        top = `<div class="p"><div class="bar"><h3 style="margin:0">${esc(tx(m.name))}${m.calibrate ? ` <span class="tag">${t("m.cal_tag")}</span>` : ""}</h3><span class="sp"></span>
            <button class="btn pri" id="mstop">${t("m.stop")}</button><button class="btn" id="mcancel">${t("m.discard")}</button></div>
          <div class="kv"><div><div class="k">${t("m.running_since")}</div><div class="v">${when(m.started)}</div></div>
            <div><div class="k">${t("m.time")}</div><div class="v">${hms(m.elapsed)}</div></div>
            <div><div class="k">${t("m.planned")}</div><div class="v">${m.target_s ? hms(m.target_s) : t("r.until_stop")}</div></div>
            <div><div class="k">${t("m.background")}</div><div class="v">${span(m.bg_duration / 3600)}</div></div></div>
          ${pr != null ? `<div class="prog"><div style="width:${pr}%"></div></div>` : ""}
          <div style="margin-top:10px">${res.ok ? this._nuclideBlock(res, false) : `<div class="empty">${t("m.first")}</div>`}</div>
          ${m.calibrate ? "" : this._activityBlock(m.activity)}
          <canvas id="mspec" style="margin-top:10px"></canvas>
          <p class="note">${t("m.legend")}</p></div>`;
      } else {
        const vw = this._view, geos = st.geometries || [], cal = !!vw.mcal;
        if (vw.mgeo && !geos.some((g) => g.id === vw.mgeo)) vw.mgeo = "";
        top = `<div class="p"><h3>${t("m.new")}</h3>
          <p class="note">${t("m.new_note", { bg: this._bgDesc(st.background) })}</p>
          <div class="bar" style="margin-top:10px"><input type="text" id="mname" placeholder="${t("m.name_ph")}" value="${esc(vw.mname || "")}" style="flex:1 1 220px"></div>
          <div class="seg">${durs.map(([d, l]) => `<button data-d="${d}" aria-pressed="${sel === d}">${l}</button>`).join("")}</div>
          <label class="chk"><input type="checkbox" id="mcal" ${cal ? "checked" : ""}>${t("m.calibrate")}</label>
          <div class="fields"><label>${t("m.mass")}<input type="number" id="mmass" min="1" max="100000" step="any" inputmode="decimal" placeholder="${t("m.mass_ph")}" value="${esc(vw.mmass ?? "")}"></label>
            ${cal ? `<label>${t("m.k_pct")}<input type="number" id="mk" min="0.1" max="100" step="any" inputmode="decimal" value="${esc(vw.mk ?? 52.4)}"></label>`
              : `<label>${t("m.geometry")}<select id="mgeo"><option value="">${t("m.geo_none")}</option>
                ${geos.map((g) => `<option value="${esc(g.id)}" ${g.id === vw.mgeo ? "selected" : ""}>${esc(tx(g.name))}</option>`).join("")}</select></label>`}</div>
          ${cal ? "" : this._kindFields("m", vw.mkind || "food", vw.mintake ?? "", vw.musage || "bulk")}
          <p class="note">${cal ? t("m.cal_note") : geos.length ? t("m.act_hint") : t("m.geos_none")}</p>
          <div class="bar" style="margin-top:12px"><button class="btn pri" id="mstart">${t("m.start")}</button><span id="merr" class="err"></span></div>
          <p class="note">${t("m.tip")}</p></div>`;
      }
      const geoList = st.geometries || [];
      const geoPanel = `<div class="p"><h3>${t("m.geos")}</h3>${geoList.length ? `<table>${geoList.map((g) => `<tr><td>${esc(tx(g.name))}<br>
          <span class="hint">${t("m.geo_line", { e: nf(g.eff_k40 * 100, 3), m: nf(g.mass_g, g.mass_g % 1 ? 1 : 0), k: nf(g.k_pct, 1), d: when(g.created) })}</span></td>
          <td class="r"><button class="btn sm" data-geodel="${esc(g.id)}">${t("btn.delete")}</button></td></tr>`).join("")}</table>`
        : `<p class="note">${t("m.geos_none")}</p>`}</div>`;
      const bq = (x) => nf(x, Math.abs(x) < 10 ? 1 : 0);
      const actTxt = (a) => !a ? "" : a.kind === "material" && a.index != null
        ? `<br><span class="hint">${a.index_upper ? t("m.mat_index_max", { v: nf(a.index, 2) }) : `Index I = <b>${nf(a.index, 2)}</b>`}</span>`
        : `<br><span class="hint">${t("m.act_cs")}: ${a.radiocesium_detected
        ? `${bq(a.radiocesium)} ± ${bq(a.radiocesium_sigma)} Bq/kg` : `${t("m.act_below", { v: bq(a.radiocesium_mda) })} Bq/kg`}${a.intake_usv != null
        ? ` · ${t("m.intake_title")}: ${nf(a.intake_usv, a.intake_usv < 10 ? 2 : 1)} µSv/a` : ""}</span>`;
      body.innerHTML = `<div class="grid g2 g21"><div class="grid" style="align-content:start">${top}${geoPanel}</div>
        <div class="p"><h3>${t("m.previous")}</h3>${list.length ? `<table><tr><th>${t("m.sample")}</th><th>${t("m.result")}</th><th class="r">${t("m.duration")}</th></tr>
          ${list.map((x) => `<tr class="click" data-m="${esc(x.id)}"><td>${esc(tx(x.name))}${x.calibration != null ? ` <span class="tag">${t("m.cal_tag")}</span>` : ""}<br><span class="hint">${when(x.started)}</span></td>
            <td>${x.error ? `<span class="err">${esc(tx(x.error))}</span>` : esc(tx(x.summary))}${actTxt(x.activity)}</td><td class="r">${hms(x.duration)}</td></tr>`).join("")}</table>`
          : `<div class="empty">${t("m.none")}</div>`}</div></div>
        <div id="mdetail"></div>`;
      body.querySelectorAll("[data-d]").forEach((b) => b.addEventListener("click", () => { this._view.mdur = +b.dataset.d; this._render(); }));
      const bind = (id, key, ev) => { const el = body.querySelector(id); if (el) el.addEventListener(ev || "input", () => { this._view[key] = el.value; }); };
      bind("#mname", "mname"); bind("#mmass", "mmass"); bind("#mk", "mk"); bind("#mgeo", "mgeo", "change");
      bind("#mintake", "mintake"); bind("#musage", "musage", "change");
      const mkd = body.querySelector("#mkind");
      if (mkd) mkd.addEventListener("change", () => { this._view.mkind = mkd.value; this._render(); });
      const mc0 = body.querySelector("#mcal");
      if (mc0) mc0.addEventListener("change", () => { this._view.mcal = mc0.checked; this._render(); });
      const st0 = body.querySelector("#mstart");
      if (st0) st0.addEventListener("click", async () => {
        const vw = this._view, er = body.querySelector("#merr");
        const massTxt = String(vw.mmass ?? "").trim(), mass = Number(massTxt.replace(",", "."));
        const payload = { name: String(vw.mname || "").trim() || undefined, duration: sel || undefined };
        if (massTxt && !(mass >= 1 && mass <= 100000)) { er.textContent = t("m.mass_range"); return; }
        if (vw.mcal) {
          const k = Number(String(vw.mk ?? 52.4).replace(",", "."));
          if (!massTxt || !(k > 0 && k <= 100)) { er.textContent = t("m.cal_input"); return; }
          Object.assign(payload, { calibrate: true, mass_g: mass, k_pct: Math.max(0.1, k) });
        } else {
          if (vw.mgeo && !massTxt) { er.textContent = t("m.need_mass"); return; }
          if (massTxt) payload.mass_g = mass;
          if (vw.mgeo) payload.geometry_id = vw.mgeo;
          const kind = vw.mkind || "food";
          payload.kind = kind;
          if (kind === "material") payload.usage = vw.musage || "bulk";
          const it = String(vw.mintake ?? "").trim();
          if (kind === "food" && it) {
            const g = Number(it.replace(",", "."));
            if (!(g >= 0 && g <= 100000)) { er.textContent = t("m.mass_range"); return; }
            payload.intake_g_week = g;
          }
        }
        st0.disabled = true; er.textContent = "";
        try { await this._msg("measurement_start", payload); vw.mname = ""; await this._load(); }
        catch (e) { er.textContent = e.message; st0.disabled = false; }
      });
      body.querySelectorAll("[data-geodel]").forEach((b) => b.addEventListener("click", async () => {
        const g = geoList.find((x) => x.id === b.dataset.geodel);
        if (!g || !confirm(t("m.geo_confirm_delete", { name: quote(tx(g.name)) }))) return;
        b.disabled = true;
        try { await this._msg("geometry_delete", { geometry_id: g.id }); await this._load(); }
        catch (e) { this._toast(`<span class="err">${esc(e.message)}</span>`); b.disabled = false; }
      }));
      const sp = body.querySelector("#mstop");
      if (sp) sp.addEventListener("click", async () => { sp.disabled = true; try { await this._msg("measurement_stop"); } catch (e) { alert(e.message); } this._load(); });
      const mc = body.querySelector("#mcancel");
      if (mc) mc.addEventListener("click", async () => { if (confirm(t("m.confirm_discard"))) { await this._msg("measurement_cancel"); this._load(); } });
      body.querySelectorAll("tr[data-m]").forEach((tr) => tr.addEventListener("click", () => this._openMeas(tr.dataset.m)));
      if (m && m.sample_counts && this._spec) {
        const e = this._spec.energies, cv = body.querySelector("#mspec");
        const series = [{ e, y: m.sample_counts.slice(0, e.length), color: C.spec, fill: C.fill }];
        const bgs = this._spec.background;
        if (bgs && bgs.duration > 0) { const k = m.elapsed / bgs.duration; series.push({ e, y: bgs.counts.slice(0, e.length).map((x) => x * k), color: C.bg, width: 1 }); }
        drawSpectrum(cv, { series, log: true, x0: 20, x1: 3000,
          markers: (m.result && m.result.nuclides || []).flatMap((n) => (n.lines_found || []).slice(0, 3).map((x) => ({ e: x, label: this._short(n.key), color: C.art }))), height: 240, yLabel: t("chart.counts") });
      }
      if (this._meas) this._renderMeasDetail(body.querySelector("#mdetail"));
    }

    async _openMeas(id) {
      try { this._meas = await this._msg("measurement_get", { measurement_id: id }); } catch (e) { alert(e.message); return; }
      this._render();
      const el = this.shadowRoot.getElementById("mdetail"); if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    _renderMeasDetail(el) {
      const m = this._meas; if (!el || !m) return;
      const res = m.result || {};
      const geos = (this._st && this._st.geometries) || [], cal = m.calibration;
      const canRe = !!m.sample_counts && !m.calibrate && geos.length > 0;
      el.innerHTML = `<div class="p" style="margin-top:12px"><div class="bar"><h3 style="margin:0">${esc(tx(m.name))}${m.calibrate ? ` <span class="tag">${t("m.cal_tag")}</span>` : ""}</h3><span class="sub">${when(m.started)} · ${hms(m.elapsed)}</span>
        <span class="sp"></span><button class="btn" id="mdclose">${t("btn.close")}</button><button class="btn warn" id="mddel">${t("btn.delete")}</button></div>
        ${this._nuclideBlock(res, false)}
        ${cal ? (cal.ok ? `<p class="note">✓ ${t("m.cal_ok", { e: nf(cal.eff_k40 * 100, 3), s: nf(cal.eff_k40 * cal.rel_sigma * 100, 3), a: nf(cal.activity_bq, 0) })}</p>`
          : `<div class="err">${t("m.cal_failed", { r: esc(tx(cal.reason)) })}</div>`) : ""}
        ${m.calibrate ? "" : this._activityBlock(m.activity)}
        ${canRe ? `<details ${m.activity ? "" : "open"}><summary>${t("m.recalc")}</summary><div class="fields">
          <label>${t("m.mass")}<input type="number" id="rmass" min="1" max="100000" step="any" inputmode="decimal" placeholder="${t("m.mass_ph")}" value="${m.mass_g != null ? esc(m.mass_g) : ""}"></label>
          <label>${t("m.geometry")}<select id="rgeo">${geos.map((g) => `<option value="${esc(g.id)}" ${g.id === m.geometry_id ? "selected" : ""}>${esc(tx(g.name))}</option>`).join("")}</select></label></div>
          ${this._kindFields("r", this._view.rkind || m.kind || "food", m.intake_g_week ?? "", m.usage || "bulk")}
          <div class="bar" style="margin-top:8px"><button class="btn" id="rgo">${t("m.recalc_btn")}</button><span class="err" id="rerr"></span></div></details>` : ""}
        <canvas id="mdspec" style="margin-top:8px"></canvas>
        <div class="bar" style="margin-top:8px"><button class="btn" data-dl="report" data-q="${esc(JSON.stringify({ measurement_id: m.id }))}">${t("m.report")}</button>
          <button class="btn" id="mdmedia">${t("m.report_media")}</button>
          ${m.sample_counts ? `<button class="btn" id="mdcmp">${t("cmp.open")}</button>` : ""}</div>
        ${m.sample_counts ? this._exportBar({ source: "measurement", ref_id: m.id }) : ""}
        ${m.sample_counts ? `<div class="bgwrap"><div class="bar" style="margin-top:8px">${this._isActiveBg("measurement", m.id, 0, "spectrum")
          ? `<span class="tag">${t("bg.active")}</span>` : this._bgButton(`data-src="measurement" data-id="${esc(m.id)}"`, m.elapsed)}</div><div class="bgch"></div></div>` : ""}</div>`;
      this._wireBgButtons(el);
      this._wireDl(el);
      const mm = el.querySelector("#mdmedia");
      mm.addEventListener("click", async () => {
        mm.disabled = true;
        try { await this._msg("report_save", { measurement_id: m.id }); this._toast(t("m.report_saved")); }
        catch (e) { this._toast(`<span class="err">${t("m.report_failed", { err: esc(e.message) })}</span>`); }
        mm.disabled = false;
      });
      const mcb = el.querySelector("#mdcmp");
      if (mcb) mcb.addEventListener("click", () => this._compareIn("m:" + m.id, tx(m.name), { source: "measurement", ref_id: m.id }));
      const rgo = el.querySelector("#rgo");
      if (rgo) rgo.addEventListener("click", async () => {
        const mass = Number(String(el.querySelector("#rmass").value).replace(",", ".")), gid = el.querySelector("#rgeo").value, er = el.querySelector("#rerr");
        if (!(mass >= 1 && mass <= 100000)) { er.textContent = t("m.mass_range"); return; }
        const kind = el.querySelector("#rkind") ? el.querySelector("#rkind").value : "food";
        const extra = { kind };
        if (kind === "material") extra.usage = el.querySelector("#rusage").value;
        if (kind === "food") {
          const it = String(el.querySelector("#rintake").value || "").trim();
          const g = it ? Number(it.replace(",", ".")) : 0;
          if (!(g >= 0 && g <= 100000)) { er.textContent = t("m.mass_range"); return; }
          extra.intake_g_week = g;
        }
        rgo.disabled = true; er.textContent = "";
        try {
          const a = await this._msg("measurement_activity", { measurement_id: m.id, mass_g: mass, geometry_id: gid, ...extra });
          this._view.rkind = null;
          this._meas = { ...m, activity: a, mass_g: mass, geometry_id: gid, kind, usage: extra.usage || m.usage, intake_g_week: extra.intake_g_week || null }; this._render();
        } catch (e) { er.textContent = e.message; rgo.disabled = false; }
      });
      const rk = el.querySelector("#rkind");
      if (rk) rk.addEventListener("change", () => { this._view.rkind = rk.value; this._render(); });
      el.querySelector("#mdclose").addEventListener("click", () => { this._meas = null; this._view.rkind = null; this._render(); });
      el.querySelector("#mddel").addEventListener("click", async () => {
        if (!confirm(t("m.confirm_delete", { name: tx(m.name) }))) return;
        await this._msg("measurement_delete", { measurement_id: m.id }); this._meas = null; this._load();
      });
      if (m.sample_counts && m.energies) drawSpectrum(el.querySelector("#mdspec"), { series: [{ e: m.energies, y: m.sample_counts.slice(0, m.energies.length), color: C.spec, fill: C.fill }],
        log: true, x0: 20, x1: 3000, markers: (res.nuclides || []).flatMap((n) => (n.lines_found || []).slice(0, 3).map((x) => ({ e: x, label: this._short(n.key), color: C.art }))), height: 240, yLabel: t("chart.counts") });
    }

    _tVerlauf(body) {
      const v = this._view, sg = this._sg;
      const hrs = [[1, t("r.1h")], [6, t("r.6h")], [24, t("r.24h")], [72, t("r.3d")], [168, t("r.7d")], [720, t("r.30d")]];
      body.innerHTML = `<div class="p"><div class="bar"><div class="seg">${hrs.map(([h, l]) => `<button data-h="${h}" aria-pressed="${v.hours === h}">${l}</button>`).join("")}</div>
          <span class="sp"></span><div class="seg"><button data-mode="ratio" aria-pressed="${v.sgMode === "ratio"}">${t("v.change")}</button>
          <button data-mode="abs" aria-pressed="${v.sgMode === "abs"}">${t("v.rate")}</button></div></div>
        <canvas id="sg"></canvas><div class="readout" id="sgro"></div>
        <p class="note">${t("v.note")}</p>
        ${sg && sg.error ? `<div class="err">${esc(sg.error)}</div>` : ""}</div>
        <div class="p" style="margin-top:12px"><h3>${t("v.rate_title")}</h3><canvas id="sgcps"></canvas></div>
        ${sg && (sg.radon || []).some((x) => x != null) ? `<div class="p" style="margin-top:12px"><h3>${t("v.radon_title")}</h3><canvas id="sgrn"></canvas>
          <p class="note">${t("rn.note")}</p></div>` : ""}`;
      body.querySelectorAll("[data-h]").forEach((b) => b.addEventListener("click", async () => { v.hours = +b.dataset.h; this._sg = null; this._render(); await this._loadSpectrogram(); this._render(); }));
      body.querySelectorAll("[data-mode]").forEach((b) => b.addEventListener("click", () => { v.sgMode = b.dataset.mode; this._render(); }));
      if (!sg) { body.querySelector("#sgro").textContent = t("root.loading"); return; }
      const cv = body.querySelector("#sg");
      drawSpectrogram(cv, sg, { x0: 20, x1: 3000, mode: v.sgMode, hours: v.hours, height: 380 });
      cv.addEventListener("pointermove", (ev) => {
        if (!cv._map) return;
        const r = cv.getBoundingClientRect(), px = ev.clientX - r.left, py = ev.clientY - r.top;
        const e = cv._map.inv(px), ri = Math.floor((1 - (py - cv._map.T) / cv._map.h) * cv._map.rows);
        const at = sg.t && sg.t[Math.max(0, Math.min(sg.t.length - 1, ri))];
        body.querySelector("#sgro").textContent = e > 0 && at ? `${nf(e, 0)} keV · ${when(at)}` : "";
      });
      const pts = (sg.rows || []).map((row, i) => [Date.parse(sg.t[i]), row.reduce((a, b) => a + b, 0)]);
      if (pts.length) drawSeries(body.querySelector("#sgcps"), pts, { t0: pts[0][0], t1: pts[pts.length - 1][0], color: C.spec, height: 150 });
      const rn = body.querySelector("#sgrn");
      if (rn && pts.length) drawSeries(rn, sg.radon.map((x, i) => [Date.parse(sg.t[i]), x]), { t0: pts[0][0], t1: pts[pts.length - 1][0], color: C.cont, height: 150, ref: 100 });
    }

    async _loadTracks() {
      try { this._trk = await this._msg("tracks"); }
      catch (e) { this._trk = { error: e.message, tracks: [], days: [], classes: [0.1, 0.2, 0.5, 1, 5], webhook: {} }; }
    }

    async _openTrack(id, switchTab) {
      if (switchTab && this._tab !== "karte") { this._tab = "karte"; await this._loadTracks(); }
      try { this._trkData = await this._msg("track_get", { track_id: id }); this._trkSel = id; }
      catch (e) { this._toast(`<span class="err">${esc(e.message)}</span>`); return; }
      this._mapFit = true; this._render();
      const m = this.shadowRoot.getElementById("kmap"); if (m && m.scrollIntoView) m.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    _closeTrack() { this._trkSel = null; this._trkData = null; this._mapFit = true; this._render(); }

    _kRange() {
      const r = this._view.mapRange || "30d", now = Date.now() / 1000;
      const d = { "7d": 7, "30d": 30, "1y": 365 }[r];
      return d ? [now - d * 86400, null] : [null, null];
    }

    _kTracks() {
      const [a] = this._kRange();
      return ((this._trk || {}).tracks || []).filter((x) => a == null || (x.end || 0) >= a);
    }

    _kColor(v, bg) {
      if (this._view.mapColor === "rel" && bg > 0) {
        const r = v / bg; let i = 0; while (i < KREL.length && r >= KREL[i]) i++; return KCOL[i];
      }
      const cl = (this._trk || {}).classes || [0.1, 0.2, 0.5, 1, 5]; let i = 0; while (i < cl.length && v >= cl[i]) i++; return KCOL[i];
    }

    _dropMap() { this._drawSig = null; if (this._mapObj) { try { this._mapObj.remove(); } catch (e) { this._mapObj = null; } this._mapObj = null; this._grid = null; this._gridKey = null; } }

    _tKarte(body) {
      if (!this._trk) { body.innerHTML = `<div class="p empty">${t("k.loading")}</div>`; this._loadTracks().then(() => this._render()); return; }
      if (this._mapObj && body.querySelector("#kmap")) { this._kPanels(body); this._kDraw(false); return; }
      this._dropMap();
      body.innerHTML = `<link rel="stylesheet" href="${STATIC}/leaflet/leaflet.css?v=${VERSION}"><div class="grid">
        <div class="p"><div id="kbar"></div><div class="map" id="kmap"></div><div id="klegend" class="legend"></div><p class="note" id="knote"></p></div>
        <div class="grid g2"><div class="p" id="kdays"></div><div class="p" id="kside"></div></div>
        <div class="p" id="kimport"></div></div>`;
      this._kPanels(body);
      this._kInit();
    }

    _kPanels(body) {
      const v = this._view, sel = !!this._trkData;
      const bar = body.querySelector("#kbar");
      bar.innerHTML = `<div class="bar">${sel ? `<button class="btn" id="kback">← ${t("k.back")}</button><h3 style="margin:0">${esc(this._trkData.name || "")}</h3>`
          : `<div class="seg">${["7d", "30d", "1y", "all"].map((r) => `<button data-kr="${r}" aria-pressed="${(v.mapRange || "30d") === r}">${t("k.r" + r)}</button>`).join("")}</div>`}
        <span class="sp"></span><select id="kcolor"><option value="abs" ${v.mapColor !== "rel" ? "selected" : ""}>${t("k.color_abs")}</option>
          <option value="rel" ${v.mapColor === "rel" ? "selected" : ""}>${t("k.color_rel")}</option></select>
        <label class="hint">${t("k.min")} <input type="number" id="kmin" min="0" step="any" inputmode="decimal" style="width:90px" value="${esc(v.mapMin ?? "")}"></label></div>`;
      const kb = bar.querySelector("#kback"); if (kb) kb.addEventListener("click", () => this._closeTrack());
      bar.querySelectorAll("[data-kr]").forEach((b) => b.addEventListener("click", () => { v.mapRange = b.dataset.kr; this._mapFit = true; this._gridKey = null; this._render(); }));
      bar.querySelector("#kcolor").addEventListener("change", (e) => { v.mapColor = e.target.value; this._kDraw(false); });
      bar.querySelector("#kmin").addEventListener("change", (e) => { const x = Number(String(e.target.value).replace(",", ".")); v.mapMin = e.target.value && x > 0 ? x : null; this._kDraw(false); });
      this._kDays(body.querySelector("#kdays"));
      this._kSide(body.querySelector("#kside"));
      this._kImport(body.querySelector("#kimport"));
    }

    _clsBar(cls) {
      const tot = (cls || []).reduce((a, b) => a + b, 0);
      if (!tot) return "";
      return `<div class="cls">${cls.map((x, i) => x > 0 ? `<span style="width:${x / tot * 100}%;background:${KCOL[i]}" title="${hms(x)}"></span>` : "").join("")}</div>`;
    }

    _kLegendHtml() {
      if (this._view.mapColor === "rel") {
        const edges = [0, ...KREL];
        return `<span><b>${t("k.legend_rel")}</b></span>` + edges.map((e, i) => `<span><i style="background:${KCOL[i]}"></i>${i < KREL.length ? `${nf(e, 1)}–${nf(edges[i + 1], 1)}` : `≥ ${nf(e, 0)}`}</span>`).join("");
      }
      const cl = (this._trk || {}).classes || [0.1, 0.2, 0.5, 1, 5], edges = [0, ...cl];
      return "<span><b>µSv/h</b></span>" + edges.map((e, i) => `<span><i style="background:${KCOL[i]}"></i>${i < cl.length ? `${nf(e, e < 1 && e > 0 ? 1 : 0)}–${nf(edges[i + 1], edges[i + 1] < 1 ? 1 : 0)}` : `≥ ${nf(e, 0)}`}</span>`).join("");
    }

    _kDays(el) {
      const tr = this._kTracks();
      if (!tr.length) { el.innerHTML = `<h3>${t("k.days")}</h3><div class="empty">${t("k.none")}</div>`; return; }
      const days = {};
      for (const x of tr) (days[x.day] = days[x.day] || []).push(x);
      const keys = Object.keys(days).sort().reverse();
      const tot = [0, 0, 0, 0, 0, 0];
      tr.forEach((x) => (x.classes || []).forEach((c, i) => { tot[i] += c; }));
      const open = this._view.kday;
      el.innerHTML = `<h3>${t("k.days")} <span class="sub">${t(tr.length === 1 ? "k.in_period_one" : "k.in_period", { n: nf(tr.length, 0) })}</span></h3>
        <div class="hint">${t("k.intensity")}</div>${this._clsBar(tot)}<div class="legend">${this._kLegendAbs()}</div>
        ${keys.map((d) => {
          const xs = days[d], km = xs.reduce((a, x) => a + (x.km || 0), 0), dose = xs.reduce((a, x) => a + (x.dose_usv || 0), 0);
          const mx = Math.max(...xs.map((x) => x.dose_max || 0)), dur = xs.reduce((a, x) => a + (x.duration_s || 0), 0);
          const dt = new Date(d + "T12:00:00").toLocaleDateString(LOC(), { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" });
          return `<div class="day"><div class="dh" data-kday="${esc(d)}"><b>${esc(dt)}</b><span class="hint">${nf(xs.length, 0)} ${t(xs.length === 1 ? "k.track" : "k.tracks")} · ${nf(km, 1)} km · ${hms(dur)} · ${t("k.max")} ${nf(mx, 3)} µSv/h · ${nf(dose, 2)} µSv</span></div>
            ${this._clsBar(xs.reduce((acc, x) => acc.map((a, i) => a + ((x.classes || [])[i] || 0)), [0, 0, 0, 0, 0, 0]))}
            ${open === d || keys.length === 1 ? xs.map((x) => `<div class="trk ${x.id === this._trkSel ? "sel" : ""}" data-ktrk="${esc(x.id)}">
              <span><b>${esc(x.name || "")}</b>${x.flight ? ` <span class="tag">${t("k.flight")}</span>` : ""}<br><span class="hint">${new Date(x.start * 1000).toLocaleTimeString(LOC(), { hour: "2-digit", minute: "2-digit" })} · ${nf(x.km, 2)} km · ${hms(x.duration_s)}</span></span>
              <span class="hint" style="text-align:right">${t("k.max")} <b style="color:var(--tx)">${nf(x.dose_max, 3)}</b> µSv/h<br>${x.hotspots ? `${nf(x.hotspots, 0)} ${t("k.hotspots")}` : ""}</span></div>`).join("") : ""}</div>`;
        }).join("")}`;
      el.querySelectorAll("[data-kday]").forEach((h) => h.addEventListener("click", () => { this._view.kday = this._view.kday === h.dataset.kday ? null : h.dataset.kday; this._kDays(el); }));
      el.querySelectorAll("[data-ktrk]").forEach((r) => r.addEventListener("click", () => this._openTrack(r.dataset.ktrk)));
    }

    _kLegendAbs() {
      const cl = (this._trk || {}).classes || [0.1, 0.2, 0.5, 1, 5], edges = [0, ...cl];
      return "<span><b>µSv/h</b></span>" + edges.map((e, i) => `<span><i style="background:${KCOL[i]}"></i>${i < cl.length ? `< ${nf(edges[i + 1], edges[i + 1] < 1 ? 1 : 0)}` : `≥ ${nf(e, 0)}`}</span>`).join("");
    }

    _kHotList(hs, bg) {
      if (!hs || !hs.length) return `<p class="note">${t("k.hot_none")}</p>`;
      return `<table>${hs.map((h, i) => `<tr><td><span style="color:${this._kColor(h.mean, bg)}">●</span> ${t("k.hot_line", { v: nf(h.mean, 3), r: nf(h.ratio, 1) })}
        <br><span class="hint">${t("k.max")} ${nf(h.max, 3)} µSv/h · ${nf(h.points, 0)} ${t("k.points")}</span></td>
        <td class="r"><button class="btn sm" data-khot="${i}">${t("k.show")}</button></td></tr>`).join("")}</table>`;
    }

    _kSide(el) {
      const d = this._trkData;
      if (!d) {
        const g = this._grid;
        el.innerHTML = `<h3>${t("k.hotspots")}</h3>${g ? (this._kTracks().length ? this._kHotList(g.hotspots, g.background) : `<p class="note">${t("k.hot_empty")}</p>`) + `<p class="note">${t("k.grid_note", { m: nf(g.size_m, 0) })}</p>` : `<div class="empty">${t("c.loading")}</div>`}`;
        el.querySelectorAll("[data-khot]").forEach((b) => b.addEventListener("click", () => { const h = g.hotspots[+b.dataset.khot]; this._kFly(h); }));
        return;
      }
      const s = d.summary || {}, r = s.removed || {};
      el.innerHTML = `<div class="bar"><h3 style="margin:0">${esc(d.name || "")}</h3>${s.flight ? `<span class="tag">${t("k.flight")}</span>` : ""}<span class="sp"></span>
          <button class="btn sm warn" id="kdel">${t("btn.delete")}</button></div>
        <div class="hint">${s.start ? when(new Date(s.start * 1000).toISOString()) : ""}</div>
        <div class="kv" style="margin-top:8px"><div><div class="k">${t("k.km")}</div><div class="v">${nf(s.km, 2)} km</div></div>
          <div><div class="k">${t("k.dur")}</div><div class="v">${hms(s.duration_s)}</div></div>
          <div><div class="k">${t("k.mean")}</div><div class="v">${nf(s.dose_mean, 3)} µSv/h</div></div>
          <div><div class="k">${t("k.max")}</div><div class="v">${nf(s.dose_max, 3)} µSv/h</div></div>
          <div><div class="k">${t("k.dose")}</div><div class="v">${nf(s.dose_usv, 3)} µSv</div></div>
          <div><div class="k">${t("k.speed")}</div><div class="v">${s.speed_kmh != null ? nf(s.speed_kmh, 1) + " km/h" : "–"}</div></div></div>
        ${this._clsBar(s.classes)}
        <h3 style="margin-top:12px">${t("k.chart")}</h3><canvas id="kchart"></canvas><div class="readout" id="kread"></div>
        <p class="note">${t("k.removed", { g: nf(r.gps || 0, 0), s: nf(r.stuck || 0, 0) })} · ${s.lag_found ? t("k.lag", { s: nf(s.lag_s, 0) }) : t("k.lag_none")}</p>
        <h3 style="margin-top:12px">${t("k.hotspots")}</h3>${this._kHotList(s.hotspots, s.background)}`;
      el.querySelectorAll("[data-khot]").forEach((b) => b.addEventListener("click", () => this._kFly(s.hotspots[+b.dataset.khot])));
      el.querySelector("#kdel").addEventListener("click", async () => {
        if (!confirm(t("k.delete_confirm", { name: quote(d.name || "") }))) return;
        try { await this._msg("track_delete", { track_id: d.id }); this._trkSel = null; this._trkData = null; await this._loadTracks(); this._gridKey = null; this._render(); }
        catch (e) { this._toast(`<span class="err">${esc(e.message)}</span>`); }
      });
      const pts = d.points || [], cv = el.querySelector("#kchart");
      if (cv && pts.length > 1) {
        const t0 = pts[0][0] * 1000, t1 = pts[pts.length - 1][0] * 1000;
        drawSeries(cv, pts.map((p) => [p[0] * 1000, p[3]]), { t0, t1, color: C.spec, height: 150, ref: s.background });
        const pick = (ev) => {
          const rc = cv.getBoundingClientRect(), x = (ev.touches ? ev.touches[0].clientX : ev.clientX) - rc.left;
          const tt = (t0 + Math.max(0, Math.min(1, (x - 54) / Math.max(1, rc.width - 64))) * (t1 - t0)) / 1000;
          let lo = 0, hi = pts.length - 1;
          while (hi - lo > 1) { const m = (lo + hi) >> 1; if (pts[m][0] < tt) lo = m; else hi = m; }
          const p = Math.abs(pts[lo][0] - tt) < Math.abs(pts[hi][0] - tt) ? pts[lo] : pts[hi];
          const rd = el.querySelector("#kread"); if (rd) rd.textContent = t("k.popup_pt", { v: nf(p[3], 3), t: new Date(p[0] * 1000).toLocaleTimeString(LOC()) });
          this._kCursor(p);
        };
        cv.addEventListener("pointermove", pick); cv.addEventListener("pointerdown", pick);
      }
    }

    _kCursor(p) {
      const L = this._L, map = this._mapObj; if (!L || !map) return;
      if (!this._cursor) this._cursor = L.circleMarker([p[1], p[2]], { radius: 8, color: "#fff", weight: 3, fill: false }).addTo(map);
      else this._cursor.setLatLng([p[1], p[2]]);
      if (!map.getBounds().contains([p[1], p[2]])) map.panTo([p[1], p[2]]);
    }

    _kFly(h) {
      if (!h || !this._mapObj) return;
      this._mapObj.flyTo([h.lat, h.lon], Math.max(this._mapObj.getZoom(), 17));
      const m = this.shadowRoot.getElementById("kmap"); if (m && m.scrollIntoView) m.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    _kImport(el) {
      const wh = (this._trk || {}).webhook || {};
      const url = wh.external || wh.internal || (wh.path ? location.origin + wh.path : "");
      if (this._hass && this._hass.user && !this._hass.user.is_admin) {
        el.innerHTML = `<h3>${t("k.import_title")}</h3><p class="note">${t("k.admin_only")}</p>`;
        return;
      }
      const op = this._view.kSteps || [false, false];
      el.innerHTML = `<h3>${t("k.import_title")}</h3>
        <div class="bar"><button class="btn" id="kpick">${t("k.import_pick")}</button><input type="file" id="kfile" multiple hidden accept=".rctrk,.gpx,.json,.zip,.csv,.xml"><span id="kupres">${this._view.kUpRes || ""}</span></div>
        ${url ? `<div class="hint" style="margin-top:8px">${t("k.hook")}</div><div class="url" id="kurl">${esc(url)}</div>
          <div class="bar" style="margin-top:8px"><button class="btn" id="kcopy">${t("k.hook_copy")}</button><button class="btn" id="krenew">${t("k.hook_renew")}</button></div>
          <p class="note">${wh.external ? t("k.hook_ext") : t("k.hook_int")} ${t("k.hook_secret")}</p>` : ""}
        <details class="steps"${op[0] ? " open" : ""}><summary>${t("k.ios_title")}</summary>${t("k.ios_steps")}</details>
        <details class="steps"${op[1] ? " open" : ""}><summary>${t("k.android_title")}</summary>${t("k.android_steps")}</details>
        <p class="note">${t("k.privacy")}</p>`;
      el.querySelectorAll("details.steps").forEach((d, i) => d.addEventListener("toggle", () => {
        const v = (this._view.kSteps || [false, false]).slice(); v[i] = d.open; this._view.kSteps = v;
      }));
      const inp = el.querySelector("#kfile");
      el.querySelector("#kpick").addEventListener("click", () => inp.click());
      inp.addEventListener("change", () => this._kUpload([...inp.files], el.querySelector("#kupres")));
      const cp = el.querySelector("#kcopy");
      if (cp) cp.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(url); }
        catch (e) {
          const ta = document.createElement("textarea"); ta.value = url; document.body.appendChild(ta); ta.select();
          try { document.execCommand("copy"); } finally { ta.remove(); }
        }
        this._toast(t("k.hook_copied"));
      });
      const rn = el.querySelector("#krenew");
      if (rn) rn.addEventListener("click", async () => {
        if (!confirm(t("k.hook_renew_confirm"))) return;
        try { const w = await this._msg("webhook_renew"); this._trk.webhook = w; this._kImport(el); }
        catch (e) { this._toast(`<span class="err">${esc(e.message)}</span>`); }
      });
    }

    async _kUpload(files, el) {
      if (!files.length) return;
      el.textContent = files.length === 1 ? t("i.uploading_one") : t("i.uploading", { n: nf(files.length, 0) });
      const fd = new FormData();
      for (const f of files) fd.append("file", f, f.name);
      try {
        let url = `/api/${D}/import?lang=${LANG}`;
        if (this._cfg && this._cfg.entry_id) url += `&entry_id=${encodeURIComponent(this._cfg.entry_id)}`;
        const r = await this._hass.fetchWithAuth(url, { method: "POST", body: fd });
        const j = await r.json();
        if (!r.ok) throw new Error(j.message || r.statusText);
        this._view.kUpRes = el.innerHTML = j.results.map((x) => x.error ? `<span class="err">${esc(x.name)}: ${esc(tx(x.error))}</span>` : `${x.duplicate ? t("i.dup") : "✓"} ${esc(x.name)}`).join(" · ");
        await this._loadTracks(); this._gridKey = null;
        const tid = (j.results.find((x) => (x.tracks || []).length) || {}).tracks;
        if (tid) await this._openTrack(tid[0]); else this._render();
      } catch (e) { this._view.kUpRes = el.innerHTML = `<span class="err">${t("i.upload_failed", { err: esc(e.message) })}</span>`; }
    }

    async _kInit() {
      let L;
      try { L = await loadLeaflet(); }
      catch (e) { const m = this.shadowRoot.getElementById("kmap"); if (m) m.innerHTML = `<div class="empty">${t("k.map_failed", { err: esc(e.message) })}</div>`; return; }
      const el = this.shadowRoot.getElementById("kmap");
      if (!el || this._mapObj) return;
      const map = L.map(el, { preferCanvas: true, worldCopyJump: true, scrollWheelZoom: false });
      map.on("click focus", () => map.scrollWheelZoom.enable());
      map.on("mouseout blur", () => map.scrollWheelZoom.disable());
      const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' });
      const dark = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, referrerPolicy: "strict-origin-when-cross-origin", className: "kdark",
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>' });
      (this._view.mapLayer === "dark" ? dark : osm).addTo(map);
      L.control.layers({ [t("k.layer_osm")]: osm, [t("k.layer_dark")]: dark }, null, { position: "topright" }).addTo(map);
      map.on("baselayerchange", (e) => { this._view.mapLayer = e.layer === dark ? "dark" : "osm"; });
      this._L = L; this._mapObj = map; this._cursor = null;
      this._kLayer = L.layerGroup().addTo(map);
      map.on("zoomend", () => { if (!this._trkData) this._kDraw(false); });
      map.on("moveend", () => { this._view.mapCenter = map.getCenter(); this._view.mapZoom = map.getZoom(); });
      if (this._view.mapCenter && !this._mapFit) map.setView(this._view.mapCenter, this._view.mapZoom);
      else this._mapFit = true;
      if (!this._kFitBounds()) map.setView([this._hass.config.latitude || 51, this._hass.config.longitude || 10], 6);
      setTimeout(() => map.invalidateSize(), 60);
      this._kDraw(false);
    }

    _kFitBounds() {
      const map = this._mapObj; if (!map) return false;
      if (!this._mapFit) return true;
      let bb = null;
      if (this._trkData) bb = (this._trkData.summary || {}).bbox;
      else for (const x of this._kTracks()) if (x.bbox) bb = bb ? [Math.min(bb[0], x.bbox[0]), Math.min(bb[1], x.bbox[1]), Math.max(bb[2], x.bbox[2]), Math.max(bb[3], x.bbox[3])] : x.bbox.slice();
      if (!bb) return false;
      this._mapFit = false;
      map.fitBounds([[bb[0], bb[1]], [bb[2], bb[3]]], { padding: [24, 24], maxZoom: 17 });
      return true;
    }

    async _kDraw(_force) {
      const map = this._mapObj, L = this._L; if (!map || !L) return;
      this._kFitBounds();
      const lg = this.shadowRoot.getElementById("klegend"), note = this.shadowRoot.getElementById("knote");
      if (lg) lg.innerHTML = this._kLegendHtml();
      const minV = this._view.mapMin || 0;
      if (this._trkData) {
        const d = this._trkData, s = d.summary || {}, pts = d.points || [], bg = s.background;
        const sig = `t|${d.id}|${pts.length}|${this._view.mapColor}|${minV}`;
        if (this._drawSig === sig) return;
        this._drawSig = sig;
        this._kLayer.clearLayers(); this._cursor = null;
        L.polyline(pts.map((p) => [p[1], p[2]]), { color: "#8b9aa6", weight: 2, opacity: 0.5, interactive: false }).addTo(this._kLayer);
        const step = Math.ceil(pts.length / 4000);
        const shown = step <= 1 ? pts : pts.filter((_p, i) => i % step === 0).map((_p, k) => {
          let best = pts[k * step];
          for (let i = k * step + 1; i < Math.min(pts.length, (k + 1) * step); i++) if (pts[i][3] > best[3]) best = pts[i];
          return best;
        });
        for (const p of shown) {
          const faint = minV && p[3] < minV;
          L.circleMarker([p[1], p[2]], { radius: faint ? 2 : 4, stroke: false, fillColor: faint ? "#8b9aa6" : this._kColor(p[3], bg), fillOpacity: faint ? 0.35 : 0.9 })
            .bindPopup(() => esc(t("k.popup_pt", { v: nf(p[3], 3), t: new Date(p[0] * 1000).toLocaleString(LOC()) }))).addTo(this._kLayer);
        }
        for (const h of s.hotspots || []) L.circleMarker([h.lat, h.lon], { radius: 12, color: "#ff453a", weight: 3, fill: false })
          .bindPopup(esc(t("k.hot_line", { v: nf(h.mean, 3), r: nf(h.ratio, 1) }))).addTo(this._kLayer);
        if (note) note.textContent = t("k.track_note");
        return;
      }
      const z = map.getZoom(), level = z >= 16 ? 0 : z >= 14 ? 1 : z >= 11 ? 2 : 3;
      const [a, b] = this._kRange();
      const key = `${this._view.mapRange || "30d"}|${level}|${((this._trk || {}).tracks || []).map((x) => x.id + ":" + x.points).join(",")}`;
      if (this._gridKey !== key) {
        this._gridKey = key;
        this._gridPending = true;
        let res;
        try { res = await this._msg("track_grid", { start: a, end: b, level }); }
        catch (e) { res = { cells: [], hotspots: [], size_m: 0, error: e.message }; }
        if (this._gridKey !== key || !this._mapObj) return;
        this._grid = res; this._gridPending = false; this._gridSeq = (this._gridSeq || 0) + 1;
        const side = this.shadowRoot.getElementById("kside"); if (side && !this._trkData) this._kSide(side);
      }
      if (this._gridPending) return;
      const g = this._grid || { cells: [] };
      const sig = `g|${this._gridSeq}|${this._view.mapColor}|${minV}`;
      if (this._drawSig === sig) return;
      this._drawSig = sig;
      this._kLayer.clearLayers(); this._cursor = null;
      for (const c of g.cells) {
        const faint = minV && c[4] < minV;
        L.rectangle([[c[0], c[1]], [c[2], c[3]]], { stroke: false, fillColor: faint ? "#8b9aa6" : this._kColor(c[4], g.background), fillOpacity: faint ? 0.2 : 0.75 })
          .bindPopup(() => esc(t("k.popup", { v: nf(c[4], 3), max: nf(c[5], 3), n: nf(c[6], 0) }))).addTo(this._kLayer);
      }
      for (const h of g.hotspots || []) L.circleMarker([h.lat, h.lon], { radius: 12, color: "#ff453a", weight: 3, fill: false })
        .bindPopup(esc(t("k.hot_line", { v: nf(h.mean, 3), r: nf(h.ratio, 1) }))).addTo(this._kLayer);
      if (note) note.textContent = g.size_m ? t("k.grid_note", { m: nf(g.size_m, 0) }) : "";
    }

    _tImporte(body) {
      const list = this._st.imports || [], fo = this._st.import_folder || {};
      body.innerHTML = `<div class="grid g2 g21"><div class="p"><h3>${t("i.title")}</h3>
          <div class="drop" id="drop"><b>${t("i.drop")}</b> ${t("i.or")} <button class="btn" id="pick">${t("i.pick")}</button>
            <input type="file" id="file" multiple hidden></div>
          <div id="upres">${this._view.upRes || ""}</div>
          <p class="note">${t("i.note")}</p>
          <p class="note">${fo.path ? t("i.folder", { path: `<b>${esc(fo.path)}</b>` }) + (fo.last ? " – " + t(fo.count === 1 ? "i.folder_last_one" : "i.folder_last", { t: when(fo.last), n: nf(fo.count || 0, 0) }) : "")
            : t("i.folder_off")}</p>${fo.path && fo.error ? `<div class="err">${t("i.folder_error", { err: esc(tx(fo.error)) })}</div>` : ""}</div>
        <div class="p"><h3>${t("i.list")}</h3>${list.length ? `<table><tr><th>${t("i.file")}</th><th>${t("i.result")}</th></tr>
          ${list.map((x) => `<tr class="click" data-i="${esc(x.id)}"><td>${esc(tx(x.name))}<br><span class="hint">${when(x.created)} · ${x.saved ? t("i.saved") : esc((x.kinds || []).map((k) => t("kind." + k)).join(", "))}${x.auto ? " · " + t("i.auto") : ""}${(this._st.background || {}).source && this._st.background.source.kind === "import" && this._st.background.source.id === x.id ? " · " + t("bg.active") : ""}</span></td>
            <td>${x.category === "künstlich" ? "☢ " : ""}${esc(tx(x.summary))}</td></tr>`).join("")}</table>` : `<div class="empty">${t("i.none")}</div>`}
          <p class="note">${t("i.save_note")}</p></div></div>
        <div id="idetail"></div>`;
      const inp = body.querySelector("#file"), drop = body.querySelector("#drop");
      body.querySelector("#pick").addEventListener("click", () => inp.click());
      inp.addEventListener("change", () => this._upload([...inp.files], body.querySelector("#upres")));
      drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("on"); });
      drop.addEventListener("dragleave", () => drop.classList.remove("on"));
      drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("on"); this._upload([...e.dataTransfer.files], body.querySelector("#upres")); });
      body.querySelectorAll("tr[data-i]").forEach((tr) => tr.addEventListener("click", () => this._openImport(tr.dataset.i)));
      if (this._imp) this._renderImport(body.querySelector("#idetail"));
    }

    async _upload(files, el) {
      if (!files.length) return;
      el.innerHTML = `<p class="note">${files.length === 1 ? t("i.uploading_one") : t("i.uploading", { n: nf(files.length, 0) })}</p>`;
      const fd = new FormData();
      for (const f of files) fd.append("file", f, f.name);
      try {
        let url = `/api/${D}/import?lang=${LANG}`;
        if (this._cfg && this._cfg.entry_id) url += `&entry_id=${encodeURIComponent(this._cfg.entry_id)}`;
        const r = await this._hass.fetchWithAuth(url, { method: "POST", body: fd });
        const j = await r.json();
        if (!r.ok) throw new Error(j.message || r.statusText);
        this._view.upRes = el.innerHTML = j.results.map((x) => x.error ? `<div class="err">${esc(x.name)}: ${esc(tx(x.error))}</div>`
          : `<p class="note">${x.duplicate ? t("i.dup") : "✓"} ${esc(x.name)}: ${esc(tx(x.summary))}</p>`).join("");
        await this._load();
        const okOne = j.results.find((x) => !x.error);
        if (okOne) this._openImport(okOne.id);
      } catch (e) { this._view.upRes = el.innerHTML = `<div class="err">${t("i.upload_failed", { err: esc(e.message) })}</div>`; }
    }

    async _openImport(id) {
      try { this._imp = await this._msg("import_get", { import_id: id }); } catch (e) { alert(e.message); return; }
      this._render();
      const el = this.shadowRoot.getElementById("idetail"); if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    _renderImport(el) {
      const im = this._imp; if (!el || !im) return;
      let h = `<div class="p" style="margin-top:12px"><div class="bar"><h3 style="margin:0">${esc(tx(im.name))}</h3><span class="sub">${when(im.created)}</span>
        <span class="sp"></span><button class="btn" id="iclose">${t("btn.close")}</button><button class="btn warn" id="idel">${t("btn.delete")}</button></div>`;
      im.items.forEach((it, i) => {
        const kind = t("kind." + it.kind);
        h += `<div style="border-top:1px solid var(--line);padding-top:10px;margin-top:10px"><h3>${esc(kind)} ${esc(it.name || "")}
          <span class="sub">${esc(it.serial || "")} ${it.start ? "· " + when(it.start) : ""} ${it.duration ? "· " + hms(it.duration) : ""}</span></h3>
          ${(it.notes || []).length ? `<p class="note">${it.notes.map((x) => esc(tx(x))).join("<br>")}</p>` : ""}`;
        if (it.kind === "track") {
          const s = it.stats || {};
          h += `<div class="kv"><div><div class="k">${t("i.points")}</div><div class="v">${nf(s.points)}</div></div>
            <div><div class="k">${t("i.distance")}</div><div class="v">${nf((s.distance_m || 0) / 1000, 2)} km</div></div>
            <div><div class="k">${t("i.mean")}</div><div class="v">${nf(s.dose_mean, 3)} µSv/h</div></div>
            <div><div class="k">${t("i.max")}</div><div class="v">${nf(s.dose_max, 3)} µSv/h</div></div></div>
            <canvas id="trk${i}" style="margin-top:10px"></canvas>
            ${(() => { const tid = im.track_map ? im.track_map[String(i)] : (im.tracks || [])[Math.min(im.items.slice(0, i).filter((x) => x.kind === "track").length, (im.tracks || []).length - 1)];
              return tid ? `<div class="bar" style="margin-top:8px"><button class="btn" data-openmap="${esc(tid)}">${t("k.open_map")}</button></div>` : ""; })()}
            ${s.dose_max_at ? `<p class="note">${t("i.map_note", { t: esc(when(s.dose_max_at.t)),
              link: `style="color:var(--blue)" target="_blank" rel="noopener" href="https://www.openstreetmap.org/?mlat=${s.dose_max_at.lat}&mlon=${s.dose_max_at.lon}#map=17/${s.dose_max_at.lat}/${s.dose_max_at.lon}"` })}</p>` : ""}`;
        } else {
          const res = it.result_difference || it.result;
          h += this._nuclideBlock(res, false);
          if (it.hotspot_result && (it.hotspot_result.nuclides || []).length) h += `<div class="nuc art"><div class="t"><b>${t("i.hotspot")}</b><span class="tag">${t("i.intervals", { n: nf(it.hotspot_samples) })}</span></div>
            <div class="lines">${esc(tx(it.hotspot_result.summary))}</div></div>`;
          h += `<canvas id="isp${i}" style="margin-top:8px"></canvas>`;
          if (it.spectrum) {
            const btn = (part, dur, label) => this._isActiveBg("import", im.id, i, part) ? `<span class="tag">${t("bg.active")}</span>`
              : this._bgButton(`data-src="import" data-id="${esc(im.id)}" data-item="${i}" data-part="${part}"`, dur, label);
            h += `<div class="bgwrap"><div class="bar" style="margin-top:8px">${btn("spectrum", it.spectrum.duration)}
              ${it.background ? btn("background", it.background.duration, t("bg.use_included")) : ""}</div><div class="bgch"></div></div>`;
            h += this._exportBar({ source: "import", ref_id: im.id, item: i, part: "spectrum" }, `<button class="btn sm" data-cmpi="${i}">${t("cmp.open")}</button>`);
          }
          if (it.timeline) h += `<canvas id="itl${i}" style="margin-top:8px"></canvas>`;
        }
        h += `</div>`;
      });
      el.innerHTML = h + `</div>`;
      this._wireBgButtons(el);
      this._wireDl(el);
      el.querySelectorAll("[data-cmpi]").forEach((b) => b.addEventListener("click", () => {
        const i = +b.dataset.cmpi, it = im.items[i];
        this._compareIn(`i:${im.id}:${i}`, tx(im.name) + (it.name ? ` – ${it.name}` : ""), { source: "import", ref_id: im.id, item: i, part: "spectrum" });
      }));
      el.querySelectorAll("[data-openmap]").forEach((b) => b.addEventListener("click", () => this._openTrack(b.dataset.openmap, true)));
      el.querySelector("#iclose").addEventListener("click", () => { this._imp = null; this._render(); });
      el.querySelector("#idel").addEventListener("click", async () => {
        if (!confirm(t("i.confirm_delete", { name: tx(im.name) }))) return;
        await this._msg("import_delete", { import_id: im.id }); this._imp = null; this._load();
      });
      im.items.forEach((it, i) => {
        if (it.kind === "track") { const c = el.querySelector(`#trk${i}`); if (c) drawTrack(c, it.points || []); return; }
        const c = el.querySelector(`#isp${i}`);
        if (c && it.spectrum) {
          const series = [{ e: it.spectrum.energies, y: it.spectrum.counts, color: C.spec, fill: C.fill }];
          if (it.background) { const k = it.spectrum.duration / Math.max(1, it.background.duration);
            series.push({ e: it.background.energies, y: it.background.counts.map((x) => x * k), color: C.bg, width: 1 }); }
          const res = it.result_difference || it.result || {};
          drawSpectrum(c, { series, log: true, x0: 20, x1: 3000, height: 260, yLabel: t("chart.counts"),
            markers: (res.nuclides || []).flatMap((n) => (n.lines_found || []).slice(0, 3).map((x) => ({ e: x, label: this._short(n.key),
              color: n.group === "natürlich" ? C.nat : n.group === "medizinisch" ? C.med : C.art }))) });
        }
        const tl = el.querySelector(`#itl${i}`);
        if (tl && it.timeline) {
          const pts = it.timeline.t.map((x, j) => [Date.parse(x), it.timeline.cps[j]]).filter((p) => Number.isFinite(p[0]));
          if (pts.length > 1) drawSeries(tl, pts, { t0: pts[0][0], t1: pts[pts.length - 1][0], color: C.spec, height: 130 });
        }
      });
    }

    async _loadWiki() {
      if (!this._wiki) { try { this._wiki = await this._msg("wiki_list"); } catch (e) { this._wiki = null; } }
      if (!this._lib) { try { this._lib = await this._msg("library"); } catch (e) { this._lib = []; } }
    }

    _tDatenbank(body) {
      const db = this._st.db || {}, w = this._wiki || [], cat = this._view.lexcat || "all";
      const cnt = (c) => (c === "all" ? w.length : w.filter((x) => x.cat === c).length);
      body.innerHTML = `<div class="p"><div class="bar"><input type="search" id="q" placeholder="${t("lx.ph")}" style="flex:1 1 260px" value="${esc(this._view.q || "")}">
          <button class="btn" id="qgo">${t("lx.search_db")}</button></div>
        <div class="seg" style="margin-top:10px">${["all", ...LEXCATS].map((c) => `<button data-lexcat="${c}" aria-pressed="${cat === c}">${c === "all" ? t("lx.all") : t("wk.cat." + c)} (${nf(cnt(c))})</button>`).join("")}</div>
        <p class="note">${t("lx.stats", { w: nf(w.length), n: nf(db.nuclides), m: nf(db.lines), src: esc(tx(db.source)) })}</p><div id="qres"></div></div>
        <div id="dbdetail"></div>
        <div class="p" style="margin-top:12px"><div id="lexgrid"></div></div>`;
      const q = body.querySelector("#q");
      const go = () => this._dbSearch(q.value, body.querySelector("#qres"));
      body.querySelector("#qgo").addEventListener("click", go);
      q.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); });
      q.addEventListener("input", () => { this._view.q = q.value; this._lexGrid(body); });
      body.querySelectorAll("[data-lexcat]").forEach((b) => b.addEventListener("click", () => {
        this._view.lexcat = b.dataset.lexcat;
        body.querySelectorAll("[data-lexcat]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        this._lexGrid(body);
      }));
      this._lexGrid(body);
      if (this._dbList) this._renderDbList(body.querySelector("#qres"));
      if (this._dbItem) this._renderDbItem(body.querySelector("#dbdetail"));
    }

    _lexGrid(body) {
      const el = body.querySelector("#lexgrid"); if (!el) return;
      const cat = this._view.lexcat || "all", f = LEXALIAS.reduce((v, [x, y]) => v.replace(x, y), fold(this._view.q));
      const hit = (x) => !f || [x.symbol, x.name, x.title && x.title.de, x.title && x.title.en].some((v) => fold(v).includes(f));
      const r = (this._wiki || []).filter((x) => (cat === "all" || x.cat === cat) && hit(x));
      el.innerHTML = r.length ? `<div class="lib">${r.map((x) => `<button class="${WCAT[x.cat] || ""}" data-sym="${esc(x.symbol)}"><b>${esc(lexTitle(x))}</b>
          <small>${t("lk.half_life")} ${halfLife(x.half_life)}</small>
          <small>${x.lines && x.lines.length ? x.lines.map((e) => Math.round(e)).join(" · ") + " keV" : t("lx.no_gamma")}</small></button>`).join("")}</div>`
        : `<p class="note" style="margin:0">${t("lx.nothing")}</p>`;
      el.querySelectorAll("button[data-sym]").forEach((b) => b.addEventListener("click", () => this._dbOpen(b.dataset.sym)));
    }

    async _dbSearch(text, el) {
      this._view.q = text;
      if (!String(text).trim()) return;
      try { this._dbList = await this._msg("nuclide_search", { query: text }); } catch (e) { el.innerHTML = `<div class="err">${esc(e.message)}</div>`; return; }
      this._renderDbList(el);
    }

    _renderDbList(el) {
      const r = this._dbList || [];
      if (!r.length) { el.innerHTML = `<p class="note">${t("db.nothing")}</p>`; return; }
      const byEnergy = r[0] && r[0].energy != null;
      el.innerHTML = `<table><tr><th>${t("an.nuclide")}</th>${byEnergy ? `<th class="r">${t("lk.line")}</th><th class="r">${t("lk.intensity")}</th>` : ""}<th>${t("lk.half_life")}</th></tr>
        ${r.slice(0, 60).map((x) => `<tr class="click" data-sym="${esc(x.symbol)}"><td>${esc(x.name)}${x.annihilation ? " (β⁺)" : ""}</td>
          ${byEnergy ? `<td class="r">${nf(x.energy, 1)}</td><td class="r">${pctN(x.intensity)} %</td>` : ""}
          <td>${halfLife(x.half_life)}</td></tr>`).join("")}</table>`;
      el.querySelectorAll("tr[data-sym]").forEach((tr) => tr.addEventListener("click", () => this._dbOpen(tr.dataset.sym)));
    }

    async _dbOpen(sym) {
      try { this._dbItem = await this._msg("nuclide_detail", { symbol: sym }); } catch (e) { alert(e.message); return; }
      if (this._tab !== "datenbank") this._tab = "datenbank";
      if (!this._wiki || !this._lib) await this._loadWiki();
      this._render();
      const el = this.shadowRoot.getElementById("dbdetail"); if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    _wikiBlock(w) {
      const L = w[LANG] || w.de || {};
      const refs = (w.refs || []).filter((r) => String(r[1] || "").startsWith("https:"));
      return `<div class="wiki"><span class="tag ${WCAT[w.cat] || ""}" style="margin-left:0">${t("wk.cat." + w.cat)}</span>
        ${L.summary ? `<p class="lead">${esc(L.summary)}</p>` : ""}
        ${["occurs", "uses", "spectrum", "safety"].map((k) => (L[k] ? `<h4>${t("wk." + k)}</h4><p>${esc(L[k])}</p>` : "")).join("")}
        ${refs.length ? `<h4>${t("wk.refs")}</h4><ul>${refs.map((r) => `<li><a href="${esc(r[1])}" target="_blank" rel="noopener noreferrer">${esc(r[0])}</a></li>`).join("")}</ul>` : ""}</div>`;
    }

    _renderDbItem(el) {
      const d = this._dbItem; if (!el || !d) return;
      const prac = d.practical_lines || [], chain = d.chain_lines || [], lines = prac.length ? prac : d.lines || [];
      el.innerHTML = `<div class="p" style="margin-top:12px"><div class="bar"><h3 style="margin:0">${esc(d.wiki ? lexHead(lexTitle(d.wiki), d.name) : d.name)}</h3>
          <span class="sub">${t("db.detail_sub", { z: d.Z, a: d.A, hl: halfLife(d.half_life) })}${d.positrons ? t("db.positrons", { x: pctN(d.positrons) }) : ""}</span>
          <span class="sp"></span><button class="btn" id="dbclose">${t("btn.close")}</button></div>
        ${d.wiki ? this._wikiBlock(d.wiki) : ""}
        ${d.library ? `<p class="note">${t("db.in_list", { name: quote(esc(nm(d.library))), group: esc(grpLabel(d.library.group)), src: esc((LANG === "en" && d.library.src_en ? lcFirst(d.library.src_en) : d.library.src) || "") })}</p>` : ""}
        <div class="grid g2"><div><h3>${t("db.decay")}</h3><table><tr><th>${t("db.mode")}</th><th>${t("db.daughter")}</th><th class="r">${t("db.branch")}</th><th>${t("db.daughter_hl")}</th></tr>
          ${(d.decays || []).map((x) => `<tr ${x.child ? `class="click" data-sym="${esc(x.child)}"` : ""}><td>${esc(DECAY(x.mode))}</td><td>${esc(x.child_name || "–")}</td>
            <td class="r">${x.branch < 1e-5 ? "< " + nf(0.001, 3) : nf(x.branch * 100, x.branch < 0.01 ? 3 : 1)} %</td><td>${x.child ? halfLife(x.child_half_life) : ""}</td></tr>`).join("")}</table></div>
        <div><h3>${t(prac.length ? "db.lines_short" : "db.lines")}</h3><canvas id="dbl"></canvas>
          <table><tr><th class="r">keV</th><th class="r">${t(prac.length ? "db.per_parent" : "db.per_decay")}</th></tr>${lines.slice(0, 15).map((l) => `<tr><td class="r">${nf(l.energy, 2)}</td><td class="r">${pctN(l.intensity)} %</td></tr>`).join("")}</table></div></div>
        ${chain.some((c) => !lines.some((l) => l.energy === c.energy)) ? `<details><summary>${t("db.chain", { n: nf(chain.length, 0) })}</summary><table><tr><th class="r">keV</th><th class="r">${t("db.per_parent")}</th></tr>
          ${chain.slice(0, 40).map((l) => `<tr><td class="r">${nf(l.energy, 2)}</td><td class="r">${pctN(l.intensity)} %</td></tr>`).join("")}</table></details>` : ""}
        <p class="note">${t("db.source", { src: esc(tx(d.source)) })}</p></div>`;
      el.querySelector("#dbclose").addEventListener("click", () => { this._dbItem = null; this._render(); });
      el.querySelectorAll("tr[data-sym]").forEach((tr) => tr.addEventListener("click", () => this._dbOpen(tr.dataset.sym)));
      const c = el.querySelector("#dbl");
      if (c && lines.length) {
        const e = [], y = [];
        for (const l of lines) { e.push(l.energy - 0.01, l.energy, l.energy + 0.01); y.push(0, l.intensity * 100, 0); }
        const order = e.map((v, i) => [v, y[i]]).sort((a, b) => a[0] - b[0]);
        const mx = Math.max(...lines.map((l) => l.energy));
        drawSpectrum(c, { series: [{ e: order.map((p) => p[0]), y: order.map((p) => p[1]), color: C.mark, width: 2 }], log: false, x0: 0,
          x1: Math.max(100, Math.min(3000, mx * 1.1)), height: 160, yLabel: "%" });
      }
    }

    _deviceRows() {
      const E = this._ents(), s = (r) => this._s(E.rc[r]);
      const sw = (r, label, small) => { const x = s(r); if (!x) return "";
        return `<div class="row"><div class="l">${label}${small ? `<small>${small}</small>` : ""}</div>
          <button class="sw" data-sw="${E.rc[r]}" role="switch" aria-checked="${x.state === "on"}" ${x.state === "unavailable" ? "disabled" : ""}></button></div>`; };
      const nb = (r, label, unit) => { const x = s(r); if (!x) return "";
        return `<div class="row"><div class="l">${label}</div><span><input type="number" data-num="${E.rc[r]}" value="${esc(Number.isFinite(+x.state) ? String(+x.state) : x.state)}" step="any"
          style="width:110px;text-align:right"> <span class="sub">${esc(unit || x.attributes.unit_of_measurement || "")}</span></span></div>`; };
      const sel = (r, label) => { const x = s(r); if (!x) return "";
        const lbl = (o) => (I18N[LANG]["opt." + o] != null ? t("opt." + o) : /^\d+s$/.test(o) ? o.replace(/s$/, " s") : o);
        return `<div class="row"><div class="l">${label}</div><select data-sel="${E.rc[r]}">${(x.attributes.options || []).map((o) =>
          `<option value="${esc(o)}" ${o === x.state ? "selected" : ""}>${esc(lbl(o))}</option>`).join("")}</select></div>`; };
      return `<div class="grid g2"><div class="p"><h3>${t("dev.device")}</h3>${sw("sound", t("dev.sound"))}${sw("vibration", t("dev.vibration"))}${sw("display", t("dev.display"))}
          ${sw("backlight", t("dev.backlight"))}${nb("brightness", t("dev.brightness"))}${sel("direction", t("dev.direction"))}${sel("off_time", t("dev.off_time"))}</div>
        <div class="p"><h3>${t("dev.thresholds")}</h3>${nb("dr_l1", t("dev.dr1"))}${nb("dr_l2", t("dev.dr2"))}
          ${nb("cr_l1", t("dev.cr1"))}${nb("cr_l2", t("dev.cr2"))}${nb("ds_l1", t("dev.ds1"))}${nb("ds_l2", t("dev.ds2"))}</div></div>`;
    }
    _wireDevice() {
      const r = this.shadowRoot;
      r.querySelectorAll("[data-sw]").forEach((b) => b.addEventListener("click", () =>
        this._hass.callService("switch", b.getAttribute("aria-checked") === "true" ? "turn_off" : "turn_on", { entity_id: b.dataset.sw })));
      r.querySelectorAll("[data-num]").forEach((i) => i.addEventListener("change", () => {
        const v = Number(String(i.value).replace(",", ".")); if (Number.isFinite(v)) this._hass.callService("number", "set_value", { entity_id: i.dataset.num, value: v });
      }));
      r.querySelectorAll("[data-sel]").forEach((s) => s.addEventListener("change", () =>
        this._hass.callService("select", "select_option", { entity_id: s.dataset.sel, option: s.value })));
    }

    _tGeraet(body) {
      const st = this._st, E = this._ents(), cal = st.calibration || {}, bg = st.background || {};
      const conn = this._s(E.own.connection);
      body.innerHTML = `<div class="p" style="margin-bottom:12px"><h3>${t("dev.connection")}</h3>
          <div class="row"><div class="l">${t("dev.connect")}<small>${t("dev.connect_note")}</small></div>
            <button class="sw" id="conn2" role="switch" aria-checked="${conn ? conn.state === "on" : false}" ${conn ? "" : "disabled"}></button></div></div>
        <div id="devrows">${this._deviceRows()}</div>
        <div class="p" style="margin-top:12px"><h3>${t("dev.analysis")}</h3>
          <div class="kv"><div><div class="k">${t("dev.background")}</div><div class="v">${bg.hours != null ? span(bg.hours) : "–"}</div></div>
            <div><div class="k">${t(bg.source ? "dev.set" : "dev.since")}</div><div class="v">${when(bg.since)}</div></div>
            <div><div class="k">${t("dev.gain")}</div><div class="v">${cal.gain ? nf((cal.gain - 1) * 100, 2) + " %" : "–"}</div></div>
            <div><div class="k">${t("dev.model")}</div><div class="v">${esc(st.model || "–")}</div></div></div>
          <p class="note">${t("dev.bg_line", { desc: this._bgDesc(st.background) })}${st.background_prev ? `<br>${t("dev.prev_line", { desc: this._bgDesc(st.background_prev) })}` : ""}</p>
          <div class="bar" style="margin-top:12px"><button class="btn" id="refresh">${t("dev.refresh")}</button>
            <button class="btn" id="savebg" ${bg.hours ? "" : "disabled"}>${t("dev.save_bg")}</button>
            ${st.background_prev ? `<button class="btn" id="prevbg">${t("dev.restore")}</button>` : ""}
            <button class="btn warn" id="resetbg">${t("dev.reset")}</button></div><div id="bgres"></div>
          <p class="note">${t("dev.note", { v: VERSION })}</p></div>
        ${this._healthPanel()}`;
      this._wireDevice();
      this._drawHealth(body);
      const c2 = body.querySelector("#conn2");
      c2.addEventListener("click", async () => { c2.disabled = true;
        try { await this._hass.callService("switch", c2.getAttribute("aria-checked") === "true" ? "turn_off" : "turn_on", { entity_id: E.own.connection }); }
        catch (e) { alert(e.message); } setTimeout(() => this._render(), 800); });
      body.querySelector("#refresh").addEventListener("click", async (ev) => { ev.target.disabled = true;
        try { const r = await this._msg("refresh"); if (!r.ok) alert(t("dev.no_answer")); } catch (e) { alert(e.message); }
        ev.target.disabled = false; });
      const bgres = body.querySelector("#bgres");
      const run = async (fn) => { try { await fn(); } catch (e) { bgres.innerHTML = `<div class="err">${esc(e.message)}</div>`; } };
      body.querySelector("#resetbg").addEventListener("click", () => run(async () => {
        if (!confirm(t("dev.confirm_reset"))) return;
        await this._msg("reset_background"); await this._load(); }));
      body.querySelector("#savebg").addEventListener("click", (ev) => run(async () => {
        ev.target.disabled = true;
        const r = await this._msg("spectrum_save", { what: "background" });
        this._toast(t("saved.toast", { name: esc(tx(r.name)) })); await this._load(); }));
      const pb = body.querySelector("#prevbg");
      if (pb) pb.addEventListener("click", () => run(async () => {
        if (!confirm(t("dev.confirm_restore", { desc: plain(this._bgDesc(st.background_prev)) }))) return;
        await this._msg("background_restore"); await this._load(); }));
    }
  }

  customElements.define(TAG, RadiacodeAnalyseCard);
  window.customCards = window.customCards || [];
  setLang(null);
  window.customCards.push({ type: TAG, name: t("card.name"), description: t("card.desc"), preview: false });
  console.info(`%c RADIACODE-ANALYSE %c ${VERSION} `, "background:#2c9c45;color:#fff;font-weight:600", "background:#141b21;color:#e8eef2");
})();
