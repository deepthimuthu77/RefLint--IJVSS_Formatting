# Browser citation extraction prototype

Build the original RefLint editor with python3 browser-crf/build.py and serve only browser-crf/site as static files. The standalone index.html is a parser demonstration. No Python, Docker or Java is required for the editor. Use a local HTTP server for testing, since browsers restrict fetch from file URLs. Choose a DOCX file, select individual corrections and download a new copy. Alternatively paste one reference per line. The browser handles the entire file locally using fflate 0.8.2 (see fflate-LICENSE.txt). The prototype does not check Crossref or verify a locator as a page or article number.

Only supported edits within a single Word text run are offered. The prototype checks title separators, commas before the final author, journal italics, volume/article labels and DOI normalization. An external file-linked chart with cached data can be reviewed. Export requires explicit approval to disconnect the linked file while retaining cached chart data. Other external resources and embedded objects are rejected. The original is never overwritten.

Local browser tests covered Mishra (47 references, 115 suggestions) and Seelan (28 references, 17 suggestions). Both exported files reopened. A separate single-selection test changed only reference 1 in each manuscript. The automated file-picker interaction timed out, so the UI test supplied local File objects and captured the generated download blobs. The integrated editor also passed a two-document scan, individual approval, verified export and rescan. The Seelan batch test approved all 17 suggestions in Table view. Word rendering and the Windows 11 workflow still need testing. Crossref, library import and Docker setup are unavailable in the static build. Local account sign-in is optional.

The decoder uses the GROBID citation Wapiti model from CRF image 232e927cebd8 (runtime revision 0.9.1-143-g3c8c82762). The JavaScript feature extraction and field formatting are approximations. The generated model and dictionaries are local assets. Review redistribution rights before publishing. Do not put manuscripts in the served directory.

From the repository root, prepare the assets from the installed CRF container if needed.

```sh
docker compose cp crf:/opt/grobid/grobid-home /tmp/reflint-grobid-home
python3 browser-crf/prepare.py /tmp/reflint-grobid-home
python3 browser-crf/build.py
python3 -m http.server 8793 --bind 127.0.0.1 --directory browser-crf/site
```

Open http://127.0.0.1:8793/. For the developer comparison, run with the project dependencies, Node.js and the CRF service on port 18070.

```sh
PYTHONPATH=src .venv/bin/python browser-crf/compare.py manuscripts/originals/M260805_Mishra_et_al.docx 'manuscripts/originals/P260714_Seelan_et_al _Proof_v1.docx'
```

The comparison reads only paragraph text from word/document.xml. It does not run the full upload workflow. Exact agreement with the local service is a compatibility measure, not a measure of editorial correctness. The prototype preserves leading zeros in printed locators and treats explicit article numbers as locators, even when GROBID reports an issue.

Pass `--deep` to compare the native CRF and deep services as well (deep on port 18071). This is a development benchmark, not browser deep inference. On the two original manuscripts the native engines agreed on all eight fields for 42/47 Mishra references and 24/28 Seelan references. Review Mishra 13, 24, 35, 45, 47 and Seelan 4, 18, 27, 28 against the source. Agreement alone cannot establish accuracy.
