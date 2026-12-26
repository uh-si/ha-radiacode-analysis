# Drittanbieter-Daten / Third-party data

## Nukliddaten / Nuclide data

`custom_components/radiacode_analysis/nuclides.json.gz` enthält Halbwertszeiten, Zerfallswege sowie Gamma- und Röntgenlinien aus **SandiaDecay** (`sandia.decay.xml`) der Sandia National Laboratories, die ihrerseits auf den ENSDF-Datenblättern beruhen.

`custom_components/radiacode_analysis/nuclides.json.gz` contains half-lives, decay paths and gamma and X-ray lines from **SandiaDecay** (`sandia.decay.xml`) by Sandia National Laboratories, which in turn is based on the ENSDF data sheets.

- Quelle / Source: https://github.com/sandialabs/SandiaDecay (Commit `cd75314b56e12b80497531a1fbeed9c8e9968403`)
- Lizenz / License: GNU Lesser General Public License v2.1 – [LICENSES/LGPL-2.1.txt](LICENSES/LGPL-2.1.txt)
- Diese Datei steht weiterhin unter der LGPL v2.1. / This file remains under the LGPL v2.1.

Die Datei wird mit [`tools/build_nuclide_db.py`](tools/build_nuclide_db.py) erzeugt: Linien unter 10⁻⁵ pro Zerfall entfallen, Energien sind auf 0,01 keV gerundet, die 511-keV-Ausbeute stammt aus den Positronen-Anteilen.

The file is generated with [`tools/build_nuclide_db.py`](tools/build_nuclide_db.py): lines below 10⁻⁵ per decay are dropped, energies are rounded to 0.01 keV, and the 511 keV yield is derived from the positron branches.

```sh
python3 tools/build_nuclide_db.py sandia.decay.xml custom_components/radiacode_analysis/nuclides.json.gz
```

Die Werte sind nicht als verbindliche Referenzdaten gedacht. / The values are not intended as authoritative reference data.

## Bluetooth-Anbindung / Bluetooth connection

Der Ordner `custom_components/radiacode_analysis/device/` und die Tests unter `test/device/` beruhen auf der Home-Assistant-Integration **ha-radiacode** von Bryan Fleming (Stand `9d7d6631d055e4f58a151b4875457a3854de2b83`, Version 2026.12.2). Der Code wurde übernommen und angepasst: eigene Domain, zweisprachige Bezeichnungen, gemeinsames Gerät mit der Analyse, eigene Fehlermeldungen; Kommentare und Docstrings wurden entfernt.

The folder `custom_components/radiacode_analysis/device/` and the tests under `test/device/` are based on the Home Assistant integration **ha-radiacode** by Bryan Fleming (revision `9d7d6631d055e4f58a151b4875457a3854de2b83`, version 2026.12.2). The code was taken over and adapted: own domain, bilingual names, a device shared with the analysis, own error messages; comments and docstrings were removed.

- Quelle / Source: https://github.com/303Bryan/ha-radiacode
- Lizenz / License: MIT – Copyright (c) 2025 Bryan Fleming – [LICENSES/MIT-Bryan-Fleming.txt](LICENSES/MIT-Bryan-Fleming.txt)

Das Bluetooth-Protokoll dort wurde nach diesen Projekten nachgebaut / The Bluetooth protocol there was reimplemented after these projects:

- **cdump/radiacode** – https://github.com/cdump/radiacode – MIT – Copyright (c) 2021 Maxim Andreev – [LICENSES/MIT-Maxim-Andreev.txt](LICENSES/MIT-Maxim-Andreev.txt)
- **mkgeiger/RadiaCode** – https://github.com/mkgeiger/RadiaCode – MIT – Copyright (c) 2025 Markus Geiger – [LICENSES/MIT-Markus-Geiger.txt](LICENSES/MIT-Markus-Geiger.txt)

## Alles andere / Everything else

Der übrige Code, die Nuklid-Suchliste (`library.json`), die Bilder und Anleitungen stehen unter der [MIT-Lizenz](LICENSE) – © 2026 U. Hartung.

All other code, the nuclide search list (`library.json`), the images and the manuals are licensed under the [MIT License](LICENSE) – © 2026 U. Hartung.
