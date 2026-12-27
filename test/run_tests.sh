#!/bin/bash
set -u
cd "$(dirname "$0")" || exit 1
find .. -name __pycache__ -prune -exec rm -rf {} +
PY=${PYTHON:-python3}
rc=0
for t in check_no_comments check_translations test_analysis; do
  echo "::group::$t"
  if "$PY" "$t.py"; then echo "::endgroup::"; else echo "::endgroup::"; echo "::error::$t fehlgeschlagen"; rc=1; fi
done
echo "::group::test_device"
if PYTHONPATH=.. "$PY" -m pytest -q -p no:cacheprovider -p no:homeassistant -p no:pytest_homeassistant -p no:respx -c device/pytest.ini --rootdir=device --confcutdir=device device; then echo "::endgroup::"; else echo "::endgroup::"; echo "::error::test_device fehlgeschlagen"; rc=1; fi
echo "::group::test_ha"
if "$PY" -m pytest -q -c pytest.ini test_ha.py test_edge.py test_features.py test_merge.py test_v21.py test_wiki.py; then echo "::endgroup::"; else echo "::endgroup::"; echo "::error::test_ha fehlgeschlagen"; rc=1; fi
exit $rc
